"""P21-10b (card C5b): EEG-block permutation test of the C5 EEG gain. Follows prereg.md (frozen 2026-12-20).

Numbers are an "internal benchmark" until the STEW licence version is confirmed.
Reuses the C5 feature cache read-only and the C5 run.py functions (features,
splits, model, metric). Null arrays go to <bci-data>/derived/ghost-workload-gain/.
Only aggregate numbers go to results/.

Run from the repo root:

    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-20-ghost-workload-gain/run.py \
        > <bci-data>/derived/ghost-workload-gain/run.log 2>&1

Exact command used for the committed results (Git Bash, repo root):

    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 .venv/Scripts/python.exe -I \
        experiments/2026-12-20-ghost-workload-gain/run.py > D:/bci-data/derived/ghost-workload-gain/run.log 2>&1
"""

from __future__ import annotations

import importlib.util
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
C5_DIR = HERE.parent / "2026-12-20-ghost-workload"

_spec = importlib.util.spec_from_file_location("c5_run", C5_DIR / "run.py")
assert _spec is not None and _spec.loader is not None
c5 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(c5)

OUT = c5.DATA / "derived" / "ghost-workload-gain"
CACHE = c5.OUT / "features_cache.npz"
N_A = 14
N_WIN = c5.N_WIN
NULLS = {"P": (range(1, 1000),), "S1": (range(10001, 10200),), "S2": (range(20001, 20200),)}


def check_hashes() -> dict[str, str]:
    fz = json.loads((HERE / "freeze.json").read_text())
    got = {"prereg": c5.sha256(HERE / "prereg.md"), "c5_prereg": c5.sha256(C5_DIR / "prereg.md"), "zip": c5.sha256(c5.ZIP)}
    want = {"prereg": fz["sha256"]["prereg.md"], "c5_prereg": fz["parent_sha256"]["../2026-12-20-ghost-workload/prereg.md"],
            "zip": fz["data_sha256"]["STEW Dataset.zip"]}
    bad = [k for k in got if got[k] != want[k]]
    if bad:
        raise SystemExit(f"SHA-256 mismatch for {bad}; stop")
    return got


def permute_blocks(E3: np.ndarray, scheme: str, rng: np.random.Generator) -> np.ndarray:
    """E3 is (96 recordings, 37 windows, D); recording r = 2 * person_index + class (lo 0, hi 1)."""
    if scheme == "P":
        return E3[rng.permutation(len(E3))]
    if scheme == "S1":
        out = np.empty_like(E3)
        n = len(E3) // 2
        for c in (0, 1):
            sig = rng.permutation(n)
            out[2 * np.arange(n) + c] = E3[2 * sig + c]
        return out
    if scheme == "S2":
        return np.stack([E3[r][rng.permutation(E3.shape[1])] for r in range(len(E3))])
    raise ValueError(scheme)


