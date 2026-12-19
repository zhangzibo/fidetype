r"""Plan A runner: same-user pretraining (arm P) with controls, time-ordered split (follow-up to P15-54, gap 219).

Our own code, Apache-2.0. Plan: plan.md (pre-registered, d7b699b, frozen) and amendment-1.md (runner choices,
before any GPU run). Rules: same_user_rules.py (frozen, imported, not copied). Values: config.json.

A thin wrapper over the P15-54 runner (``../2026-11-25-f3-small-data-falcon/f3s.py``, imported READ-ONLY and
UNCHANGED): its H2 reader, H2Store, model (per-session A_s, P_in, E1a trunk, head), train loop with exact resume,
target run (S1 blank bias, S2 'trained' flag, C1 shuffle), re-seed rules (S3), C2 and C1 rules and the commit gate.
This file adds: the two tracks F and O (plan 4), the P and PD pretraining per track (PD = deranged source labels),
the six run types R, P, PD, R-d, P-d, PD-d per (track, budget, seed), the GPU caps (8 h track F, 20 h total) and the
outcome from the frozen rule functions.

Stages (``all`` runs them in order; finished parts are skipped; every training part resumes from its checkpoint):
  prep      stage 0 (CPU): NWB -> own H2 cache, roles (time order asserted), removed source trials, overlap,
            frames per character -> session_roles.json (no neural value, no text)
  gate 0    results/session_roles.json committed and on origin/main (else exit code 4)
  pretrain  P-F, PD-F, P-O, PD-O (10,000 steps each, source sessions only) -> pretrain.json; S2 fails -> exit 5
  gate 1    results/pretrain.json committed and on origin/main (else exit code 4)
  target    track F (seeds 30-34; budgets 12, 3; R, P, PD, R-d, P-d, PD-d), then track O (budgets 24, 12, 3)
  summary   labels, outcome -> summary.json (aggregates only; also results/summary.json)

Run (repo root, GPU venv):  C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-11-28-f3-same-user-pretraining\launch.py
A file ``pause`` or ``stop`` in --out saves latest.pt after the current step and exits with code 3.
Exit codes: 0 done / cap / partial, 2 refused, 3 paused, 4 waiting for a commit, 5 data stop or pretraining stop.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import date
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
P54_DIR = HERE.parent / "2026-11-25-f3-small-data-falcon"
sys.path.insert(0, str(P54_DIR))
sys.path.insert(0, str(HERE))
import f3s  # noqa: E402  (P15-54 runner, read only)
import same_user_rules as SR  # noqa: E402  (frozen rules of plan.md)

e1, R8 = f3s.e1, f3s.R8
DATA_ROOT = Path(os.environ.get("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser().absolute()
OUT = DATA_ROOT / "derived/f3-same-user"
DERIVED = DATA_ROOT / "derived"
RESULTS = HERE / "results"
OWN = "f3-same-user"
REFUSED, PAUSED, WAITING, DATA_STOP = 2, 3, 4, 5
ARMS = ("R", "P", "PD")
TRACKS = ("F", "O")
DataStop = f3s.DataStop


class CapReached(Exception):
    pass


class PretrainStop(Exception):
    pass


# =====================================================================================================================
# Roles and data rules (CPU-tested)
# =====================================================================================================================


def check_time_order(roles: dict) -> None:
    """Plan 4.2: every source session is strictly earlier than every test session of its track; no session is both.
    Raises RuntimeError (never stripped by python -O, unlike assert)."""
    for t in TRACKS:
        src, test = list(roles[t]["source"]), list(roles[t]["test"])
        if not src or not test:
            raise RuntimeError(f"track {t}: empty source or test list")
        if set(src) & set(test):
            raise RuntimeError(f"track {t}: a session is both source and test")
        if max(src) >= min(test):
            raise RuntimeError(f"track {t}: source session {max(src)} is not earlier than test session {min(test)}")


def held_texts(store: f3s.H2Store, test: list[str], test_last: int) -> set[str]:
    return {store.meta[i]["text"] for d in test for i in store.by_date[d][-test_last:]}


def source_trials(store: f3s.H2Store, tr: dict, test_last: int) -> tuple[list[int], int]:
    """Plan 4.2: all trials of the track's source sessions (date order, then trial order) minus the trials whose text
    equals the text of a test sentence (the last ``test_last`` trials of a test session) of the same track."""
    held = held_texts(store, tr["test"], test_last)
    idx = [i for d in sorted(tr["source"]) for i in store.by_date[d]]
    keep = [i for i in idx if store.meta[i]["text"] not in held]
    last = min(tr["test"])
    if any(store.meta[i]["date"] >= last for i in keep):
        raise RuntimeError("a source trial is not earlier than the first test session")
    return keep, len(idx) - len(keep)


def source_targets(store: f3s.H2Store, idx: list[int], arm: str, rng_key) -> dict:
    """P: the true text of each source trial. PD (plan 6): each source trial gets the text of another source trial,
    a derangement over all kept source trials of the track, RNG ``rng_key`` (default [12345, 77])."""
    if arm == "P":
        return {i: store.tgt[i] for i in idx}
    if arm != "PD":
        raise ValueError(arm)
    perm = e1.derangement(len(idx), np.random.default_rng(list(rng_key)))
    return {idx[k]: store.tgt[idx[int(perm[k])]] for k in range(len(idx))}


def overlap(store: f3s.H2Store, tr: dict, test_last: int) -> dict:
    """Per budget: test sentences whose text also occurs in the run's train pool (counts only, not removed)."""
    out = {}
    for b in tr["budgets"]:
        pool, ev = store.split(tr["test"], b, test_last)
        texts = {store.meta[i]["text"] for i in pool}
        out[str(b)] = int(sum(store.meta[i]["text"] in texts for i in ev))
    return out


def frames_per_char(store: f3s.H2Store, idx: list[int]) -> float:
    """S1 report (descriptive only): 10 ms frames per target character of a pool."""
    return round(float(sum(store.length[i] for i in idx)) / max(1, sum(len(store.tgt[i]) for i in idx)), 2)


