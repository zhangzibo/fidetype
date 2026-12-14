r"""P19-11 T15 control (the FB-branch control of precondition C5): CPU runner.

Our own code, Apache-2.0. Plan: p19-11-t15-control-preregistration.md (frozen; SHA-256 in its .sha256 sidecar;
section 12 = the accepted C5 amendment). Configuration: config-t15-control.json (keys that end in ``_choice`` are
runner readings where the plan is not explicit).

What it does, per seed (2, then 3):
  1. Hash checks (section 6 check 1) of every section-3 input; the branch ``dir_hash``; the live version name and
     ``last_sess`` (check 2); no S27-S44 item in ``trained_on`` (check 4); T-F before T-V in the label code (check 5).
  2. Prior gate labels: the S9-S26 check blocks (cg2 phase B), decoded by the branch champion.
  3. Per test session S27-S44: phase A, the check block and phase C, decoded by the same frozen decoder. The frozen
     start-guard view of every item is compared with the HX0 log (check 3). The drop-score view feeds the frozen rule
     (section 4): the strict per-person gate (``mpdlib.strict_gate``), the cg2 block rule (``cg2.make_loop``,
     ``force_version``) and the phase-C rule (``mpdlib.commit_decision``). Secondary layouts (s1), (s2) run beside.
  4. The control label of section 7 (C-X, C-F, C-P, C-Q, C-V).

Reused READ ONLY by import (never copied or edited): cg2 (``Ctx``, ``prefix_out``, ``gate_ok``, ``fw_entry``,
``first_word_right``, ``make_loop``, ``read_branch_snapshot``, ``dir_hash``, ``session_specs``, ``PrefixFeedbackUser``,
``aci_identity``), E2 through cg2 (``with_day``, ``Store``, ``word_errors``), ``mpdlib`` (``strict_gate``,
``commit_decision``, ``condition_label``) and ``score`` (``guard_counts``, ``precision_gate``, ``calibration``,
``route_cache``, ``ScoreFault``).

Check 3 follows amendment 1 (2026-12-13, owner decision D-41; experiments/2026-12-13-p19-11-t15-control-repro-amendment/,
SHA-256 pinned in the config and checked at start). Outputs: ``<bci-data>/derived/p19-11-t15-control-r2/`` only (run.log, timing.json, clock.json, s<seed>/state.pkl with its
hash in s<seed>/state.json, summary.json, a DONE / FAULT / CAP marker) and, at the end, the aggregate summary in
``results/p19-11-t15-control.json``. No sentence text, decoded text or item id leaves memory into a summary.

Commands:
  run      the full control (resumes from the last session checkpoint). ``--smoke`` = a few items into a scratch
           folder outside <bci-data>/derived (not a result).
  launch   start ``run`` fully detached (survives the caller), pid in run.pid, output in run.out.
Exit codes: 0 done, 2 refused (bad arguments, bad checkpoint, marker present), 3 stopped (stop / pause file),
5 fault (label C-X; FAULT marker), 6 CPU cap reached (CAP marker).
"""
from __future__ import annotations

import os

for _k, _v in (("OMP_NUM_THREADS", "1"), ("HIP_VISIBLE_DEVICES", "-1"), ("CUDA_VISIBLE_DEVICES", "-1")):
    os.environ[_k] = _v  # CPU only; an empty HIP_VISIBLE_DEVICES does not hide the GPU here

import argparse  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import pickle  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
import tempfile  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CG2_DIR = HERE.parent / "2026-12-04-commit-guard-v2"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(CG2_DIR))
import mpdlib as L  # noqa: E402
import score as S  # noqa: E402

CONFIG = HERE / "config-t15-control.json"
PREREG = "p19-11-t15-control-preregistration.md"
CONTROL = "6c149820f42198f0950ee1d4206ae66029c20f7a2512260f51b13343d0eba60d"
DONE_OK, REFUSED, STOPPED, FAULTED, CAPPED = 0, 2, 3, 5, 6
MARKERS = ("DONE", "FAULT", "CAP")


class ControlFault(RuntimeError):
    """A section-6 check failed: label C-X, no result."""


class CheckpointError(RuntimeError):
    """A checkpoint does not match its recorded hash or this configuration: refuse to resume."""


class CapReached(Exception):
    pass


class Stopped(Exception):
    pass


def require(ok, reason: str) -> None:
    if not ok:
        raise ControlFault(reason)


def read_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        for i in range(20):  # Windows: a reader (antivirus, indexer) can hold the target for a moment
            try:
                os.replace(tmp, path)
                break
            except PermissionError:
                if i == 19:
                    raise
                time.sleep(0.25)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def write_json(path: Path, obj) -> None:
    atomic_write(Path(path), (json.dumps(obj, indent=1, allow_nan=False) + "\n").encode("utf-8"))


def bci_data() -> Path:
    return Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data")))


def resolve(p: str, data: Path | None = None) -> Path:
    if p.startswith("<bci-data>"):
        return (data or bci_data()) / p[len("<bci-data>"):].lstrip("/\\")
    return ROOT / p


# --- registration, inputs, label code ---------------------------------------------------------------------------------


def verify_registration(cfg: dict, here: Path = HERE) -> str:
    """The frozen plan: SHA-256 of its LF bytes = the pin in this file = the sidecar = the config pin."""
    raw = (here / PREREG).read_bytes().replace(b"\r\n", b"\n")
    side = (here / (PREREG + ".sha256")).read_text(encoding="utf-8").split()[0]
    digest = sha256_bytes(raw)
    require(digest == CONTROL == side == cfg["preregistration_sha256"], "registered plan digest mismatch")
    return digest


class AmendmentError(RuntimeError):
    """The pinned amendment file is missing or differs: refuse to start (no marker)."""


