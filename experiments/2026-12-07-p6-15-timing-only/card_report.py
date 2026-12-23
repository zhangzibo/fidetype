"""Print the complete local timing comparison from finished aggregate cards only."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import runpy
import sys

from fidetype.benchmark import leaderboard

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE.parents[1] / "benchmark/results/v0.2"
# Import the reviewed rosters and pins. No producer main or training code runs.
KT = runpy.run_path(str(HERE / "kt_shared.py"))
TOR = runpy.run_path(str(HERE / "toronto_shared.py"))
INDEX = runpy.run_path(str(HERE / "original_meg_index.py"))
EEG_SHA = "62996a6e9b58a181f8d31c0592c7d0c708362223c5884b362ad900c828e6adcd"
METRIC = "held-out top-1 key accuracy"


class Incomplete(ValueError):
    """A fixed, safe diagnostic without private fields."""


def require(ok, message):
    if not ok:
        raise Incomplete(message)


def checked_object(pairs):
    # JSON invokes this hook for every nested comparison as well as the top level.
    obj = INDEX["unique_keys"](pairs)
    require(not obj.get("withheld") and obj.get("status") != "withheld", "withheld aggregate")
    return obj


def read(path, pin=None):
    data = leaderboard._pinned_text(path, pin) if pin else path.read_bytes()
    obj = json.loads(data, object_pairs_hook=checked_object)
    require(isinstance(obj, dict), "invalid aggregate")
    return obj


def number(x):
    return type(x) in (int, float) and math.isfinite(x)


def row(name, d, n, clusters, controls="-"):
    require(type(d["n"]) is int and d["n"] == n and type(d["clusters"]) is int
            and d["clusters"] == clusters, "wrong comparison roster")
    real, noise = d["real_correct"], d["timing_only_correct"]
    require(all(type(k) is int and 0 <= k <= n for k in (real, noise)), "invalid hits")
    gain = (real - noise) / n
    for key, value in (("real_accuracy", real/n), ("timing_only_accuracy", noise/n), ("difference", gain)):
        require(number(d[key]) and math.isclose(d[key], value, abs_tol=1e-14, rel_tol=0), "inconsistent accuracy")
    lo, hi = d["paired_cluster_ci95"]
    # A perfect or zero-hit arm has the same accuracy in every paired resample.
    def bounds(hits):
        return (hits/n, hits/n) if hits in (0, n) else (0, 1)

    real_min, real_max = bounds(real)
    noise_min, noise_max = bounds(noise)
    require(number(lo) and number(hi) and real_min - noise_max <= lo <= hi <= real_max - noise_min
            and d["timing_ambiguous"] is (lo <= 0), "invalid interval or ambiguity flag")
    flag = "YES" if lo <= 0 else "no"
    return (f"{name:<46} {n:>7,} {clusters:>4} {100*gain:>+7.2f}  [{100*lo:>+7.2f}, {100*hi:>+7.2f}]"
            f"  {flag:<5} {controls}")


def policy(stem, card, old, pin, regime, units, summary=None):
    track = stem.split("__")[0]
    coverage = card["coverage"]
    sizes = (card["n_trials"], coverage["n_scored_units"], coverage["n_covered"])
    require(card["schema"] == "fidetype.benchmark.result/0.2" and card["track"] == track
            and card["regime"] == regime and card["sources"] == [stem] and coverage["partial"] is False
            and all(type(size) is int and size == units for size in sizes),
            "wrong policy card or coverage")
    kinds = ("shuffled", "zeros", "null_commit")
    statuses = [card["controls"][k]["status"] for k in kinds]
    passed = all(s == "pass" for s in statuses)
    require(all(s in ("pass", "fail") for s in statuses)
            and statuses == [old["controls"][k]["status"] for k in kinds]
            and card["controls"]["passed"] is old["controls"]["passed"] is passed
            and card["status"] == ("scored" if passed else "scored: controls failed"),
            "inconsistent policy controls")
    require(all(card[k] == old[k] for k in ("schema", "track", "regime", "sources", "entry_id",
                                             "decoder", "policy", "metrics", "status", "coverage", "n_trials"))
            and card["controls"]["basis"] == old["controls"]["basis"], "historical policy mismatch")
    d = card["decoder_timing_control"]
    require(summary is not None or track == "emg2qwerty", "missing shared diagnostic")
    require(d["submission_sha256"] == pin and d["track"] == track and d["regime"] == regime
            and d["split_digest"] == card["track_info"]["split_digest"] == old["track_info"]["split_digest"]
            and d["metric"] == METRIC and type(d["seed"]) is int and d["seed"] == 0
            and d["cluster"] == ("run" if track == "kt-semg" else "participant"), "wrong timing binding")
    shared = {k: v for k, v in d.items() if k != "submission_sha256"}
    if summary is not None:
        require(shared == summary, "policy differs from paired aggregate")
    return shared, "pass" if passed else "FAIL"


def public_rows():
    rows = []
    shared = None
    for name in ("guard", "always-commit"):
        stem = "emg2qwerty__lda-oracle__" + name
        filename = stem + ".json"
        card_pin, evidence_file, evidence_pin, pin = leaderboard._TIMING_ARCHIVES[filename]
        old = read(ARCHIVE / filename, card_pin)
        d = read(HERE / evidence_file, evidence_pin)
        shared, status = policy(stem, dict(old, decoder_timing_control=d), old, pin,
                                "personalised", 15867, shared)
        rows.append(row("emg2qwerty LDA / " + name, shared, 479484, 104, status))
    eeg = read(HERE / "bigp3bci-timing-2026-12-12.json", EEG_SHA)
    require(eeg["track"] == "bigp3bci-rc-lda" and eeg["metric"] == "held-out top-1 accuracy"
            and eeg["cluster"] == "participant" and eeg["control"] == "continuous-timing-only"
            and eeg["seed"] == 0, "wrong EEG observation")
    rows.append(row("bigP3BCI row-column LDA / standalone", eeg, 468, 13))
    return rows


def private_rows(folder, kt):
    summary = read(folder / "comparison.json")
    entries = {}
    if kt:
        checks = summary["policies"]
        require(summary["historical_checks_passed"] is True and summary["real_matches_history"] is True
                and checks.keys() == KT["SUBMISSIONS"].keys()
                and all(p["metrics_match"] is True and p["status_match"] is True for p in checks.values()),
                "KT cards withheld")
        for name, pin in KT["SUBMISSIONS"].items():
            entries[name] = (KT["PREFIX"] + name, pin, "cross-session", summary["card_diagnostic"])
        n, clusters, units = KT["TEST_KEYS"], 6, 172
    else:
        checks = summary["historical_match"]
        require(summary["diagnostics"].keys() == TOR["REGIMES"].keys(), "wrong Toronto regimes")
        for code, regime in TOR["REGIMES"].items():
            for name, pin in zip(TOR["POLICIES"], TOR["PINS"][code], strict=True):
                stem = f"toronto-semg__cnn-{code}__{name}"
                entries[stem] = (stem, pin, regime, summary["diagnostics"][code])
        require(checks.keys() == entries.keys() and all(v is True for v in checks.values()),
                "Toronto cards withheld")
        units, n, clusters = TOR["ROSTER"][2:]

    expected = {key + "-card.json" for key in entries}
    actual = {p.name for p in folder.glob("*.json") if p.name != "comparison.json"
              and not p.name.endswith("-evidence.json")}
    require(actual == expected, "missing or unexpected " + ("KT" if kt else "Toronto") + " policy cards")
    rows = []
    for key, (stem, pin, regime, diagnostic) in entries.items():
        card = read(folder / (key + "-card.json"))
        old = read(ARCHIVE / (stem + ".json"))
        d, status = policy(stem, card, old, pin, regime, units, diagnostic)
        name = "KT LDA" if kt else "Toronto CNN " + regime
        rows.append(row(name + " / " + stem.split("__")[-1], d, n, clusters, status))
    if kt:
        eligible = summary["in_vocabulary_diagnostic"]
        require(eligible["real_accuracy"] == summary["historical_test_key_accuracy"]
                == read(KT["HISTORY"])["test_key_accuracy"]
                and all(eligible[k] == d[k] for k in ("real_correct", "timing_only_correct")),
                "KT historical denominator mismatch")
        rows.append(row("  KT in-vocabulary check / same hits", eligible, KT["IN_VOCAB"], clusters))
    return rows


def meg_rows(path):
    doc = read(path)
    require(doc["track"] == "spanishbcbl-sync" and doc["metric"] == METRIC
            and doc["cluster"] == "participant" and doc["control"] == "continuous-timing-only"
            and type(doc["seed"]) is int and doc["seed"] == 0
            and doc["historical_signal_identity"] == "unverified"
            and doc["historical_report_blob"] == INDEX["REPORT_BLOB"], "wrong synchronous MEG comparison")
    raw = (HERE.parents[1] / INDEX["REPORT"]).read_bytes().replace(b"\r\n", b"\n")
    require(hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() == INDEX["REPORT_BLOB"],
            "changed MEG archive")
    old = json.loads(raw)
    models = ("lr", "mlp")
    choices, val, cards = doc["chosen"], doc["validation"], doc["comparisons"]
    require(choices.keys() == val.keys() == {"real", "timing_only"}
            and cards.keys() == {"lr", "mlp", "selected"}, "missing or extra MEG comparison")
    for arm, kind in choices.items():
        metrics = val[arm]
        require(metrics.keys() == set(models) and all(
            number(m["val_acc"]) and 0 <= m["val_acc"] <= 1 and number(m["val_nll"]) and m["val_nll"] >= 0
            for m in metrics.values()), "invalid validation metrics")
        best = max(models, key=lambda k: (metrics[k]["val_acc"], -metrics[k]["val_nll"]))
        key = arm + "_correct"
        require(best == kind and cards["selected"][key] == cards[kind][key], "wrong MEG validation choice")
    if choices["real"] == choices["timing_only"]:
        require(cards["selected"] == cards[choices["real"]], "inconsistent selected MEG interval")

    flags = doc["real_mismatches"]
    allowed = {f"{k}.{s}.accuracy" for k in cards for s in ("val", "test")}
    allowed.update(("validation_selection_metrics", "chosen_model", "mlp.best_epoch", "lr.penalty"))
    require(isinstance(flags, list) and len(set(flags)) == len(flags) and set(flags) <= allowed
            and ("chosen_model" in flags) == (old["chosen_model"] != choices["real"])
            and ("validation_selection_metrics" in flags) == (old["model_selection"] != val["real"]),
            "invalid MEG history flags")
    rows = []
    for kind in (*models, "selected"):
        d = cards[kind]
        ref = old["decoder_metrics"]["real" if kind == "selected" else kind]
        chosen = choices["real"] if kind == "selected" else kind
        for part, value in (("test", d["real_accuracy"]), ("val", val["real"][chosen]["val_acc"])):
            require(value == ref[part]["all"]["key_acc"] or f"{kind}.{part}.accuracy" in flags,
                    "unreported MEG historical mismatch")
        label = kind.upper() if kind in models else "selected " + "/".join(
            choices[a].upper() for a in ("real", "timing_only"))
        rows.append(row("SpanishBCBL sync MEG CPU / " + label, d, 8423, 10))
    return rows, ", ".join(flags) or "none reported"


def report(root):
    base = root / "derived" / HERE.name
    rows = public_rows()
    rows.extend(private_rows(base / "kt-registered-01/result", True))
    rows.extend(private_rows(base / "toronto-registered-01/result", False))
    meg, flags = meg_rows(base / "meg-registered-01/aggregate.json")
    rows.extend(meg)
    return "\n".join([
        "Timing controls | 13 policy cards, 4 standalone comparisons and one KT denominator check",
        "Top-1 accuracy gain = signal minus continuous noise, in percentage points.",
        "Decoder / policy or comparison                       N  Grp    Gain     Paired 95% CI    Ambig Controls",
        *rows, "",
        "YES flags a lower endpoint at or below zero. Controls shows the archived policy checks.",
        "Policies share a pre-policy decoder comparison within each regime. No safety inference.",
        "N counts keys or EEG characters. Grp counts people except KT (runs). One noise draw.",
        "EMG uses oracle timing. emg2qwerty is research only. EEG repeats the prompt schedule.",
        "KT counts 13 extra codes missed by both arms. The in-vocabulary real score matches history.",
        "Toronto uses CPU refits on composed key placements. Historical GPU predictions may differ.",
        "MEG is a separate synchronous CPU rerun. Historical signal identity is unverified.",
        "Selected models are listed signal/noise. No asynchronous or language-model comparison.",
        "MEG historical mismatches (including checks by recording ID) = " + flags,
    ])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path, help="private data root")
    args = parser.parse_args(argv)
    try:
        result = report(args.root)
    except Incomplete as error:
        print(f"Report withheld ({error}).", file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError) as error:
        # Never echo untrusted contents, trial metadata or absolute filenames.
        print(f"Report withheld ({type(error).__name__}). Check completed cards and bindings.", file=sys.stderr)
        return 2
    print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
