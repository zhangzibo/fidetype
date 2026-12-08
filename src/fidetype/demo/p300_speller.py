"""P300 speller end to end: replay -> simple classifier -> NTS -> trust guard -> text.

One command::

    python -m fidetype.demo.p300_speller --synthetic            # no data needed
    python -m fidetype.demo.p300_speller --data <bigP3BCI folder>

Steps (docs/p300-speller.md):

1. **Replay.** Read the speller runs of each participant
   (:mod:`fidetype.adapters.bigp3bci`; or make synthetic runs).
2. **Classifier.** Per participant, one reference decoder
   (:class:`~fidetype.adapters.bigp3bci.FlashLda`) per left-out calibration
   run. Model ``i`` decodes calibration run ``i`` (n-best lists for the trust
   calibration) and the test runs assigned to it. Its score model comes from
   an inner leave-one-run-out, so it never saw the labels of a run it scores.
3. **NTS.** Each test run is written as NTS JSON Lines (flashes as
   ``fidetype.stimulus`` events, one frame and one ``hypothesis`` per
   character).
4. **Trust guard.** One guard on the pooled calibration lists
   (:func:`fidetype.trust.calibrate`, n-best route). Gate controls: the flash
   ratios shuffled inside each flash sequence (``null_inputs``; stimulus log
   out of step with the EEG) and a marker lag of one flash (checked here with
   the same rule). "No attention" is reported only. If a gate fails, the guard
   is refused and nothing is typed: a valid result. Otherwise the guard reads
   the test streams back and decides each character: commit, offer or withhold.
5. **Text.** Print each word: committed characters as they are, offered
   characters in parentheses, withheld characters as ``_``.

The intended characters are used only to fit and to score. They never
enter a stream or a decision.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from fidetype.adapters import bigp3bci as P

ALPHA, DELTA = 0.05, 0.1
SYNTH_WORDS = ("HELLO", "WATER", "THANK_YOU", "HELP", "YES", "NO", "PLEASE", "LIGHT", "BED", "MUSIC",
               "COLD", "HOT", "TV", "BOOK", "DOOR", "SLEEP", "PAIN", "FOOD")


@dataclass
class Subject:
    name: str
    train: list[P.P300Run]
    test: list[P.P300Run]


@dataclass
class Decoded:
    """Held-out n-best lists of one participant (calibration) and the test runs."""

    cal_nbest: list[list[tuple[str, float]]] = field(default_factory=list)
    cal_texts: list[str] = field(default_factory=list)
    #: n-best lists on null input, by control name (see :func:`null_llrs`); one per calibration item.
    nulls: dict[str, list[list[tuple[str, float]]]] = field(default_factory=dict)
    #: (run, log-posteriors, index of the model that decoded it)
    test_runs: list[tuple[P.P300Run, np.ndarray, int]] = field(default_factory=list)
    weights_sha256: list[str] = field(default_factory=list)


def _fit_with_score_model(feats: Sequence[np.ndarray], runs: Sequence[P.P300Run]) -> P.FlashLda:
    """LDA on all ``runs``; its Gaussian score model from an inner leave-one-run-out on the same runs.

    So the score model never sees the run that the model later scores.
    """
    keep = [r.flash_trial >= 0 for r in runs]
    X = np.vstack([f[k] for f, k in zip(feats, keep)])
    y = np.concatenate([r.flash_is_target[k] for r, k in zip(runs, keep)])
    model = P.FlashLda.fit(X, y)
    if len(runs) < 2:
        return model
    s_in, y_in = [], []
    for i in range(len(runs)):
        o = [j for j in range(len(runs)) if j != i]
        Xi = np.vstack([feats[j][keep[j]] for j in o])
        yi = np.concatenate([runs[j].flash_is_target[keep[j]] for j in o])
        s_in.append(P.FlashLda.fit(Xi, yi).score(feats[i][keep[i]]))
        y_in.append(runs[i].flash_is_target[keep[i]])
    return model.fit_scores(np.concatenate(s_in), np.concatenate(y_in))


def null_llrs(run: P.P300Run, llr: np.ndarray, nontarget: np.ndarray, rng: np.random.Generator,
              shuffle_rngs: Sequence[np.random.Generator] | None = None) -> dict[str, np.ndarray]:
    """Flash ratios of the null inputs of one run (each keeps the real ratios, only the timing is wrong).

    - ``sequence-shuffle#k``: inside each flash sequence, the ratios are shuffled over the flashes (the
      stimulus log is out of step with the EEG); one input per generator in ``shuffle_rngs`` (default:
      ``rng``). A gate.
    - ``lag``: each flash gets the ratio of the flash before it (a marker lag of one flash). A gate.
    - ``no-attention``: each flash gets a held-out non-target ratio (the user looks at no item). Reported only.
    """
    nc = max(run.n_codes, 1)
    lag = llr.copy()
    for f in P.trial_flashes(run):
        lag[f[1:]] = llr[f[:-1]]
    out: dict[str, np.ndarray] = {}
    for k, g in enumerate(shuffle_rngs if shuffle_rngs is not None else [rng]):
        seq = llr.copy()
        for f in P.trial_flashes(run):
            for a in range(0, len(f), nc):
                blk = f[a:a + nc]
                seq[blk] = llr[g.permutation(blk)]
        out[f"sequence-shuffle#{k}"] = seq
    out["lag"] = lag
    out["no-attention"] = rng.choice(nontarget, size=len(llr))
    return out


def decode_subject(s: Subject, sequences: int | None, n_best: int, rng: np.random.Generator,
                   shuffle_rngs: Sequence[np.random.Generator] | None = None) -> Decoded:
    """Leave-one-run-out models on the calibration runs; the same models decode the test runs.

    Model ``i`` is fitted on all calibration runs except run ``i`` (its score model on an inner
    leave-one-run-out). It decodes calibration run ``i`` (calibration items) and test run ``j`` with
    ``j mod n_runs = i``. So calibration items and test items come from the same models, and no score
    model saw the labels of the run it scores.
    """
    out = Decoded()
    n = len(s.train)
    if n < 3:
        raise ValueError(f"{s.name}: needs at least 3 calibration runs")
    feats = [P.flash_features(r) for r in s.train]
    models = [_fit_with_score_model([feats[j] for j in range(n) if j != i], [s.train[j] for j in range(n) if j != i])
              for i in range(n)]
    for i, r in enumerate(s.train):
        m = models[i]
        sc = m.score(feats[i])
        llr = m.llr(sc)
        lp = P.item_log_posteriors(r, llr, sequences)
        own = r.flash_trial >= 0
        nontarget = m.llr(sc[own & ~r.flash_is_target])  # this run's non-target ratios, any trial
        nulls = {k: P.item_log_posteriors(r, v, sequences)
                 for k, v in null_llrs(r, llr, nontarget, rng, shuffle_rngs).items()}
        for k in range(r.n_trials):
            if r.trial_target[k] < 0:
                continue
            out.cal_nbest.append(P.nbest(lp[k], P.vocab(r), n_best))
            out.cal_texts.append(r.item_labels[r.trial_target[k]])
            for name, nl in nulls.items():
                out.nulls.setdefault(name, []).append(P.nbest(nl[k], P.vocab(r), n_best))
    out.weights_sha256 = [m.weights_sha256() for m in models]
    for j, r in enumerate(s.test):
        m = models[j % n]
        out.test_runs.append((r, P.item_log_posteriors(r, m.llr(m.score(P.flash_features(r))), sequences), j % n))
    return out


def read_hypotheses(path: Path) -> list[list[tuple[str, float]]]:
    """The final ``hypothesis`` events of an NTS JSON Lines file: n-best lists with log scores."""
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            ev = json.loads(line)
            if ev.get("type") == "hypothesis" and ev.get("is_final"):
                out.append([(it["text"], math.log(max(float(it["score"]), 1e-300))) for it in ev["nbest"]])
    return out


def render(actions: Sequence[str], texts: Sequence[str | None]) -> str:
    """Screen text: commits as they are, offers in parentheses, withholds as ``_``."""
    parts = []
    for a, t in zip(actions, texts):
        if a == "commit":
            parts.append(P.item_text(t or ""))
        elif a == "offer" and t:
            parts.append(f"({P.item_text(t or '')})")
        else:
            parts.append("_")
    return "".join(parts)


#: Null controls of the demo and their role.
CONTROLS = {"sequence-shuffle": "gate: must pass for at least min_pass of n_shuffle_seeds seeds",
            "lag": "gate: must pass", "no-attention": "reported only"}
#: The rule of the demo, fixed before the 10-seed results were seen.
N_SHUFFLE_SEEDS, MIN_PASS = 10, 9


def _participant_calibration(guard, inputs, truths, users, seed, alpha, delta):
    """Check the deployed threshold on each participant's original held-out LTT rows."""
    from fidetype.trust.dropin import _split, _user_view
    from fidetype.trust.session_risk import min_ltt_items
    from fidetype.trust.user_check import certified

    names = list(dict.fromkeys(users))
    level = delta / len(names)
    minimum = min_ltt_items(alpha, level)
    n_fit, n_policy, _ = _split(len(inputs))
    held = np.random.default_rng(seed).permutation(len(inputs))[n_fit + n_policy:]
    if guard is not None and len(held) != guard.sheet.n_ltt:
        raise RuntimeError("participant report does not reproduce the calibration split")
    membership = np.asarray(users)
    rows = {}
    for name in names:
        indices = held[membership[held] == name]
        if guard is None:
            status = "pooled guard refused"
        elif len(indices) < minimum:
            status = "insufficient LTT items"
        else:
            scores, wrong, offers = _user_view(guard, inputs, truths, indices, None)
            threshold, _ = certified(scores, wrong, offers, alpha, level)
            status = ("deployed threshold passes" if math.isfinite(threshold)
                      and math.isfinite(guard.sheet.commit_threshold) and guard.sheet.commit_threshold >= threshold
                      else "deployed threshold uncertified")
        rows[name] = {"calibration_characters": int(np.count_nonzero(membership == name)),
                      "ltt_items": len(indices), "calibration_status": status}
    return rows, {"target_wrong_per_character": alpha, "family_delta": delta, "per_participant_delta": level,
                  "minimum_ltt_zero_errors": minimum, "minimum_ltt_one_participant_alone": min_ltt_items(alpha, delta)}