def verify_amendment(cfg: dict) -> str:
    """Amendment 1 (check 3): SHA-256 of its LF bytes = the config pin = its sidecar."""
    a = cfg["amendment"]
    path = ROOT / a["path"]
    try:
        raw = path.read_bytes().replace(b"\r\n", b"\n")
        side = Path(str(path) + ".sha256").read_text(encoding="utf-8").split()[0]
    except (OSError, IndexError) as ex:
        raise AmendmentError(f"amendment unreadable ({type(ex).__name__})") from ex
    digest = sha256_bytes(raw)
    if not digest == a["sha256"] == side:
        raise AmendmentError("amendment SHA-256 mismatch")
    return digest


def verify_inputs(cfg: dict, data: Path | None = None) -> dict:
    """Section 6 check 1: every section-3 SHA-256 before any decode. Unreadable or different = fault (C-X)."""
    got = {}
    for key, want in cfg["frozen"].items():
        if key.startswith("_"):
            continue
        try:
            h = sha256_file(resolve(key, data))
        except OSError as ex:
            raise ControlFault(f"cannot read registered input {key} ({type(ex).__name__})") from ex
        require(h == want, f"SHA-256 mismatch for {key}")
        got[key] = h
    return got


def label_code_check() -> dict:
    """Section 6 check 5: the label code tests T-F before T-V (10 commits, all wrong, is T-F although < 70)."""
    a = L.condition_label(10, 10, 2191)["label"]
    b = L.condition_label(9, 9, 2191)["label"]
    c = L.condition_label(69, 0, 2191)["label"]
    require(a == "T-F" and b == "T-V" and c == "T-V", "label code does not apply T-F before T-V")
    return {"ok": True}


def control_label(seed_labels: dict, floor: int, fault: bool = False, complete: bool = True) -> dict:
    """Section 7, in order C-X, C-F, C-P, C-Q, C-V. ``seed_labels``: seed -> condition_label dict (finished seeds).

    An incomplete run (CPU cap) gets C-N unless an observed T-F already gives C-F (config ``incomplete_choice``)."""
    labs = {s: r["label"] for s, r in seed_labels.items()}
    floor_met = {s: int(r["commits"]) >= int(floor) for s, r in seed_labels.items()}
    if fault or "T-X" in labs.values():
        lab = "C-X"
    elif "T-F" in labs.values():
        lab = "C-F"
    elif not complete:
        lab = "C-N"
    elif labs and all(v == "T-P" for v in labs.values()):
        lab = "C-P"
    elif any(floor_met.values()):
        lab = "C-Q"
    else:
        lab = "C-V"
    verdict = {"C-P": "pass", "C-F": "fail (safety)", "C-V": "fail (coverage floor not met)",
               "C-Q": "inconclusive", "C-X": "fault", "C-N": "not determined"}[lab]
    return {"label": lab, "verdict": verdict, "seed_labels": {str(s): v for s, v in labs.items()},
            "floor_met": {str(s): v for s, v in floor_met.items()}, "coverage_floor": int(floor)}


# --- the CPU clock --------------------------------------------------------------------------------------------------


class Clock:
    """Active wall time of the runner, summed over restarts (config ``cap_clock_choice``)."""

    def __init__(self, path: Path, cap_h: float, now=time.monotonic):
        self.path, self.cap_s, self.now = Path(path), float(cap_h) * 3600.0, now
        self.prior = float(read_json(self.path)["used_s"]) if self.path.exists() else 0.0
        self.t0 = now()

    def used_s(self) -> float:
        return self.prior + (self.now() - self.t0)

    def save(self) -> None:
        write_json(self.path, {"used_s": round(self.used_s(), 3), "cap_s": self.cap_s})

    def over(self) -> bool:
        return self.used_s() >= self.cap_s


# --- the frozen rule on one layout -------------------------------------------------------------------------------------


class Replay:
    """One gate-label layout of the frozen rule (section 4): strict gate + cg2 block rule + phase-C commit rule.

    The gate entries are (s_1, right) of labelled items that pass the frozen commit gate with a finite s_1, in
    arrival order; a phase-C label never enters. Mirrors ``score.replay`` (P19-05) with the T15 item layout."""

    def __init__(self, name: str, cfg: dict, prior: list):
        import cg2

        self.name = name
        self.loop = cg2.make_loop(cfg, None, f"p19-11-{name}", float(cfg["guard_rule"]["floor"]),
                                  cfg["q_lower"]["U1"])
        self.entries = [(float(s), bool(r)) for s, r, ok in prior if ok]
        self.labels = len(prior)
        self.opened = None
        self.sessions: list[dict] = []
        self.total = [0, 0, 0]  # wrong, commits, items

    def session(self, cfg: dict, seed: int, d: int, block: list[dict], phase: list[dict], first_index: int) -> dict:
        import cg2

        u = cfg["users"]["U1"]
        user = cg2.PrefixFeedbackUser(cg2.FeedbackUser(p_notice=u["p_notice"], p_retype=u["p_retype"],
                                                       p_sloppy=u["p_sloppy"]))
        self.entries.extend((r["score"], r["right"]) for r in block if r["eligible"])
        self.labels += len(block)
        threshold = S.precision_gate(self.entries)
        if self.opened is None and threshold is not None:
            self.opened = {"session": d, "labels": self.labels, "labelled_commits": len(self.entries),
                           "threshold": threshold}
        loop = self.loop
        loop.start_session(f"S{d:02d}")
        evidence = [cg2.fw_entry(r, r["truth"], r["eligible"]) for r in block]
        loop.force_version("frozen", (), evidence, "fixed decoder (P19-11 T15 control)")
        block_threshold = float(loop.lambda_session) if loop.certified else None
        commits = wrong = 0
        alarm_at = None
        for j, r in enumerate(phase):
            index = first_index + j
            effective = r["score"] if threshold is not None and r["score"] >= threshold else -math.inf
            decision = loop.decide(effective, text=r["top1"] or None, text_ok=bool(r["top1"]), guard_risk=r["risk"])
            alarmed = bool(loop.monitor.alarmed or loop.e_alarm.alarmed)
            expected = L.commit_decision(r["score"], threshold, block_threshold, r["eligible"], alarmed)
            require(decision.commit == expected, "guard decision check failed")
            loss = None
            if decision.commit:
                rng = np.random.default_rng([seed, cg2.USER_ID["U1"], d, index])
                fb, _ = user.respond_prefix(r["words"], 1, r["truth"], r["offered"], rng)
                loss = fb.observed_commit_loss
                require(bool(fb.true_loss) != r["right"], "first-word loss check failed")
            loop.observe(decision, loss)
            if alarm_at is None and (loop.monitor.alarmed or loop.e_alarm.alarmed):
                alarm_at = j
            wrong += int(decision.commit and not r["right"])
            commits += int(decision.commit)
        self.total = [self.total[0] + wrong, self.total[1] + commits, self.total[2] + len(phase)]
        row = {"session": d, "gate_open": threshold is not None, "gate_threshold": threshold,
               "certified": block_threshold is not None, "block_threshold": block_threshold,
               "block_reason": (loop.cert or {}).get("reason"), "labels": self.labels,
               "labelled_commits": len(self.entries), "commits": commits, "wrong": wrong, "items": len(phase),
               "alarm": alarm_at is not None, "first_alarm_idx": alarm_at}
        self.sessions.append(row)
        return row

    def result(self, n_phase_c: int | None = None) -> dict:
        import cg2

        require(cg2.aci_identity(self.loop.aci)["holds"], "ACI identity failed")
        if n_phase_c is not None:
            require(self.total[2] == n_phase_c, f"{self.name}: phase-C denominator {self.total[2]} != {n_phase_c}")
        g = S.guard_counts(*self.total)
        return dict(guard=g, labels_at_end=self.labels, gate_first_open=self.opened,
                    sessions_certified=sum(r["certified"] for r in self.sessions),
                    sessions_gate_open=sum(r["gate_open"] for r in self.sessions),
                    sessions=self.sessions)


