r"""P19-19 stronger Gaddy front end by regularisation, on a new held-out set (prereg.md).

    C:\venvs\fidetype-rocm\Scripts\python.exe -I run.py <command>

Commands:
    selftest              CPU checks of the split and the statistics (no real data)
    split                 build the held-out set H and targets-h.jsonl (reads ids and texts; no EMG)
    train <arm> <seed>    one GPU training run (resumable; reuses P19-09's gpu_frontend.py unchanged)
    train-all             every arm and seed in order; skips finished runs
    dry <arm>             CPU dry run of one arm (HIP/CUDA_VISIBLE_DEVICES=-1)
    eval                  after every run is DONE: greedy PER on H for every model, the dev selection and the
                          primary test; writes summary.json (aggregates and item ids only)

Every command except selftest checks freeze.json first.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
P0 = REPO / "experiments" / "2026-12-11-gaddy-emg-path"
DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data")))
OUT_REL = "derived/p19-19-front-end"
OUT = DATA / OUT_REL
TARGETS_IN = DATA / "derived" / "gaddy-emg" / "targets-v2.jsonl"
TARGETS_H = OUT / "targets-h.jsonl"

N_H, SEED_H, MIN_LEFT = 150, 1919, 5
SEEDS = (0, 1)
CAP_H = 0.75
ARMS = {  # changes to P19-09's config-gpu.json (F1g); everything else is the F1g setting
    "A0": {},
    "A1": {"model": {"dropout": 0.25}, "train": {"weight_decay": 0.05, "mask_spans": 4}},
    "A2": {"model": {"dropout": 0.4}, "train": {"weight_decay": 0.1, "mask_spans": 4, "mask_max_frac": 0.15}},
}
N_BOOT, SEED_BOOT, SHUF_SEED = 10_000, 1919, 1234
FROZEN = ["prereg.md", "run.py"]
OUTSIDE = [P0 / n for n in ("gpu_frontend.py", "frontend.py", "train_frontend.py", "run_step3.py",
                            "run_pipeline.py", "config-gpu.json")]


# --- freeze -----------------------------------------------------------------------------

def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def code_hashes() -> dict[str, str]:
    h = {n: _sha(HERE / n) for n in FROZEN}
    h.update({str(p.relative_to(REPO)).replace("\\", "/"): _sha(p) for p in OUTSIDE})
    return h


def check_freeze() -> None:
    f = HERE / "freeze.json"
    if not f.exists():
        raise SystemExit("refuse: freeze.json missing (the plan is not frozen)")
    want = json.loads(f.read_text(encoding="utf-8"))["sha256"]
    have = code_hashes()
    bad = [k for k in want if want[k] != have.get(k)]
    if bad:
        raise SystemExit(f"refuse: changed after the freeze: {bad}")


# --- split ------------------------------------------------------------------------------

def choose_h(rows: list[dict], n: int = N_H, seed: int = SEED_H, min_left: int = MIN_LEFT) -> set[str]:
    """Texts of H: n distinct texts of silent train recordings with phoneme targets, drawn with ``seed``
    from the sorted list. A text is skipped if taking it would leave a session with fewer than
    ``min_left`` silent train recordings (the session affine must stay trained)."""
    sil = [r for r in rows if r["split"] == "train" and r["mode"] == "silent" and r["symbols"] and r["text"]]
    texts = sorted({r["text"] for r in sil})
    left: dict[str, int] = {}
    for r in sil:
        k = f"{r['group']}/{r['session']}"
        left[k] = left.get(k, 0) + 1
    by_text: dict[str, list[str]] = {}
    for r in sil:
        by_text.setdefault(r["text"], []).append(f"{r['group']}/{r['session']}")
    order = np.random.default_rng(seed).permutation(len(texts))
    chosen: set[str] = set()
    for i in order:
        t = texts[i]
        if len(chosen) == n:
            break
        if all(left[k] - by_text[t].count(k) >= min_left for k in set(by_text[t])):
            for k in by_text[t]:
                left[k] -= 1
            chosen.add(t)
    if len(chosen) < n:
        raise ValueError(f"only {len(chosen)} H texts")
    return chosen


def relabel(rows: list[dict], h: set[str]) -> list[dict]:
    """Every train row (silent or voiced) whose text is in H becomes split 'heldout'."""
    out = []
    for r in rows:
        r = dict(r)
        if r["split"] == "train" and r["text"] in h:
            r["split"] = "heldout"
        out.append(r)
    return out


def cmd_split() -> None:
    rows = [json.loads(l) for l in open(TARGETS_IN, encoding="utf-8")]
    h = choose_h(rows)
    new = relabel(rows, h)
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = TARGETS_H.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        for r in new:
            fh.write(json.dumps(r) + "\n")
    os.replace(tmp, TARGETS_H)
    ids = sorted(r["id"] for r in new if r["split"] == "heldout" and r["mode"] == "silent")
    rep = {"h_texts": len(h), "h_silent_ids": len(ids),
           "h_voiced_removed": sum(1 for r in new if r["split"] == "heldout" and r["mode"] == "voiced"),
           "train_left": sum(1 for r in new if r["split"] == "train"),
           "h_ids_sha256": hashlib.sha256("\n".join(ids).encode()).hexdigest(),
           "targets_in_sha256": _sha(TARGETS_IN)}
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "split.json").write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(rep))


# --- training ---------------------------------------------------------------------------

def arm_config(arm: str, seed: int) -> dict:
    cfg = json.loads((P0 / "config-gpu.json").read_text(encoding="utf-8"))
    for part, ch in ARMS[arm].items():
        cfg[part].update(ch)
    cfg["seed"] = seed
    cfg["out"] = f"{OUT_REL}/{arm}-s{seed}"
    cfg["run"] = f"runs/p19-19-{arm}-s{seed}"
    cfg["budget"]["cap_hours"] = CAP_H
    cfg["note"] = f"P19-19 arm {arm} seed {seed} (generated by run.py from P19-09 config-gpu.json)"
    return cfg


def _gpu_module():
    sys.path.insert(0, str(P0))
    sys.path.insert(0, str(REPO / "src"))
    import gpu_frontend as G  # noqa: E402

    def ours() -> tuple[bool, str]:  # the P19-19 freeze replaces the P19-09 sidecar check
        check_freeze()
        return True, _sha(HERE / "prereg.md")

    G.prereg_check = ours
    return G


def cmd_train(arm: str, seed: int, dry: bool = False) -> int:
    check_freeze()
    if not TARGETS_H.exists():
        raise SystemExit("run split first")
    G = _gpu_module()
    cfg = arm_config(arm, seed)
    cdir = OUT / "configs"
    cdir.mkdir(parents=True, exist_ok=True)
    cp = cdir / f"{arm}-s{seed}.json"
    cp.write_text(json.dumps(cfg, indent=1), encoding="utf-8")
    argv = ["--config", str(cp), "--targets", str(TARGETS_H)]
    if dry:
        argv += ["--dry-run", "--out", str(OUT / f"dry-{arm}"), "--run", str(OUT / f"dry-{arm}-run")]
    return G.main(argv)


def cmd_train_all() -> int:
    for arm in ARMS:
        for s in SEEDS:
            if (OUT / f"{arm}-s{s}" / "DONE").exists():
                continue
            rc = cmd_train(arm, s)
            if rc != 0:
                return rc
    (OUT / "TRAIN-DONE").write_text("done\n", encoding="utf-8")
    return 0


# --- evaluation -------------------------------------------------------------------------

def item_errors(model, rows: list[dict], shuffle_seed: int | None = None) -> dict[str, list[int]]:
    """id -> [edits, reference length] of greedy CTC output against the phoneme target."""
    from frontend import SYM_ID, edit_distance, greedy  # noqa: E402
    out = {}
    rng = np.random.default_rng(shuffle_seed) if shuffle_seed is not None else None
    for r in rows:
        f = np.load(r["path"])
        if rng is not None:
            f = f[rng.permutation(f.shape[0])]
        lp = model.log_probs(model.norm(f, f"{r['group']}/{r['session']}"), f"{r['group']}/{r['session']}", "silent")
        ref = [SYM_ID[c] for c in r["symbols"]]
        out[r["id"]] = [int(edit_distance(greedy(lp), ref)), len(ref)]
    return out


def pooled(errs: dict[str, list[int]], ids: list[str]) -> float:
    return sum(errs[i][0] for i in ids) / sum(errs[i][1] for i in ids)


def boot_diff(a: dict[str, list[float]], b: dict[str, list[float]], ids: list[str],
              n: int = N_BOOT, seed: int = SEED_BOOT) -> dict:
    """Pooled PER(a) - PER(b) over items (each value [edits, ref length], already summed over seeds);
    item bootstrap; one-sided 95 % upper bound."""
    ea = np.array([a[i][0] for i in ids], float)
    eb = np.array([b[i][0] for i in ids], float)
    t = np.array([a[i][1] for i in ids], float)
    d0 = ea.sum() / t.sum() - eb.sum() / t.sum()
    rng = np.random.default_rng(seed)
    ix = rng.integers(0, len(ids), (n, len(ids)))
    d = ea[ix].sum(1) / t[ix].sum(1) - eb[ix].sum(1) / t[ix].sum(1)
    return {"diff": float(d0), "upper95_one_sided": float(np.quantile(d, 0.95)), "n_items": len(ids)}


def select_arm(dev: dict[str, float]) -> str:
    """Lowest mean dev PER over seeds; A0 wins ties."""
    best = min(dev.values())
    return "A0" if dev["A0"] == best else min((a for a in dev if dev[a] == best))


def cmd_eval() -> None:
    check_freeze()
    sys.path.insert(0, str(P0))
    sys.path.insert(0, str(REPO / "src"))
    import torch  # noqa: E402
    torch.set_num_threads(int(os.environ.get("OMP_NUM_THREADS", "1")))
    from run_step3 import ModelG  # noqa: E402
    rows = [json.loads(l) for l in open(TARGETS_H, encoding="utf-8")]
    h = [r for r in rows if r["split"] == "heldout" and r["mode"] == "silent" and r["symbols"] and r["n_frames"] >= 20]
    ids = sorted(r["id"] for r in h)
    res, dev = {}, {}
    for arm in ARMS:
        dv = []
        for s in SEEDS:
            d = OUT / f"{arm}-s{s}"
            sm = json.loads((d / "summary.json").read_text(encoding="utf-8"))
            dv.append(sm["best_dev_per"])
            m = ModelG(DATA / "runs" / f"p19-19-{arm}-s{s}" / "best.pt")
            e = item_errors(m, h)
            sh = item_errors(m, h, SHUF_SEED)
            res[f"{arm}-s{s}"] = {"train": sm, "h_per": pooled(e, ids), "h_per_timeshuffled": pooled(sh, ids),
                                  "items": e}
        dev[arm] = float(np.mean(dv))
    sel = select_arm(dev)

    def summed(arm: str) -> dict[str, list[int]]:
        return {i: [sum(res[f"{arm}-s{s}"]["items"][i][0] for s in SEEDS), sum(res[f"{arm}-s{s}"]["items"][i][1] for s in SEEDS)]
                for i in ids}

    primary = boot_diff(summed(sel), summed("A0"), ids) if sel != "A0" else None
    arms = {a: {"dev_per_mean": dev[a], "h_per_seed_pooled": pooled(summed(a), ids)} for a in ARMS}
    summ = {"h_items": len(ids), "selected": sel, "arms": arms, "primary": primary,
            "h1": (primary is not None and primary["upper95_one_sided"] < 0),
            "runs": {k: {kk: vv for kk, vv in v.items() if kk != "items"} for k, v in res.items()},
            "items": {k: v["items"] for k, v in res.items()}}
    (OUT / "summary.json").write_text(json.dumps(summ, indent=1), encoding="utf-8")
    print(json.dumps({k: summ[k] for k in ("h_items", "selected", "arms", "primary", "h1")}, indent=1))


# --- self-test --------------------------------------------------------------------------

def selftest() -> None:
    rng = np.random.default_rng(0)
    rows = []
    for i in range(400):
        sess = f"s{i % 8}"
        t = f"sentence {i}"
        rows.append({"id": f"sil{i}", "split": "train", "mode": "silent", "group": "silent_parallel",
                     "session": sess, "symbols": "ab", "text": t})
        rows.append({"id": f"voi{i}", "split": "train", "mode": "voiced", "group": "voiced_parallel",
                     "session": sess, "symbols": "ab", "text": t})
    rows.append({"id": "d0", "split": "dev", "mode": "silent", "group": "silent_parallel", "session": "s0",
                 "symbols": "ab", "text": "dev sentence"})
    h = choose_h(rows, n=150)
    assert len(h) == 150 and choose_h(rows, n=150) == h
    new = relabel(rows, h)
    assert sum(r["split"] == "heldout" for r in new) == 300  # silent + voiced twins
    assert all(r["split"] == "dev" for r in new if r["id"] == "d0")
    assert not {r["text"] for r in new if r["split"] == "train"} & h
    # a session that would drop below MIN_LEFT keeps its recordings
    small = [r for r in rows if r["session"] != "s7" or int(r["id"][3:]) < 6 * 8]
    h2 = choose_h(small, n=100)
    left = sum(1 for r in relabel(small, h2) if r["split"] == "train" and r["session"] == "s7" and r["mode"] == "silent")
    assert left >= MIN_LEFT, left
    # statistics
    ids = [str(i) for i in range(50)]
    a = {i: [int(rng.integers(0, 5)), 10] for i in ids}
    b = {i: [a[i][0] + 2, 10] for i in ids}
    r = boot_diff(a, b, ids, n=500)
    assert abs(r["diff"] + 0.2) < 1e-9 and r["upper95_one_sided"] < 0
    r = boot_diff(a, a, ids, n=500)
    assert r["diff"] == 0 and r["upper95_one_sided"] == 0
    assert select_arm({"A0": 0.3, "A1": 0.3, "A2": 0.4}) == "A0"
    assert select_arm({"A0": 0.3, "A1": 0.29, "A2": 0.28}) == "A2"
    cfg = arm_config("A2", 1)
    assert cfg["model"]["dropout"] == 0.4 and cfg["train"]["mask_max_frac"] == 0.15 and cfg["seed"] == 1
    assert cfg["model"]["d"] == 384 and cfg["train"]["epochs"] == 50 and cfg["budget"]["cap_hours"] == CAP_H
    assert arm_config("A0", 0)["model"]["dropout"] == 0.1
    print("selftest OK")


def main(argv: list[str]) -> int:
    if not argv or argv[0] == "selftest":
        selftest()
        return 0
    c = argv[0]
    if c == "split":
        check_freeze()
        cmd_split()
        return 0
    if c == "train":
        return cmd_train(argv[1], int(argv[2]))
    if c == "train-all":
        return cmd_train_all()
    if c == "dry":
        return cmd_train(argv[1], 0, dry=True)
    if c == "eval":
        cmd_eval()
        return 0
    raise SystemExit(__doc__)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
