"""Card F7.2.8 seed check (before the freeze): can the committed F2.2.3 sampler build traces for the new
replicate masters, and how much do the new test epochs overlap with the epochs of the 10 frozen traces?

Reads only the label arrays (person, session, run, trial_in_run, rot) of the parent epoch cache. It never
loads the EEG array, never opens scores.npz and never opens a trace file. It imports the committed
sampler.py by path (no edit; SHA-256 checked) and calls only its label-level draw functions
(pair, pools, standin_truth, draw_subject). These need rows and labels, not scores.

Output: results/seed_check.json (counts and shares only; no row, person ID or score).

Run from the repo root:

    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-24-firewall-budget-fix/seed_check.py
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import zipfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", "D:/bci-data"))
CACHE = DATA / "derived" / "2026-12-21-ghost-iwane-fresh" / "epochs_cache.npz"
SAMPLER = REPO / "experiments" / "2026-12-23-firewall-replay-pairing" / "sampler.py"
SAMPLER_SHA = "058d1d38a34d9983c4851eabaea3c473d03468e0f1fe6e9d0d9d3c26d754f8c3"
CACHE_SHA = "fbf0826255db555d23793775319d8e40052fb2d2b8adb8c2d375b998cb069590"

OLD = {f"r{i}": 2026122300 + i for i in range(5)}
NEW = {f"n{i}": 2026122410 + i for i in range(5)}
SPARE = [2026122415 + i for i in range(5)]  # used in order only if a NEW master stops (prereg 2.3)
RHO_DRY = (0.05, 0.10, 0.20)
LABEL_KEYS = ("person", "session", "run", "trial_in_run", "rot")


def sha_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 24), b""):
            h.update(chunk)
    return h.hexdigest()


def load_labels() -> dict:
    """Read only the label members of the npz (zip); the x.npy member is never opened."""
    out = {}
    with zipfile.ZipFile(CACHE) as z:
        for k in LABEL_KEYS:
            with z.open(f"{k}.npy") as f:
                out[k] = np.lib.format.read_array(f, allow_pickle=False)
    return out


def load_sampler():
    if sha_file(SAMPLER) != SAMPLER_SHA:
        raise SystemExit("sampler.py hash differs from the freeze")
    spec = importlib.util.spec_from_file_location("f223_sampler", SAMPLER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def refs(sm, lab: dict, master: int, cond: str, rho: float = 0.10):
    """Per v: (person, test-ref rows (primary + reserves), calibration rows). Raises PoolExhausted."""
    c = sm.COND[cond]
    y = (lab["rot"] != 0).astype(int)
    perm = sm.pair(master, len(np.unique(lab["person"])))
    out = []
    for v, p in enumerate(perm.tolist()):
        cal, test = sm.pools(lab, cond, master, p)
        wrong = sm.standin_truth(master, c, v, sm.N_SLOTS, rho)
        d = sm.draw_subject(test, y, wrong, master, c, v)
        used = np.concatenate([d["primary"], d["reserve_error"], d["reserve_correct"]])
        out.append((int(p), used, cal, test))
    return out


def main() -> dict:
    sm = load_sampler()
    cache_ok = sha_file(CACHE) == CACHE_SHA
    lab = load_labels()
    y = (lab["rot"] != 0).astype(int)
    res = {"card": "F7.2.8 seed check (labels only; no score, no trace file)", "sampler_py_sha256": SAMPLER_SHA,
           "epoch_cache_sha256_matches_manifest": cache_ok, "old_masters": OLD, "new_masters": NEW,
           "spare_masters": SPARE, "label_members_read": list(LABEL_KEYS)}
    feas = {}
    for name, m in NEW.items():
        for cond in sm.BUILT:
            for rho in RHO_DRY:
                try:
                    refs(sm, lab, m, cond, rho)
                    ok = True
                except sm.PoolExhausted:
                    ok = False
                feas[f"{name}_{cond}_rho{rho}"] = ok
    res["feasible"] = feas
    res["all_new_feasible_at_rho_0.10"] = all(v for k, v in feas.items() if k.endswith("rho0.1"))

    ov = {}
    for cond in sm.BUILT:
        old_test, old_cal, old_err_used = set(), set(), set()
        for m in OLD.values():
            for p, used, cal, test in refs(sm, lab, m, cond):
                old_test |= set(used.tolist())
                old_cal |= set(cal.tolist())
        new_used_all, per_rep = [], {}
        new_err = new_err_old = 0
        for name, m in NEW.items():
            rows = np.concatenate([used for _, used, _, _ in refs(sm, lab, m, cond)])
            new_used_all.append(rows)
            per_rep[name] = dict(n_refs=int(len(rows)),
                                 share_in_old_test_refs=float(np.mean([r in old_test for r in rows.tolist()])),
                                 share_in_old_cal_pools=float(np.mean([r in old_cal for r in rows.tolist()])))
            err_rows = rows[y[rows] == 1]
            new_err += len(err_rows)
            new_err_old += int(sum(r in old_test for r in err_rows.tolist()))
        allr = np.concatenate(new_used_all)
        ov[cond] = dict(
            per_new_replicate=per_rep,
            new_refs_total=int(len(allr)),
            new_distinct_epochs=int(len(np.unique(allr))),
            old_distinct_test_epochs=int(len(old_test)),
            share_new_refs_in_old_test_refs=float(np.mean([r in old_test for r in allr.tolist()])),
            share_new_error_refs_in_old_test_refs=float(new_err_old / max(new_err, 1)),
            share_new_refs_in_old_cal_pools=float(np.mean([r in old_cal for r in allr.tolist()])),
        )
    res["overlap"] = ov
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "seed_check.json").write_text(json.dumps(res, indent=1, sort_keys=True) + "\n",
                                                      encoding="utf-8", newline="\n")
    return res


if __name__ == "__main__":
    print(json.dumps(main(), indent=1, sort_keys=True))