# --- the reproduction check (section 6 check 3) -------------------------------------------------------------------------


class Repro:
    """Check 3 as amended by amendment 1 (2026-12-13, owner decision D-41;
    experiments/2026-12-13-p19-11-t15-control-repro-amendment/amendment-1.md).

    An item is *reproduced* if its top-1 text and its offered list equal the HX0 log; reproduced items with a finite
    logged s_1 keep max |delta s_1| <= 2e-3 (a non-finite CPU s_1 there is a breach). Any other item is a *flip*;
    flips count against the 1 % budget (<= 34 of 3,433 per seed). A breach or too many flips = C-X."""

    def __init__(self, total_items: int, top1_min: float, max_ds1: float, high: float = 0.90):
        self.n = self.equal = self.n_ds1 = 0
        self.max_ds1 = 0.0
        self.flips: list[dict] = []
        self.total = int(total_items)
        self.top1_min, self.bound, self.high = float(top1_min), float(max_ds1), float(high)

    def allowed_mismatch(self) -> int:
        return self.total - math.ceil(self.top1_min * self.total - 1e-9)

    @staticmethod
    def _logged_s1(r: dict) -> float | None:
        mono = r.get("mono") or []
        if mono and isinstance(mono[0], (int, float)) and math.isfinite(float(mono[0])):
            return float(mono[0])
        return None

    def session(self, ids: list[str], views: list[dict], log: list[dict], full: bool) -> None:
        by_id = {r["id"]: k for k, r in enumerate(log)}
        if full:
            require([r["id"] for r in log] == ids, "reproduction: item ids or order differ from the HX0 log")
        else:
            pos = [by_id.get(i) for i in ids]
            require(None not in pos and pos == sorted(pos), "reproduction: item ids or order differ from the HX0 log")
        for i, v in zip(ids, views):
            r = log[by_id[i]]
            self.n += 1
            self.equal += int(v["top1"] == r["top1"])
            logged = self._logged_s1(r)
            s = float(v["score"])
            ds = (abs(s - logged) if math.isfinite(s) else math.inf) if logged is not None else None
            if v["top1"] == r["top1"] and list(v["offered"]) == list(r.get("offered") or []):
                if ds is not None:
                    self.n_ds1 += 1
                    self.max_ds1 = max(self.max_ds1, ds)
            else:
                high = (math.isfinite(s) and s >= self.high) or (logged is not None and logged >= self.high)
                self.flips.append({"abs_delta_s1": ds if ds is None or math.isfinite(ds) else None,
                                   "cpu_s1_finite": math.isfinite(s), "logged_s1_finite": logged is not None,
                                   "either_ge_floor": bool(high), "top1_differs": v["top1"] != r["top1"]})
        require(self.max_ds1 <= self.bound,
                f"reproduction: max |delta s_1| {self.max_ds1:.3g} > {self.bound:g} on reproduced items")
        require(len(self.flips) <= self.allowed_mismatch(),
                f"reproduction: {len(self.flips)} flips > budget {self.allowed_mismatch()} (1 %)")

    def result(self) -> dict:
        require(self.n > 0 and len(self.flips) <= self.allowed_mismatch(), "reproduction: flip budget exceeded")
        return {"rule": "amendment-1 (D-41)", "items": self.n, "top1_equal": self.equal,
                "top1_equal_rate": self.equal / self.n, "reproduced": self.n - len(self.flips),
                "reproduced_with_logged_s1": self.n_ds1, "max_abs_delta_s1_reproduced": self.max_ds1,
                "bound_delta_s1": self.bound, "flips": len(self.flips), "flip_budget": self.allowed_mismatch(),
                "flip_abs_delta_s1": [f["abs_delta_s1"] for f in self.flips],
                "flips_either_score_ge_0.90": sum(f["either_ge_floor"] for f in self.flips),
                "flips_top1_differs": sum(f["top1_differs"] for f in self.flips), "passed": True}


# --- the real engine (torch, guard, word route); tests replace it -----------------------------------------------------