def days_between(a: str, b: str) -> int:
    da = date(int(a[:4]), int(a[4:6]), int(a[6:]))
    db = date(int(b[:4]), int(b[4:6]), int(b[6:]))
    return (db - da).days


def smoke_roles(real: dict, counts: dict) -> dict:
    """CPU smoke test (plan 12): stand-in tracks built from SOURCE sessions only. Stand-in test = the last 2 source
    sessions (not a real test session) with enough trials; stand-in source = the 2 sessions before them. No real test
    session of either track is ever a stand-in target."""
    forbidden = set(real["F"]["test"]) | set(real["O"]["test"])
    out = {}
    for t in TRACKS:
        b = list(real[t]["budgets"])
        need = max(b) + SR.TEST_LAST
        src = [d for d in real[t]["source"] if d not in forbidden]
        test = [d for d in src if counts[d] >= need][-2:]
        out[t] = {"test": test, "source": [d for d in src if d < test[0]][-2:], "budgets": b}
    if any(set(out[t]["test"]) & forbidden for t in TRACKS):
        raise RuntimeError("smoke roles use a real test session")
    check_time_order(out)
    return out


def target_plan(roles: dict, cfg: dict) -> list[dict]:
    """Plan 12, steps 4-5: per track (F, then O), per seed (30-34), per budget (largest first): R, P, PD, then R-d,
    P-d, PD-d (j = 0). The conditional C2 pairs (j = 1, 2) are added at run time."""
    s2 = cfg["stage2"]
    out = []
    for t in s2["track_order"]:
        for s in s2["seeds"]:
            for b in sorted(roles[t]["budgets"], reverse=True):
                for a in s2["normal_arms"]:
                    out.append({"track": t, "arm": a, "budget": int(b), "seed": int(s), "j": None})
                for a in s2["deranged_arms"]:
                    out.append({"track": t, "arm": a, "budget": int(b), "seed": int(s), "j": 0})
    return out


def run_dir(track: str, arm: str, budget: int, seed: int, j: int | None = None) -> str:
    return f"{track}/{f3s.run_name(arm, budget, seed, j)}"


#: Normal arm(s) that each deranged arm is checked against (plan 8): R-d -> C2(R); P-d -> C2(P);
#: PD-d -> C2*(P) (against P normal) and C2(PD) (against PD normal). Amendment 1, point 3.
C2_REFS = {"R": ("R",), "P": ("P",), "PD": ("P", "PD")}


def needs_extra(normals: dict, der_arm: str, der_cer: float, rules: dict) -> bool:
    """Amendment 1, point 3: 2 more deranged runs if the first one is within +-c2_band of the need of ANY control
    it serves. normals = {arm: accepted normal test CER}."""
    return any(f3s.c2_triggers_extra(normals[a], der_cer, rules) for a in C2_REFS[der_arm])


def control(normal: dict, der: dict, der_bad: set, norm_arm: str, der_arm: str, budget: int, rules: dict,
            seeds: list[int]) -> dict:
    """C2-type control (plan 8) with the P15-54 rule f3s.c2_rule: deranged runs of ``der_arm`` against the normal runs
    of ``norm_arm``. normal[(arm, b, s)] = result; der[(arm, b, s, j)] = test CER; der_bad = untrained deranged keys."""
    n2 = {("X", budget, s): normal[(norm_arm, budget, s)] for s in seeds if (norm_arm, budget, s) in normal}
    d2 = {("X", budget, s, j): v for (a, b, s, j), v in der.items() if a == der_arm and b == budget}
    bad = {("X", budget, s, j) for (a, b, s, j) in der_bad if a == der_arm and b == budget}
    r = f3s.c2_rule("X", budget, n2, d2, rules, seeds, bad)
    r.update({"normal_arm": norm_arm, "deranged_arm": der_arm})
    r.pop("arm", None)
    return r


def c2_state(p) -> str | None:
    return None if p is None else ("pass" if p else "fail")


def cell_eval(normal: dict, der: dict, der_bad: set, budget: int, rules: dict, seeds: list[int]) -> dict:
    """Plan 8-9 for one (track, budget) cell. Returns the P cell label (same_user_rules.p_cell_label), the PD arm
    label (arm_label), the R qualifier and every verdict and control. Label None if a run is missing (cap)."""
    missing = [f"{a}-s{s}" for a in ARMS for s in seeds if (a, budget, s) not in normal]
    if missing:
        return {"budget": budget, "status": "not run (cap)", "missing": missing, "p_label": None, "pd_label": None}
    ref = np.asarray(normal[("R", budget, seeds[0])]["test_ref"], float)
    E = {}
    for a in ARMS:
        for s in seeds:
            if not np.array_equal(np.asarray(normal[(a, budget, s)]["test_ref"], float), ref):
                raise RuntimeError("test references differ")
        E[a] = np.asarray([normal[(a, budget, s)]["test_edits_final"] for s in seeds], float)
    n, bs = int(rules["bootstrap_n"]), int(rules["bootstrap_seed"])
    ci, v = {}, {}
    for a, b in (("P", "R"), ("PD", "R"), ("P", "PD")):
        c = SR.hier_ci(E[a], E[b], ref, n=n, seed=bs)
        ci[f"{a}|{b}"] = c
        v[f"{a}|{b}"] = SR.verdict(c["d_seeds"], c["lo"], c["hi"])
    ctl = {"C2(R)": control(normal, der, der_bad, "R", "R", budget, rules, seeds),
           "C2(P)": control(normal, der, der_bad, "P", "P", budget, rules, seeds),
           "C2*(P)": control(normal, der, der_bad, "P", "PD", budget, rules, seeds),
           "C2(PD)": control(normal, der, der_bad, "PD", "PD", budget, rules, seeds)}
    c1 = {a: f3s.c1_rule(a, budget, normal, rules, seeds) for a in ("P", "PD")}
    untrained = sorted(f"{a}-s{s}" for a in ARMS for s in seeds if normal[(a, budget, s)].get("trained") is False)
    unstable_p = bool(untrained)  # amendment 1, point 4: R, P and PD are all paired in the P cell
    unstable_pd = any(not x.startswith("P-") for x in untrained)  # R or PD
    rows = {"budget": budget, "verdict": v, "ci": ci, "controls": ctl, "C1": c1, "untrained_normal": untrained}
    states = {k: c2_state(x["pass"]) for k, x in ctl.items()}
    if None in states.values():
        return {**rows, "status": "incomplete control", "p_label": None, "pd_label": None}
    p_label = SR.p_cell_label(v["P|R"], states["C2*(P)"], bool(c1["P"]["pass"]), v["P|PD"], states["C2(P)"],
                              unstable_p)
    pd_label = SR.arm_label(v["PD|R"], states["C2(PD)"], bool(c1["PD"]["pass"]), unstable_pd)
    sec_rules = {**rules, "seed_ci_min": math.ceil(2 * len(seeds) / 3 - 1e-9)}
    secondary = {f"{a}|R": f3s.win(a, "R", budget, normal, sec_rules, seeds) for a in ("P", "PD")}
    return {**rows, "status": "done", "p_label": p_label, "pd_label": pd_label,
            "r_qualifier": "R-reads" if states["C2(R)"] == "pass" else "R-no-read",
            "secondary_rule": {k: {"pass": w["pass"], "all_d_positive": w["all_d_positive"],
                                   "n_ci_above_0": w["n_ci_above_0"], "seed_ci_min": sec_rules["seed_ci_min"]}
                               for k, w in secondary.items()}}


