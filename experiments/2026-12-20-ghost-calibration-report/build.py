"""Card C7 (P21-12): one calibration report for all Phase 0 ghost signals.

Reads ONLY the committed aggregate results of C2, C3, C4, C5 and C6 and writes
wiki/questions/ghost-calibration-report.md. No data, no model fitting.

Run from the repo root:

    .venv/Scripts/python.exe -I experiments/2026-12-20-ghost-calibration-report/build.py
    .venv/Scripts/python.exe -I experiments/2026-12-20-ghost-calibration-report/build.py --check

--check exits 1 if the page on disk differs from what the script would write.

Reliability curves: the inputs hold only summary calibration numbers (ECE and
Brier), no per-bin reliability data. So the script draws no curves and the
page lists that as a gap. If a later run adds per-bin data (a key named
"reliability" with "bins"), extend draw_reliability() to write SVGs to
wiki/questions/ghost-calibration-report/.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "wiki" / "questions" / "ghost-calibration-report.md"
UPDATED = "2026-12-20"  # fixed, so a rerun on the same inputs gives the same bytes

INPUTS = {
    "errp": "experiments/2026-12-19-ghost-errp/results/summary.json",
    "p300": "experiments/2026-12-19-ghost-p300/results/aggregate.json",
    "emg": "experiments/2026-12-19-ghost-emg-confirm/results/aggregate.json",
    "workload": "experiments/2026-12-20-ghost-workload/results/aggregate.json",
    "deciding": "experiments/2026-12-20-ghost-deciding/results/aggregate.json",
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


def has_reliability_bins(obj) -> bool:
    if isinstance(obj, dict):
        if "reliability" in obj or "bins" in obj:
            return True
        return any(has_reliability_bins(v) for v in obj.values())
    if isinstance(obj, list):
        return any(has_reliability_bins(v) for v in obj)
    return False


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


def draw_reliability(d: dict) -> list[str]:
    """Write reliability SVGs if per-bin data exist. Returns the written paths (none today)."""
    if not any(has_reliability_bins(v) for v in d.values()):
        return []
    raise SystemExit("Per-bin reliability data found: extend draw_reliability() before building.")


def render(d: dict) -> str:
    rows = signals(d)
    svgs = draw_reliability(d)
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

    a("## Reliability curves")
    a("")
    if svgs:
        for s in svgs:
            a(f"![reliability]({s})")
    else:
        a("Not available. The committed result files hold only summary calibration numbers (ECE, and Brier score for ErrP). "
          "They hold no per-bin reliability data (mean predicted `p` against observed rate per bin). "
          "So this page cannot draw reliability curves. Only ECE is reported.")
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
    a("| No per-bin reliability data in any result file | No reliability curves; only ECE | Add per-bin counts (mean `p`, observed rate, n per bin) to the C2–C4 aggregate outputs, then extend `draw_reliability()` |")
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
    text = render(load())
    if args.check:
        same = OUT.exists() and OUT.read_bytes() == text.encode("utf-8")
        print("up to date" if same else f"out of date: {OUT.relative_to(ROOT)}")
        return 0 if same else 1
    OUT.write_bytes(text.encode("utf-8"))
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