class Engine:
    """cg2 objects on CPU: one ``Ctx`` (model, T15 store, word route), the frozen start guard and the drop-score
    guard (the start guard with only its ``commit_score`` replaced, as ``score.make_engine``). Both guards share the
    route, so the second view of an item reads the route's n-best cache."""

    def __init__(self, ccfg: dict, out: Path, log, data: Path | None = None):
        import dataclasses

        import cg2
        from fidetype.trust.commit_score import LearnedCommitScore

        cg2.torch.set_num_threads(1)
        self.cg2, self.E = cg2, cg2.E
        self.ccfg, self.data, self.out = ccfg, data or bci_data(), Path(out)
        self.cfg = cg2.merged_config()
        require(cg2.bci_data().resolve() == self.data.resolve(), "cg2 and the runner see different <bci-data>")
        self.ctx = cg2.Ctx(self.cfg, self.out, "cpu", log)
        try:  # cg2 hash-checks the bytes it loads (Ctx.frozen_bytes); a mismatch is a section-6 fault
            self.frozen = self.ctx.load_guard()
            self.drop = self.ctx.load_guard()
            self.ctx.ensure_model(cg2.resolve(self.cfg["frozen"]["base_ckpt"]))
        except cg2.HashFault as ex:
            raise ControlFault(f"cg2 frozen input check: {ex}") from ex
        floor = float(self.drop.commit_score.threshold)
        require(floor == float(ccfg["threshold_floor"]) == float(self.cfg["guard_rule"]["floor"]),
                "frozen threshold mismatch")
        key = ccfg["drop_score"]
        drop_bytes = (ROOT / key).read_bytes()
        require(sha256_bytes(drop_bytes) == ccfg["frozen"][key], "SHA-256 mismatch for the drop score")
        drop = LearnedCommitScore.from_dict(json.loads(drop_bytes.decode("utf-8")))
        self.drop.commit_score = dataclasses.replace(drop, threshold=floor)
        self.cache = S.route_cache(self.ctx.tap.inner)
        self.k = int(self.cfg["loop"]["offer_k"])
        self.elig = cg2.make_loop(self.cfg, None, "eligibility", floor, self.cfg["q_lower"]["U1"])

    # sessions and items
    def specs(self) -> tuple[list[int], list[int]]:
        specs = self.cg2.session_specs(self.cfg, "FB")
        for s in specs:
            require(s.lo == 0 and s.hi is None, "unexpected session slice")
        names = [s.name() for s in specs]
        cut = names.index(self.cfg["branch"]["after"]) + 1
        return [s.si for s in specs[:cut]], [s.si for s in specs[cut:]]

    def items(self, si: int) -> list[dict]:
        return self.ctx.store.items(si)

    def truth(self, it: dict) -> str:
        return it["text"]

    # the frozen decoder
    def branch(self, seed: int) -> dict:
        """Section 6 checks 1-2 on a private copy of the branch files; returns the live version."""
        import shutil

        cg2 = self.cg2
        bd = resolve(self.ccfg["cg2_out"], self.data) / "branch" / f"s{seed}"
        b = self.ccfg["branch"][str(seed)]
        meta_bytes = (bd / "branch.json").read_bytes()
        require(sha256_bytes(meta_bytes) == b["branch_json_sha256"], f"s{seed}: branch.json SHA-256 mismatch")
        meta = json.loads(meta_bytes)
        with tempfile.TemporaryDirectory(prefix=".branch-", dir=self.out) as tmp:
            snap = Path(tmp)
            for name in cg2.BRANCH_FILES:
                shutil.copyfile(bd / "ckpt" / name, snap / name)
            for name, want in b["files"].items():
                require(sha256_file(snap / name) == want, f"s{seed}: SHA-256 mismatch for branch {name}")
            digest = cg2.dir_hash(snap)
            require(digest == b["dir_hash"] == meta["hash"], f"s{seed}: branch dir_hash mismatch")
            try:
                _, state = cg2.read_branch_snapshot(self.ctx, seed, bd, snap)
            except cg2.HashFault as ex:
                raise ControlFault(str(ex)) from ex
        live = state["live"]
        require(live.name == meta["champion"] == b["champion"], f"s{seed}: live version is not the branch champion")
        require(int(live.last_sess) == int(self.ccfg["branch_last_sess"]), f"s{seed}: last_sess is not 26")
        require(not live.broken, f"s{seed}: the branch champion is marked broken")
        require(state["last_good"].name == live.name and meta.get("last_good") == live.name,
                f"s{seed}: last-good version is not the branch champion (A3 would have another version)")
        return {"live": live, "last_sess": int(live.last_sess), "trained_on": frozenset(live.trained_on), "pool_ids": frozenset(r["id"] for r in
                                                                                             state["pool"]),
                "dir_hash": digest, "name": live.name}

    def decode(self, branch: dict, src: int, d: int, items: list[dict]) -> list[np.ndarray]:
        """cg2 ``Run2.decode`` of ``with_day(live, src, d)``: the fixed champion, day layer of ``src`` on ``d``
        (``src`` from :func:`day_source`)."""
        return self.ctx.lps(self.E.with_day(branch["live"], src, d), items)

    def view(self, lp: np.ndarray, which: str) -> dict:
        g = self.frozen if which == "frozen" else self.drop
        v = self.cg2.prefix_out(g, self.ctx.tap, lp, self.k)
        require(self.ctx.tap.last is not None, "guard did not decode an item")
        return v

    def gate_ok(self, v: dict) -> bool:
        return bool(self.cg2.gate_ok(self.elig, v))

    def right(self, v: dict, truth: str) -> bool:
        return bool(self.cg2.first_word_right(v["words"], truth))

    def word_errors(self, hyp: str, truth: str) -> tuple[int, int]:
        return self.E.word_errors(hyp, truth)

    def reset(self) -> None:
        self.cache.clear()

    def hx0_log(self, seed: int, d: int) -> list[dict]:
        p = resolve(self.ccfg["cg2_out"], self.data) / "runs" / f"HX0-U1-s{seed}" / "items" / f"S{d:02d}.jsonl"
        try:
            with open(p, encoding="utf-8") as fh:
                rows = [json.loads(line) for line in fh if line.strip()]
        except (OSError, ValueError) as ex:
            raise ControlFault(f"S{d:02d}: unreadable HX0 log ({type(ex).__name__})") from ex
        require(all(isinstance(r, dict) and {"id", "top1", "phase", "w_ed", "w_n"} <= r.keys() for r in rows),
                f"S{d:02d}: malformed HX0 log")
        return rows


