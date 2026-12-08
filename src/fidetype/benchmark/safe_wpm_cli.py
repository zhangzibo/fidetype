"""Console entry for safe WPM with registered language profiles."""

import json
import sys
from pathlib import Path

from fidetype.lang import WordsNotDefinedError, resolve


def run(a) -> int:
    import math

    from fidetype.benchmark.__main__ import _dump

    language = a.language

    from fidetype.benchmark.safe_wpm import (CorrectionRule, controls_from_sheet, format_line, guarantee_from_sheet,
                                             load_trials_jsonl, model_neural_s, safe_wpm, undefined_word_rate)

    controls = None
    if a.guard:
        g = json.loads(Path(a.guard).read_text(encoding="utf-8"))
        sheet = g.get("sheet", g)
        guarantee = guarantee_from_sheet(sheet)
        controls = controls_from_sheet(sheet)
    elif a.guarantee:
        guarantee = json.loads(Path(a.guarantee).read_text(encoding="utf-8")) if Path(a.guarantee).exists() else json.loads(a.guarantee)
    else:
        guarantee = {"method": a.method, "alpha": a.alpha, "delta": a.delta, "n_cal": a.n_cal}
    try:
        cols = load_trials_jsonl(a.trials, language)
    except WordsNotDefinedError:
        res = undefined_word_rate(language, a.metric_version)
        _dump(res, a.out)
        print(format_line(res), file=sys.stderr)
        return 0
    ns = cols["neural_s"]
    missing = [i for i, x in enumerate(ns) if math.isnan(x)]
    if missing and a.chars_per_min is None:
        print(f"{len(missing)} trial(s) have no neural_s; give --chars-per-min for the rate model", file=sys.stderr)
        return 2
    if missing:
        model = model_neural_s(cols["n_chars"], a.chars_per_min)
        ns = [model[i] if math.isnan(x) else x for i, x in enumerate(ns)]
        timing = (f"rate model {a.chars_per_min:g} chars/min" if len(missing) == len(ns) else
                  f"measured for {len(ns) - len(missing)} trials, rate model {a.chars_per_min:g} chars/min for "
                  f"{len(missing)}")
    else:
        timing = "measured per-trial durations (neural_s)"
    clusters = [{"cluster": c} for c in cols["cluster"]] if all(cols["cluster"]) else None
    v02 = {}
    if a.metric_version == "0.2":  # adopted 2026-11-22: the default (P14-61)
        sp = cols["speech_s"]
        v02 = {"committed_words": cols["committed_words"], "complete": cols["complete"],
               "penalty_chars": cols["penalty_chars"]}
        if not any(math.isnan(x) for x in sp):
            v02.update(speech_s=sp, speech_timing="per-trial speech_s")
        v02.update(read_s_per_commit=a.read_s_per_commit, read_s_per_word=a.read_s_per_word,
                   min_prefix_words=a.min_prefix_words)  # reading cost: None = the adopted aac-gaze-v1 values
        # rule (7): several append-only commits per trial. A wrong-stream-commit bound also passes the
        # commit events the file gives, so a one-commit stream policy can be an adopted headline.
        stream = str((guarantee or {}).get("risk", "")) == "wrong-stream-commit"
        if any(x > 1 for x in cols["n_commits"]) or (stream and any(cols["n_commits_given"])):
            v02["n_commits"] = cols["n_commits"]
    elif (a.read_s_per_commit not in (None, 0.0) or a.read_s_per_word not in (None, 0.0)
          or a.min_prefix_words != 1):
        print("--read-s-per-commit, --read-s-per-word and --min-prefix-words need --metric-version 0.2",
              file=sys.stderr)
        return 2
    ok = cols["correct_v02"] if a.metric_version == "0.2" else cols["correct"]
    res = safe_wpm(cols["committed"], ok, cols["n_words"], cols["n_chars"], ns, guarantee=guarantee,
                   rule=CorrectionRule.for_language(language, a.correction), timing=timing, clusters=clusters,
                   ci_unit="cluster" if clusters else None, controls=controls, B=a.B, seed=a.seed,
                   metric_version=a.metric_version, language=language, **v02)
    _dump(res, a.out)
    print(format_line(res), file=sys.stderr)
    return 0


def _profile(tag):
    from argparse import ArgumentTypeError

    try:
        return resolve(tag)
    except (ValueError, KeyError) as exc:
        raise ArgumentTypeError(str(exc)) from None


def configure_parser(p) -> None:
    p.add_argument("--language", default="en", type=_profile, help="registered BCP 47 language tag (default: en)")
    p.add_argument("--trials", required=True, help="per-trial JSON Lines: committed, correct, truth (or n_words + "
                   "n_chars), neural_s, optional cluster")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--guard", default=None, help="a saved drop-in TrustGuard JSON (guard.save): alpha, delta, n_cal "
                   "and null controls from its sheet")
    g.add_argument("--guarantee", default=None, help="guarantee JSON (file or inline): method, alpha, delta, n_cal")
    p.add_argument("--method", default="none", choices=("none", "crc", "ltt"))
    p.add_argument("--alpha", type=float, default=None)
    p.add_argument("--delta", type=float, default=None)
    p.add_argument("--n-cal", type=int, default=None)
    p.add_argument("--chars-per-min", type=float, default=None, help="rate model for trials without neural_s")
    p.add_argument("--correction", default="rewrite", choices=("rewrite", "none"))
    p.add_argument("--metric-version", default="0.2", choices=("0.1", "0.2"),
                   help="0.2 (default; adopted 2026-11-22: prefix credit, the aac-gaze-v1 reading cost, speech "
                   "time; docs/safe-wpm.md section 6a) or 0.1 (the earlier headline, to reproduce old numbers)")
    p.add_argument("--read-s-per-commit", type=float, default=None,
                   help="v0.2 only: reading / checking seconds added to every commit (default: the adopted 0.5; "
                   "another value is a sensitivity variant)")
    p.add_argument("--read-s-per-word", type=float, default=None,
                   help="v0.2 only: reading seconds per committed word (default: the adopted 0.3)")
    p.add_argument("--min-prefix-words", type=int, default=1,
                   help="v0.2 only: prefix commits with fewer words count as no commit (adopted: 1)")
    p.add_argument("--out", default=None)
    p.add_argument("--B", type=int, default=2000)
    p.add_argument("--seed", type=int, default=0)
    p.set_defaults(fn=run)
