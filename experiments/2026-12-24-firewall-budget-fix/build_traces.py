"""Prereg 2.3 (TB1-TB6): build the new traces with the committed F2.2.3 sampler, no code change.

TB1 the sampler is imported by path and hash-checked; TB2 labels from the five label members of the epoch
cache, scores from the pairing scores.npz (hash = pairing manifest), arrays compared element by element;
TB3 sampler.build_and_write with the new masters, plus G7-diff (n0 != n1); TB4 spare masters on R7;
TB5 only counts, hashes and flags are logged; TB6 the hashes go to run.log / summary.json (run.py).
"""
from __future__ import annotations

import json
import zipfile

import numpy as np

from bf_common import (CACHE, CONDITIONS, MASTERS, PAIRING_DIR, SAMPLER, SPARES, TRACE_DIR, freeze, load_by_path,
                       sha256_file)

LABEL_KEYS = ("person", "session", "run", "trial_in_run", "rot")


def load_sampler():
    return load_by_path("bf_sampler", SAMPLER, freeze()["sha256"]["../2026-12-23-firewall-replay-pairing/sampler.py"])


def load_labels() -> dict:
    out = {}
    with zipfile.ZipFile(CACHE) as z:
        for k in LABEL_KEYS:
            with z.open(f"{k}.npy") as f:
                out[k] = np.lib.format.read_array(f, allow_pickle=False)
    return out


def load_scores(lab: dict) -> np.ndarray:
    fz = freeze()
    path = PAIRING_DIR / "scores.npz"
    if sha256_file(path) != fz["inputs"]["scores_npz"]["sha256"]:
        raise SystemExit("scores.npz hash differs from the freeze")
    z = np.load(path, allow_pickle=False)
    for k in ("person", "session", "run", "trial_in_run"):
        if not np.array_equal(z[k], lab[k]):
            raise SystemExit(f"scores.npz {k} differs from the epoch cache")
    return np.asarray(z["e"], float)


def build(log=print) -> dict:
    """Build, check and write the 10 traces. Returns counts, hashes and flags only."""
    sm = load_sampler()
    lab = load_labels()
    scores = load_scores(lab)
    masters = dict(MASTERS)
    spares = list(SPARES)
    replaced = []
    while True:
        res = sm.build_and_write(lab, scores, masters, tuple(CONDITIONS), TRACE_DIR, log,
                                 extra={"scores_npz_sha256": sha256_file(PAIRING_DIR / "scores.npz"),
                                        "masters": masters})
        if res["written"]:
            break
        if res.get("reason") == "pool exhausted (R7)" and spares:
            rk = res["failed"][0]
            new = spares.pop(0)
            replaced.append({"replicate": rk, "old": masters[rk], "new": new})
            log(f"TB4: {rk} master {masters[rk]} stopped (R7); replaced by spare {new}")
            masters[rk] = new
            continue
        raise SystemExit(f"trace build stopped: {res.get('reason')} {res.get('failed')}")
    man = json.loads((TRACE_DIR / "manifest.json").read_text(encoding="utf-8"))
    g7_diff = all(man[f"trace_n0_{c}.json"] != man[f"trace_n1_{c}.json"] for c in CONDITIONS)
    if not g7_diff:
        raise SystemExit("G7-diff failed: n0 and n1 give the same trace")
    flags = {k: all(v.values()) for k, v in res["checks"].items()}
    return dict(masters=masters, replaced=replaced, checks_all_pass=all(flags.values()), checks=res["checks"],
                g7_diff=g7_diff, manifest_sha256=sha256_file(TRACE_DIR / "manifest.json"),
                traces={k: v for k, v in man.items() if k.startswith("trace_")},
                counts={k: {kk: vv for kk, vv in v.items() if kk != "sha256"} for k, v in res["traces"].items()})


def verify() -> dict | None:
    """Resume: the written traces must equal their manifest. Returns None if no manifest exists."""
    mp = TRACE_DIR / "manifest.json"
    if not mp.exists():
        return None
    man = json.loads(mp.read_text(encoding="utf-8"))
    ok = all(sha256_file(TRACE_DIR / k) == v for k, v in man.items() if k.startswith("trace_"))
    if not ok:
        raise SystemExit("trace files differ from manifest.json")
    return dict(masters=man.get("masters", MASTERS), manifest_sha256=sha256_file(mp),
                traces={k: v for k, v in man.items() if k.startswith("trace_")}, resumed=True)


if __name__ == "__main__":
    print(json.dumps(verify() or build(), indent=1, default=str))
