"""Recheck final offer decisions on the calibration split and each named null batch."""
from __future__ import annotations

from dataclasses import replace

import numpy as np

from .dropin import _group_split, _run_controls, offer_control
from .offer_provider import LocalRanker, OfferRanking, offer_choices


def check_evidence(guard, provider, report):
    """Validate operator-supplied measurements against the loaded guard and its saved controls."""
    sh = guard.sheet
    if not sh or report.get("guard") != guard.guard_id or report.get("provider") != provider.identity:
        raise ValueError("offer evidence needs this guard and provider revision")
    controls = sh.controls
    names = {c.name for c in controls}
    if "uniform" not in names or len(names) < 2 or any(not c.passed or not c.n for c in controls):
        raise ValueError("missing or failed decoder null controls")
    rows = report.get("nulls")
    if not isinstance(rows, dict) or set(rows) != names:
        raise ValueError("null batches differ from the loaded guard")
    measured = []
    activity = report.get("null_ranking", {})
    if not isinstance(activity, dict) or set(activity) != names:
        raise ValueError("missing provider counts for a null batch")
    for c in controls:
        row = rows[c.name]
        if (not isinstance(row, list) or len(row) != 3 or any(type(x) is not int for x in row)
                or row[:2] != [c.n, c.n_commit] or not 0 <= row[2] <= c.n - c.n_commit):
            raise ValueError("null counts differ from the loaded guard")
        measured.append(replace(c, n_offer=row[2]))
        stats = activity[c.name]
        if not isinstance(stats, dict) or any(type(stats.get(k)) is not int for k in (
                "eligible", "invoked", "ranked", "fallback")):
            raise ValueError("invalid provider counts for a null batch")
        if (not 0 <= stats["ranked"] <= stats["eligible"] <= row[2] or stats["invoked"] != stats["eligible"]
                or stats["fallback"] != stats["eligible"] - stats["ranked"]):
            raise ValueError("unverified provider calls on a null batch")
    counts = report.get("real", {})
    if not isinstance(counts, dict):
        raise ValueError("incomplete real offer counts")
    values = [counts.get(k) for k in ("n", "commits", "offers", "eligible", "invoked", "ranked")]
    if any(type(v) is not int for v in values):
        raise ValueError("incomplete real offer counts")
    n, commits, offers, eligible, invoked, ranked = values
    if (n != sh.n_ltt or commits != sh.ltt_commits or not 0 < ranked <= eligible <= offers <= n - commits
            or invoked != eligible
            or not offer_control(n, offers, measured, rate=sh.null_max_commit_rate)["passed"]
            or report.get("commit_checked") is not True):
        raise ValueError("real offer or commit preservation evidence is missing")


def measure(guard, provider, inputs, *, null_inputs=None, groups=None, commit_probe=None, allow_hosted=False,
            truths=None):
    """Use original calibration inputs in their original order. Hosted measurements need separate consent."""
    if type(provider) is not LocalRanker and allow_hosted is not True:
        raise ValueError("hosted or custom calibration providers require explicit authorization")
    sh = guard.sheet
    if sh is None or len(inputs) != sh.n_items or (truths is not None and len(truths) != len(inputs)):
        raise ValueError("expected the complete calibration inputs")
    rng = np.random.default_rng(sh.seed)
    order = rng.permutation(len(inputs))
    split = guard.config.recipe.get("split", {})
    if split.get("group_aware"):
        if groups is None or len(groups) != len(inputs):
            raise ValueError("expected the original calibration groups")
        order, nf, npol, _ = _group_split(order, groups, sh.seed)
        if (nf, npol) != (sh.n_fit, sh.n_policy):
            raise ValueError("group split differs from calibration")
    ranking = OfferRanking(provider, {"guard": guard.guard_id, "provider": provider.identity})
    ranking.grant(provider_identity=provider.identity, check_free=True, allow_disclosure=allow_hosted)
    ranking.guard = guard  # Measurement only, with the caller's calibration-data grant.
    counts = dict(n=0, commits=0, offers=0, eligible=0, invoked=0, ranked=0)
    null_observations = []
    counting_nulls = False
    labels = dict(n=0, covered=0, original_first=0, displayed_first=0, original_rank_sum=0, displayed_rank_sum=0)

    class Paired:
        _codec = guard._codec

        def _decide_quiet(self, x, input_scale=None, truth=None):
            result = guard._decide_quiet(x, input_scale)
            event = result.event
            req = ranking.begin(event, guard, seq=counts["n"])
            shown = event
            counts["n"] += 1
            counts["commits"] += int(result.action == "commit")
            counts["offers"] += int(result.action == "offer")
            eligible = bool(offer_choices(event))
            counts["eligible"] += int(eligible)
            if req is not None:
                req.done.wait(max(0, req.deadline - ranking.clock()))
                shown = ranking.finish(req, event, force=True)
                counts["ranked"] += int("offer_display_order" in shown)
                counts["invoked"] += int(req.invoked)
                if {k: v for k, v in shown.items() if k != "offer_display_order"} != event:
                    raise ValueError("ranking changed the baseline decision")
            if counting_nulls:
                null_observations.append((eligible, req is not None and req.invoked, "offer_display_order" in shown))
            if truth is not None and event["action"] == "OFFER":
                choices = event.get("shown", [])
                labels["n"] += 1
                if truth in choices:
                    labels["covered"] += 1
                    original = choices.index(truth)
                    position = shown.get("offer_display_order", list(range(len(choices)))).index(original)
                    labels["original_first"] += int(original == 0)
                    labels["displayed_first"] += int(position == 0)
                    labels["original_rank_sum"] += original + 1
                    labels["displayed_rank_sum"] += position + 1
            return result

    paired = Paired()
    for i in order[sh.n_fit + sh.n_policy:]:
        paired._decide_quiet(inputs[int(i)], truth=None if truths is None else truths[int(i)])
    real = counts.copy()
    checked = bool(real["commits"])
    if not checked and commit_probe is not None:
        checked = paired._decide_quiet(commit_probe).action == "commit"
    n_trials = next(c.n for c in sh.controls if c.name == "uniform")
    counting_nulls = True
    controls = _run_controls(paired, inputs, sh.input_kind, rng, n_trials, sh.null_max_commit_rate, null_inputs)
    observations = iter(null_observations)
    per_control = {}
    for control in controls:
        rows = [next(observations) for _ in range(control.n)]
        eligible, invoked, ranked = map(sum, zip(*rows))
        per_control[control.name] = dict(eligible=eligible, invoked=invoked, ranked=ranked, fallback=eligible-ranked)
    report = dict(guard=guard.guard_id, provider=provider.identity, real=real, commit_checked=checked,
                  null_ranking=per_control,
                  nulls={c.name: [c.n, c.n_commit, c.n_offer] for c in controls},
                  offer_control=offer_control(real["n"], real["offers"], controls, rate=sh.null_max_commit_rate))
    if truths is not None:
        report["labelled_offers"] = labels
    return report
