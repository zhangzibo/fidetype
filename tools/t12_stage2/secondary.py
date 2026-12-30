"""Private descriptive supplement to outcome.evaluate for already completed T12 days.

Pass the same evidence (or the evaluate_with_screen arguments). Only complete
runs in the audited prefix get summaries. The caller still authenticates the
clock, stops, roster, ledger anchors and decoder outputs, including unseen
challenger counts. A ledger alone cannot verify the hypotheses. No admission.

Match E2 and the T15 reporting conventions at 5514397 (analyze.py, item_reports).
Both typing rates are simulations. The SDK status under an assumed block LTT
is descriptive only and does not establish a live safety guarantee.
"""
from collections import Counter
from copy import deepcopy
import json
import math

from fidetype.benchmark.safe_wpm import safe_wpm
from fidetype.utils.binomial import clopper_pearson

if __package__:
    from . import analysis, audit, outcome, stage2 as s
else:
    import analysis
    import audit
    import outcome
    import stage2 as s


_COUNTS = ("w_ed", "w_n", "ph_ed", "ph_n")
_REASONS = ("non-finite fit", "refused by card rule", "refused by ipw rule",
            "null controls failed", "worse than champion", "block wrong among commits")


def _check(e, k):
    # One word at most per nonempty phoneme segment, separated by a
    # boundary symbol. N words require at least 2*N-1 CTC frames.
    bins = e["n_bins"]
    s.require(type(bins) is int and bins >= 32, "invalid timing evidence")
    frames = (bins - 32) // 4 + 1
    max_words = (frames + 1) // 2
    top, offered = e["top1"], e["offered"]
    # E2 guard_out prepends the normalized choice to distinct n-best
    # texts. Withholding clears the choice but need not clear the n-best.
    s.require(type(top) is str and type(offered) in (tuple, list) and len(offered) <= k
              and all(type(t) is str and t and t == " ".join(t.split()) and len(t.split()) <= max_words
                      for t in offered)
              and len(set(offered)) == len(offered) and (not top or bool(offered) and offered[0] == top),
              "invalid guard candidates")
    action, score, risk = e["guard_action"], e["score"], e["risk"]
    s.require(type(action) is str and type(score) is type(risk) is float and 0 <= risk <= 1
              and ((action == "commit" and top and 0 <= score <= 1)
                   or (action in ("offer", "withhold") and score == -math.inf
                       and (action != "withhold" or not top))), "invalid guard output")
    if e["phase"] != "C":
        return
    if "learning" in e:
        view = e["learning"]
        s.require(type(view) is dict and view.keys() == set(_COUNTS)
                  and (e["shown"] != "ch" or all(view[f] == e.get(f) for f in _COUNTS)),
                  "invalid challenger counts")
    for row in (e, e["learning"]) if "learning" in e else (e,):
        s.require(all(type(row.get(f)) is int and row[f] >= 0 for f in _COUNTS)
                  and row["w_n"] == e["w_n"] and row["ph_n"] == e["ph_n"]
                  and row["w_ed"] <= max(row["w_n"], max_words)
                  and row["ph_ed"] <= audit._max_edits(e["n_bins"], e["ph_n"]),
                  "invalid phase C edits")


def _pool(rows):
    totals = {f: sum(r[f] for r in rows) for f in _COUNTS}
    return dict(totals, wer=totals["w_ed"] / totals["w_n"] if rows else None,
                per=totals["ph_ed"] / totals["ph_n"] if rows else None)


def _cost(e, seconds):
    """Add feedback costs to neural seconds, credit only correct final words."""
    source, offered = e["source"], e["offered"]
    if e["action"] == "commit":
        seconds += .5 + .3 * len(e["top1"].split())
        if source == "correction":
            seconds += 2. + (2 * 60 / 152) * len(e["truth"])
    elif source == "accept":
        seconds += .5 * (offered.index(e["label"]) + 1) + 1.
    else:
        seconds += .5 * len(offered)
        if source == "retype":
            seconds += len(e["truth"]) * 60 / 20
    ok = source in ("kept", "correction", "accept", "retype")
    return seconds, e["w_n"] if ok else 0


