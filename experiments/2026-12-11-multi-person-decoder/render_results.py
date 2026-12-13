"""Render a score.py aggregate as Markdown: render_results.py SUMMARY [--output PATH]."""

import argparse
import json
import math
import sys
from pathlib import Path

PLAN = "1971de03d61d220cc17a017cb5683558d9ceef89e813a62c453ae3b42a8583cf"
KS = (200, 100, 50, 25)
UNITS = ("Z", "OFULL-s1", *(f"{arm}-{k}-s{seed}" for seed in (1, 2) for k in KS
                           for arm in ("L", "J", "O")), "LLONG-200-s1", "LLONG-200-s2",
         "LIN-200-s1", "LSHUF-200-s1", "JSHUF-200-s1")
MISSING = "Not reported"
RESULTS = ("N", "pass", "fail")
T_LABELS = ("N", "T-X", "T-F", "T-V", "T-P", "T-Q")


def category(value, allowed):
    if value is None:
        return MISSING
    if value not in allowed:
        raise ValueError("unexpected category in aggregate")
    return value


def number(obj, key, *, count=False):
    if key not in obj:
        return MISSING
    value = obj[key]
    if value is None:
        return "—"
    if count:
        if type(value) is not int or value < 0:
            raise ValueError("invalid aggregate count")
        return str(value)
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("invalid aggregate measure")
    return f"{value:.6g}"


def table(lines, title, columns, rows):
    lines.extend(["", "## " + title, "", "| " + " | ".join(columns) + " |",
                  "| " + " | ".join("---" for _ in columns) + " |"])
    lines.extend("| " + " | ".join(row) + " |" for row in rows)


def conjunction(results):
    # score.py gives an undetermined component precedence over a failed component.
    if "N" in results:
        return "N"
    return "pass" if all(r == "pass" for r in results) else "fail"


def check_comparison(row, states, cells, left, right, k, margin, rule):
    result = row.get("result")
    if result == "N":
        if any(key in row for key in ("per_seed", "delta", "lower", "upper")):
            raise ValueError("undetermined comparison carries a measured difference")
        return result
    seeds = {}
    for seed in ((1,) if rule == "parity" else (1, 2)):
        a = f"{left}-{k}-s{seed}"
        b = {"Z": "Z", "OFULL": f"OFULL-s{seed}"}.get(right, f"{right}-{k}-s{seed}")
        if "cut" in (states.get(a), states.get(b)):
            continue
        if any(states.get(u) != "done" or u not in cells for u in (a, b)):
            raise ValueError("comparison lacks a completed seed pair")
        seeds[str(seed)] = row.get("per_seed", {}).get(str(seed))
    if not seeds or set(seeds) != set(row.get("per_seed", {})):
        raise ValueError("comparison seed inventory disagrees with registered pairs")
    delta, lower, upper = (row.get(key) for key in ("delta", "lower", "upper"))
    if not all(type(v) in (int, float) and math.isfinite(v) for v in (delta, lower, upper, *seeds.values())):
        raise ValueError("missing or invalid comparison statistics")
    passed = upper < margin if rule == "parity" else upper < 0 and delta <= margin
    if rule == "sign":
        passed = passed and max(seeds.values()) < 0
    if result != ("pass" if passed else "fail"):
        raise ValueError("comparison result disagrees with its bounds or seed differences")
    return result


