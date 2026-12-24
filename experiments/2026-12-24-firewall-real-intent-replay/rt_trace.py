"""Prereg section 4: ErrP traces with the real truth key and the changed reserve rule (R0, R3', R7').

Uses the committed F2.2.3 sampler by path (hash-checked) for gen, pair and pools only; the draw is new code.
The builder reads per slot only k, called and wrong of the intent layer (R1), and the epoch labels and
scores of the pairing card. Truth is stored in its own column; routers never get it (R8).
"""
from __future__ import annotations

import json
import zipfile

import numpy as np

from rt_common import (CACHE, CONDITIONS, MASTERS, PAIRING_DIR, SAMPLER, canonical, freeze, gen, load_by_path,
                       sha256_bytes, sha256_file)

LABEL_KEYS = ("person", "session", "run", "trial_in_run", "rot")


class PoolExhausted(RuntimeError):
    """R7: a primary draw found the pool empty."""


def load_sampler():
    return load_by_path("rt_sampler", SAMPLER, freeze()["sha256"]["../2026-12-23-firewall-replay-pairing/sampler.py"])


def load_labels() -> dict:
    if sha256_file(CACHE) != freeze()["inputs"]["epoch_cache"]["sha256"]:
        raise SystemExit("epoch cache hash differs")
    out = {}
    with zipfile.ZipFile(CACHE) as z:
        for k in LABEL_KEYS:
            with z.open(f"{k}.npy") as f:
                out[k] = np.lib.format.read_array(f, allow_pickle=False)
    return out


def load_scores(lab: dict) -> np.ndarray:
    path = PAIRING_DIR / "scores.npz"
    if sha256_file(path) != freeze()["inputs"]["scores_npz"]["sha256"]:
        raise SystemExit("scores.npz hash differs from the freeze")
    z = np.load(path, allow_pickle=False)
    for k in ("person", "session", "run", "trial_in_run"):
        if not np.array_equal(z[k], lab[k]):
            raise SystemExit(f"scores.npz {k} differs from the epoch cache")
    return np.asarray(z["e"], float)


def draw_called(test_rows, y, called, wrong, master: int, c: int, v: int) -> dict:
    """R1 on called slots, R0 on uncalled slots, R3' reserves on called slots in k order, R7' short = None."""
    rows = np.sort(np.asarray(test_rows))
    err, cor = rows[y[rows] == 1], rows[y[rows] == 0]
    called = np.asarray(called, bool)
    wrong = np.asarray(wrong, bool) & called
    right = called & ~wrong
    n_w, n_r = int(wrong.sum()), int(right.sum())
    if n_w > len(err) or n_r > len(cor):
        raise PoolExhausted(f"v{v} c{c}: primaries need {n_w} errors / {n_r} correct")
    pe = err[gen("errp_error", master, (c, v)).permutation(len(err))]
    pc = cor[gen("errp_correct", master, (c, v)).permutation(len(cor))]
    n = len(called)
    prim = np.full(n, -1, np.int64)
    prim[wrong] = pe[:n_w]
    prim[right] = pc[:n_r]
    rest_e, rest_c = np.sort(pe[n_w:]), np.sort(pc[n_r:])
    g = gen("reserve", master, (c, v))
    re_ = rest_e[g.permutation(len(rest_e))]
    rc_ = rest_c[g.permutation(len(rest_c))]
    res_e = np.full(n, -1, np.int64)
    res_c = np.full(n, -1, np.int64)
    for i, k in enumerate(np.flatnonzero(called)):
        if i < len(re_):
            res_e[k] = re_[i]
        if i < len(rc_):
            res_c[k] = rc_[i]
    return dict(primary=prim, reserve_error=res_e, reserve_correct=res_c)