def outcome_from(cells: dict) -> dict:
    """Plan 9 experiment outcome from the P labels; a cell without a label (cap) gives 'not run (cap)'."""
    if all(cells.get(k) for k in [("F", b) for b in SR.BUDGETS["F"]] + [("O", b) for b in SR.BUDGETS["O"]]):
        return SR.outcome(cells)
    o = {str(b): cells.get(("O", b)) for b in SR.BUDGETS["O"]}
    return {"primary": cells.get(("F", 12)) or "not run (cap)", "HA2": cells.get(("F", 3)) or "not run (cap)",
            "HA3": SR.track_o_label(o) if all(o.values()) else "not run (cap)", "agree": None}


def check_out(out: Path, derived: Path = DERIVED) -> bool:
    """Never write into another experiment's derived folder (only derived/f3-same-user or outside derived)."""
    return f3s.F3.check_out(out, derived, own=OWN)


# =====================================================================================================================
# Clock with a per-track share (plan 11 caps: track F 8 h, total 20 h)
# =====================================================================================================================


class Clocks:
    """GPU wall clock of the main run (total) and the share of each track. ``set_track`` names the track that the
    following time belongs to (pretraining of a track counts for that track). Saved at every checkpoint."""

    def __init__(self, path: Path):
        self.path = path
        old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        self.total = float(old.get("seconds", 0.0))
        self.tracks = {t: float(old.get("tracks", {}).get(t, 0.0)) for t in TRACKS}
        self.launches = old.get("launches", []) + [{"start": time.strftime("%Y-%m-%dT%H:%M:%S")}]
        self.t0 = self.mark = time.time()
        self.active: str | None = None

    def _flush(self) -> None:
        now = time.time()
        dt = now - self.mark
        self.total += dt
        if self.active:
            self.tracks[self.active] += dt
        self.mark = now

    def set_track(self, t: str | None) -> None:
        self._flush()
        self.active = t

    def hours(self) -> float:
        self._flush()
        return self.total / 3600.0

    def track_hours(self, t: str) -> float:
        self._flush()
        return self.tracks[t] / 3600.0

    def save(self) -> None:
        self._flush()
        self.launches[-1]["end"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        self.launches[-1]["seconds"] = round(time.time() - self.t0, 1)
        e1.save_json({"seconds": round(self.total, 1), "tracks": {t: round(v, 1) for t, v in self.tracks.items()},
                      "launches": self.launches}, self.path)


class Env(f3s.Env):
    """f3s.Env plus a smoke-only stop hook: after ``stop_after`` stop checks (one per optimiser step) the job writes
    its own ``stop`` file, so a CPU dry run can prove an exact stop / resume at a fixed step."""

    stop_after: int | None = None
    _checks: int = 0

    def stop_requested(self) -> bool:
        if self.stop_after is not None:
            self._checks += 1
            if self._checks == self.stop_after:
                (self.out / "stop").write_text("smoke stop hook", encoding="utf-8")
        return super().stop_requested()


def cap_check(env: Env, track: str, pretraining: bool = False) -> None:
    """Plan 11: checked before each run (a started run finishes). Total cap 20 h; track-F cap 8 h for track-F target
    runs (amendment 1, point 7: the track-F clock includes the track-F pretraining time)."""
    caps = env.cfg["caps"]
    if env.clock is None:
        return
    if env.clock.hours() >= float(caps["total_hours"]):
        raise CapReached("total")
    if track == "F" and not pretraining and env.clock.track_hours("F") >= float(caps["track_F_hours"]):
        raise CapReached("F")


# =====================================================================================================================
# Stage 0 (CPU)
# =====================================================================================================================


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def data_check(cfg: dict, files: list[Path]) -> dict | None:
    """Each local H2 held-in calibration file has the size and SHA-256 of the P15-54 manifest (CC BY 4.0)."""
    man = Path(cfg["raw"]["manifest"])
    if not man.exists():
        return None
    pre = cfg["raw"]["manifest_prefix"]
    m = {x["path"][len(pre):]: x for x in json.loads(man.read_text(encoding="utf-8")) if x["path"].startswith(pre)}
    ok = [p.name in m and p.stat().st_size == int(m[p.name]["size"]) and sha256(p) == m[p.name]["sha256"]
          for p in files]
    if not all(ok):
        raise DataStop("an H2 file does not match the manifest (size or SHA-256)")
    return {"dandiset": "000950", "version": next(iter(m.values()))["version"], "files": len(files),
            "bytes": int(sum(p.stat().st_size for p in files)), "sha256_ok": True}


def build_record(store: f3s.H2Store, counts: dict, roles: dict, test_last: int) -> dict:
    """session_roles.json content: dates, counts, roles, counts of removed and overlapping trials, frames per
    character. No neural value, no text, no time stamp (the gate compares it with the committed copy)."""
    tracks = {}
    for t in TRACKS:
        tr = roles[t]
        keep, removed = source_trials(store, tr, test_last)
        last = max(tr["source"])
        fpc = {}
        for b in tr["budgets"]:
            pool, _ = store.split(tr["test"], b, test_last)
            fpc[str(b)] = frames_per_char(store, pool)
        tracks[t] = {"test": list(tr["test"]), "source": list(tr["source"]), "budgets": list(tr["budgets"]),
                     "source_trials_all": int(sum(counts[d] for d in tr["source"])), "source_trials_kept": len(keep),
                     "source_removed": int(removed), "overlap": overlap(store, tr, test_last),
                     "frames_per_char_source": frames_per_char(store, keep), "frames_per_char_train_pool": fpc,
                     "last_source": last, "days_since_last_source": {d: days_between(last, d) for d in tr["test"]}}
    return {"note": "Plan A stage 0 (plan 4, 12 step 2): session roles from the trial counts (same_user_rules.roles), "
                    "time order checked (every source session strictly earlier than every test session of its "
                    "track). 'source_removed' = source trials removed because their text equals a test sentence of "
                    "the track. 'overlap' = test sentences whose text also occurs in the run's train pool (counts "
                    "only, not removed). Frames per character: 10 ms frames, descriptive only (S1 keeps b = 9.6). "
                    "No neural value, no text.",
            "test_last": int(test_last), "counts": {d: int(counts[d]) for d in sorted(counts)},
            "tracks": tracks, "unused": list(roles["unused"])}


def stage_prep(cfg: dict, out: Path, log) -> dict:
    """Stage 0 (CPU): own H2 cache (as P15-54 stage 0, H2 only) and session_roles.json."""
    c = out / "cache" / "h2"
    if (out / "cache" / "DONE.json").exists():
        return json.loads((out / "session_roles.json").read_text(encoding="utf-8"))
    c.mkdir(parents=True, exist_ok=True)
    files = sorted(Path(cfg["raw"]["h2"]).glob("*.nwb"))
    data = data_check(cfg, files)
    meta, counts, clip = [], {}, 0
    for p in files:
        d = f3s.nwb_date(p)
        x, off, rows, cl = f3s.read_h2_file(p)
        clip += cl
        np.savez(c / f"{d}.npz", x=x, off=off)
        counts[d] = len(rows)
        for k, r in enumerate(rows):
            meta.append({"date": d, "trial": r["trial"], "block": r["block"], "n_bins": r["n_bins"], "row": k,
                         "text": f3s.map_text(r["cue"], cfg["roles"]["symbol_map"])})
        log(f"[prep] H2 {d}: {len(rows)} trials")
    if f3s.check_symbols([r["text"] for r in meta]):
        raise DataStop("an H2 symbol is not in the 98-token vocabulary")
    e1.save_json(meta, c / "meta.json")
    try:
        roles = SR.roles(counts)
    except ValueError as ex:
        raise DataStop(str(ex)) from ex
    check_time_order(roles)
    store = f3s.H2Store.load(c)
    rec = {**build_record(store, counts, roles, int(cfg["roles"]["test_last"])), "h2_clipped_values": int(clip),
           "symbols_ok": True, "data": data}
    e1.save_json(rec, out / "session_roles.json")
    e1.save_json({"time": time.strftime("%Y-%m-%dT%H:%M:%S")}, out / "cache" / "DONE.json")
    log(f"[prep] DONE F test {roles['F']['test']} O test {roles['O']['test']} unused {roles['unused']}")
    return rec


def roles_for_run(rec: dict) -> dict:
    r = {t: {k: rec["tracks"][t][k] for k in ("test", "source", "budgets")} for t in TRACKS}
    r["test_last"] = int(rec["test_last"])
    return r


# =====================================================================================================================
# Pretraining (P, PD per track)
# =====================================================================================================================


def pretrain_dir(arm: str, track: str) -> str:
    return f"pretrain-{arm}-{track}"


def licence(arm: str, cfg: dict, deranged: bool = False) -> dict:
    """Every arm is on the clean track (plan 3): FALCON H2 only, CC BY 4.0, weights may ship with attribution."""
    return {"arm": arm, "data": [cfg["licences"]["h2"]], "research_only": False, "label_deranged": bool(deranged),
            "source_labels_deranged": arm == "PD"}


def pretrain_su(env: Env, arm: str, track: str, max_steps: int | None = None) -> dict:
    """Plan 6: character CTC on the track's source sessions, channels permuted by default_rng(12345).permutation(192),
    one A_s per source session, seed 0, the P15-54 pretraining settings. PD: deranged source labels; the same
    neural data, batches, augmentation and init as P (same RNG keys)."""
    d = env.out / pretrain_dir(arm, track)
    d.mkdir(parents=True, exist_ok=True)
    if (d / "DONE.json").exists():
        return json.loads((d / "DONE.json").read_text(encoding="utf-8"))
    pc, st, h2 = env.cfg["pretrain"], env.cfg["stability"], env.h2
    tr = env.roles[track]
    idx, removed = source_trials(h2, tr, int(env.roles["test_last"]))
    tgt = source_targets(h2, idx, arm, pc["derangement_rng"])
    sidx = {dd: k for k, dd in enumerate(sorted(tr["source"]))}
    sess_of = {i: sidx[h2.meta[i]["date"]] for i in idx}
    perm = np.random.default_rng(int(pc["perm_seed"])).permutation(int(env.cfg["model"]["n_h2"]))
    mean, std = f3s.norm_stats([(sess_of[i], h2.x20[i][:, perm]) for i in idx], len(sidx), len(perm),
                               float(env.cfg["model"]["std_floor"]))
    mean_t, std_t = torch.from_numpy(mean).to(env.device), torch.from_numpy(std).to(env.device)
    aug = f3s.aug_cfg(env.cfg)
    torch.manual_seed(int(pc["seed"]))
    bias = f3s.blank_bias(env.cfg)
    model = f3s.Net(env.trunk, {"h2": (len(perm), len(sidx))}, vocab=98,
                    p_drop=float(env.cfg["model"]["adapter_dropout"]), blank_bias=bias, blank=e1.BLANK).to(env.device)
    total = int(env.extra.get("pretrain_steps", pc["steps"]))
    warm = min(int(pc["warmup"]), max(1, total // 4))
    opt = R8.make_optim(model, float(pc["weight_decay"]), float(pc["lr"]))
    meta = {"arm": arm, "track": track, "source_sessions": sorted(tr["source"]), "source_last": max(tr["source"]),
            "first_test": min(tr["test"]), "n_trials": len(idx), "n_removed": int(removed), "n_sessions": len(sidx),
            "steps_planned": total, "blank_bias": bias, "perm_seed": int(pc["perm_seed"]),
            "derangement_rng": list(pc["derangement_rng"]) if arm == "PD" else None}
    e1.save_json({"pretrain": pc, "trunk": e1.cfg_json(env.trunk), **meta}, d / "config.json")
    e1.save_json(licence(arm, env.cfg), d / "licence.json")

    def batch_at(k):
        rng = np.random.default_rng([int(pc["seed"]), int(pc["batch_rng_tag"]), k])
        gs, ts = int(rng.integers(2 ** 62)), int(rng.integers(2 ** 62))
        bi = e1.pack_batch(idx, h2.length, env.max_frames("pretrain"), rng)
        return {"gen_seed": gs, "torch_seed": ts, **e1.collate([(h2.frames(i, perm), tgt[i], sess_of[i]) for i in bi])}

    pool = ThreadPoolExecutor(1)
    futs: dict = {}

    def step_fn(step):
        for k in range(step, min(total, step + 3)):
            if k not in futs:
                futs[k] = pool.submit(batch_at, k)
        b = futs.pop(step).result()
        torch.manual_seed(int(b["torch_seed"]))
        gen = torch.Generator().manual_seed(int(b["gen_seed"]))
        sess = torch.from_numpy(b["sess"]).to(env.device)
        x = e1.augment_w(f3s.normalise(torch.from_numpy(b["x"]).to(env.device), sess, mean_t, std_t),
                         torch.from_numpy(b["lengths"]), aug, gen)
        lp = model(x, "h2", sess)
        return F.ctc_loss(lp.transpose(0, 1), torch.from_numpy(b["targets"]).to(env.device),
                          torch.from_numpy(b["lengths"]), torch.from_numpy(b["target_lengths"]),
                          blank=e1.BLANK, reduction="mean", zero_infinity=True)

    tag = pretrain_dir(arm, track)
    env.log(f"[{tag}] start, {total} steps, {len(idx)} source trials ({removed} removed), {len(sidx)} sessions"
            + (f", GPU clock {env.clock.hours():.2f} h" if env.clock is not None else ""))
    try:
        r = f3s.train_loop(env, d, tag, model, opt, total, float(pc["lr"]), float(pc["lr_min"]), warm,
                           float(pc["clip"]), float(pc["ckpt_minutes"]), step_fn, max_steps)
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    if r.get("partial"):
        return r
    R8.atomic_save({"model": model.state_dict(), "step": total}, d / "final.pt")
    prior = f3s.prior_loss([tgt[i] for i in idx], [h2.length[i] for i in idx])
    trained = f3s.trained_rule(r["final_train_loss"], prior, st)
    rec = {**meta, "steps": r["steps"], "skipped": r["skipped"], "final_train_loss": r["final_train_loss"],
           "prior_loss": prior, "trained_max_loss": prior + float(st["trained_margin"]), "trained": trained,
           "loss_curve": r["loss_curve"], "sha256_final": sha256(d / "final.pt")}
    e1.save_json(rec, d / "DONE.json")
    (d / "latest.pt").unlink(missing_ok=True)
    env.log(f"[{tag}] DONE final train loss {r['final_train_loss']}, label-prior loss {prior:.4f} -> trained {trained}")
    if env.clock is not None:
        env.clock.save()
    return rec


def pretrain_record(env: Env) -> dict:
    runs = {}
    for arm, track in env.cfg["pretrain"]["order"]:
        runs[f"{arm}-{track}"] = json.loads((env.out / pretrain_dir(arm, track) / "DONE.json").read_text(encoding="utf-8"))
    return {"note": "Plan A pretraining (plan 6, 12 step 3): source sessions only, no target session. S2 rule: trained "
                    "if the mean train loss of the last 100 steps <= the run's own label-prior loss + 1.0. "
                    "sha256_final = SHA-256 of final.pt (the weights stay in the derived folder).",
            "runs": runs}


# =====================================================================================================================
# Target runs
# =====================================================================================================================


def init_target(env: Env, arm: str, seed: int, n_sess: int, bias: float | None = None) -> f3s.Net:
    """As f3s.init_target (amendment 1 of P15-54, 3.8): seed -> build every layer in one order -> copy the
    pretrained trunk, LayerNorm and head (TRUNK_HEAD) of the track's P or PD pretraining. A_s and P_in are new."""
    torch.manual_seed(seed)
    model = f3s.Net(env.trunk, {"h2": (int(env.cfg["model"]["n_h2"]), n_sess)}, per_session=True, vocab=98,
                    p_drop=float(env.cfg["model"]["adapter_dropout"]), blank_bias=f3s.blank_bias(env.cfg, bias),
                    blank=e1.BLANK)
    if arm in ("P", "PD"):
        sd = torch.load(env.out / pretrain_dir(arm, env.extra["track"]) / "final.pt", map_location="cpu",
                        weights_only=True)["model"]
        f3s.copy_parts(model, sd, f3s.TRUNK_HEAD)
    elif arm != "R":
        raise ValueError(arm)
    return model.to(env.device)


@contextmanager
def hooks():
    """Route f3s.target_run to this plan's init and licence for the duration of one call (then restore f3s)."""
    old = f3s.init_target, f3s.licence
    f3s.init_target, f3s.licence = init_target, licence
    try:
        yield
    finally:
        f3s.init_target, f3s.licence = old


def run_target(env: Env, track: str, spec: dict, max_steps: int | None = None) -> dict:
    """One attempt of one target run (f3s.target_run, stage 's2'), with the time-order and test-session guards."""
    sessions = list(env.roles[track]["test"])
    if list(spec["sessions"]) != sessions:
        raise RuntimeError("a target run must use the track's test sessions")
    if set(sessions) & set(env.extra.get("forbidden", ())):
        raise RuntimeError("smoke run on a real test session")
    if spec["arm"] in ("P", "PD"):
        done = json.loads((env.out / pretrain_dir(spec["arm"], track) / "DONE.json").read_text(encoding="utf-8"))
        if done["source_last"] >= min(sessions) or done["track"] != track:
            raise RuntimeError("pretraining is not strictly earlier than the target sessions")
    env.extra["track"] = track
    with hooks():
        return f3s.target_run(env, spec, max_steps)


def slot(env: Env, track: str, spec: dict, max_steps: int | None = None) -> dict:
    """S3 (as f3s.slot_run): attempt 0, then re-seed attempts while the latest did not train. The cap is checked
    before each attempt that has not started yet (a started run finishes)."""
    st = env.cfg["stability"]
    while True:
        acc = f3s.accept(f3s.read_attempts(env, spec["dir"]), st)
        if acc["status"] == "done":
            res = dict(acc["result"])
            res["accept"] = {"attempt": acc["attempt"], "trained": acc["trained"],
                             "n_untrained_before": acc["n_untrained_before"]}
            return res
        a = 0 if acc["status"] == "missing" else int(acc["next"])
        if a > 0:
            env.log(f"[{spec['dir']}] attempt {a - 1} did not train (rule S2): re-seed attempt {a}")
        if not (env.out / f3s.attempt_dir(spec["dir"], a) / "latest.pt").exists():
            cap_check(env, track)
        if env.clock is not None:
            env.clock.set_track(track)
        r = run_target(env, track, {**spec, "attempt": a}, max_steps)
        if r.get("partial"):
            return r


def stage2(env: Env, plan: list[dict], max_steps: int | None = None) -> bool:
    """Target runs in plan order. Track-F cap -> the remaining track-F runs are 'not run (cap)', track O starts.
    Total cap -> CapReached('total') goes up. Returns False on a partial run (max_steps)."""
    rules, lr = env.cfg["rules"], float(env.cfg["target"]["lr"])
    for track in env.cfg["stage2"]["track_order"]:
        try:
            for r in [x for x in plan if x["track"] == track]:
                js, k = [r["j"]], 0
                while k < len(js):
                    j = js[k]; k += 1
                    spec = {"stage": "s2", "arm": r["arm"], "budget": r["budget"], "seed": r["seed"], "j": j, "lr": lr,
                            "sessions": list(env.roles[track]["test"]),
                            "dir": run_dir(track, r["arm"], r["budget"], r["seed"], j)}
                    res = slot(env, track, spec, max_steps)
                    if res.get("partial"):
                        return False
                    if j == 0:
                        normals = {}
                        for a in C2_REFS[r["arm"]]:
                            nr = f3s.accepted_result(env, run_dir(track, a, r["budget"], r["seed"]))
                            normals[a] = float(nr["test_cer_final"])
                        if needs_extra(normals, r["arm"], float(res["test_cer_final"]), rules):
                            env.log(f"[{spec['dir']}] C2 margin within +-{rules['c2_band']}: 2 more deranged runs")
                            js += list(range(1, 1 + int(rules["c2_extra"])))
        except CapReached as ex:
            if str(ex) != "F" or track != "F":
                raise
            env.log(f"[cap] track-F cap {env.cfg['caps']['track_F_hours']} h reached: remaining track-F runs "
                    "'not run (cap)'; track O starts")
    return True


# =====================================================================================================================
# Summary
# =====================================================================================================================


def load_track(env: Env, track: str, plan: list[dict]) -> tuple[dict, dict, set, list[dict]]:
    normal, der, bad, rows, seen = {}, {}, set(), [], set()
    for r in [x for x in plan if x["track"] == track]:
        for j in ([None] if r["j"] is None else range(1 + int(env.cfg["rules"]["c2_extra"]))):
            name = run_dir(track, r["arm"], r["budget"], r["seed"], j)
            if name in seen:
                continue
            seen.add(name)
            row = {"run": name, "track": track, "arm": r["arm"], "budget": r["budget"], "seed": r["seed"], "j": j}
            res = f3s.accepted_result(env, name)
            if res is None:
                if j is None or j == 0:
                    rows.append({**row, "status": "not run (cap)"})
                continue
            if res["arm"] != r["arm"] or int(res["budget"]) != r["budget"] or res["j"] != j:
                raise RuntimeError(f"{name} does not match its plan row")
            if j is None:
                normal[(r["arm"], r["budget"], r["seed"])] = res
            else:
                der[(r["arm"], r["budget"], r["seed"], j)] = float(res["test_cer_final"])
                if res.get("trained") is False:
                    bad.add((r["arm"], r["budget"], r["seed"], j))
            n_att = sum(x is not None for x in f3s.read_attempts(env, name))
            rows.append({**row, "status": "done", "attempt": res.get("attempt", 0), "attempts_run": n_att,
                         "trained": res.get("trained"), "final_train_loss": res.get("final_train_loss"),
                         "prior_loss": res.get("prior_loss"), "steps": res["steps"], "skipped": res["skipped"],
                         "test_cer_final": res["test_cer_final"], "falcon_cer_mean": res.get("falcon_cer_mean"),
                         "falcon_wer_mean": res.get("falcon_wer_mean"), "c1_shuffled_cer": res.get("c1_shuffled_cer")})
    return normal, der, bad, rows


def table(normal: dict, budgets: list[int], seeds: list[int]) -> dict:
    out = {}
    for a in ARMS:
        for b in budgets:
            rs = [normal[(a, b, s)] for s in seeds if (a, b, s) in normal]
            if not rs:
                continue
            per = {}
            for r in rs:
                for d, v in r["per_session"].items():
                    per.setdefault(d, []).append(v)
            out.setdefault(a, {})[str(b)] = {
                "mean_cer": float(np.mean([r["test_cer_final"] for r in rs])), "seeds": [r["test_cer_final"] for r in rs],
                "n": len(rs), "falcon_wer_mean": float(np.mean([r["falcon_wer_mean"] for r in rs])),
                "per_session": {d: {"cer": float(np.mean([x["cer"] for x in v])),
                                    "wer": float(np.mean([x["wer"] for x in v]))} for d, v in sorted(per.items())}}
    return out


def p1554_p() -> dict | None:
    """Descriptive (plan 10): the committed P15-54 arm-P mean CER (other seeds, mostly later source sessions)."""
    p = P54_DIR / "results" / "summary.json"
    try:
        t = json.loads(p.read_text(encoding="utf-8"))["table"]["P"]
        return {b: v["mean_cer"] for b, v in t.items()}
    except Exception:  # noqa: BLE001
        return None


def stage_summary(env: Env, status: str) -> dict:
    plan = target_plan(env.roles, env.cfg)
    seeds = [int(s) for s in env.cfg["stage2"]["seeds"]]
    rules = env.cfg["rules"]
    cells, labels, rows_all, tables = {}, {}, [], {}
    for t in env.cfg["stage2"]["track_order"]:
        normal, der, bad, rows = load_track(env, t, plan)
        rows_all += rows
        tables[t] = table(normal, env.roles[t]["budgets"], seeds)
        for b in env.roles[t]["budgets"]:
            c = cell_eval(normal, der, bad, int(b), rules, seeds)
            cells[f"{t}|{b}"] = c
            if c["p_label"]:
                labels[(t, int(b))] = c["p_label"]
    roles_rec = json.loads((env.out / "session_roles.json").read_text(encoding="utf-8"))
    pre = pretrain_record(env)["runs"] if all((env.out / pretrain_dir(a, t) / "DONE.json").exists()
                                              for a, t in env.cfg["pretrain"]["order"]) else None
    agg = {"note": "Plan A aggregate only (plan d7b699b, amendment-1.md): pooled test CER over the 50 test sentences "
                   "of each track (last 10 trials of 5 H2 held-in sessions), greedy CTC, no LM, final step. Primary = "
                   "cell (F, 12). Track O is secondary (its test sentences were read in P15-54). Not comparable with "
                   "the FALCON leaderboard.",
           "status": status, "gpu_hours": round(env.clock.hours(), 3) if env.clock is not None else None,
           "gpu_hours_track": {t: round(env.clock.track_hours(t), 3) for t in TRACKS} if env.clock is not None else None,
           "roles": {t: env.roles[t] for t in TRACKS},
           "days_since_last_source": {t: roles_rec["tracks"][t]["days_since_last_source"] for t in TRACKS}
           if "tracks" in roles_rec else None,
           "outcome": outcome_from(labels), "cells": cells, "table": tables, "p1554_P_mean_cer": p1554_p(),
           "stability": f3s.stability_table([{**r, "arm": f"{r['track']}:{r['arm']}"} for r in rows_all]),
           "pretrain": pre, "runs": rows_all, "time": time.strftime("%Y-%m-%dT%H:%M:%S")}
    agg = json.loads(json.dumps(agg, default=float))
    e1.save_json(agg, env.out / "summary.json")
    if env.out.resolve() == OUT.resolve():
        RESULTS.mkdir(parents=True, exist_ok=True)
        e1.save_json(agg, RESULTS / "summary.json")
    env.log(f"[summary] outcome {agg['outcome']}")
    return agg


# =====================================================================================================================
# Gates and the main sequence
# =====================================================================================================================


def publish(env: Env, name: str) -> None:
    """Copy an aggregate file (no text, no neural value) from --out to results/ (real run folder only)."""
    if env.out.resolve() == OUT.resolve():
        RESULTS.mkdir(parents=True, exist_ok=True)
        src = json.loads((env.out / name).read_text(encoding="utf-8"))
        if not (RESULTS / name).exists() or json.loads((RESULTS / name).read_text(encoding="utf-8")) != src:
            e1.save_json(src, RESULTS / name)


def gate(env: Env, name: str) -> bool:
    if not env.gates:
        return True
    publish(env, name)
    ok, why = f3s.committed(RESULTS / name, env.out / name)
    env.log(f"[gate] {name}: " + (f"committed in {why}" if ok else f"waits: {why} (commit + push it, then re-launch)"))
    return ok


def run_all(env: Env, max_steps: int | None = None) -> int:
    """After stage 0: gate 0, pretraining, pretrain.json, gate 1, target runs, summary. Returns an exit code."""
    if not gate(env, "session_roles.json"):
        return WAITING
    for arm, track in env.cfg["pretrain"]["order"]:
        d = env.out / pretrain_dir(arm, track)
        if not (d / "DONE.json").exists() and not (d / "latest.pt").exists():
            cap_check(env, track, pretraining=True)
        if env.clock is not None:
            env.clock.set_track(track)
        if pretrain_su(env, arm, track, max_steps).get("partial"):
            return 0
    rec = pretrain_record(env)
    e1.save_json(rec, env.out / "pretrain.json")
    bad = [k for k, v in rec["runs"].items() if not v["trained"]]
    if bad:
        if env.gates:
            publish(env, "pretrain.json")
        raise PretrainStop(f"pretraining did not train (rule S2): {bad}")
    if not gate(env, "pretrain.json"):
        return WAITING
    if not stage2(env, target_plan(env.roles, env.cfg), max_steps):
        return 0
    if env.clock is not None:
        env.clock.set_track(None)
    stage_summary(env, "done")
    (env.out / "DONE").write_text(time.strftime("%Y-%m-%dT%H:%M:%S"), encoding="utf-8")
    env.log("ALL DONE")
    return 0


def make_env(cfg: dict, out: Path, device: str, roles: dict, crop: int | None = None) -> Env:
    t = dict(cfg["trunk"]); t["dilations"] = tuple(t["dilations"])
    env = Env(cfg=cfg, out=out, device=device, trunk=e1.TrunkCfg(**t), roles=roles)
    env.h2 = f3s.H2Store.load(out / "cache" / "h2", crop=crop)
    return env


def apply_smoke(cfg: dict, env: Env, a, real_roles: dict, counts: dict) -> None:
    """CPU dry run: stand-in tracks from source sessions only, tiny settings, no gates."""
    env.roles = {**smoke_roles(real_roles, counts), "test_last": real_roles["test_last"]}
    env.extra["forbidden"] = sorted(set(real_roles["F"]["test"]) | set(real_roles["O"]["test"]))
    env.gates = False
    env.max_frames_override = a.smoke_max_frames
    cfg["target"]["steps"] = {k: a.smoke_steps for k in cfg["target"]["steps"]}
    cfg["target"]["warmup"] = 1
    env.extra["pretrain_steps"] = a.smoke_pretrain_steps
    cfg["stage2"]["seeds"] = cfg["stage2"]["seeds"][:a.smoke_seeds]
    cfg["stability"]["trained_margin"] = a.smoke_margin
    cfg["rules"]["bootstrap_n"] = 200
    if a.smoke_c2_band is not None:
        cfg["rules"]["c2_band"] = a.smoke_c2_band
    env.stop_after = a.smoke_stop_after


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Plan A same-user pretraining runner")
    ap.add_argument("stage", choices=("all", "prep", "gate", "summary", "smoke"))
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--config", default=str(HERE / "config.json"))
    ap.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    ap.add_argument("--allow-cpu", action="store_true", help="'all' on the CPU (refused by default)")
    ap.add_argument("--threads", type=int, default=3)
    ap.add_argument("--smoke-steps", type=int, default=4)
    ap.add_argument("--smoke-pretrain-steps", type=int, default=6)
    ap.add_argument("--smoke-crop", type=int, default=300)
    ap.add_argument("--smoke-max-frames", type=int, default=1500)
    ap.add_argument("--smoke-seeds", type=int, default=1)
    ap.add_argument("--smoke-margin", type=float, default=1e9, help="S2 margin in the smoke (default: all trained)")
    ap.add_argument("--smoke-c2-band", type=float, default=None, help="smoke only: c2_band (1.0 runs every C2 pair)")
    ap.add_argument("--smoke-stop-after", type=int, default=None, help="smoke only: write 'stop' after N steps")
    a = ap.parse_args(argv)
    out = Path(a.out).resolve()
    if not check_out(out):
        print(f"never write into {out}", file=sys.stderr)
        return REFUSED
    smoke = a.stage == "smoke"
    if smoke and (out == OUT.resolve() or a.device != "cpu"):
        print("smoke needs another --out and --device cpu", file=sys.stderr)
        return REFUSED
    if a.stage == "all" and a.device == "cpu" and not a.allow_cpu:
        print("'all' would run on the CPU (no GPU found): refused; pass --allow-cpu to force", file=sys.stderr)
        return REFUSED
    cfg = json.loads(Path(a.config).read_text(encoding="utf-8"))
    out.mkdir(parents=True, exist_ok=True)
    torch.set_num_threads(a.threads)
    logenv = Env(cfg=cfg, out=out, device=a.device, trunk=e1.TrunkCfg(), roles={})
    logenv.log(f"start stage={a.stage} device={a.device} torch={torch.__version__} pid={os.getpid()}")
    if a.stage in ("all", "smoke") and (out / "DONE").exists():
        logenv.log("DONE exists: the run is finished")
        return 0
    try:
        rec = stage_prep(cfg, out, logenv.log)
    except DataStop as ex:
        logenv.log(f"DATA STOP: {ex}")
        (out / "STOPPED").write_text(f"{time.strftime('%Y-%m-%dT%H:%M:%S')} {ex}", encoding="utf-8")
        return DATA_STOP
    roles = roles_for_run(rec)
    env = make_env(cfg, out, a.device, roles, crop=a.smoke_crop if smoke else None)
    if a.stage == "prep":
        publish(env, "session_roles.json")
        return 0
    if a.stage == "gate":
        oks = [gate(env, n) for n in ("session_roles.json", "pretrain.json") if (out / n).exists()]
        return 0 if all(oks) else WAITING
    if a.stage == "summary":
        stage_summary(env, "summary")
        return 0
    if smoke:
        apply_smoke(cfg, env, a, roles, rec["counts"])
    env.clock = Clocks(out / "gpu_clock.json")
    R8.keep_awake(True)
    try:
        return run_all(env)
    except R8.Paused:
        return PAUSED
    except CapReached:
        env.log(f"GPU cap {cfg['caps']['total_hours']} h reached: stop (plan 11); remaining runs 'not run (cap)'")
        stage_summary(env, "cap")
        (out / "DONE").write_text(time.strftime("%Y-%m-%dT%H:%M:%S") + " cap", encoding="utf-8")
        return 0
    except (DataStop, PretrainStop) as ex:
        env.log(f"STOP: {ex}")
        (out / "STOPPED").write_text(f"{time.strftime('%Y-%m-%dT%H:%M:%S')} {ex}", encoding="utf-8")
        return DATA_STOP
    except Exception as ex:  # noqa: BLE001
        env.log(f"FAILED: {ex!r}")
        (out / "FAILED").write_text(time.strftime("%Y-%m-%dT%H:%M:%S") + f" {ex!r}", encoding="utf-8")
        raise
    finally:
        env.clock.save()
        R8.keep_awake(False)


if __name__ == "__main__":
    sys.exit(main())