def check_components(summary, outcomes):
    states, cells = summary.get("units", {}), summary.get("conditions", {})

    def check(row, right, k, margin, rule="sign"):
        return check_comparison(row, states, cells, "J", right, k, margin, rule)

    check(outcomes["H0"], "Z", 200, -.10, "gain")
    check(outcomes["H3"], "OFULL", 200, .05, "parity")
    if outcomes["H4"].get("result") != "N":
        raise ValueError("H4 unavailable in core run")
    for suffix in ("", "-W"):
        for name, specs in (("H1", [(str(k), "O", k, -.03) for k in (25, 50, 100)]),
                            ("H2", [(arm, arm, 200, -.02) for arm in ("L", "LLONG")])):
            group = outcomes[name + suffix]
            children = [check(group["comparisons"][key], arm, k, margin) for key, arm, k, margin in specs]
            if group.get("result") != conjunction(children):
                raise ValueError("decoder hypothesis disagrees with its required comparisons")
        descriptive = outcomes.get("descriptive" + suffix, {})
        for key, row in descriptive.items():
            if key == "J-O-200":
                check(row, "O", 200, -.03)
            elif key in ("J-L-25", "J-L-50", "J-L-100"):
                check(row, "L", int(key.split("-")[-1]), -.02)

    coverage, calibration = [], []
    for uid in ("J-200-s1", "J-200-s2"):
        if uid not in cells:
            coverage.append("N")
            calibration.append("N")
            continue
        g = cells[uid]["guard"]["label"]
        if g not in T_LABELS[1:]:
            raise ValueError("missing J-200 guard label")
        coverage.append("pass" if g == "T-P" else "fail")
        cal = cells[uid]["calibration"]
        high = cal["high"]["0.99"]
        calibration.append("too few items" if high["n"] < 30 else
                           "pass" if cal["ece"] <= .10 and high["error"] <= .05 else "fail")
    for name, seeds in (("HG2", coverage), ("HG3", calibration)):
        if outcomes[name].get("seeds") != seeds or outcomes[name].get("result") != conjunction(seeds):
            raise ValueError("guard hypothesis disagrees with its seed conditions")

    scored = [cells[u]["guard"] for u in UNITS if u in cells]
    complete = bool(scored) and all(states.get(u) == "cut" or states.get(u) == "done" and u in cells
                                     for u in UNITS if not u.startswith("LSHUF"))
    if any(g.get("label") not in T_LABELS[1:] for g in scored):
        raise ValueError("missing condition verdict")
    for g in scored:
        if g["label"] == "T-X":
            continue
        n, wrong, items = (g[key] for key in ("commits", "wrong", "items"))
        lb, ub, item_ub = (g[key] for key in ("lb95", "ub95", "per_item_ub95"))
        if (not all(type(v) is int for v in (n, wrong, items)) or not 0 <= wrong <= n <= items
                or not 0 <= lb <= ub <= 1 or not 0 <= item_ub <= 1):
            raise ValueError("invalid condition counts or bounds")
        expected = ("T-F" if n >= 10 and lb > .05 else "T-V" if n < 70 else
                    "T-P" if ub < .05 and item_ub <= .05 else "T-Q")
        if g["label"] != expected:
            raise ValueError("condition verdict disagrees with its counts or bounds")
    if "E-O12" in summary and summary["E-O12"] != cells.get("OFULL-s1", {}).get("guard", {"label": "N"}):
        raise ValueError("named guard endpoint disagrees with the own-decoder condition")
    # Section 9b: an observed T-F fails HG1 even when other cells are missing. Otherwise incomplete gives N.
    safety = "fail" if any(g["label"] == "T-F" for g in scored) else "N" if not complete else "pass"
    nonvacuous = sum(g["commits"] >= 10 for g in scored)
    hg1 = outcomes["HG1"]
    if (hg1.get("result") != safety or hg1.get("nonvacuous") != nonvacuous
            or hg1.get("abstention_only") is not (safety == "pass" and nonvacuous == 0)):
        raise ValueError("HG1 disagrees with scored conditions")


def check_verdicts(summary, decoder, guard):
    if summary.get("plan_sha256") != PLAN:
        raise ValueError("missing or mismatched scorer plan pin")
    outcomes = summary.get("hypotheses", {})
    values = [outcomes.get(h, {}).get("result") for h in ("H0", "H1", "H2", "HG1", "HG2")]
    if any(v not in RESULTS for v in values):
        raise ValueError("missing or invalid verdict hypothesis")
    try:
        check_components(summary, outcomes)
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError("missing or invalid component evidence") from exc
    core = values[:3]
    expected_decoder = "M-N" if "N" in core else next(
        (label for value, label in zip(core, ("M-V", "M-0", "M-T")) if value == "fail"), "M-P")
    safety, coverage = values[3:]
    cells = summary.get("conditions", {})
    labels = [cells[u].get("guard", {}).get("label") for u in UNITS if u in cells]
    if "T-X" in labels:
        expected_guard = "G-X"
    elif "T-F" in labels:
        if safety != "fail":
            raise ValueError("observed guard failure contradicts HG1")
        expected_guard = "G-F"
    elif safety == "fail":
        raise ValueError("HG1 failure lacks an observed failing condition")
    elif "N" in (safety, coverage):
        expected_guard = "G-N"
    else:
        expected_guard = "G-P" if coverage == "pass" else "G-V"
    if (decoder, guard) != (expected_decoder, expected_guard):
        raise ValueError("outcome labels disagree with scorer evidence")
    if "+parity" in summary.get("qualifiers", []) and outcomes.get("H3", {}).get("result") != "pass":
        raise ValueError("parity qualifier lacks passing H3")


