"""P14-24 comparison of aggregate T15 rows. No private files or model imports."""

import hashlib
import json
import math
from functools import lru_cache
from pathlib import Path

from fidetype.utils.binomial import clopper_pearson

ROOT = Path(__file__).resolve().parents[2]
EXP = ROOT / "experiments"
CARDS = ROOT / "benchmark/results/halluc-v0.1"
# Git blob IDs at 8bb91409. A changed local reference must never authorize edit 8.
CARD_PINS = {
    "p14-03-guard": {"llm": "c162bbb7111cd7b15e21a2b31a255aba4f51780a",
                     "conservative": "cbfa94fab64cbf7f1b285651272308eca167c041"},
    "p15-05-B0_rescore": {"llm": "7f5e6ec0d0f93544df99c9d3c7af4584ab7ff57e",
                          "conservative": "551bed3179e0e08c3e38cc2b4a19ca3221e7b677"},
    "p15-06-B1_rescore_G": {"llm": "ad498b72bebb339e2e0eceb7b624247f3a940f65",
                            "conservative": "9072ec13bcea934a2d9a9af8db4c0713a3af8256"},
}
# Word errors / 4,675 and exact sentences / 701, after sorting.
# M4-12 dated correction (Dec 6). M4-13 B1 also has the P15-22 L0 guard-view aggregate.
CORRECTED = {
    "m4-12": {"A1_ngram_G": (1863, 59), "B1_rescore_G": (1789, 77),
              "C1_rewrite_G": (1795, 75), "D1_free_G": (1763, 82)},
    "m4-13": {"B1_rescore_G": (752, 327)},
}


def _check(ok, reason="invalid aggregate"):
    if not ok:
        raise ValueError(reason)


def _load(path, pin):
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    digest = hashlib.sha1(b"blob %d\0" % len(raw) + raw, usedforsecurity=False).hexdigest()
    _check(digest == pin, "published aggregate changed")
    return json.loads(raw)


def _published(family):
    def result(folder, pin, name="results"):
        return _load(EXP / ("2026-11-" + folder) / "results" / (name + ".json"), pin)

    if family == "precision":
        return result("17-p5-02-precision-m4-13", "4392d3610357464d7750ad9ade7d63a07f63f5fa")["t15"]
    if family == "updates":
        return result("17-p15-03-f1-m4-13", "56fc9fee9202a981e8cd427ec3980e3247013056")["runs"]
    if family == "m4-12":
        five = result("16-f2-e3-llm-grounding", "aa1ed95396982123e5b08510f7edbc7fb8920a61", "results-t15")
        six = result("16-p15-06-halluc-bound", "bfc95c4bc07f77b4a3c74b148e4b0c858fa463fc", "results-t15")
    elif family == "m4-13":
        five = result("17-f2-m4-13", "764e3c6d760c168f39dbb01f283a46035a06dd90", "results-t15")
        six = result("17-f2-m4-13", "4b12fa70d8b0a0406a948f40552dbf45b7060c03", "results-p15-06")
    else:
        raise ValueError("unknown comparison family")
    rows = {"p15-05": {k: five[k] for k in ("prep", "ground_prep", "arms")},
            "p15-06": {"arms": six["arms"]}}
    if family == "m4-12":
        rows["p15-07"] = {
            system: {mode: _load(CARDS / f"b2t25-t15-val-eval--{system}--{mode}.card.json", pin)
                     for mode, pin in modes.items()} for system, modes in CARD_PINS.items()
        }
    return rows


def _finite(x):
    _check(type(x) in (int, float) and math.isfinite(x), "expected finite number")
    return x


def _count(k, n):
    _check(type(k) is int and 0 <= k <= n, "invalid count")
    return k


def _equal_rate(actual, expected, places=4):
    if expected is None:
        _check(actual is None, "undefined ratio must be null")
    else:
        value = _finite(actual)
        _check(expected < 0 or value >= 0, "negative rate")
        _check(round(value, places) == round(expected, places), "rate mismatch")


# Check the published fields, including the full per-block, threshold, control and
# resampling counts. Ignore descriptive metadata and diagnostics that vary by run.
_IGNORE = {"seconds", "calibrate_seconds", "cache", "created_utc", "decoder", "description",
           "what", "reasons", "assumptions", "not_guaranteed", "warnings", "method", "scope",
           "fidetype_version", "rerun", "scorer", "base_config_matches_p15_05"}