# --- the run of one seed ------------------------------------------------------------------------------------------------


def day_source(d: int, last_sess: int) -> int:
    """The day layer that decodes session ``d`` (config ``prior_day_layer_choice``). A session the champion knows
    (d <= last_sess = 26: the S9-S26 prior gate labels) uses its own layer, ``with_day(live, d, d)`` = the live delta
    unchanged; this is the path the FB fits trained (E2 ``fit`` runs each item through the layer of its own session
    and restores every other layer). A later session (S27-S44) has no trained layer and uses the S26 layer,
    ``with_day(live, 26, d)``: the cg2 HX0 candidate (check 3). P19-05 E-O12 states the same rule."""
    return int(d) if int(d) <= int(last_sess) else int(last_sess)


def drop_row(engine, it: dict, lp) -> dict:
    v = engine.view(lp, "drop")
    truth = engine.truth(it)
    ok = bool(engine.gate_ok(v) and math.isfinite(v["score"]))
    return dict(score=float(v["score"]), right=engine.right(v, truth), eligible=ok, top1=v["top1"], risk=v["risk"],
                words=v["words"], offered=v["offered"], mono=v["mono"], truth=truth)


class Checkpoint:
    """``s<seed>/state.pkl`` plus ``s<seed>/state.json`` (its SHA-256 and the config digest). Resume refuses a
    checkpoint whose bytes or configuration differ (:class:`CheckpointError`)."""

    def __init__(self, out: Path, seed: int, config_sha: str):
        self.dir = Path(out) / f"s{seed}"
        self.meta, self.config_sha = self.dir / "state.json", config_sha

    def load(self) -> dict | None:
        if not self.meta.exists():
            return None
        try:
            meta = read_json(self.meta)
            data = (self.dir / Path(meta["file"]).name).read_bytes()
        except (OSError, ValueError, KeyError, TypeError) as ex:
            raise CheckpointError(f"{self.dir.name}: unreadable checkpoint ({type(ex).__name__})") from ex
        if sha256_bytes(data) != meta.get("sha256"):
            raise CheckpointError(f"{self.dir.name}: checkpoint SHA-256 mismatch")
        if meta.get("config_sha256") != self.config_sha:
            raise CheckpointError(f"{self.dir.name}: checkpoint from a different configuration")
        return pickle.loads(data)

    def save(self, state: dict) -> None:
        """New pickle under a new name first, then ``state.json`` names it (atomic replace), then the old pickle
        goes. A kill at any point leaves a ``state.json`` that names an intact pickle."""
        data = pickle.dumps(state, protocol=pickle.HIGHEST_PROTOCOL)
        n = 1 + max((int(f.stem.split("-")[1]) for f in self.dir.glob("state-*.pkl")), default=0)
        name = f"state-{n:05d}.pkl"
        atomic_write(self.dir / name, data)
        write_json(self.meta, {"file": name, "sha256": sha256_bytes(data), "config_sha256": self.config_sha,
                               "prior_done": len(state["prior_done"]), "test_done": len(state["test_done"]),
                               "complete": state.get("result") is not None,
                               "time": time.strftime("%Y-%m-%dT%H:%M:%S")})
        for f in self.dir.glob("state-*.pkl"):
            if f.name != name:
                f.unlink(missing_ok=True)


def stop_requested(out: Path) -> bool:
    return any((Path(out) / f).exists() for f in ("stop", "pause"))


def plan_sessions(engine, ccfg: dict, smoke: dict | None) -> tuple[list[int], list[int]]:
    prior_s, test_s = engine.specs()
    if smoke is None:
        exp = ccfg["expected"]
        require(len(prior_s) == exp["prior_sessions"] and len(test_s) == exp["test_sessions"],
                "registered session counts mismatch")
        return prior_s, test_s
    t0 = int(smoke.get("test_start", 0))
    return prior_s[:smoke["prior_sessions"]], test_s[t0:t0 + smoke["test_sessions"]]


def precheck(engine, ccfg: dict, smoke: dict | None) -> dict:
    """Section 6 checks 1-2 for every seed and check 4 on every S27-S44 item, before any decode."""
    _, test_s = plan_sessions(engine, ccfg, smoke)
    test_ids = [it["id"] for d in test_s for it in engine.items(d)]
    branches = {}
    for seed in ccfg["seeds"]:
        br = engine.branch(int(seed))
        require(not set(test_ids) & br["trained_on"], f"s{seed}: an S27-S44 item is in trained_on (check 4)")
        branches[int(seed)] = br
    return branches