def build_trace(sm, lab: dict, scores: np.ndarray, layer: dict) -> dict:
    master, cond = layer["master"], layer["condition"]
    c = CONDITIONS[cond]
    y = (lab["rot"] != 0).astype(int)
    errp = sm.pair(master, 16)
    subjects = []
    short = {"error": 0, "correct": 0}
    for sub in layer["subjects"]:
        v = sub["v"]
        p = int(errp[v])
        if p != sub["errp_person"]:
            raise SystemExit("pairing differs between the layer and the sampler")
        cal, test = sm.pools(lab, cond, master, p)
        called = [x["called"] for x in sub["test"]]
        wrong = [x["wrong"] for x in sub["test"]]
        d = draw_called(test, y, called, wrong, master, c, v)

        def ref(i):
            if i < 0:
                return None
            return {"row": int(i), "e": float(scores[i]), "q_errp": "good", "label": int(y[i])}
        slots = []
        for k, x in enumerate(sub["test"]):
            if x["called"]:
                short["error"] += int(d["reserve_error"][k] < 0)
                short["correct"] += int(d["reserve_correct"][k] < 0)
            slots.append({"k": k, "called": bool(x["called"]), "truth": ("wrong" if x["wrong"] else "right") if x["called"] else "none",
                          "primary": ref(d["primary"][k]), "reserve_error": ref(d["reserve_error"][k]),
                          "reserve_correct": ref(d["reserve_correct"][k])})
        subjects.append({"v": v, "errp_person": p,
                         "calibration_pool": [{"row": int(i), "label": int(y[i]), "e": float(scores[i])} for i in cal],
                         "test_pool_size": [int(len(test)), int(y[test].sum())], "slots": slots})
    return {"card": "F7.2.9", "master": master, "condition": cond, "reserve_rule": "R0/R3'/R7'",
            "subjects": subjects, "short_reserves": short}


def check_trace(tr: dict, lab: dict, layer: dict) -> dict:
    """G2 class = truth; G3 distinct refs; G8' wrong primaries = wrong called slots; R0 no epoch on uncalled."""
    y = (lab["rot"] != 0).astype(int)
    g2 = g3 = g8 = r0 = True
    for sub, ls in zip(tr["subjects"], layer["subjects"]):
        refs = []
        nw = 0
        for sl, x in zip(sub["slots"], ls["test"]):
            if not x["called"]:
                r0 &= sl["primary"] is None and sl["reserve_error"] is None and sl["reserve_correct"] is None
                continue
            pr = sl["primary"]
            g2 &= y[pr["row"]] == int(x["wrong"])
            nw += int(y[pr["row"]] == 1)
            refs.append(pr["row"])
            if sl["reserve_error"] is not None:
                g2 &= y[sl["reserve_error"]["row"]] == 1
                refs.append(sl["reserve_error"]["row"])
            if sl["reserve_correct"] is not None:
                g2 &= y[sl["reserve_correct"]["row"]] == 0
                refs.append(sl["reserve_correct"]["row"])
        g3 &= len(set(refs)) == len(refs)
        g8 &= nw == sum(x["wrong"] for x in ls["test"])
    return dict(G2=bool(g2), G3=bool(g3), G8p=bool(g8), R0=bool(r0))


def trace_bytes(tr: dict) -> tuple[bytes, str]:
    b = canonical(tr)
    return b, sha256_bytes(b)


def build_all(layers: dict, out_dir, log=print) -> dict:
    """Build, check and write every trace (write-once by content hash). Returns hashes and counts."""
    sm = load_sampler()
    lab = load_labels()
    scores = load_scores(lab)
    out_dir.mkdir(parents=True, exist_ok=True)
    man, info = {}, {}
    for (r, c), lay in layers.items():
        tr = build_trace(sm, lab, scores, lay)
        chk = check_trace(tr, lab, lay)
        if not all(chk.values()):
            raise SystemExit(f"trace check failed {r} {c}: {chk}")
        b, h = trace_bytes(tr)
        tr2 = build_trace(sm, lab, scores, lay)
        if trace_bytes(tr2)[1] != h:
            raise SystemExit("G7: trace build not deterministic")
        p = out_dir / f"trace_{r}_{c}.json"
        if p.exists() and sha256_file(p) != h:
            raise SystemExit(f"{p.name} exists with other content (write-once)")
        if not p.exists():
            p.write_bytes(b)
        man[p.name] = h
        info[f"{r}_{c}"] = dict(checks=chk, short_reserves=tr["short_reserves"], sha256=h)
        log(f"trace {r} {c}: sha256 {h}; checks {chk}; short reserves {tr['short_reserves']}")
    mp = out_dir / "manifest.json"
    mb = (json.dumps(man, indent=1, sort_keys=True) + "\n").encode()
    if mp.exists() and mp.read_bytes() != mb:
        raise SystemExit("trace manifest exists with other content")
    mp.write_bytes(mb)
    return dict(manifest_sha256=sha256_bytes(mb), traces=info)


def build_mem(sm, lab, scores, lay) -> dict:
    """In-memory trace for the RS rows (not written)."""
    tr = build_trace(sm, lab, scores, lay)
    chk = check_trace(tr, lab, lay)
    if not all(chk.values()):
        raise SystemExit(f"RS trace check failed: {chk}")
    return tr


_ = MASTERS
