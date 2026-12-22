"""Card C7 (P21-12): one calibration report for all Phase 0 ghost signals.

Reads only committed aggregate results, including later calibration studies, and writes
wiki/questions/ghost-calibration-report.md. No data, no model fitting.

Run from the repo root:

    .venv/Scripts/python.exe -I experiments/2026-12-20-ghost-calibration-report/build.py
    .venv/Scripts/python.exe -I experiments/2026-12-20-ghost-calibration-report/build.py --check

--check exits 1 if the page or the chart on disk differs from what the script would write.

Reliability curves: each C2-C5 result file holds a key "reliability_bins"
(10 equal-width bins of the calibrated p: n, mean p, observed rate). That key is
a post-hoc reporting addition written by reliability.py in this folder from
per-trial predictions kept outside the repo. This script draws one offline SVG
(wiki/questions/ghost-calibration-report/reliability.svg) and one table per signal.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "wiki" / "questions" / "ghost-calibration-report.md"
SVG = ROOT / "wiki" / "questions" / "ghost-calibration-report" / "reliability.svg"
SVG_LINK = "ghost-calibration-report/reliability.svg"
UPDATED = "2026-12-21"  # fixed, so a rerun on the same inputs gives the same bytes

INPUTS = {
    "errp": "experiments/2026-12-19-ghost-errp/results/summary.json",
    "p300": "experiments/2026-12-19-ghost-p300/results/aggregate.json",
    "emg": "experiments/2026-12-19-ghost-emg-confirm/results/aggregate.json",
    "workload": "experiments/2026-12-20-ghost-workload/results/aggregate.json",
    "deciding": "experiments/2026-12-20-ghost-deciding/results/aggregate.json",
    "topup": "experiments/2026-12-21-ghost-topup-curve/results/summary.json",
    "fresh": "experiments/2026-12-21-ghost-iwane-fresh/results/summary.json",
    "sets": "experiments/2026-12-21-ghost-conformal/results/aggregate.json",
    "visits": "experiments/2026-12-21-ghost-visit-coverage/results/aggregate.json",
}


def load() -> dict:
    return {k: json.loads((ROOT / p).read_text(encoding="utf-8")) for k, p in INPUTS.items()}


def f3(x: float) -> str:
    return f"{x:.3f}"


def f4(x: float) -> str:
    return f"{x:+.4f}"


def ci(pair, fmt=f3) -> str:
    return f"[{fmt(pair[0])}, {fmt(pair[1])}]"


def pct(x: float) -> str:
    return f"{100 * x:.1f} %"


def link(path: str) -> str:
    return f"[{Path(path).parts[1]}/{Path(path).name}](../../{path})"


def signals(d: dict) -> list[dict]:
    """One summary row per signal, with the detail tables."""
    rows = []

    # --- error (C2, ErrP) -------------------------------------------------------
    e = d["errp"]
    ss = e["splits"]["subject_specific"]
    det = ss["detector_xdawn_ts"]
    nulls = [("shuffled labels", "N1_shuffled_labels"), ("eye proxy (EOG-like channels)", "N2_eye_proxy"),
             ("frontal-only full pipeline", "N2b_frontal_full_pipeline"),
             ("no-signal pre-marker epochs", "N3_no_signal_pre_marker")]
    rows.append({
        "signal": "error", "card": "C2 (P21-07)", "detector": "`detectors/errp.py`",
        "results": "ghost-errp-results.md", "data": e["label"],
        "split": "subject-specific, cross-session (primary)",
        "auc": det["mean_auc"], "auc_ci": det["ci95"], "ece": det["ece"],
        "abstain": det["abstain_rate"], "kept": det["balanced_accuracy_non_abstained"],
        "kept_label": "balanced accuracy", "pass": e["c2_pass"],
        "null_summary": "; ".join(f"{n.split(' (')[0]} {f3(ss[k]['mean_auc'])}" for n, k in nulls),
        "nulls": [(n, ss[k]["mean_auc"], ss[k]["ci95"], ss[k]["ece"], ss["pass"]["beats"].get(k, "n/a")) for n, k in nulls],
        "other_splits": [(name, e["splits"][key]["detector_xdawn_ts"]) for name, key in
                         (("leave-one-subject-out", "loso"), ("generic", "generic"))],
        "input": INPUTS["errp"],
    })

    # --- surprise (C3, P300) ----------------------------------------------------
    p = d["p300"]
    w = p["within_subject"]
    full = w["full"]
    pnulls = [("shuffled labels", "shuffled"), ("pre-stimulus (no-signal) epochs", "pre-stimulus"),
              ("artefact-only (frontal channels)", "artefact-only")]
    checks = p["pass_checks"]
    rows.append({
        "signal": "surprise", "card": "C3 (P21-08)", "detector": "`detectors/p300.py`",
        "results": "ghost-p300-results.md", "data": p["dataset"],
        "split": "within subject, single trial, 32 channels (primary)",
        "auc": full["auc"]["mean"], "auc_ci": full["auc"]["ci95"], "ece": full["ece"]["mean"],
        "abstain": full["abstain_rate"]["mean"], "kept": full["selective_accuracy"]["mean"],
        "kept_label": "plain accuracy", "pass": p["pass"],
        "pass_detail": f"{sum(checks.values())}/{len(checks)} checks",
        "null_summary": "; ".join(f"{n.split(' (')[0]} {f3(w[k]['auc']['mean'])}" for n, k in pnulls),
        "nulls": [(n, w[k]["auc"]["mean"], w[k]["auc"]["ci95"], w[k]["ece"]["mean"], None) for n, k in pnulls],
        "paired": [(k, v["mean"], v["ci95"]) for k, v in p["paired_differences"].items()
                   if k in ("within full - artefact-only", "within full - pre-stimulus")],
        "other_rows": [("within subject, 4-channel Muse proxy", w["muse-proxy"]),
                       ("within subject, 4-channel midline", w["midline"]),
                       ("leave-one-subject-out, 32 channels", p["loso"]["full"])],
        "input": INPUTS["p300"],
    })

    # --- confirm (C4, EMG) ------------------------------------------------------
    m = d["emg"]
    r = m["results"]["real"]
    mchecks = m["checks"]
    rows.append({
        "signal": "confirm", "card": "C4 (P21-09)", "detector": "`detectors/emg_confirm.py`",
        "results": "ghost-emg-confirm-results.md", "data": m["dataset"],
        "split": f"held-out people ({len(m['people'])} people, {len(m['folds'])} folds)",
        "auc": r["auc"]["mean"], "auc_ci": r["auc"]["ci95"], "ece": r["ece"]["mean"],
        "abstain": r["abstain_rate"]["mean"], "kept": r["selective_acc"]["mean"],
        "kept_label": "plain accuracy", "pass": m["pass"],
        "pass_detail": f"{sum(mchecks.values())}/{len(mchecks)} checks",
        "null_summary": (f"shuffled labels {f3(m['results']['shuffled']['auc']['mean'])}; "
                         f"timing-shifted {f3(m['results']['shifted']['auc_letter']['mean'])} (vs letters)"),
        "nulls": [("shuffled labels", m["results"]["shuffled"]["auc"]["mean"], m["results"]["shuffled"]["auc"]["ci95"], None, None),
                  ("timing-shifted windows (AUC vs letters)", m["results"]["shifted"]["auc_letter"]["mean"],
                   m["results"]["shifted"]["auc_letter"]["ci95"], None, None)],
        "emg_extra": {
            "det": r["det@0.8"], "fcr_letter": r["fcr_letter@0.8"], "fcr_rest": r["fcr_rest@0.8"],
            "fcr_noise": r["fcr_noise@0.8"], "diff": m["results"]["diff_auc_letter_real_minus_shifted"],
            "flat": m["results"]["flat_windows_all_abstain"], "checks": mchecks,
        },
        "input": INPUTS["emg"],
    })

    # --- workload (C5) ----------------------------------------------------------
    wl = d["workload"]
    pr = wl["primary_fit_split_norm"]
    ae, aa = pr["AE"], pr["A"]
    nl = wl["null_shuffled_labels"]
    v = wl["verdict"]
    rows.append({
        "signal": "workload", "card": "C5 (P21-10)", "detector": "`detectors/workload.py`",
        "results": "ghost-workload-results.md", "data": wl["label"],
        "split": f"held-out people ({wl['n_subjects']} people, {len(wl['folds'])} folds), task vs rest",
        "auc": ae["mean_auc"], "auc_ci": ae["mean_auc_ci95"], "ece": ae["ece"],
        "abstain": ae["abstain_rate"], "kept": ae["balanced_accuracy_kept"],
        "kept_label": "balanced accuracy", "pass": v["c5"] == "PASS",
        "pass_detail": f"EEG gain p {nl['delta']['p_perm']:.2f}; detector usable: {'yes' if v['detector_usable'] else 'no'}",
        "null_summary": f"shuffled labels {f3(nl['AE']['mean'])}; artefact-only model {f3(aa['mean_auc'])}",
        "nulls": [("shuffled labels (2.5-97.5 % of 99 permutations)", nl["AE"]["mean"], [nl["AE"]["p2.5"], nl["AE"]["p97.5"]], None, None),
                  ("artefact-only model A (eye / muscle features, no EEG)", aa["mean_auc"], aa["mean_auc_ci95"], aa["ece"], None)],
        "workload_extra": {"delta": pr["delta"], "delta_strict": pr["delta_strict"], "p": nl["delta"]["p_perm"],
                           "p_strict": nl["delta_strict"]["p_perm"], "verdict": v},
        "input": INPUTS["workload"],
    })
    return rows


REL_KEYS = (("error", "errp"), ("surprise", "p300"), ("confirm", "emg"), ("workload", "workload"))


def reliability(d: dict) -> list[tuple[str, dict]]:
    """(signal, reliability_bins) per signal; stops if a result file lacks the key."""
    out = []
    for sig, k in REL_KEYS:
        if "reliability_bins" not in d[k]:
            raise SystemExit(f"{INPUTS[k]} has no reliability_bins: run reliability.py in this folder first")
        out.append((sig, d[k]["reliability_bins"]))
    return out


SMALL_BIN = 100  # bins with fewer cases are drawn hollow, with their n


def ece_kind_short(r: dict) -> str:
    return "mean per person" if r["ece_reported_kind"].startswith("mean over people") else "pooled"


def bin_at(r: dict, lo: float) -> dict:
    return next(b for b in r["bins"] if abs(b["lo"] - lo) < 1e-9)


def curves_text(rel: list[tuple[str, dict]]) -> list[str]:
    """'What the curves show': every number is read from the bins, so the text follows the data."""
    R = dict(rel)
    out = []
    e = R["error"]
    top = bin_at(e, 0.9)
    over = [b for b in e["bins"] if b["n"] and b["lo"] >= 0.3]
    worst = min(over, key=lambda b: b["observed_rate"] - b["mean_p"])
    low = sum(b["n"] for b in e["bins"] if b["hi"] <= 0.2 + 1e-9) / e["n"]
    out.append(f"- **Error (ErrP): overconfident above p ≈ 0.3.** In the 0.9–1.0 bin the mean predicted p is "
               f"{f3(top['mean_p'])}, but the observed error rate is {f3(top['observed_rate'])} (n {top['n']}). "
               f"The largest gap is in the {worst['lo']:.1f}–{worst['hi']:.1f} bin: {f3(worst['mean_p'])} predicted, "
               f"{f3(worst['observed_rate'])} observed. The pooled ECE ({f3(e['ece_pooled_from_bins'])}) hides this, because "
               f"{pct(low)} of the test epochs have p below 0.2, where calibration is good. This matters: the ghost acts on high p.")
    c = R["confirm"]
    hi = [b for b in c["bins"] if b["n"] and b["lo"] >= 0.7]
    out.append("- **Confirm (EMG): the high bins are thin and overconfident.** "
               + "; ".join(f"{b['lo']:.1f}–{b['hi']:.1f}: {f3(b['mean_p'])} predicted, {f3(b['observed_rate'])} observed, n {b['n']}"
                           for b in hi)
               + f". Together these bins hold {sum(b['n'] for b in hi)} of {c['n']} windows. "
               f"The pooled ECE is {f3(c['ece_pooled_from_bins'])}, but the mean per-person ECE is {f3(c['ece_reported'])}. "
               "So the miscalibration is mostly per person: pooled over people the curve is near the line, but within one person it is not "
               "(a small part of this gap is the small-sample bias of a per-person ECE).")
    s = R["surprise"]
    mid = [b for b in s["bins"] if b["n"] and 0.4 - 1e-9 <= b["lo"] < 0.7 - 1e-9]
    out.append("- **Surprise (P300): underconfident in the middle.** "
               + "; ".join(f"{b['lo']:.1f}–{b['hi']:.1f}: {f3(b['mean_p'])} predicted, {f3(b['observed_rate'])} observed"
                           for b in mid)
               + ". Targets are more frequent there than p says. The low bins, which hold most flashes, are close to the line.")
    w = R["workload"]
    lo_b = [b for b in w["bins"] if b["n"] and 0.1 - 1e-9 <= b["lo"] < 0.4 - 1e-9]
    hi_b = [b for b in w["bins"] if b["n"] and 0.4 - 1e-9 <= b["lo"] < 0.7 - 1e-9]

    def gaps(bs):
        return f"{min(b['observed_rate'] - b['mean_p'] for b in bs):+.3f} to {max(b['observed_rate'] - b['mean_p'] for b in bs):+.3f}"

    out.append(f"- **Workload: S-shaped.** From p 0.1 to 0.4 the observed rate is below p (gap {gaps(lo_b)}); "
               f"from 0.4 to 0.7 it is above p (gap {gaps(hi_b)}). So around p 0.4 the observed rate rises faster than p: "
               "the detector is underconfident near its decision point.")
    return out


def draw_reliability(rel: list[tuple[str, dict]]) -> str:
    """One static SVG: 2 x 2 small multiples, mean predicted p (x) against observed rate (y)."""
    pw, ph, ml, mt, gap = 230, 230, 46, 34, 40  # panel size, left / top margin, gap between panels
    W, H = ml + 2 * pw + gap + 16, mt + 2 * ph + gap + 84
    ink, ink2, grid, blue = "#191919", "#666666", "#e5e5e5", "#257de0"
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
         'font-family="system-ui, -apple-system, Segoe UI, sans-serif" font-size="11">',
         '<title>Reliability curves of the ghost detectors</title>',
         f'<rect width="{W}" height="{H}" fill="#ffffff"/>']
    for i, (sig, r) in enumerate(rel):
        x0 = ml + (i % 2) * (pw + gap)
        y0 = mt + (i // 2) * (ph + gap + 10)

        def X(v):
            return x0 + v * pw

        def Y(v):
            return y0 + (1 - v) * ph

        o.append(f'<text x="{x0}" y="{y0 - 10}" fill="{ink}" font-size="12" font-weight="600">'
                 f'{sig} (ECE {r["ece_reported"]:.3f}, {ece_kind_short(r)})</text>')
        for t in (0, 0.25, 0.5, 0.75, 1):
            o.append(f'<line x1="{X(0):.1f}" y1="{Y(t):.1f}" x2="{X(1):.1f}" y2="{Y(t):.1f}" stroke="{grid}" stroke-width="1"/>')
            o.append(f'<text x="{X(0) - 6:.1f}" y="{Y(t) + 4:.1f}" fill="{ink2}" text-anchor="end">{t:g}</text>')
            o.append(f'<text x="{X(t):.1f}" y="{Y(0) + 15:.1f}" fill="{ink2}" text-anchor="middle">{t:g}</text>')
        o.append(f'<line x1="{X(0):.1f}" y1="{Y(0):.1f}" x2="{X(1):.1f}" y2="{Y(1):.1f}" stroke="{ink2}" '
                 'stroke-width="1" stroke-dasharray="4 4"/>')
        pts = [(b["mean_p"], b["observed_rate"], b["n"]) for b in r["bins"] if b["n"]]
        o.append('<polyline fill="none" stroke="' + blue + '" stroke-width="2" stroke-linejoin="round" points="'
                 + " ".join(f"{X(a):.1f},{Y(c):.1f}" for a, c, _ in pts) + '"/>')
        for a, c, n in pts:
            if n >= SMALL_BIN:
                o.append(f'<circle cx="{X(a):.1f}" cy="{Y(c):.1f}" r="4" fill="{blue}" stroke="#ffffff" stroke-width="2"/>')
            else:  # few cases: hollow marker and its n, so the reader does not over-read it
                o.append(f'<circle cx="{X(a):.1f}" cy="{Y(c):.1f}" r="4" fill="#ffffff" stroke="{blue}" stroke-width="2"/>')
                o.append(f'<text x="{X(a) + 8:.1f}" y="{Y(c) + 4:.1f}" fill="{ink2}">n {n}</text>')
    o.append(f'<text x="{ml + pw + gap / 2:.1f}" y="{H - 28}" fill="{ink2}" text-anchor="middle">'
             'x: mean predicted p in the bin · y: observed positive rate · dashed line: perfect calibration</text>')
    o.append(f'<text x="{ml + pw + gap / 2:.1f}" y="{H - 12}" fill="{ink2}" text-anchor="middle">'
             f'Hollow points: bins with fewer than {SMALL_BIN} cases (n printed). Empty bins are left out.</text>')
    o.append("</svg>")
    return "\n".join(o) + "\n"


def topup_rows(d: dict) -> list[str]:
    """Compare maps on the same scoring tail within each registered visit."""
    visits = d["fresh"]["primary"]
    rows = [
        "## What changes after a labelled top-up?",
        "",
        "Each pair compares the original error map with a map fitted on the early "
        "20% of the later visit when enough labels exist. Both score the same held-out tail "
        "after reserving the initial 40% within that study. "
        "Lower is better for all three measures. The high range uses p ≥ 0.5. "
        "Its membership can change after refitting.",
        "",
        "| Error benchmark | Scoring cases | ECE before → after | High-range error before → after | Brier before → after |",
        "|---|---:|---:|---:|---:|",
    ]
    for name, n, maps, key in (
        ("BNCI visit 2 (internal benchmark)", d["topup"]["scoring_set"]["n"], d["topup"]["maps"], "U_20"),
        ("Iwane visit 2", visits["S2"]["n_R"], visits["S2"]["maps"], "U20"),
        ("Iwane visit 3", visits["S3"]["n_R"], visits["S3"]["maps"], "U20"),
    ):
        cells = [f"{f3(maps['M0'][metric])} → {f3(maps[key][metric])}"
                 for metric in ("ece", "hce", "brier")]
        rows.append(f"| {name} | {n} | " + " | ".join(cells) + " |")
    return rows + [
        "",
        "The [BNCI study](ghost-topup-curve-results.md) found overconfidence and then overshoot. "
        "The [fresh test](ghost-iwane-fresh-results.md) found a different starting point. "
        "The full high-range result did not replicate. A top-up needs a later check.",
        "",
    ]


def coverage_rows(d: dict) -> list[str]:
    """Mean raw set coverage and selective risk have different denominators."""
    rows = [
        "## Does a 90% prediction set include the true label?",
        "",
        "A set can contain both labels, one label or neither. Coverage counts sets "
        "that include the truth. Only a single label that passes the native veto is kept. "
        "The table averages people equally. Kept error uses only people with kept answers. "
        "The 90% target applies to overall coverage before the veto, even if nobody gets an answer.",
        "",
        "| Evaluation | Overall coverage | Positive coverage | People at ≥90% | Kept | Kept error (people) |",
        "|---|---:|---:|---:|---:|---:|",
    ]

    def add(name, overall, positive):
        stats = overall["person"]
        risk = stats["retained_risk"]
        kept_error = "—" if risk["mean"] is None else pct(risk["mean"])
        rows.append(
            f"| {name} | {pct(stats['coverage']['mean'])} | {pct(positive['person']['coverage']['mean'])} "
            f"| {overall['people_at_target']}/{stats['coverage']['contributors']} "
            f"| {pct(stats['retention']['mean'])} | {kept_error} ({risk['contributors']}) |"
        )

    for key, label in (
        ("ErrP visits", "Error, Iwane visit 2 → 3"),
        ("P300 runs", "P300, Study A later runs"),
        ("STEW, internal benchmark", "Task vs rest, STEW, new people (internal benchmark)"),
    ):
        split = d["sets"]["results"][key]["splits"]["primary"]["conformal"]
        add(label, split["all"], split["presence"])
    for key, label in (
        ("p300", "P300, Study N visit 2 and changed electrodes"),
        ("workload", "Difficult vs easy, MATB-II visit 2"),
    ):
        arm = d["visits"]["results"][key]["tables"]["conformal"]
        add(label, arm["all"]["visit2"], arm["presence"]["visit2"])
    return rows + [
        "",
        "The [three original streams](../../experiments/2026-12-21-ghost-conformal/README.md) "
        "use the original probability maps without the labelled top-up. The [additional visits]"
        "(../../experiments/2026-12-21-ghost-visit-coverage/README.md) use separate recordings and fits. "
        "Task difficulty and task versus rest have different labels. A high average can hide "
        "missed targets, especially for P300. These offline checks give no live guarantee. "
        "See [how to read the sets](ghost-conformal-application.md) and "
        "[confidence wording](../../docs/ghost-confidence.md).",
        "",
    ]


def render(d: dict) -> str:
    rows = signals(d)
    rel = reliability(d)
    dec = d["deciding"]
    s1 = dec["stage1_errors_bigP3BCI_H"]
    s1p = s1["primary_all_conditions"]
    s2 = dec["stage2_targets_ds006593"]
    s3 = dec["stage3_eye_bci"]

    L = []
    a = L.append
    a("---")
    a("title: Ghost calibration report (C7)")
    a("type: question")
    a("tags: [ghost-layer, calibration, ece, abstention, nulls, errp, p300, emg, workload]")
    a("sources: []")
    a(f"updated: {UPDATED}")
    a("---")
    a("")
    a("<!-- Generated by experiments/2026-12-20-ghost-calibration-report/build.py - do not edit by hand. -->")
    a("")
    a("# Ghost calibration report (card C7, P21-12)")
    a("")
    a("> **Generated by [build.py](../../experiments/2026-12-20-ghost-calibration-report/build.py). Do not edit by hand.** "
      "Run `.venv/Scripts/python.exe -I experiments/2026-12-20-ghost-calibration-report/build.py` to refresh it.")
    a("")
    a("This page puts the calibration numbers of every Phase 0 ghost signal in one place. "
      "It reads only the committed aggregate result files: "
      + ", ".join(link(p) for p in INPUTS.values()) + ". "
      "Each signal is one `StateEvent` state of [contract v1](../../src/fidetype/ghost/contract.py). "
      "Card list: [work split](ghost-layer-work-split.md).")
    a("")
    a("## Summary")
    a("")
    a("| Signal | Card | Data and licence | Primary split | AUC [95 % CI] | ECE | Abstain rate | Accuracy on kept cases | Null controls (AUC) | Verdict |")
    a("|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        if "pending" in r:
            a(f"| {r['signal']} | {r['card']} | — | — | — | — | — | — | — | {r['pending']} |")
            continue
        verdict = "**PASS**" if r["pass"] else "**FAIL**"
        if "pass_detail" in r:
            verdict += f" ({r['pass_detail']})"
        a(f"| {r['signal']} | [{r['card']}]({r['results']}) | {r['data']} | {r['split']} | "
          f"{f3(r['auc'])} {ci(r['auc_ci'])} | {f3(r['ece'])} | {pct(r['abstain'])} | "
          f"{f3(r['kept'])} ({r['kept_label']}) | {r['null_summary']} | {verdict} |")
    a("")
    a(f"**Deciding experiment (C6): what EEG adds over eyes + machine.** "
      f"Stage 1, machine errors ({s1['dataset']}, {s1['n_people']} people, {s1['n_errors']} errors): "
      f"C − B = {f4(s1p['contrasts']['C-B']['diff'])} {ci(s1p['contrasts']['C-B']['ci95'], f4)}, verdict {s1p['verdict']}. "
      f"Stage 2, target events ({s2['dataset']}, {s2['n_people_used']} of {s2['n_people_total']} people): "
      f"C − B = {f4(s2['contrasts']['C-B']['diff'])} {ci(s2['contrasts']['C-B']['ci95'], f4)}, verdict {s2['verdict']}; "
      f"EEG alone over the stimulus model (A + EEG − A) = {f4(s2['contrasts']['AE-A']['diff'])} {ci(s2['contrasts']['AE-A']['ci95'], f4)}. "
      f"Stage 3: {s3['status']}. Details: [deciding results](ghost-deciding-results.md).")
    a("")
    a("How to read the table:")
    a("")
    a("- **ECE** is the expected calibration error of the calibrated probability `p` (lower is better; 0 = perfect). "
      "Each experiment computes it in its own script.")
    a("- **Abstain rate** is the share of test cases where the detector sets `abstain = true`. "
      "**Accuracy on kept cases** is measured on the other cases only. "
      "For ErrP it is balanced accuracy. For P300 and EMG it is plain accuracy, and the classes are unbalanced, "
      "so compare it with the null rows below, not with 0.5.")
    a("- Non-commercial data give **internal benchmark** results only.")
    a("")

    L.extend(topup_rows(d))
    L.extend(coverage_rows(d))
    a("## Reliability curves")
    a("")
    a("Each detector's calibrated `p` on its primary test set is put in 10 equal-width bins. "
      "Each point is one bin: its mean predicted `p` against the observed positive rate. "
      "A point on the dashed line is perfectly calibrated. A point below the line means the detector is overconfident there. "
      "The bins are stored in each result file. "
      "They are a **post-hoc reporting addition** (written by "
      "[reliability.py](../../experiments/2026-12-20-ghost-calibration-report/reliability.py) from per-trial predictions kept outside the repo). "
      "It is not in any prereg and changes no other number.")
    a("")
    a(f"![Reliability curves of the four ghost detectors]({SVG_LINK})")
    a("")
    a("### What the curves show")
    a("")
    for line in curves_text(rel):
        a(line)
    a("")
    a("### Bins per signal")
    a("")
    for sig, r in rel:
        a(f"**{sig}** ({r['n']} test cases, {r['n_pos']} positive). "
          f"Reported ECE {f3(r['ece_reported'])} ({ece_kind_short(r)} ECE). "
          f"ECE of the pooled bins below: {f3(r['ece_pooled_from_bins'])}.")
        a("")
        a("| Bin of `p` | n | Mean predicted `p` | Observed rate | Gap (observed − predicted) |")
        a("|---|---|---|---|---|")
        for b in r["bins"]:
            if b["n"]:
                a(f"| {b['lo']:.1f}–{b['hi']:.1f} | {b['n']} | {f3(b['mean_p'])} | {f3(b['observed_rate'])} | "
                  f"{b['observed_rate'] - b['mean_p']:+.3f} |")
            else:
                a(f"| {b['lo']:.1f}–{b['hi']:.1f} | 0 | — | — | — |")
        a("")

    for r in rows:
        if "pending" in r:
            continue
        a(f"## {r['signal'].capitalize()} ({r['card']}, {r['detector']})")
        a("")
        a(f"Data: {r['data']}. Input: {link(r['input'])}. Results page: [{r['results']}]({r['results']}).")
        a("")
        a("| Condition | AUC [95 % CI] | ECE |")
        a("|---|---|---|")
        a(f"| **detector, {r['split']}** | **{f3(r['auc'])} {ci(r['auc_ci'])}** | {f3(r['ece'])} |")
        for name, auc, c, ece, beats in r["nulls"]:
            tag = {None: "", "n/a": " (not in the pass rule)", True: " (detector beats it)"}.get(beats, " (detector does NOT beat it)")
            a(f"| null: {name}{tag} | {f3(auc)} {ci(c)} | {'—' if ece is None else f3(ece)} |")
        a("")
        if r["signal"] == "error":
            a("| Split | AUC [95 % CI] | ECE | Abstain rate | Balanced accuracy on kept cases |")
            a("|---|---|---|---|---|")
            for name, s in [(r["split"], d["errp"]["splits"]["subject_specific"]["detector_xdawn_ts"])] + r["other_splits"]:
                a(f"| {name} | {f3(s['mean_auc'])} {ci(s['ci95'])} | {f3(s['ece'])} | {pct(s['abstain_rate'])} | "
                  f"{f3(s['balanced_accuracy_non_abstained'])} |")
            a("")
        if r["signal"] == "surprise":
            a("| Condition | AUC [95 % CI] | ECE | Abstain rate | Accuracy on kept cases |")
            a("|---|---|---|---|---|")
            for name, s in r["other_rows"] + [("null: shuffled labels", d["p300"]["within_subject"]["shuffled"])]:
                a(f"| {name} | {f3(s['auc']['mean'])} {ci(s['auc']['ci95'])} | {f3(s['ece']['mean'])} | "
                  f"{pct(s['abstain_rate']['mean'])} | {f3(s['selective_accuracy']['mean'])} |")
            a("")
            for k, mean, c in r["paired"]:
                a(f"- Paired AUC difference, {k}: {f4(mean)} {ci(c, f4)}.")
            a("")
        if r["signal"] == "confirm":
            x = r["emg_extra"]
            a(f"- At the 80 % detection threshold: detection {f3(x['det']['mean'])} {ci(x['det']['ci95'])}; "
              f"false-confirm rate on letter presses {f3(x['fcr_letter']['mean'])} {ci(x['fcr_letter']['ci95'])}, "
              f"on rest {f3(x['fcr_rest']['mean'])} {ci(x['fcr_rest']['ci95'])}, "
              f"on noise {f3(x['fcr_noise']['mean'])} {ci(x['fcr_noise']['ci95'])}.")
            a(f"- Real minus timing-shifted AUC (vs letters): {f4(x['diff']['mean'])} {ci(x['diff']['ci95'], f4)}. "
              f"Flat windows all abstain: {'yes' if x['flat'] else 'no'}.")
            a(f"- The abstain rate is {pct(r['abstain'])}: the detector keeps very few cases, "
              "so the accuracy on kept cases covers a small share of the data.")
            failed = [k for k, v in x["checks"].items() if not v]
            a(f"- Failed checks: {', '.join('`' + k + '`' for k in failed)}.")
            a("")
        if r["signal"] == "workload":
            x = r["workload_extra"]
            a(f"- EEG gain over the artefact-only model (A+E − A): {f4(x['delta']['value'])} {ci(x['delta']['ci95'], f4)}, "
              f"permutation p {x['p']:.2f}. Strict set (no forehead or temple channels): "
              f"{f4(x['delta_strict']['value'])} {ci(x['delta_strict']['ci95'], f4)}, p {x['p_strict']:.2f}.")
            a(f"- Verdict {x['verdict']['c5']} (the pre-registered rule needs p ≤ 0.05). Detector usable: "
              f"{'yes' if x['verdict']['detector_usable'] else 'no'}. The label is task vs rest (a workload proxy), "
              "and most of the signal is in eye and muscle features.")
            a("")

    a("## Gaps")
    a("")
    a("| Gap | Effect | Fix |")
    a("|---|---|---|")
    a("| ~~No per-bin reliability data in any result file~~ | **Closed 2026-12-20.** Reliability curves and per-bin tables are above | Done: post-hoc per-bin data added to the C2–C5 result files (see Reliability curves) |")
    if s3.get("status") == "pending":
        a(f"| Deciding experiment stage 3 pending | No result with two or more sessions per person | {s3['reason']} |")
    a("| ECE is computed separately in each experiment script | ECE values are comparable only roughly across signals | Use one shared ECE function when the experiments are rerun |")
    a("")
    a("Related: [ErrP results](ghost-errp-results.md) · [P300 results](ghost-p300-results.md) · "
      "[EMG confirm results](ghost-emg-confirm-results.md) · [workload results](ghost-workload-results.md) · "
      "[deciding results](ghost-deciding-results.md) · "
      "[work split](ghost-layer-work-split.md)")
    a("")
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="exit 1 if the page is out of date")
    args = ap.parse_args()
    d = load()
    outputs = {OUT: render(d), SVG: draw_reliability(reliability(d))}
    if args.check:
        stale = [p for p, t in outputs.items() if not (p.exists() and p.read_bytes() == t.encode("utf-8"))]
        print("up to date" if not stale else "out of date: " + ", ".join(str(p.relative_to(ROOT)) for p in stale))
        return 0 if not stale else 1
    for p, t in outputs.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(t.encode("utf-8"))
        print(f"wrote {p.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
