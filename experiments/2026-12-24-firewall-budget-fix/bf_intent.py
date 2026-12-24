"""Prereg section 3: the synthetic intent stand-in layer. The I-rules I1-I10 of the main replay, unchanged.

Copied from experiments/2026-12-24-firewall-main-replay/intent_standin.py (SHA-256 in freeze.json); the only
change is that `master` is the NEW replicate master of each trace. Reads only `k` and `truth` of each trace
slot (IC5). Writes intent_<n>_<c>.json + intent_manifest.json into the derived folder.
"""
from __future__ import annotations

import hashlib
import json

import numpy as np

from bf_common import CONDITIONS, DELTA, MENUS, N_SLOTS, OUT_DIR, TRACE_DIR, canonical, gen


def build_slots(master: int, c: int, v: int, wrong: np.ndarray, suffix: str = "") -> list[dict]:
    n = len(wrong)
    tiers = gen("tier_standin" + suffix, master, (c, v)).permutation(np.repeat(np.arange(4), n // 4))
    g_int = gen("intent_option" + suffix, master, (c, v))
    g_opt = gen("option_standin" + suffix, master, (c, v))
    g_post = gen("posterior_standin" + suffix, master, (c, v))
    g_ord = gen("menu_order" + suffix, master, (c, v))
    out = []
    for k in range(n):
        t_int = int(tiers[k])
        menu = MENUS[t_int]
        cand = [i for i, o in enumerate(menu) if o[1] == t_int]
        intended = cand[int(g_int.integers(len(cand)))]
        pick = int(g_opt.integers(3))
        others = [i for i in range(4) if i != intended]
        actual = others[pick] if wrong[k] else intended
        while True:
            z = g_post.standard_normal(5)
            z[intended] += DELTA
            if int(np.argmax(z)) == actual:
                break
        p = np.exp(z - z.max())
        p /= p.sum()
        srt = np.sort(p)[::-1]
        order = [int(x) for x in g_ord.permutation(4)]
        out.append(dict(k=k, task=k // 4, step=k % 4, tier_int=t_int, intended=intended, actual=actual,
                        tier=menu[actual][1], reasons=menu[actual][2], posterior=[float(x) for x in p],
                        s=float(srt[0]), margin=float(srt[0] - srt[1]), order=order, wrong=bool(wrong[k])))
    return out


def cal_wrong(master: int, c: int, v: int, n: int, suffix: str) -> np.ndarray:
    w = np.zeros(n, bool)
    w[gen("truth_standin" + suffix, master, (c, v)).choice(n, round(0.10 * n), replace=False)] = True
    return w


def build_layer(trace: dict, master: int) -> dict:
    c = CONDITIONS[trace["condition"]]
    subjects = []
    for sub in trace["subjects"]:
        v = sub["v"]
        wrong = np.array([sl["truth"] == "wrong" for sl in sorted(sub["slots"], key=lambda x: x["k"])])
        subjects.append(dict(
            v=v,
            test=build_slots(master, c, v, wrong),
            cal=build_slots(master, c, v, cal_wrong(master, c, v, N_SLOTS, "_cal"), "_cal"),
            cal_fp=build_slots(master, c, v, cal_wrong(master, c, v, 160, "_cal_fp"), "_cal_fp"),
        ))
    return dict(card="F7.2.8 intent stand-in (main replay I-rules, new masters)", condition=trace["condition"],
                master=master, subjects=subjects)


def strip_trace(trace: dict) -> dict:
    """IC5: the builder sees only k and truth."""
    return dict(condition=trace["condition"],
                subjects=[dict(v=s["v"], slots=[dict(k=x["k"], truth=x["truth"]) for x in s["slots"]])
                          for s in trace["subjects"]])


def check(layer: dict) -> dict:
    ok = dict(IC1=True, IC2=True, IC3=True)
    for sub in layer["subjects"]:
        for part in ("test", "cal", "cal_fp"):
            sl = sub[part]
            cnt = np.bincount([x["tier_int"] for x in sl], minlength=4)
            ok["IC1"] &= bool((cnt == len(sl) // 4).all())
            for x in sl:
                ok["IC2"] &= int(np.argmax(x["posterior"])) == x["actual"]
                ok["IC3"] &= MENUS[x["tier_int"]][x["actual"]][1] == x["tier"]
                ok["IC3"] &= MENUS[x["tier_int"]][x["intended"]][1] == x["tier_int"]
    return ok


def main(masters: dict) -> dict:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest, checks = {}, {}
    for c in CONDITIONS:
        for r, master in masters.items():
            trace = strip_trace(json.loads((TRACE_DIR / f"trace_{r}_{c}.json").read_text(encoding="utf-8")))
            layer = build_layer(trace, master)
            ck = check(layer)
            ck["IC1"] &= all(x["wrong"] == (t["truth"] == "wrong") for s, ts in zip(layer["subjects"], trace["subjects"])
                             for x, t in zip(s["test"], sorted(ts["slots"], key=lambda q: q["k"])))
            b = canonical(layer)
            ck["IC4"] = canonical(build_layer(trace, master)) == b
            if not all(ck.values()):
                raise SystemExit(f"intent layer check failed {r} {c}: {ck}")
            name = f"intent_{r}_{c}.json"
            (OUT_DIR / name).write_bytes(b)
            manifest[name] = hashlib.sha256(b).hexdigest()
            checks[f"{r}_{c}"] = ck
    (OUT_DIR / "intent_manifest.json").write_bytes((json.dumps(manifest, indent=1, sort_keys=True) + "\n").encode())
    return dict(manifest=manifest, checks=checks)