def run_seed(engine, ccfg: dict, seed: int, out: Path, clock: Clock, log, smoke: dict | None = None,
             br: dict | None = None) -> dict:
    """Prior labels, then S27-S44; a checkpoint after every session. Returns the seed's aggregate result."""
    cfg = engine.cfg
    full = smoke is None
    exp = ccfg["expected"]
    nA, nB = int(cfg["loop"]["n_phase_a"]), int(cfg["loop"]["n_check"])
    ck = Checkpoint(out, seed, ccfg["_config_sha256"])
    st = ck.load()
    if st is not None and st.get("result") is not None:
        return st["result"]
    prior_s, test_s = plan_sessions(engine, ccfg, smoke)
    br = br or engine.branch(seed)
    if st is None:
        st = {"seed": seed, "branch": br["name"], "dir_hash": br["dir_hash"], "prior_done": [], "prior": [],
              "test_done": [], "replays": None, "calib": [], "wer": [0, 0], "wer_log": [0, 0], "repro": None,
              "trained_prior": 0, "pool_prior": 0, "result": None}
    require(st["branch"] == br["name"] and st["dir_hash"] == br["dir_hash"], "checkpoint belongs to another branch")
    log(f"[s{seed}] branch {br['name']} ok; resume at prior {len(st['prior_done'])}, test {len(st['test_done'])}")

    def guard_time():
        clock.save()
        if clock.over():
            raise CapReached()
        if stop_requested(out):
            raise Stopped()

    # --- prior gate labels: the S9-S26 check blocks --------------------------------------------------------------------
    for d in prior_s:
        if d in st["prior_done"]:
            continue
        guard_time()
        t0 = time.time()
        items = engine.items(d)
        require(len(items) > nA + nB, f"S{d:02d}: too few items")
        block = items[nA:nA + nB]
        if not full:
            block = block[:smoke["items"]]
        lps = engine.decode(br, day_source(d, br["last_sess"]), d, block)
        for it, lp in zip(block, lps):
            r = drop_row(engine, it, lp)
            st["prior"].append((r["score"], r["right"], r["eligible"], it["id"] in br["trained_on"],
                                it["id"] in br["pool_ids"]))
            st["trained_prior"] += int(it["id"] in br["trained_on"])
            st["pool_prior"] += int(it["id"] in br["pool_ids"])
        engine.reset()
        st["prior_done"].append(d)
        ck.save(st)
        log(f"[s{seed}] prior S{d:02d}: {len(block)} labels, {time.time() - t0:.1f} s")
    if full:
        require(len(st["prior"]) == exp["prior_labels"], "registered prior-label count mismatch")
        require(st["pool_prior"] == int(ccfg["registered_pool_prior"][str(seed)]),
                f"s{seed}: prior labels in the feedback pool {st['pool_prior']} != registered "
                f"{ccfg['registered_pool_prior'][str(seed)]} (plan section 2)")
    # --- test sessions S27-S44 -------------------------------------------------------------------------------------------
    if st["replays"] is None:
        prior = [(s, r, ok) for s, r, ok, _, _ in st["prior"]]
        not_pool = [(s, r, ok) for s, r, ok, _, pool in st["prior"] if not pool]
        untrained = [(s, r, ok) for s, r, ok, t, _ in st["prior"] if not t]
        st["replays"] = {"primary": Replay("primary", cfg, prior), "s1": Replay("s1", cfg, []),
                         "s2": Replay("s2", cfg, not_pool), "s2_trained_on": Replay("s2_trained_on", cfg, untrained)}
        total = exp["phase_a"] + exp["check"] + exp["phase_c"]
        st["repro"] = Repro(total if full else 10 ** 9, ccfg["repro"]["top1_equal_min"], ccfg["repro"]["max_abs_ds1"])
    rep: Repro = st["repro"]
    for d in test_s:
        if d in st["test_done"]:
            continue
        guard_time()
        t0 = time.time()
        items = engine.items(d)
        require(len(items) > nA + nB, f"S{d:02d}: too few items")
        require(not any(it["id"] in br["trained_on"] for it in items), "an S27-S44 item is in trained_on (check 4)")
        A, B, C = items[:nA], items[nA:nA + nB], items[nA + nB:]
        if not full:
            c0 = int(smoke.get("c_start", 0))
            A, B, C = A[:smoke["items"]], B[:smoke["items"]], C[c0:c0 + smoke["items"]]
        src = day_source(d, br["last_sess"])
        lpA, lpB, lpC = (engine.decode(br, src, d, x) for x in (A, B, C))  # per phase, as cg2 Run2.session
        fA = [engine.view(lp, "frozen") for lp in lpA]
        fB = [engine.view(lp, "frozen") for lp in lpB]
        fC = [engine.view(lp, "frozen") for lp in lpC]
        hx0 = engine.hx0_log(seed, d)
        rep.session([it["id"] for it in A + B + C], fA + fB + fC, hx0, full)
        rows_B = [drop_row(engine, it, lp) for it, lp in zip(B, lpB)]
        rows_C = [drop_row(engine, it, lp) for it, lp in zip(C, lpC)]
        engine.reset()
        for r in rows_C:
            if r["eligible"]:
                st["calib"].append((r["score"], r["right"]))
        for it, v in zip(C, fC):
            we, wn = engine.word_errors(v["top1"], engine.truth(it))
            st["wer"] = [st["wer"][0] + int(we), st["wer"][1] + int(wn)]
        c_ids = {it["id"] for it in C}
        log_c = [r for r in hx0 if r.get("phase") == "C" and r["id"] in c_ids]
        del hx0
        st["wer_log"] = [st["wer_log"][0] + sum(int(r["w_ed"]) for r in log_c),
                         st["wer_log"][1] + sum(int(r["w_n"]) for r in log_c)]
        rows = {}
        for name, rp in st["replays"].items():
            rows[name] = rp.session(cfg, seed, d, rows_B, rows_C, nA + nB)
        st["test_done"].append(d)
        ck.save(st)
        p = rows["primary"]
        log(f"[s{seed}] S{d:02d}: gate {'open' if p['gate_open'] else 'closed'}, "
            f"{'certified' if p['certified'] else 'uncertified'}, commits {p['commits']}, wrong {p['wrong']}, "
            f"items {p['items']}, {time.time() - t0:.1f} s")
    # --- result of the seed ------------------------------------------------------------------------------------------
    n_c = exp["phase_c"] if full else None
    res = {name: rp.result(n_c) for name, rp in st["replays"].items()}
    primary = res.pop("primary")
    result = {
        "seed": seed, "branch_champion": br["name"],
        "guard": primary["guard"], "floor_met": primary["guard"]["commits"] >= int(ccfg["coverage_floor"]),
        "gate": {"first_open": primary["gate_first_open"], "sessions_open": primary["sessions_gate_open"],
                 "labels_at_end": primary["labels_at_end"]},
        "block_rule": {"sessions_certified": primary["sessions_certified"], "sessions": len(primary["sessions"])},
        "sessions": primary["sessions"],
        "calibration": S.calibration(st["calib"]),
        "decoder": {"phase_c_word_errors": st["wer"][0], "phase_c_words": st["wer"][1],
                    "phase_c_wer": st["wer"][0] / st["wer"][1] if st["wer"][1] else None,
                    "hx0_log_phase_c_wer": st["wer_log"][0] / st["wer_log"][1] if st["wer_log"][1] else None},
        "reproduction": rep.result(),
        "prior_labels": {"items": len(st["prior"]), "eligible": sum(1 for x in st["prior"] if x[2]),
                         "in_trained_on": st["trained_prior"], "in_feedback_pool": st["pool_prior"]},
        "secondary_note": "s2 = registered layout (prior labels in the FB feedback pool removed); s2_trained_on = "
                          "descriptive extra (prior labels in the champion's trained_on removed)",
        "secondary": {k: {"guard": v["guard"], "gate_first_open": v["gate_first_open"],
                          "sessions_gate_open": v["sessions_gate_open"], "labels_at_end": v["labels_at_end"]}
                      for k, v in res.items()},
    }
    st["result"] = result
    ck.save(st)
    log(f"[s{seed}] done: {result['guard']['label']}, commits {result['guard']['commits']}, "
        f"wrong {result['guard']['wrong']}")
    return result