def _window(days, loop):
    rows = [e for day in days for e in day.events[69:]]
    learning = [e["learning"] for e in rows if "learning" in e]
    times = [e["n_bins"] * .02 for e in rows]
    commits = [e["action"] == "commit" for e in rows]
    # Only point values are reported by T15, so omit the unused bootstrap.
    sw = safe_wpm(commits, [c and not e["true_loss"] for e, c in zip(rows, commits)],
                  [e["w_n"] for e in rows], [len(e["truth"]) for e in rows], times,
                  guarantee=dict(method="ltt", alpha=loop["alpha"], delta=loop["delta"]),
                  metric_version="0.2", timing="simulated, 20 ms per bin")
    costs = [_cost(e, t) for e, t in zip(rows, times)]
    words = sum(w for _, w in costs)
    seconds = sum(t for t, _ in costs)
    return dict(n_items=len(rows), commits=sum(commits), live=_pool(rows),
                learning_view=dict(_pool(learning), items=len(learning),
                                   sessions=sum("learning" in d.events[69] for d in days)),
                ewpm=dict(status="exploratory", words=words, seconds=seconds, value=60 * words / seconds),
                safe_wpm_v0_2=dict(status="descriptive only, assumed block LTT", safe_status=sw["status"],
                                   value=sw["value"], unguarded_wpm=sw["unguarded_wpm"]))


def _add(days, run, loop):
    labels, reasons = Counter(), Counter()
    broken = exceeded = 0
    for day, session in zip(days, run["per_session"], strict=True):
        for e in day.events:
            _check(e, loop["offer_k"])
            labels[f"{e['phase']}:{e['source']}"] += 1
        broken += day.nightly_broken is True
        for proposal in day.selection["proposals"]:
            for reason in proposal.reasons:
                category = next((k for k in _REASONS if reason == k or reason.startswith(k + " ")), None)
                s.require(category is not None, "unknown refusal reason")
                reasons[category] += 1
        rows = day.events[69:]
        wrong = sum(int(e["true_loss"]) for e in rows)
        exceeded += wrong / len(rows) > loop["alpha"]
        session.update(commits=sum(e["action"] == "commit" for e in rows), wrong=wrong,
                       silent=sum(int(e["silent"]) for e in rows),
                       ph_ed=sum(e["ph_ed"] for e in rows), ph_n=sum(e["ph_n"] for e in rows))

    risk = run["p2b"]
    n, silent = risk["items"], risk["silent_errors"]
    primary = [d for d, row in zip(days, run["per_session"]) if row["si"] in analysis.PRIMARY]
    run["secondary"] = dict(
        labels_by_phase_source=dict(sorted(labels.items())), refusal_reasons=dict(reasons),
        n_accepted_recalibration=run["n_accepted"] - run["n_accepted_decoder"],
        n_broken_fits=broken + reasons["non-finite fit"],
        sessions_true_rate_above_alpha=exceeded,
        observed_rate=risk["observed_wrong"] / n, gap_true_minus_observed=silent / n,
        silent_rate_cp95=clopper_pearson(silent, n, .95),
        all=_window(days, loop), last_third=_window(primary, loop))


def evaluate(runs, **evidence):
    """Return the existing table with per-session counts and runs[name]['secondary']."""
    screen = "receipt" in evidence or "s7_session" in evidence
    gate = outcome.evaluate_with_screen if screen else outcome.evaluate
    try:
        snapshot = {name: deepcopy(tuple(days)) for name, days in runs.items()}
        report = gate(snapshot, **evidence)
        loop = json.loads(evidence["config"])["loop"]
        for name, run in report["runs"].items():
            _add(snapshot[name], run, loop)
        return report
    except (AttributeError, IndexError, KeyError, OverflowError, TypeError):
        raise ValueError("incomplete secondary evidence") from None