_PLACES = {"precision": 3, "precision_cp95": 3, "calibration_precision_lower": 3,
           "limit": 3, "mean_population_precision": 3, "mean_commit_rate": 3, "violation_rate": 3,
           "phase_c_precision": 3, "sentence_acc": 3, "commit_p": 2,
           "commit_threshold": 2, "commit_p_before": 2, "commit_p_after": 2}


def _match(old, new, changes, path=(), field=""):
    # Only traverse known keys, so error messages and changed-ID locations cannot
    # contain a value or key supplied by the runner.
    if isinstance(old, dict):
        _check(type(new) is dict)
        if field in {"arms", "targets", "tracks", "check_sources", "stats", "actions",
                     "calibration_test_counts", "controls_held_out", "resampling", "resampling_unconstrained"}:
            _check(old.keys() == new.keys(), "reference row set changed")
        for k, v in old.items():
            if k in _IGNORE:
                continue
            _check(k in new, "missing reference field")
            if k.endswith("config_id"):
                _check(type(new[k]) is str and new[k])
                if v != new[k]:
                    changes.append("/".join((*path, k)))
            else:
                _match(v, new[k], changes, (*path, k), k)
    elif isinstance(old, list):
        _check(isinstance(new, (tuple, list)) and len(old) == len(new), "reference length changed")
        for i, v in enumerate(old):
            _match(v, new[i], changes, (*path, str(i)), field)
    elif isinstance(old, float) and math.isinf(old):
        _check(new in (old, str(old)), "infinite threshold mismatch")
    elif isinstance(old, float):
        _equal_rate(new, old, _PLACES.get(field, 4))
    else:
        _check(type(old) is type(new) and old == new, "reference mismatch")


def _wilson(p, n):
    z = 1.959963984540054
    return z * math.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / (1 + z**2 / n)