def run(subjects: Sequence[Subject], *, sequences: int | None = None, alpha: float = ALPHA, delta: float = DELTA,
        n_best: int = 5, out: Path | None = None, seed: int = 0, null_trials: int = 300,
        n_shuffle_seeds: int = N_SHUFFLE_SEEDS, min_pass: int = MIN_PASS, print_fn: Any = print) -> dict[str, Any]:
    """The whole pipeline. Return the result summary (also written to ``out/results.json``).

    Gate rule: a null control passes if the guard commits on at most ``floor(alpha * n)`` of its ``n``
    inputs. The sequence-shuffle control runs with ``n_shuffle_seeds`` shuffle seeds and must pass for at
    least ``min_pass`` of them; the lag control (no randomness) must pass; the automatic controls of
    :func:`fidetype.trust.calibrate` must pass. Else the guard is refused: ``summary["guard_refused"]``
    holds the reason, no character is decided, and the command prints ``guard refused: <reason>``.
    That is a valid result.
    """
    import tempfile

    import fidetype.trust as ft

    rng = np.random.default_rng(seed)
    shuffle_rngs = [np.random.default_rng([seed, 1, k]) for k in range(n_shuffle_seeds)]
    cal_nbest: list[list[tuple[str, float]]] = []
    cal_texts: list[str] = []
    users: list[str] = []
    nulls: dict[str, list[list[tuple[str, float]]]] = {}
    decoded = []
    for s in subjects:
        d = decode_subject(s, sequences, n_best, rng, shuffle_rngs)
        decoded.append((s, d))
        cal_nbest += d.cal_nbest
        cal_texts += d.cal_texts
        for k, v in d.nulls.items():
            nulls.setdefault(k, []).extend(v)
        users += [s.name] * len(d.cal_texts)
        print_fn(f"{s.name}: {len(s.train)} calibration runs, {len(s.test)} test runs, "
                 f"held-out top-1 {np.mean([nb[0][0] == t for nb, t in zip(d.cal_nbest, d.cal_texts)]):.3f}")
    summary: dict[str, Any] = {
        "schema": "fidetype.p300-speller-demo/0.3",
        "dataset": "synthetic" if all(r.info.get("synthetic") for s in subjects for r in s.train) else P.DATASET_SLUG,
        "participants": len(subjects), "sequences": sequences, "alpha": alpha, "delta": delta,
        "calibration_characters": len(cal_texts),
        "calibration_top1_accuracy": float(np.mean([nb[0][0] == t for nb, t in zip(cal_nbest, cal_texts)])),
        "rule": f"sequence shuffle passes for >= {min_pass} of {n_shuffle_seeds} seeds, lag passes, automatic "
                f"controls pass; a control passes if commits <= floor({alpha:g} x n)",
        "guard_refused": None, "controls": {},
    }
    shuf_names = [f"sequence-shuffle#{k}" for k in range(n_shuffle_seeds)]
    n_null = len(cal_texts)
    allowed = int(math.floor(alpha * n_null + 1e-9))
    # The guard (its thresholds) does not depend on null_inputs; null_inputs only feed a control. So try the
    # seeds in order until calibrate returns a guard; a refusal by another control (uniform) ends the search.
    guard, sheet_seed, counts = None, None, {}
    for k, name in enumerate(shuf_names):
        try:
            guard = ft.calibrate(cal_nbest, cal_texts, null_inputs=nulls[name], alpha=alpha, delta=delta,
                                 decoder_name="fidetype-p300-lda-baseline", modality="eeg", null_trials=null_trials,
                                 users=users if len(set(users)) > 1 else None, seed=seed)
            sheet_seed = k
            break
        except ft.NullControlError as e:
            own = [c for c in e.report if c.name == "shuffled" and c.n == len(nulls[name])]  # the null_inputs row
            other = [c for c in e.report if c not in own and not c.passed]
            if own:
                counts[name] = own[0].n_commit
            if other or not own:
                summary["guard_refused"] = str(e.args[0])
                break
    if guard is not None:
        for name in [*shuf_names, "lag", "no-attention"]:
            counts[name] = int(sum(guard._decide_quiet(nb).action == "commit" for nb in nulls[name]))  # not logged
    shuf = [counts[n] for n in shuf_names if n in counts]
    if shuf:
        n_pass = sum(c <= allowed for c in shuf)
        summary["controls"]["sequence-shuffle"] = {
            "n": n_null, "allowed": allowed, "seeds": len(shuf), "commits_per_seed": shuf, "seeds_passed": n_pass,
            "median": float(np.median(shuf)), "min": min(shuf), "max": max(shuf), "role": CONTROLS["sequence-shuffle"],
            "passed": len(shuf) == n_shuffle_seeds and n_pass >= min_pass}
    for name in ("lag", "no-attention"):
        if name in counts:
            summary["controls"][name] = {"n": n_null, "allowed": allowed, "commits": counts[name],
                                         "role": CONTROLS[name], "passed": counts[name] <= allowed}
    summary["sheet_null_inputs_seed"] = sheet_seed
    if summary["guard_refused"] is None:
        sh = summary["controls"].get("sequence-shuffle")
        lag = summary["controls"].get("lag")
        if sh is None or not sh["passed"]:
            summary["guard_refused"] = (f"calibration refused: the sequence-shuffle control passes for "
                                        f"{sh['seeds_passed'] if sh else 0} of {n_shuffle_seeds} seeds (needs "
                                        f"{min_pass}; commits per seed {shuf}, allowed {allowed})")
        elif lag is None or not lag["passed"]:
            summary["guard_refused"] = (f"calibration refused: the lag control commits on "
                                        f"{lag['commits'] if lag else '?'}/{n_null} null inputs (allowed {allowed})")
    if summary["guard_refused"] is not None:
        guard = None
    for name, c in summary["controls"].items():
        if name == "sequence-shuffle":
            print_fn(f"null control {name} ({c['role']}): commits per seed {c['commits_per_seed']} of {c['n']}, "
                     f"allowed {c['allowed']}; {c['seeds_passed']}/{c['seeds']} seeds pass: "
                     f"{'PASS' if c['passed'] else 'FAIL'}")
        else:
            print_fn(f"null control {name} ({c['role']}): {c['commits']}/{c['n']} commits, allowed {c['allowed']}: "
                     f"{'PASS' if c['passed'] else 'FAIL'}")
    tmp = None
    if out is None:
        tmp = tempfile.TemporaryDirectory()
        nts_dir = Path(tmp.name)
    else:
        nts_dir = out / "nts"
        nts_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    lines = []
    try:
        n_file = 0
        for s, d in decoded:
            for r, lp, mi in d.test_runs:
                path = nts_dir / f"run-{n_file:03d}.jsonl"
                P.write_replay(path, r, lp, sequences=sequences, n_best=n_best,
                               meta=P.stream_meta(r, sequences=sequences, weights_sha256=d.weights_sha256[mi],
                                                  stream_id=f"bigp3bci-replay-{n_file:03d}"))
                n_file += 1
                hyps = read_hypotheses(path)  # the trust guard reads the stream, not the decoder
                acts, texts = [], []
                for k, nb in enumerate(hyps):
                    truth = r.item_labels[r.trial_target[k]] if r.trial_target[k] >= 0 else None
                    res = guard(nb) if guard is not None else None
                    act = res.action if res is not None else "withhold"
                    acts.append(act)
                    texts.append(None if res is None else
                                 (res.text if act == "commit" else (res.choices[0] if res.choices else None)))
                    rows.append({"user": s.name, "action": act, "text": None if res is None else res.text,
                                 "top1": nb[0][0], "item_top1": next((t for t, _ in nb if t), None),
                                 "shown": texts[-1], "truth": truth})
                lines.append((s.name, r.target_text(), render(acts, texts)))
    finally:
        if tmp is not None:
            tmp.cleanup()
    n = len(rows)
    commits = [x for x in rows if x["action"] == "commit"]
    offers = [x for x in rows if x["action"] == "offer"]
    wrong = sum(x["text"] != x["truth"] for x in commits)
    calibration, requirements = _participant_calibration(guard, cal_nbest, cal_texts, users, seed, alpha, delta)
    per_user = {name: dict(characters=0, commits=0, offers=0, wrong_commits=0, **fields)
                for name, fields in calibration.items()}
    for x in rows:
        u = per_user[x["user"]]
        u["characters"] += 1
        u["commits"] += x["action"] == "commit"
        u["offers"] += x["action"] == "offer"
        u["wrong_commits"] += x["action"] == "commit" and x["text"] != x["truth"]
    summary.update({
        "test_characters": n,
        "test_top1_accuracy": float(np.mean([x["top1"] == x["truth"] for x in rows])) if n else None,
        "test_item_accuracy": float(np.mean([x["item_top1"] == x["truth"] for x in rows])) if n else None,
        "test_no_selection_top1": sum(x["top1"] == "" for x in rows),
        "commit_rate": len(commits) / n if n else None,
        "offer_rate": len(offers) / n if n else None,
        "withhold_rate": (n - len(commits) - len(offers)) / n if n else None,
        "wrong_commits": wrong,
        "wrong_commit_rate": wrong / n if n else None,
        "wrong_among_commits": wrong / len(commits) if commits else None,
        "offer_first_choice_right": float(np.mean([x["shown"] == x["truth"] for x in offers])) if offers else None,
        "per_user": per_user,
        "participant_check": requirements,
        "config_id": guard.config_id if guard is not None else None,
        "commit_threshold": float(guard.sheet.commit_threshold) if guard is not None else None,
        "offer_null_control_passed": (bool(guard.sheet.offers.get("passed"))
                                      if guard is not None and guard.sheet.offers else None),
        "sheet_warnings": list(guard.sheet.warnings) if guard is not None else [],
    })
    for user, target, shown in lines:
        print_fn(f"  {user:>6}  intended {target!r:<14} shown {shown!r}")
    for index, participant in enumerate(per_user.values(), 1):
        print_fn(f"Participant {index}: {participant['calibration_status']}; "
                 f"{participant['ltt_items']} held-out calibration items "
                 f"(minimum at zero errors: {requirements['minimum_ltt_zero_errors']}); "
                 f"{participant['commits']} commits, {participant['wrong_commits']} wrong "
                 f"of {participant['characters']} test characters")
    if guard is None:
        print_fn(f"guard refused: {summary['guard_refused']}")
        print_fn(f"{n} test characters: decoder best-item accuracy {summary['test_item_accuracy']:.3f}; "
                 "nothing typed (no trust configuration)")
    else:
        print_fn(f"{n} test characters: top-1 accuracy {summary['test_top1_accuracy']:.3f} "
                 f"(best item {summary['test_item_accuracy']:.3f}); "
                 f"commit {len(commits)}, offer {len(offers)}, withhold {n - len(commits) - len(offers)}; "
                 f"wrong commits {wrong} ({summary['wrong_commit_rate']:.4f} of all characters; limit {alpha}; "
                 "an empirical check, see the docs)")
    if out is not None:
        out.mkdir(parents=True, exist_ok=True)
        if guard is not None:
            guard.save(out / "trust-config.json")
            guard.write_audit(out / "audit.jsonl")
            (out / "sheet.txt").write_text(str(guard.sheet) + "\n", encoding="utf-8")
        (out / "results.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def synthetic_subjects(n_subjects: int = 4, seed: int = 0, sequences: int = 3, n_cal: int = 10, n_test: int = 3,
                       amplitude: tuple[float, float] = (0.6, 2.0), **kw: Any) -> list[Subject]:
    """Synthetic participants: ``n_cal`` calibration runs and ``n_test`` test runs each (one word per run).

    The response amplitude differs per participant, so some participants are easy and some are hard.
    """
    rng = np.random.default_rng(seed)
    out = []
    for i in range(n_subjects):
        words = [str(w) for w in rng.choice(SYNTH_WORDS, size=n_cal + n_test)]
        amp = float(rng.uniform(*amplitude))
        runs = [P.synthetic_run(w, rng, sequences=sequences, amplitude=amp, **kw) for w in words]
        out.append(Subject(f"syn{i + 1:02d}", runs[:n_cal], runs[n_cal:]))
    return out