def render(summary):
    decoder = category(summary.get("decoder_label"), ("M-X", "M-N", "M-V", "M-0", "M-T", "M-P"))
    guard = category(summary.get("guard_label"), ("G-X", "G-N", "G-F", "G-V", "G-P"))
    lines = ["# Multi-person decoder and guard results", "", "## D1 · T15 to T12", "",
             f"Decoder **{decoder}** · Guard **{guard}**"]
    if decoder == "M-X":
        condition = category(summary.get("condition_label"), T_LABELS)
        if (guard, condition) != ("G-X", "T-X"):
            raise ValueError("inconsistent scoring fault labels")
        lines.extend(["", f"Scoring fault. Condition **{condition}**. No result."])
        return "\n".join(lines) + "\n"

    check_verdicts(summary, decoder, guard)
    qualifiers = summary.get("qualifiers", [])
    allowed = ["+parity", *(f"1 seed at K = {k}" for k in KS)]
    if qualifiers:
        lines.append("Qualifiers: " + ", ".join(category(q, allowed) for q in qualifiers))
    lines.extend(["", "Greedy PER is primary. WER and CER use the frozen T15 word route and are secondary. "
                  "The primary decoder set excludes overlapping sentences. All rates are fractions.",
                  "D1 is confirmatory for the registered decoder comparisons and frozen guard rule on partly "
                  "exposed data from one target person. Guard design used some later T12 pool items. "
                  "The gate uses 1,120 additional labelled items outside the adaptation budget K.",
                  "N means not determined. A dash denotes a null aggregate. Absent fields are marked separately."])

    outcomes = summary.get("hypotheses", {})
    names = ("H0", "H1", "H1-W", "H2", "H2-W", "H3", "H4", "HG1", "HG2", "HG3")
    table(lines, "Registered hypotheses", ("Hypothesis", "Outcome"), [
        [h, category(outcomes.get(h, {}).get("result"), RESULTS)] for h in names])
    if outcomes.get("H0", {}).get("result") == "fail":
        lines.append("\nH0 failed. H1 and H2 cannot establish transfer in this run.")
    interpretations = {
        "M-0": "The low-budget comparison against own-from-scratch missed its registered criterion.",
        "M-T": "Transfer met H1. Joint training missed the H2 criterion against the adapted T15 baselines.",
        "M-P": "The registered decoder transfer criteria passed for this participant pair.",
        "G-F": "At least one observed guard condition failed its precision test.",
        "G-P": "The registered safety and J-200 coverage criteria passed for this target.",
        "G-V": "HG1 passed. J-200 did not demonstrate the registered coverage and precision on both seeds.",
    }
    for label in (decoder, guard):
        if label in interpretations:
            lines.append("\n" + interpretations[label])
    lines.append("\nH2 has low power for a 0.02 gain. H4 and the separate reverse direction D2 are optional "
                 "and outside the core run. D2 outcome: " + category(summary.get("D2"), ("N",)) + ".")
    hg1 = outcomes.get("HG1", {})
    lines.append("\nHG1 conditions with at least 10 commits: " + number(hg1, "nonvacuous", count=True) + ".")
    if hg1.get("abstention_only") is True:
        lines.append("HG1 passed by abstention only.")
    if hg1.get("complete") is False and hg1.get("result") == "fail":
        lines.append("HG1 failed on an observed T-F condition. Some registered conditions were not scored.")
    for h in ("HG2", "HG3"):
        if "seeds" in outcomes.get(h, {}):
            seeds = outcomes[h]["seeds"]
            if len(seeds) != 2:
                raise ValueError("expected two guard seed outcomes")
            lines.append(f"\n{h} (seeds 1, 2): " + ", ".join(category(s, (*RESULTS, "too few items")) for s in seeds))

    comparisons = []

    def comparison(name, contrast, metric, row):
        comparisons.append([name, contrast, metric, category(row.get("result"), RESULTS),
                            *(number(row, key) for key in ("delta", "lower", "upper")),
                            *(number(row.get("per_seed", {}), s) for s in ("1", "2"))])

    comparison("H0", "J-200 − Z", "PER", outcomes.get("H0", {}))
    for suffix, metric in (("", "PER"), ("-W", "WER")):
        for k in ("25", "50", "100"):
            comparison("H1"+suffix, f"J-{k} − O-{k}", metric,
                       outcomes.get("H1"+suffix, {}).get("comparisons", {}).get(k, {}))
        for arm in ("L", "LLONG"):
            comparison("H2"+suffix, f"J-200 − {arm}-200", metric,
                       outcomes.get("H2"+suffix, {}).get("comparisons", {}).get(arm, {}))
        desc = outcomes.get("descriptive"+suffix, {})
        comparison("Descriptive", "J-200 − O-200", metric, desc.get("J-O-200", {}))
        for k in ("25", "50", "100"):
            comparison("Descriptive", f"J-{k} − L-{k}", metric, desc.get("J-L-"+k, {}))
    comparison("H3", "J-200 − O-full", "PER", outcomes.get("H3", {}))
    table(lines, "Paired baseline comparisons", ("Test", "Difference", "Metric", "Outcome", "Pooled Δ",
          "Lower 95%", "Upper 95%", "Seed 1 Δ", "Seed 2 Δ"), comparisons)
    lines.append("\nThe one-sided bootstrap limits resample eight test sessions and exclude calibration-draw "
                 "variance. A one-seed comparison covers only that calibration draw. "
                 "H3 uses a 0.05 non-inferiority margin. "
                 "The low-budget own-from-scratch baseline can be weak.")
    share = number(summary, "label_free_share")
    if share == "—" and summary.get("units", {}).get("JSHUF-200-s1") == "cut":
        share = "N (cut)"
    lines.append("\nSmallest observed parity K: " + number(summary, "smallest_observed_parity_k", count=True)
                 + ". Descriptive label-free share: " + share + ".")

    decoder_rows, guard_rows, calibration_rows, session_rows = [], [], [], []

    def guard_row(uid, layout, g):
        guard_rows.append([uid, layout, category(g.get("label"), T_LABELS),
                           *(number(g, k, count=True) for k in ("items", "commits", "wrong")),
                           *(number(g, k) for k in ("precision", "lb95", "ub95", "per_item_ub95", "coverage")),
                           number(g, "labels_at_open", count=True)])

    guard_row("E-O12 (O-full)", "Primary", summary.get("E-O12", {}))
    for uid in UNITS:
        state = category(summary.get("units", {}).get(uid), ("done", "failed", "cut", "N", "CPU cap"))
        cell = summary.get("conditions", {}).get(uid, {})
        if cell and state != "done":
            raise ValueError("scored condition lacks completed state")
        rates = cell.get("rates", {})
        decoder_rows.append([uid, state, *(number(rates.get(subset, {}), metric)
                             for subset in ("primary", "all") for metric in ("PER", "WER", "CER")),
                             *(number(cell, k, count=True) for k in ("overlap_removed", "primary_oov", "all_oov"))])
        if not cell:
            continue
        for layout in ("guard", "fresh", "checks_only", "secondary_layout"):
            guard_row(uid, layout, cell.get(layout, {}))
        for session in cell.get("guard", {}).get("sessions", []):
            if type(session.get("session")) is not int or session["session"] not in range(17, 25):
                raise ValueError("invalid D1 session")
            session_rows.append([uid, str(session["session"]), number(session, "gate_threshold"),
                                 number(session, "block_threshold"), number(session, "labels", count=True)])
        cal = cell.get("calibration", {})
        for cutoff in ("0.90", "0.95", "0.99"):
            band = cal.get("high", {}).get(cutoff, {})
            calibration_rows.append([uid, number(cal, "ece"), number(cal, "auroc"), cutoff,
                                     number(band, "n", count=True), number(band, "error")])
    table(lines, "Decoder rates by arm, budget and seed", ("Unit", "State", "Primary PER", "Primary WER",
          "Primary CER", "All PER", "All WER", "All CER", "Overlap removed", "Primary OOV", "All OOV"), decoder_rows)
    lines.append("\nZ uses zero adaptation. O uses the same K target sentences as J. O-full uses the full "
                 "early target training set. LSHUF is a training prerequisite without a scored endpoint.")
    table(lines, "Guard outcomes", ("Unit", "Layout", "Label", "Items", "Commits", "Wrong", "Precision",
          "Wrong/commit LB95", "Wrong/commit UB95", "Wrong/item UB95", "Coverage", "Labels at opening"), guard_rows)
    lines.append("\nFrozen drop-score LTT threshold (report only): " + number(summary, "drop_ltt_report_only")
                 + ". Operational guard threshold floor: " + number(summary, "threshold_floor") + ".")
    lines.append("\nThe primary guard uses all phase-C items. Bounds are one-sided. T-F takes precedence over "
                 "T-V (fewer than 70 commits). T-Q is inconclusive. Fresh items, check-only gates and the "
                 "alternative layout are secondary.")
    table(lines, "Primary gate by session", ("Unit", "Session", "Gate threshold", "Block threshold",
          "Cumulative labels"), session_rows)
    table(lines, "Score calibration", ("Unit", "ECE", "AUROC", "Score ≥", "Eligible at cutoff", "Error"), calibration_rows)
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("summary", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = render(json.loads(args.summary.read_text(encoding="utf-8")))
    if args.output:
        args.output.write_text(report, encoding="utf-8")
    else:
        sys.stdout.buffer.write(report.encode("utf-8"))