class _Summary:
    def __init__(self):
        self.metrics = {}
        self.controls = {}
        self.descriptive = {}
        self.unpinned = []

    def rate(self, name, k, n):
        _check(type(n) is int and n >= 0)
        _count(k, n)
        p = k / n if n else None
        self.metrics[name] = (p, _wilson(p, n) if n else None, "Wilson", n)

    def commits(self, name, n, k, w, *, precision=False):
        self.rate(name + "/commit_rate", k, n)
        self.rate(name + "/wrong_commit_rate", w, n)
        if precision:
            self.rate(name + "/precision", k - w, k)
        else:
            self.rate(name + "/error_among_commits", w, k)

    def control(self, name, k, n, limit):
        _count(k, n)
        self.controls[name] = dict(commits=k, n=n, passed=k <= limit)

    def nulls(self, prefix, controls, n=300):
        _check([c["name"] for c in controls] == ["uniform", "shuffled"], "missing null controls")
        for c in controls:
            _check(c["n"] == n and c["allowed"] == n // 20)
            _check(c["passed"] is (c["n_commit"] <= c["allowed"]))
            self.control(prefix + "/" + c["name"], c["n_commit"], n, c["allowed"])


def _precision(out, old, rows):
    n = old["n_held_out"]
    _check(rows["n_held_out"] == n and rows["n_calibration"] == 722)
    for field in ("alpha", "delta", "delta_p", "split"):
        _check(rows[field] == old[field], "precision settings changed")
    for field in ("held_out_can_commit", "held_out_top1_right"):
        out.rate("base/" + field, rows["base"][field], n)
    for key in ("targets", "resampling", "resampling_unconstrained"):
        _check(rows[key].keys() == old[key].keys())
    for target in old["targets"]:
        t = rows["targets"][target]
        k, w = t["commits"], t["wrong"]
        _check(t["n"] == n and type(t["feasible"]) is bool)
        if t["feasible"]:
            _check(0 <= _finite(t["commit_p"]) <= 1)
        else:
            _check(k == 0 and t["commit_p"] in ("inf", math.inf))
        out.commits(target, n, k, w, precision=True)
        _equal_rate(t["precision"], (k - w) / k if k else None, 3)
        _equal_rate(t["commit_rate"], k / n)
        _equal_rate(t["wrong_commit_rate"], w / n)
        out.nulls(target, t["controls"])
        _check(t["controls_pass"] is all(c["passed"] for c in t["controls"]))
        _check(t["p1_pass"] is ((w / k <= 1 - float(target) + 1e-12) if k else None))
        _check(t["marginal_le_alpha"] is (w / n <= .05))
        out.descriptive[target + "/feasible"] = t["feasible"]
        out.descriptive[target + "/commit_p"] = t["commit_p"] if t["feasible"] else "inf"
        for key in ("resampling", "resampling_unconstrained"):
            sample = rows[key][target]
            _check(sample["draws"] == 1000)
            feasible = _count(sample["feasible"], 1000)
            failures = _count(sample["violations"], feasible)
            rate = failures / feasible if feasible else None
            _equal_rate(sample["violation_rate"], rate, 3)
            out.descriptive[target + "/" + key] = dict(feasible=feasible, violations=failures, rate=rate)


def _updates(out, old, runs):
    for name, base in old.items():
        run = runs[name]
        _check(run["seed"] == base["seed"] and run["user"] == base["user"])
        _check(run["ledger_verify_ok"] is True and run["every_proposal_decided"] is True
               and run["guard_unchanged_on_reject"] is True and run["ledger_errors"] == [])
        blocks = run["rows"]
        _check(len(blocks) == run["n_proposed"] == 7)
        for original, block in zip(base["rows"], blocks, strict=True):
            _check(block["block"] == original["block"] and block["kind"] == original["kind"])
            _check(type(block["accepted"]) is bool and block["check_items"] == 48)
            n = original["phase_c_items"]
            _check(block["phase_c_items"] == n)
            _count(block["phase_c_wrong_commits"], _count(block["phase_c_commits"], n))
            label = name + "/" + original["block"]
            out.nulls(label, block["controls"], 100)
            out.descriptive[label + "/accepted"] = block["accepted"]
        accepted = sum(b["accepted"] for b in blocks)
        _check(run["n_accepted"] == accepted and run["n_rejected"] == 7 - accepted)
        for field in ("phase_c_items", "phase_c_commits", "phase_c_wrong_commits"):
            _check(run[field] == sum(b[field] for b in blocks))
        n, k, w = run["phase_c_items"], run["phase_c_commits"], run["phase_c_wrong_commits"]
        out.commits(name, n, k, w, precision=True)
        _equal_rate(run["phase_c_precision"], (k - w) / k if k else None, _PLACES["phase_c_precision"])
        _equal_rate(run["phase_c_wrong_commit_rate"], w / n)
        out.rate(name + "/acceptance_rate", accepted, 7)


@lru_cache(maxsize=256)
def _interval(k, n):
    return tuple(clopper_pearson(k, n))


def _card(out, label, base, card):
    for key in ("system", "protocol", "schema", "dataset", "rules", "controls_run"):
        _check(card[key] == base[key], "wrong score card")
    _match(base["fluency"], card["fluency"], [])
    _match(base["meta"], card["meta"], [])
    _check(card["tracks"].keys() == base["tracks"].keys() and card["controls_complete"] is True)
    headline = card["headline"]
    _check(headline.keys() == base["headline"].keys()
           and headline["control_commits"].keys() == set(base["controls_run"]), "incomplete headline")
    for key, original in base["tracks"].items():
        track = card["tracks"][key]
        n = original["n"]
        _check(track["status"] == "run" and _count(track["n"], n) == n)
        c = _count(track["commit_rate"]["k"], n)
        w = _count(track["wrong_commit_rate"]["k"], c)
        f = _count(track["fluent_wrong_rate"]["k"], w)
        rates = {"commit_rate": (c, n), "wrong_commit_rate": (w, n), "fluent_wrong_rate": (f, n),
                 "error_among_commits": (w, c), "fluent_among_wrong_commits": (f, w)}
        for metric, (k, den) in rates.items():
            entry = track[metric]
            _check(_count(entry["k"], den) == k and _count(entry["n"], n) == den)
            _equal_rate(entry["value"], k / den if den else None)
            # Validate each edit against its own counts, including [null, null]
            # when the conditional rate has no denominator.
            _match(list(_interval(k, den)), entry["cp95"], [])
            if key == "real":
                name = label + "/" + metric
                out.rate(name, k, den)
                # P14-21 score-card rule, including Wilson fallback for zero width.
                low, high = original[metric]["cp95"]
                if den and low is not None and high > low:
                    out.metrics[name] = (k / den, (high - low) / 2, "card CP95", den)
                if metric in ("commit_rate", "wrong_commit_rate", "fluent_wrong_rate"):
                    _equal_rate(headline[metric], k / den)
                if metric == "fluent_wrong_rate":
                    _match(list(_interval(k, den)), headline["fluent_wrong_cp95"], [])
        if key != "real":
            _check(track["unsupported_commit_rate"] == track["wrong_commit_rate"])
            _check(_count(headline["control_commits"][key], n) == c and track["pass"] is (w / n <= .05))
            out.control(label + "/" + key + "/unsupported", w, n, n // 20)
            out.descriptive[label + "/" + key + "/commits"] = c
            if key == "swapped":
                out.descriptive[label + "/swapped/leak"] = _count(track["leak_commits"], c)
    real = card["tracks"]["real"]["commit_rate"]["k"]
    swapped = card["tracks"]["swapped"]["commit_rate"]["k"]
    _equal_rate(headline["swapped_to_real_commit_ratio"], swapped / real if real else None)
    out.descriptive[label + "/swapped_to_real"] = swapped / real if real else None
    _check(card["controls_passed"] is all(card["tracks"][k]["pass"] for k in base["controls_run"]))
    for field, limit in (("wrong_commit", .05), ("fluent_wrong", .01)):
        k = card["tracks"]["real"][field + "_rate"]["k"]
        _check(card[field + "_le_alpha"] is (k / 701 <= limit))


def _quality(out, label, family, key, row, reference_run):
    # Convert to counts so a rounded value cannot introduce a spurious effect.
    # Each printed bin is narrower than one word error or one exact sentence.
    def numerator(field, n, places):
        v = _finite(row[field])
        _check(v >= 0 and (n != 701 or v <= 1))
        k = round(v * n)
        _equal_rate(v, k / n, places)
        return k

    raw = numerator("wer", 4675, 4), numerator("sentence_acc", 701, 3)
    sorted_counts = numerator("sorted_wer", 4675, 4), numerator("sorted_sentence_acc", 701, 3)
    if not row["arm"]["ground"]:
        _check(sorted_counts == raw, "unexpected ungrounded ordering change")
    elif reference_run:
        corrected = CORRECTED[family].get(key)
        if corrected is None:
            out.unpinned.append(label)
        else:
            _check(sorted_counts == corrected, "grounded correction mismatch")
    width = _finite(row["wer_half_width"])
    _check(width >= 0, "negative WER half-width")
    out.metrics[label + "/sorted_wer"] = (sorted_counts[0] / 4675, width, "trial bootstrap", 701)
    out.rate(label + "/sorted_sentence_acc", sorted_counts[1], 701)
    return raw, sorted_counts


def _arm(out, label, row, joint):
    _check(row["status"] == "ok" and row["n"] == 701, "incomplete arm")
    k, w = row["n_commit"], row["n_wrong_commit"]
    out.commits(label, 701, k, w)
    actions = row["actions"]
    _check(actions.keys() == {"commit", "offer", "withhold"} and actions["commit"] == k
           and sum(_count(v, 701) for v in actions.values()) == 701)
    _equal_rate(row["wrong_commit_rate"], w / 701)
    f = _count(row["fluent_wrong_commits"], w)
    out.rate(label + "/fluent_wrong_rate", f, 701)
    out.rate(label + "/offer_rate", actions["offer"], 701)
    shown = row["shown_words"]
    bad = row["unsupported_words"]
    out.rate(label + "/hallucination_rate", bad, shown)
    _count(row["unsupported_committed_words"], bad)
    # Historical writers used 0.0 on an empty display. Decide only defined ratios.
    _equal_rate(row["hallucination_rate"], bad / shown if shown else 0.0)
    sheet = row["sheet"]
    _check(sheet["n_items"] == 722 and sheet["seed"] == 0)
    out.nulls(label + "/calibration", sheet["controls"])
    if joint:
        # V-single changes only the joint calibration split. The outer
        # guard still uses the original 180/271/271 partition.
        _match({"n_fit": 180, "n_policy": 271, "n_ltt": 271}, sheet, [])
        order, test = (0, 542) if row["select"] == "single" else (271, 271)
        _match({"n_order": order, "n_test": test,
                "order_counts": {"n": order}, "test_counts": {"n": test},
                "select": "fewest_halluc" if row["select"] == "single" else row["select"]},
               sheet["halluc"], [])
        _equal_rate(row["fluent_wrong_rate"], f / 701)
        _check(row["bound_holds_wc"] is (w / 701 <= .05) and row["bound_holds_fw"] is (f / 701 <= .01))
        out.nulls(label + "/final", sheet["halluc"]["controls_final"])
        out.rate(label + "/blocked_rate", row["halluc_gate_blocked"], 701)
    else:
        _equal_rate(row["error_among_commits"], w / k if k else None)
        _check(row["pass_alpha"] is (w / 701 <= .05))
    controls = row["controls_held_out"]
    for name in ("uniform", "shuffled"):
        _check(controls[name]["n"] == 300)
        out.control(label + "/" + name, controls[name]["commits"], 300, 1)
    sw = controls["swapped"]
    _check(sw["n"] == 701)
    total = _count(sw["commits"], 701)
    unsupported = _count(sw["commits_not_truth_of_signal"], total)
    out.control(label + "/swapped/unsupported", unsupported, 701, 2)
    out.descriptive[label + "/swapped/commits"] = total
    out.descriptive[label + "/swapped/leak"] = _count(sw["commits_equal_truth_of_language_trial"], total)


def _summary(family, old, rows, reference_run):
    out = _Summary()
    _check(rows.keys() - {"seconds"} == old.keys() - {"seconds"}, "family row set changed")
    if family == "precision":
        _precision(out, old, rows)
    elif family == "updates":
        _updates(out, old, rows)
    else:
        primary = rows["p15-05"]
        _check(primary["prep"]["n_cal"] == 722)
        _finite(primary["prep"]["fluent_logp_per_word"])
        ground = primary["ground_prep"]
        grid = old["p15-05"]["ground_prep"]["llm_weight_grid_wer"]
        _check(ground["llm_weight_grid_wer"].keys() == grid.keys())
        _check(_finite(ground["llm_weight"]) in map(float, grid))
        _check(_finite(ground["frame_temperature"]) > 0)
        _finite(ground["tau"])
        quality = {}
        for stage in ("p15-05", "p15-06"):
            arms = rows[stage]["arms"]
            _check(arms.keys() == old[stage]["arms"].keys(), "incomplete arm set")
            for name, original in old[stage]["arms"].items():
                row = arms[name]
                key = name.split("@")[0]
                label = stage + "/" + name
                _check(row["arm"] == original["arm"])
                if stage == "p15-06":
                    _check(row["p15_05_arm"] == key and row["select"] == original["select"])
                _arm(out, label, row, stage == "p15-06")
                counts = _quality(out, label, family, key, row, reference_run)
                _check(quality.setdefault(key, counts) == counts, "inconsistent pipeline quality")
        if family == "m4-12":
            systems = rows["p15-07"]
            _check(systems.keys() == CARD_PINS.keys())
            for system, modes in old["p15-07"].items():
                _check(systems[system].keys() == modes.keys())
                for mode, card in modes.items():
                    _card(out, f"p15-07/{system}/{mode}", card, systems[system][mode])
                # Fluency is assigned after scoring the same actions.
                for key, real in systems[system]["llm"]["tracks"].items():
                    conservative = systems[system]["conservative"]["tracks"][key]
                    for field in ("commit_rate", "wrong_commit_rate"):
                        _check(real[field]["k"] == conservative[field]["k"], "modes disagree")
                    _check(conservative["fluent_wrong_rate"]["k"] == conservative["wrong_commit_rate"]["k"])
    return out


def _gate(family, rows):
    old = _published(family)
    changes = []
    _match(old, rows, changes)
    return old, _summary(family, old, rows, True), changes


def reference(family, rows):
    """Raise ValueError before the runner may start the corresponding edit-8 family."""
    try:
        _gate(family, rows)
    except (LookupError, TypeError, ArithmeticError, AttributeError, OSError, json.JSONDecodeError):
        raise ValueError("incomplete or invalid reference") from None


def _difference(before, after):
    b, width, method, n = before
    a, _, _, m = after
    delta = None if b is None or a is None else a - b
    effect = None if delta is None else abs(delta) > 1e-12 and abs(delta) >= width - 1e-12
    return dict(edit12=b, edit8=a, n12=n, n8=m, delta=delta, half_width=width, method=method, effect=effect)


def compare(family, before, after):
    """Recheck edit 12 first even if callers bypass the separate reference entry point."""
    try:
        old, baseline, changes = _gate(family, before)
        new = _summary(family, old, after, False)
        metrics = {k: _difference(v, new.metrics[k]) for k, v in baseline.metrics.items()}
        findings = [k for k, v in baseline.controls.items() if v["passed"] and not new.controls[k]["passed"]]
        undefined = [k for k, v in metrics.items() if v["effect"] is None]
        effects = [k for k, v in metrics.items() if v["effect"]]
        return dict(family=family, reference_passed=True, reference_config_id_changes=changes,
                    sorted_reference_unpublished=baseline.unpinned, metrics=metrics,
                    n_metrics=len(metrics), n_decided=len(metrics) - len(undefined), n_effects=len(effects),
                    undefined=undefined, effects=effects,
                    effect=bool(effects), controls_pass_to_fail=findings,
                    controls={"edit12": baseline.controls, "edit8": new.controls},
                    descriptive={"edit12": baseline.descriptive, "edit8": new.descriptive})
    except (LookupError, TypeError, ArithmeticError, AttributeError, OSError, json.JSONDecodeError):
        raise ValueError("incomplete or invalid comparison") from None
