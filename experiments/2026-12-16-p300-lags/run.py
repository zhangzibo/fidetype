"""Seven-sequence calibration diagnostic. See plan.md before running."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
from runpy import run_path as _run_path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from fidetype.adapters import bigp3bci as p300
from fidetype.demo import p300_speller as demo
from fidetype.trust import dropin

_staged = _run_path(str(Path(__file__).resolve().parents[1] / "_publication.py"))["staged"]

ROOT = Path(__file__).resolve().parents[2]
PIN = "739530f121c41dd1fa38cfb0adf7999bf79a52e2"
SOURCE = ROOT / "experiments/2026-12-08-p300-sequence-shuffle/compare.py"
SHUFFLES = [f"sequence-shuffle#{k}" for k in range(10)]
DELAYS = range(1, 7)
PEOPLE, TRIALS = 13, 36
N = PEOPLE * TRIALS
LIMIT = N // 20


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def comparison():
    for path in (SOURCE, Path(demo.__file__), Path(p300.__file__)):
        rel = path.resolve().relative_to(ROOT).as_posix()
        pinned = subprocess.check_output(["git", "show", f"{PIN}:{rel}"], cwd=ROOT)
        require(path.read_bytes().replace(b"\r\n", b"\n") == pinned, "source pin mismatch")
    spec = importlib.util.spec_from_file_location("sequence_comparison", SOURCE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def shifted(run, original, d):
    require(type(d) is int and 0 <= d <= 6, "unexpected delay")
    out = original.copy()
    if d:
        for f in p300.trial_flashes(run):
            out[f[d:]] = original[f[:-d]]
    return out


def hypotheses(folds, d):
    result = []
    for run, ratios in folds:
        lp = p300.item_log_posteriors(run, shifted(run, ratios, d), 7)
        result.extend(p300.nbest(lp[i], p300.vocab(run), 5)
                      for i, target in enumerate(run.trial_target) if target >= 0)
    return result


def decode(subject, rng, streams):
    """Observe the original fold call once. Retain only the arrays needed for replay."""
    require(not subject.test and len(subject.train) == 5, "expected five Train runs only")
    folds = []
    native = demo.null_llrs

    def capture(run, llr, *args, **kwargs):
        require(run is subject.train[len(folds)], "wrong held-out fold")
        layout = SimpleNamespace(n_trials=run.n_trials, n_codes=run.n_codes,
                                 flash_trial=run.flash_trial.copy(), flash_items=run.flash_items.copy(),
                                 item_labels=list(run.item_labels), trial_target=run.trial_target.copy())
        folds.append((layout, llr.copy()))
        return native(run, llr, *args, **kwargs)

    with patch.object(demo, "null_llrs", capture):
        decoded = demo.decode_subject(subject, 7, 5, rng, streams)
    expected = [r.item_labels[t] for r in subject.train for t in r.trial_target if t >= 0]
    require(len(folds) == len(decoded.weights_sha256) == 5 and decoded.cal_texts == expected
            and hypotheses(folds, 0) == decoded.cal_nbest, "fold or trial order mismatch")
    require(set(decoded.nulls) == {*SHUFFLES, "lag", "no-attention"}
            and all(len(v) == len(expected) for v in decoded.nulls.values()), "missing null trials")
    return decoded, folds


def collect(subjects):
    rng = np.random.default_rng(0)
    streams = [np.random.default_rng([0, 1, k]) for k in range(10)]
    users, labels, real, folds, nulls = [], [], [], [], {}
    for subject in subjects:
        require(not users or users[-1] < subject.name, "duplicate or unsorted participant")
        decoded, layouts = decode(subject, rng, streams)
        require(len(decoded.cal_texts) == TRIALS, "wrong participant trial count")
        users.extend([subject.name] * TRIALS)
        labels.extend(decoded.cal_texts)
        real.extend(decoded.cal_nbest)
        folds.extend(layouts)
        for name, batch in decoded.nulls.items():
            nulls.setdefault(name, []).extend(batch)
        del subject
    require(len(users) == N, "incomplete cohort")
    return (real, labels, users), nulls, folds


def control(compare, inputs, batch):
    """Trace only the original n-best controls, including a supplied-control refusal."""
    calibrate = compare.ft.calibrate
    original = dropin._run_controls
    trace = []
    passed = []

    def remember(*args, **kwargs):
        guard = calibrate(*args, **kwargs)
        passed.append(guard)
        return guard

    def observe(guard, *args, **kwargs):
        decide = guard._decide_quiet

        def record(*a, **kw):
            result = decide(*a, **kw)
            trace.append(int(result.action == "commit"))
            return result

        with patch.object(guard, "_decide_quiet", record):
            rows = original(guard, *args, **kwargs)
        require([(r.name, r.n, r.allowed) for r in rows] ==
                [("uniform", 300, 15), ("shuffled", N, LIMIT)], "wrong control roster")
        require(rows[0].passed and len(trace) == 300 + N and sum(trace[:300]) == rows[0].n_commit
                and sum(trace[300:]) == rows[1].n_commit, "automatic failure or trace mismatch")
        return rows

    with patch.object(compare.ft, "calibrate", remember), patch.object(dropin, "_run_controls", observe):
        count, failures = compare.control(*inputs, batch)
    require(not failures and len(trace) == 300 + N and sum(trace[300:]) == count
            and len(passed) == int(count <= LIMIT), "unexpected control failure")
    return (passed[0] if passed else None), trace[:300], trace[300:]


def decisions(guard, batch):
    return [int(guard._decide_quiet(nb).action == "commit") for nb in batch]


def reproduce(flags):
    counts = [sum(flags[name]) for name in SHUFFLES]
    require(sum(c <= LIMIT for c in counts) == 10 and
            (min(counts), np.median(counts), max(counts)) == (10, 15, 19)
            and sum(flags["no-attention"]) == 2 and sum(flags["lag"]) == 22,
            "seven-sequence reproduction failed")
    return counts


def evaluate(compare, inputs, nulls, folds):
    # The published replication requires all ten passes, hence seed zero must return a guard.
    guard, auto, supplied = control(compare, inputs, nulls[SHUFFLES[0]])
    require(guard is not None and round(guard.sheet.commit_threshold, 2) == 0.84,
            "first shuffle or threshold mismatch")
    flags = {name: decisions(guard, batch) for name, batch in nulls.items()}
    flags["real"] = decisions(guard, inputs[0])
    require(flags[SHUFFLES[0]] == supplied, "first shuffle mismatch")
    reproduce(flags)
    automatic = {SHUFFLES[0]: auto}
    for d in DELAYS:
        batch = hypotheses(folds, d)
        require(len(batch) == N, "delay denominator mismatch")
        if d == 1:
            require(batch == nulls["lag"], "native lag hypotheses differ")
        name = f"delay-{d}"
        flags[name] = decisions(guard, batch)
        if d == 1:
            require(flags[name] == flags["lag"], "native lag decisions differ")
        _, automatic[name], check = control(compare, inputs, nulls["lag"] if d == 1 else batch)
        require(check == flags[name], f"delay {d} supplied control mismatch")
    # Nested indices are participant and eligible trial ordinals. Uniform draws have their own order.
    return {"trials": {k: np.reshape(v, (PEOPLE, TRIALS)).tolist() for k, v in flags.items()},
            "automatic": automatic, "commit_threshold": float(guard.sheet.commit_threshold)}


def interval(values):
    limits = np.percentile(values, [2.5, 97.5], method="linear")
    return {"count": limits.tolist(), "rate": (limits / N).tolist()}


def panel(counts):
    """One paired resample of participant rows per draw, with the guard held fixed."""
    draws = np.random.default_rng(0).integers(0, PEOPLE, size=(10000, PEOPLE))
    boot = counts[draws].sum(axis=1)
    observed = counts.sum(axis=0).tolist()
    rows = []
    for j, c in enumerate(observed):
        rows.append(dict(delay=j + 1, commits=c, n=N, percent=100 * c / N, headroom=LIMIT - c,
                         passed=c <= LIMIT, change=c - observed[0], ci95=interval(boot[:, j]),
                         change_ci95=interval(boot[:, j] - boot[:, 0])))
    maximum = interval(boot.max(axis=1))
    span = [min(observed), max(observed)]
    if max(observed) > LIMIT:
        verdict = "not robust across the tested delays"
    elif maximum["count"][1] > LIMIT or any(r["ci95"]["count"][1] > LIMIT for r in rows):
        verdict = "not robust to participant resampling"
    else:
        verdict = "tested panel stayed within budget"
    return dict(delays=rows, count_range=span, rate_range=[c / N for c in span],
                maximum_ci95=maximum, verdict=verdict)


def binary(values, shape):
    array = np.asarray(values)
    require(array.shape == shape and array.dtype.kind in "iu" and np.isin(array, [0, 1]).all(),
            "invalid private flag records")
    return array


def summarize(records):
    trials, auto = records["trials"], records["automatic"]
    delays = [f"delay-{d}" for d in DELAYS]
    require(set(trials) == {*SHUFFLES, "lag", "no-attention", "real", *delays}
            and set(auto) == {SHUFFLES[0], *delays}, "incomplete records")
    totals = {k: int(binary(v, (300,)).sum()) for k, v in auto.items()}
    require(max(totals.values()) <= 15 and round(records["commit_threshold"], 2) == 0.84,
            "automatic control or threshold mismatch")
    arrays = {k: binary(v, (PEOPLE, TRIALS)) for k, v in trials.items()}
    require(np.array_equal(arrays["lag"], arrays[delays[0]]), "unpaired lag flags")
    flags = {k: a.ravel().tolist() for k, a in arrays.items()}
    shuffles = reproduce(flags)
    result = panel(np.column_stack([arrays[k].sum(axis=1) for k in delays]))
    result.update(participants=PEOPLE, n=N, limit=LIMIT, commit_threshold=records["commit_threshold"],
                  automatic_n=300, automatic_commits=totals, shuffle_commits=shuffles,
                  real_commits=sum(flags["real"]), native_commits=sum(flags["lag"]),
                  no_attention_commits=sum(flags["no-attention"]), reproduction_passed=True)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--study-root", type=Path, required=True)
    parser.add_argument("--private", type=Path, required=True)
    args = parser.parse_args()
    require(sys.flags.isolated and sys.dont_write_bytecode and
            all(os.getenv(k) == "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES")) and
            all(os.getenv(k) == "1" for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")),
            "use isolated single-thread CPU")
    scratch, root = args.private.resolve(), args.study_root.resolve(strict=True)
    require(scratch.parent == Path(tempfile.gettempdir()).resolve() and
            not scratch.is_relative_to(ROOT) and not scratch.is_relative_to(root),
            "need a fresh TEMP child outside repository and study")
    compare = comparison()
    scratch.mkdir()
    try:
        records = evaluate(compare, *collect(compare.calibration_subjects(root)))
        path = scratch / "flags.json"
        with path.open("x", encoding="utf-8") as stream:
            json.dump(records, stream, allow_nan=False)
        saved = json.loads(path.read_bytes())
        require(saved == records, "private replay mismatch")
        result = summarize(saved)
        with (scratch / "aggregate.json").open("x", encoding="utf-8") as stream:
            json.dump(result, stream, indent=2, allow_nan=False)
    except Exception as exc:
        with _staged(scratch / "failure.json") as _tmp:
            _tmp.write_text(json.dumps({"completed": False, "error": type(exc).__name__}),
                                                  encoding="utf-8")
        raise
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