def main() -> int:
    t0 = time.time()
    hashes = check_hashes()
    d = dict(np.load(CACHE))  # read-only use of the C5 cache
    if not d["finite"].all():
        raise SystemExit("C5 cache has dropped windows; layout assumption broken")
    y, subj = d["y"].astype(int), d["subject"].astype(int)
    # recording layout check: rows are person 1..48, lo then hi, 37 windows each
    rec = np.arange(len(y)) // N_WIN
    assert np.array_equal(subj, rec // 2 + 1) and np.array_equal(y, rec % 2)
    Xs = c5.design(d)
    F = c5.folds()
    A = Xs["A"]
    auc_a = c5.per_subject_auc(c5.run_model(A, y, subj, "artefact", F)[0], y, subj)

    blocks = {"AE": Xs["AE"][:, N_A:], "AE_strict": Xs["AE_strict"][:, N_A:]}
    fset = {"AE": "full", "AE_strict": "strict"}

    def delta(E: np.ndarray, m: str) -> float:
        p, _ = c5.run_model(np.concatenate([A, E], axis=1), y, subj, fset[m], F)
        return float((c5.per_subject_auc(p, y, subj) - auc_a).mean())

    obs = {m: delta(blocks[m], m) for m in blocks}
    c5agg = json.loads((C5_DIR / "results" / "aggregate.json").read_text())["primary_fit_split_norm"]
    c5d = {"AE": c5agg["delta"], "AE_strict": c5agg["delta_strict"]}
    g1 = all(abs(obs[m] - c5d[m]["value"]) <= 1e-9 for m in obs)
    print(f"observed: {obs}; G1 reproduction {g1} ({time.time() - t0:.0f} s)", flush=True)

    runs: dict[str, dict[str, list[float]]] = {}
    plan = [("P", "AE"), ("P", "AE_strict"), ("S1", "AE"), ("S2", "AE")]
    for scheme, m in plan:
        E3 = blocks[m].reshape(96, N_WIN, -1)
        vals = []
        for seed in NULLS[scheme][0]:
            Ep = permute_blocks(E3, scheme, np.random.default_rng(seed)).reshape(len(y), -1)
            vals.append(delta(Ep, m))
        runs.setdefault(scheme, {})[m] = vals
        print(f"null {scheme} {m}: {len(vals)} reps done ({time.time() - t0:.0f} s)", flush=True)

    def summ(v: list[float], o: float) -> dict:
        a = np.array(v)
        return {"n": int(len(a)), "mean": float(a.mean()), "p2.5": float(np.percentile(a, 2.5)),
                "p97.5": float(np.percentile(a, 97.5)), "max": float(a.max()),
                "p_value": float((1 + (a >= o).sum()) / (len(a) + 1))}

    nulls = {f"{s}_{m}": summ(v, obs[m]) for s, mm in runs.items() for m, v in mm.items()}
    g2 = nulls["P_AE"]["mean"] <= 0.01

    def passes(m: str, key: str) -> bool:
        return bool(nulls[key]["p_value"] <= 0.05 and c5d[m]["ci95"][0] > 0 and c5d[m]["value"] >= 0.02)

    valid = bool(g1 and g2)
    c5b_pass = valid and passes("AE", "P_AE")
    strict = c5b_pass and passes("AE_strict", "P_AE_strict")
    verdict = "INVALID" if not valid else ("PASS" if c5b_pass else "FAIL")

    results = {
        "label": c5.LABEL, "prereg_sha256": hashes["prereg"], "c5_prereg_sha256": hashes["c5_prereg"],
        "stew_zip_sha256": hashes["zip"], "run_py_sha256": c5.sha256(Path(__file__)),
        "c5_run_py_sha256": c5.sha256(C5_DIR / "run.py"),
        "observed": {"delta": obs["AE"], "delta_strict": obs["AE_strict"]},
        "c5_reference": {"delta": c5d["AE"], "delta_strict": c5d["AE_strict"]},
        "nulls": nulls,
        "gates": {"G1_reproduction": bool(g1), "G2_null_mean_le_0.01": bool(g2)},
        "verdict": {"c5b": verdict, "strict_label": bool(strict), "rules": "prereg section 5"},
        "runtime_s": round(time.time() - t0, 1),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez(OUT / "null_deltas.npz", **{f"{s}_{m}": np.array(v) for s, mm in runs.items() for m, v in mm.items()})
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "aggregate.json").write_text(json.dumps(results, indent=1))
    (HERE / "results" / "null_distribution.json").write_text(json.dumps(
        {"label": c5.LABEL, "seeds": {s: [NULLS[s][0].start, NULLS[s][0].stop - 1] for s in NULLS},
         **{f"{s}_{m}": [round(x, 6) for x in v] for s, mm in runs.items() for m, v in mm.items()}}, indent=1))
    print(json.dumps({k: results[k] for k in ("observed", "nulls", "gates", "verdict", "runtime_s")}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