def timing(engine, ccfg: dict, out: Path, log, n_items: int, br: dict | None = None) -> dict:
    """Section 9: a timing on 50 items before the run (seed 2 champion, first phase-C items of the first test
    session; decode plus both guard views). Projects the full run; it does not stop the run (``timing_choice``)."""
    path = Path(out) / "timing.json"
    if path.exists():
        return read_json(path)
    seed = int(ccfg["seeds"][0])
    _, test_s = engine.specs()
    br = br or engine.branch(seed)
    d = test_s[0]
    first = int(engine.cfg["loop"]["n_phase_a"]) + int(engine.cfg["loop"]["n_check"])
    items = engine.items(d)[first:first + n_items]
    t0 = time.time()
    lps = engine.decode(br, day_source(d, br["last_sess"]), d, items)
    t1 = time.time()
    for lp in lps:
        engine.view(lp, "frozen")
        engine.view(lp, "drop")
    t2 = time.time()
    engine.reset()
    per = (t2 - t0) / max(1, len(items))
    total = int(ccfg["expected"]["decodes_all_seeds"])
    r = {"items": len(items), "decode_s": round(t1 - t0, 3), "views_s": round(t2 - t1, 3),
         "s_per_item": round(per, 4), "projected_h": round(per * total / 3600.0, 3), "decodes": total,
         "cap_h": float(ccfg["cpu_cap_hours"]), "time": time.strftime("%Y-%m-%dT%H:%M:%S")}
    write_json(path, r)
    log(f"timing: {r['s_per_item']} s per item, projected {r['projected_h']} h for {total} decodes")
    return r


# --- the job ----------------------------------------------------------------------------------------------------------


def make_log(out: Path):
    path = Path(out) / "run.log"

    def log(msg: str) -> None:
        line = f"{time.strftime('%Y-%m-%dT%H:%M:%S')} {msg}"
        print(line, flush=True)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")

    return log


def load_config(path: Path = CONFIG) -> dict:
    raw = Path(path).read_bytes()
    cfg = json.loads(raw.decode("utf-8"))
    cfg["_config_sha256"] = sha256_bytes(raw.replace(b"\r\n", b"\n"))
    return cfg


