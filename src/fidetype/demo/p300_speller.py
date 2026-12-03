"""P300 speller end to end: replay -> simple classifier -> NTS -> trust guard -> text.

One command::

    python -m fidetype.demo.p300_speller --synthetic            # no data needed
    python -m fidetype.demo.p300_speller --data <bigP3BCI folder>

Steps (docs/p300-speller.md):

1. **Replay.** Read the speller runs of each participant
   (:mod:`fidetype.adapters.bigp3bci`; or make synthetic runs).
2. **Classifier.** Per participant, fit the reference decoder
   (:class:`~fidetype.adapters.bigp3bci.FlashLda`) on the calibration
   runs. Leave-one-run-out scores on the calibration runs give held-out
   n-best lists to calibrate the trust layer.
3. **NTS.** Decode each test run and write it as NTS JSON Lines (flashes as
   ``fidetype.stimulus`` events, one frame and one ``hypothesis`` per
   character).
4. **Trust guard.** Calibrate one guard on the pooled held-out n-best lists
   (:func:`fidetype.trust.calibrate`, n-best route; null input = "no
   attention": every flash gets a held-out non-target score). Then read the test streams back and
   let the guard decide each character: commit, offer or withhold.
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
    null_nbest: list[list[tuple[str, float]]] = field(default_factory=list)
    shuffled_nbest: list[list[tuple[str, float]]] = field(default_factory=list)
    test_runs: list[tuple[P.P300Run, np.ndarray]] = field(default_factory=list)
    weights_sha256: str | None = None


def _xy(runs: Sequence[P.P300Run]) -> tuple[np.ndarray, np.ndarray]:
    X, y = [], []
    for r in runs:
        keep = r.flash_trial >= 0
        X.append(P.flash_features(r)[keep])
        y.append(r.flash_is_target[keep])
    return np.vstack(X), np.concatenate(y)


def decode_subject(s: Subject, sequences: int | None, n_best: int, rng: np.random.Generator) -> Decoded:
    """Leave-one-run-out on the calibration runs, then the final model on the test runs."""
    out = Decoded()
    if len(s.train) < 2:
        raise ValueError(f"{s.name}: needs at least 2 calibration runs")
    feats = [P.flash_features(r) for r in s.train]
    cv_scores: list[np.ndarray] = []
    for i, r in enumerate(s.train):
        others = [j for j in range(len(s.train)) if j != i]
        X = np.vstack([feats[j][s.train[j].flash_trial >= 0] for j in others])
        y = np.concatenate([s.train[j].flash_is_target[s.train[j].flash_trial >= 0] for j in others])
        cv_scores.append(P.FlashLda.fit(X, y).score(feats[i]))
    keep = [r.flash_trial >= 0 for r in s.train]
    s_all = np.concatenate([c[k] for c, k in zip(cv_scores, keep)])
    y_all = np.concatenate([r.flash_is_target[k] for r, k in zip(s.train, keep)])
    X, y = _xy(s.train)
    model = P.FlashLda.fit(X, y).fit_scores(s_all, y_all)  # score model from held-out scores
    nontarget = s_all[~y_all]
    for r, sc in zip(s.train, cv_scores):
        llr = model.llr(sc)
        lp = P.item_log_posteriors(r, llr, sequences)
        # null input 1, "no attention": every flash gets a held-out non-target score (no P300 anywhere)
        lp_null = P.item_log_posteriors(r, model.llr(rng.choice(nontarget, size=len(sc))), sequences)
        # null input 2, "shuffled": the trial's own flash scores, shuffled over its flashes (a diagnostic)
        shuffled = llr.copy()
        for f in P.trial_flashes(r):
            shuffled[f] = llr[rng.permutation(f)]
        lp_shuf = P.item_log_posteriors(r, shuffled, sequences)
        for k in range(r.n_trials):
            if r.trial_target[k] < 0:
                continue
            out.cal_nbest.append(P.nbest(lp[k], P.vocab(r), n_best))
            out.cal_texts.append(r.item_labels[r.trial_target[k]])
            out.null_nbest.append(P.nbest(lp_null[k], P.vocab(r), n_best))
            out.shuffled_nbest.append(P.nbest(lp_shuf[k], P.vocab(r), n_best))
    out.weights_sha256 = model.weights_sha256()
    for r in s.test:
        out.test_runs.append((r, P.item_log_posteriors(r, model.llr(model.score(P.flash_features(r))), sequences)))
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
        elif a == "offer":
            parts.append(f"({P.item_text(t or '')})")
        else:
            parts.append("_")
    return "".join(parts)


def run(subjects: Sequence[Subject], *, sequences: int | None = None, alpha: float = ALPHA, delta: float = DELTA,
        n_best: int = 5, out: Path | None = None, seed: int = 0, null_trials: int = 300,
        print_fn: Any = print) -> dict[str, Any]:
    """The whole pipeline. Return the result summary (also written to ``out/results.json``)."""
    import tempfile

    import fidetype.trust as ft

    rng = np.random.default_rng(seed)
    cal_nbest, cal_texts, null_nbest, shuf_nbest, users = [], [], [], [], []
    decoded = []
    for s in subjects:
        d = decode_subject(s, sequences, n_best, rng)
        decoded.append((s, d))
        cal_nbest += d.cal_nbest
        cal_texts += d.cal_texts
        null_nbest += d.null_nbest
        shuf_nbest += d.shuffled_nbest
        users += [s.name] * len(d.cal_texts)
        print_fn(f"{s.name}: {len(s.train)} calibration runs, {len(s.test)} test runs, "
                 f"held-out top-1 {np.mean([nb[0][0] == t for nb, t in zip(d.cal_nbest, d.cal_texts)]):.3f}")
    guard = ft.calibrate(cal_nbest, cal_texts, null_inputs=null_nbest, alpha=alpha, delta=delta,
                         decoder_name="fidetype-p300-lda-baseline", modality="eeg", null_trials=null_trials,
                         users=users if len(set(users)) > 1 else None, seed=seed)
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
            for r, lp in d.test_runs:
                path = nts_dir / f"run-{n_file:03d}.jsonl"
                n_file += 1
                P.write_replay(path, r, lp, sequences=sequences, n_best=n_best,
                               meta=P.stream_meta(r, sequences=sequences,
                                                  weights_sha256=d.weights_sha256,
                                                  stream_id=f"bigp3bci-replay-{n_file:03d}"))
                hyps = read_hypotheses(path)  # the trust guard reads the stream, not the decoder
                acts, texts = [], []
                for k, nb in enumerate(hyps):
                    res = guard(nb)
                    truth = r.item_labels[r.trial_target[k]] if r.trial_target[k] >= 0 else None
                    acts.append(res.action)
                    texts.append(res.text if res.action == "commit" else (res.choices[0] if res.choices else None))
                    rows.append({"user": s.name, "action": res.action, "text": res.text, "top1": nb[0][0],
                                 "item_top1": next((t for t, _ in nb if t), None), "shown": texts[-1],
                                 "truth": truth, "p_top1": res.p_top1})
                lines.append((s.name, r.target_text(), render(acts, texts)))
    finally:
        if tmp is not None:
            tmp.cleanup()
    n = len(rows)
    commits = [x for x in rows if x["action"] == "commit"]
    offers = [x for x in rows if x["action"] == "offer"]
    wrong = sum(x["text"] != x["truth"] for x in commits)
    summary = {
        "schema": "fidetype.p300-speller-demo/0.1",
        "dataset": "synthetic" if all(r.info.get("synthetic") for s in subjects for r in s.train) else P.DATASET_SLUG,
        "participants": len(subjects), "sequences": sequences, "alpha": alpha, "delta": delta,
        "calibration_characters": len(cal_texts),
        "calibration_top1_accuracy": float(np.mean([nb[0][0] == t for nb, t in zip(cal_nbest, cal_texts)])),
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
        "config_id": guard.config_id,
    }
    for user, target, shown in lines:
        print_fn(f"  {user:>6}  intended {target!r:<14} shown {shown!r}")
    print_fn(f"{n} test characters: top-1 accuracy {summary['test_top1_accuracy']:.3f} "
             f"(best item {summary['test_item_accuracy']:.3f}); "
             f"commit {len(commits)}, offer {len(offers)}, withhold {n - len(commits) - len(offers)}; "
             f"wrong commits {wrong} ({summary['wrong_commit_rate']:.4f} of all characters; target <= {alpha})")
    if out is not None:
        out.mkdir(parents=True, exist_ok=True)
        guard.save(out / "trust-config.json")
        guard.write_audit(out / "audit.jsonl")
        (out / "sheet.txt").write_text(str(guard.sheet) + "\n", encoding="utf-8")
    # A diagnostic after the audit is written: commits on the shuffled-flash null (strong responses on random
    # flashes). It is not the calibration null; docs/p300-speller.md says why.
    n_shuf = sum(guard(nb).action == "commit" for nb in shuf_nbest)
    summary["shuffled_null_commits"], summary["shuffled_null_inputs"] = n_shuf, len(shuf_nbest)
    print_fn(f"diagnostic: commits on the shuffled-flash null input {n_shuf}/{len(shuf_nbest)}")
    if out is not None:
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