def load_subjects(root: Path, study: str = "A", paradigm: str = "RC", only: Sequence[str] | None = None,
                  print_fn: Any = print) -> list[Subject]:
    found = P.find_runs(root, study, paradigm)
    if not found:
        raise FileNotFoundError(f"no bigP3BCI Study{study} {paradigm} runs with Train and Test files under {root}")
    out = []
    for name, ph in sorted(found.items()):
        if only and name not in only:
            continue
        out.append(Subject(name, [P.read_run(f) for f in ph["train"]], [P.read_run(f) for f in ph["test"]]))
    print_fn(f"read {len(out)} participants from {root}")
    return out


def default_data() -> Path:
    base = Path(os.environ.get("FIDETYPE_DATA", str(Path.home() / "bci-data")))
    return base / "raw" / "bigp3bci" / "bigP3BCI-data"


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m fidetype.demo.p300_speller",
                                 description="P300 speller replay -> LDA classifier -> NTS -> trust guard -> text.")
    ap.add_argument("--data", type=Path, default=None,
                    help="bigP3BCI folder (default: $FIDETYPE_DATA/raw/bigp3bci/bigP3BCI-data)")
    ap.add_argument("--synthetic", action="store_true", help="use synthetic runs (no data needed)")
    ap.add_argument("--study", default="A")
    ap.add_argument("--paradigm", default="RC", help="RC (row-column), CB (checkerboard) or RD (random)")
    ap.add_argument("--subjects", nargs="*", default=None, help="participant folders to use (default: all)")
    ap.add_argument("--sequences", type=int, default=None,
                    help="flash sequences per character (default: all that the run has)")
    ap.add_argument("--alpha", type=float, default=ALPHA)
    ap.add_argument("--delta", type=float, default=DELTA)
    ap.add_argument("--nbest", type=int, default=5)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", type=Path, default=None, help="write NTS files, trust config, audit and results here")
    a = ap.parse_args(argv)
    if a.synthetic:
        subjects = synthetic_subjects(seed=a.seed)
    else:
        root = a.data or default_data()
        if not root.exists():
            print(f"no data at {root}. Download it (docs/p300-speller.md) or use --synthetic.", file=sys.stderr)
            return 2
        subjects = load_subjects(root, a.study, a.paradigm, a.subjects)
    run(subjects, sequences=a.sequences, alpha=a.alpha, delta=a.delta, n_best=a.nbest, out=a.out, seed=a.seed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