def build_summary(ccfg: dict, status: str, results: dict, *, fault: str | None = None, timing_r=None,
                  clock: Clock | None = None, smoke: bool = False, inputs: dict | None = None) -> dict:
    complete = status == "done"
    ctl = control_label({int(s): r["guard"] for s, r in results.items()}, ccfg["coverage_floor"],
                        fault=fault is not None, complete=complete)
    if smoke:  # a smoke never carries a control label
        ctl = {"label": None, "smoke_label_not_a_result": ctl["label"], "coverage_floor": ctl["coverage_floor"]}
    return {
        "id": ccfg["id"], "preregistration_sha256": CONTROL, "amendment_sha256": ccfg["amendment"]["sha256"], "config_sha256": ccfg["_config_sha256"],
        "status": status, "smoke": smoke, "note": "SMOKE: not a result" if smoke else None,
        "control": ctl, "expected_label": ccfg["expected_label"], "fault": fault,
        "checks": {"failed": fault} if fault is not None else {
            "registration_and_input_hashes": inputs is not None, "label_order_T-F_before_T-V": inputs is not None,
            "per_seed": "branch dir_hash, live version, last_sess, trained_on disjoint and the HX0 reproduction "
                        "passed for every seed in 'seeds' (a seed result exists only after its checks pass)"},
        "inputs_sha256": inputs, "phase_c_items_per_seed": ccfg["expected"]["phase_c"],
        "threshold_floor": ccfg["threshold_floor"], "drop_ltt_report_only": 0.92,
        "seeds": {str(s): r for s, r in results.items()},
        "timing": timing_r, "cpu_hours_used": round(clock.used_s() / 3600.0, 4) if clock else None,
        "cpu_cap_hours": ccfg["cpu_cap_hours"], "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }


def run(out: Path, summary_path: Path | None, engine_factory=None, ccfg: dict | None = None,
        smoke: dict | None = None, data: Path | None = None) -> int:
    ccfg = ccfg or load_config()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for m in MARKERS:
        if (out / m).exists():
            print(f"{out / m} exists: the control has finished or stopped (see run.log)", file=sys.stderr)
            return REFUSED
    log = make_log(out)
    try:
        amendment = verify_amendment(ccfg)
    except AmendmentError as ex:
        log(f"refused: {ex}")
        return REFUSED
    log(f"amendment 1 (check 3) pinned: {amendment[:12]}")
    clock = Clock(out / "clock.json", ccfg["cpu_cap_hours"])
    results: dict = {}
    inputs = timing_r = None
    status, fault, code = "done", None, DONE_OK
    try:
        verify_registration(ccfg)
        inputs = verify_inputs(ccfg, data)
        label_code_check()
        log(f"checks: registration, {len(inputs)} input hashes, label order ok")
        engine = (engine_factory or (lambda: Engine(ccfg, out, log, data)))()
        branches = precheck(engine, ccfg, smoke)
        log(f"checks 1-2 and 4: branches {', '.join(b['name'] for b in branches.values())} ok")
        timing_r = timing(engine, ccfg, out, log, int(smoke["items"] if smoke else ccfg["timing_items"]),
                          branches[int(ccfg["seeds"][0])])
        for seed in ccfg["seeds"]:
            results[seed] = run_seed(engine, ccfg, int(seed), out, clock, log, smoke, branches[int(seed)])
    except (ControlFault, S.ScoreFault) as ex:
        status, fault, code = "fault", str(ex), FAULTED
        log(f"FAULT (C-X): {ex}")
    except CapReached:
        status, code = "cap", CAPPED
        log("CPU cap reached")
    except Stopped:
        clock.save()
        log("stop file found: stopped at a session boundary (resume = delete it and run again)")
        return STOPPED
    except CheckpointError as ex:
        log(f"refused: {ex}")
        return REFUSED
    finally:
        clock.save()
    summary = build_summary(ccfg, status, results, fault=fault, timing_r=timing_r, clock=clock,
                            smoke=smoke is not None, inputs=inputs)
    write_json(out / "summary.json", summary)
    if summary_path is not None:
        write_json(Path(summary_path), summary)
    marker = {"done": "DONE", "fault": "FAULT", "cap": "CAP"}[status]
    if smoke is None:
        (out / marker).write_text(summary["control"]["label"] + "\n", encoding="utf-8")
    log(f"{status}: control label {summary['control']['label']}")
    return code


# --- launch --------------------------------------------------------------------------------------------------------------


CREATE_NO_WINDOW, CREATE_NEW_PROCESS_GROUP = 0x08000000, 0x00000200
CREATE_BREAKAWAY_FROM_JOB, NORMAL_PRIORITY_CLASS = 0x01000000, 0x00000020


def launch(out: Path) -> int:
    """Start ``run`` detached (as the cg2 / P19-05 launchers): no window, own process group, break away from the
    caller's job when Windows allows it. The child survives the end of the calling shell."""
    out.mkdir(parents=True, exist_ok=True)
    for f in ("stop", "pause") + MARKERS:
        if (out / f).exists():
            print(f"{out / f} exists: remove it first (or the control is finished)", file=sys.stderr)
            return REFUSED
    pid_file = out / "run.pid"
    if pid_file.exists():
        old = pid_file.read_text(encoding="utf-8").strip()
        r = subprocess.run(["tasklist", "/FI", f"PID eq {old}", "/FO", "CSV", "/NH"], capture_output=True, text=True)
        rows = [[c.strip('"') for c in line.split('","')] for line in r.stdout.splitlines() if line.strip()]
        if old and any(len(c) > 1 and c[1] == old and "python" in c[0].lower() for c in rows):
            print(f"pid {old} still runs", file=sys.stderr)
            return REFUSED
    cmd = [sys.executable, "-I", "-u", str(Path(__file__).resolve()), "run", "--out", str(out)]
    env = dict(os.environ, OMP_NUM_THREADS="1", HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1")
    fh = open(out / "run.out", "ab")
    flags = CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP | NORMAL_PRIORITY_CLASS
    kw = dict(cwd=ROOT, stdin=subprocess.DEVNULL, stdout=fh, stderr=subprocess.STDOUT, close_fds=True, env=env)
    try:
        p = subprocess.Popen(cmd, creationflags=flags | CREATE_BREAKAWAY_FROM_JOB, **kw)
        breakaway = True
    except OSError:
        p = subprocess.Popen(cmd, creationflags=flags, **kw)
        breakaway = False
    pid_file.write_text(str(p.pid), encoding="utf-8")
    line = f"{time.strftime('%Y-%m-%dT%H:%M:%S')} launched pid {p.pid} breakaway={breakaway}\n"
    with open(out / "launcher.log", "a", encoding="utf-8") as lf:
        lf.write(line)
    print(line, end="")
    return DONE_OK


def main(argv: list[str] | None = None) -> int:
    ccfg = load_config()
    data = bci_data()
    registered_out = resolve(ccfg["out"], data)
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=("run", "launch"))
    ap.add_argument("--out", type=Path, default=registered_out)
    ap.add_argument("--summary", type=Path, default=None, help="default: results/p19-11-t15-control.json (full run)")
    ap.add_argument("--smoke", action="store_true", help="a few items into a scratch folder; not a result")
    ap.add_argument("--smoke-items", type=int, default=3)
    ap.add_argument("--smoke-prior-sessions", type=int, default=1)
    ap.add_argument("--smoke-test-sessions", type=int, default=1)
    ap.add_argument("--smoke-test-start", type=int, default=0, help="skip this many test sessions (S27 = 0)")
    ap.add_argument("--smoke-c-start", type=int, default=0, help="first phase-C item of each smoke test session")
    a = ap.parse_args(argv)
    out = a.out.resolve()
    derived = (data / "derived").resolve()
    if a.smoke:
        if out == derived or derived in out.parents:
            print("a smoke writes only outside <bci-data>/derived", file=sys.stderr)
            return REFUSED
        smoke = {"items": a.smoke_items, "prior_sessions": a.smoke_prior_sessions,
                 "test_sessions": a.smoke_test_sessions, "test_start": a.smoke_test_start,
                 "c_start": a.smoke_c_start}
        summary = a.summary or out / "summary-smoke.json"
    else:
        if out != registered_out.resolve():
            print(f"the control writes only to {registered_out}", file=sys.stderr)
            return REFUSED
        smoke = None
        summary = a.summary or ROOT / ccfg["summary"]
    if a.command == "launch":
        if a.smoke:
            print("launch runs the full control only", file=sys.stderr)
            return REFUSED
        return launch(out)
    return run(out, summary, ccfg=ccfg, smoke=smoke, data=data)


if __name__ == "__main__":
    raise SystemExit(main())
