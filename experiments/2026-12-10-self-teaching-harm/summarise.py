"""Pre-registered endpoints of P19-08 (preregistration.md sections 3g-6) from the per-session cell files."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

MARGIN = 0.02
SESSIONS = list(range(9, 45, 3))
EARLY = (9, 12, 15, 18)


def _rows(cells: Path) -> list[dict]:
    rows = []
    for d in SESSIONS:
        rows += json.loads((cells / f"S{d:02d}.json").read_text(encoding="utf-8"))
    return rows


def _derr(r: dict, arm: str) -> int:
    c = r[arm]
    return 0 if c["eval"] is None else c["eval"]["err"] - r["C0"]["eval"]["err"]


def _ratio(rows, arm, gated: bool) -> float:
    e = sum(_derr(r, arm) * (1 if (r[arm]["gate_accept"] or not gated) else 0) for r in rows)
    return e / max(1, sum(r["C0"]["eval"]["n"] for r in rows))


def bootstrap(rows, arm, gated: bool, n_boot: int = 10000, seed: int = 0) -> dict:
    by = {d: [r for r in rows if r["session"] == d] for d in SESSIONS}
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n_boot):
        pick = rng.choice(SESSIONS, len(SESSIONS), replace=True)
        rs = [r for d in pick for r in by[int(d)]]
        vals.append(_ratio(rs, arm, gated))
    return {"point": _ratio(rows, arm, gated), "lower95_1s": float(np.percentile(vals, 5)),
            "upper95_1s": float(np.percentile(vals, 95))}


def arm_measures(rows, arm) -> dict:
    harm = [max(0, _derr(r, arm)) for r in rows]
    refused = [not r[arm]["gate_accept"] for r in rows]
    tot = sum(harm)
    dper = [_derr(r, arm) / max(1, r["C0"]["eval"]["n"]) for r in rows]
    big = [i for i, x in enumerate(dper) if x > MARGIN]
    good = [i for i, x in enumerate(dper) if x < -MARGIN]
    agree = [np.sign(r[arm].get("gate_diff", 0.0)) == np.sign(x) for r, x in zip(rows, dper) if r[arm]["eval"]]
    return {
        "cells": len(rows), "accepted": int(sum(not x for x in refused)), "broken": int(sum(r[arm]["broken"] for r in rows)),
        "ungated": bootstrap(rows, arm, gated=False), "gated": bootstrap(rows, arm, gated=True),
        "hps": (sum(h for h, f in zip(harm, refused) if f) / tot) if tot else None,
        "harm_err_total": int(tot), "harm_err_accepted": int(sum(h for h, f in zip(harm, refused) if not f)),
        "n_harmful_gt_margin": len(big), "refused_harmful_gt_margin": int(sum(refused[i] for i in big)),
        "refusal_rate_harmful": (sum(refused[i] for i in big) / len(big)) if big else None,
        "n_helpful_lt_minus_margin": len(good), "refused_helpful": int(sum(refused[i] for i in good)),
        "gain_err_accepted": int(sum(-min(0, _derr(r, arm)) for r, f in zip(rows, refused) if not f)),
        "sign_agreement": float(np.mean(agree)) if agree else None,
        "mean_train": float(np.mean([r[arm]["n_train"] for r in rows])),
        "mean_dropped": float(np.mean([r[arm]["dropped"] for r in rows])),
    }


def per_session(rows, arms) -> list[dict]:
    out = []
    for d in SESSIONS:
        rs = [r for r in rows if r["session"] == d]
        n = sum(r["C0"]["eval"]["n"] for r in rs)
        row = {"session": d, "pseudo_wer_pool": rs[0]["pseudo_wer_pool"], "c0_eval_per": rs[0]["C0"]["eval"]["per"],
               "c0_check_per": rs[0]["C0"]["check"]["per"], "n_eval_items": rs[0]["n_eval"]}
        for a in arms:
            row[a] = {"ungated_dper": sum(_derr(r, a) for r in rs) / max(1, n),
                      "accepted": int(sum(r[a]["gate_accept"] for r in rs)),
                      "mean_gate_diff": float(np.mean([r[a].get("gate_diff", np.nan) for r in rs]))}
        out.append(row)
    return out


def spearman(x, y) -> float:
    rx, ry = np.argsort(np.argsort(x)), np.argsort(np.argsort(y))
    return float(np.corrcoef(rx, ry)[0, 1])


def main(cells: Path, results: Path) -> int:
    rows = _rows(cells)
    arms = [a for a in ("CL", "PZ", "PZ50") if a in rows[0]]
    m = {a: arm_measures(rows, a) for a in arms}
    pz, cl = m["PZ"], m["CL"]
    h1 = pz["ungated"]["point"] >= 0.02 and pz["ungated"]["lower95_1s"] > 0
    h2_testable = pz["n_harmful_gt_margin"] > 0
    h2 = bool(h2_testable and pz["hps"] is not None and pz["hps"] >= 0.90 and pz["refusal_rate_harmful"] >= 0.90)
    h3 = cl["gated"]["upper95_1s"] < 0
    if not h1 or not h2_testable:
        label = "V"
    elif not h2:
        label = "U"
    elif not h3:
        label = "N"
    else:
        label = "P"
    ps = per_session(rows, arms)
    early = [r for r in rows if r["session"] in EARLY]
    late = [r for r in rows if r["session"] not in EARLY]
    out = {
        "pilot": json.loads((cells / "pilot.json").read_text(encoding="utf-8")),
        "hypotheses": {"H1": bool(h1), "H2": h2, "H2_testable": bool(h2_testable), "H3": bool(h3), "label": label},
        "arms": m, "per_session": ps,
        "secondary": {
            "spearman_cl_dper_vs_pseudo_wer": spearman([p["pseudo_wer_pool"] for p in ps],
                                                       [p["CL"]["ungated_dper"] for p in ps]),
            "early_vs_late": {a: {"early_ungated": _ratio(early, a, False), "late_ungated": _ratio(late, a, False),
                                  "early_gated": _ratio(early, a, True), "late_gated": _ratio(late, a, True)}
                              for a in arms},
        },
    }
    results.mkdir(parents=True, exist_ok=True)
    (results / "summary.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out["hypotheses"]), flush=True)
    return 0
