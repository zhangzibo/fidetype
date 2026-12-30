"""Generated P14-27 evidence only. No checkpoint, corpus or trial files."""
from dataclasses import replace
from pathlib import Path
import sys
from unittest.mock import patch

import numpy as np
import pytest
from fidetype.lm.phoneme_words import PronLexicon

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.t15_smoothing import calibration as c, test_paired as gen, test_scoring as synth  # noqa: E402

IDS = (2, 3, 4, 5, 6)
LP = synth.frames(IDS)
SYMBOLS = "".join(c.b.SYMBOL_VOCAB[i] for i in IDS)


def batch(refs, trials):
    # Decoder.log_probs is replaced by a known five-frame posterior.
    return (np.zeros((len(refs), 1)), np.array([r.session for r in refs]),
            np.array([t.bins for t in trials]), refs)


@pytest.fixture(scope="module")
def held():
    # Preserve the published aggregate dimensions with invented references.
    refs = tuple(c.scoring.Reference(t.unit, 0, (2,) * t.phones,
                                     "a " * (t.words - 1) + "b" * (t.chars - 2 * (t.words - 1)))
                 for t in gen.roster)
    roster = tuple(replace(t, reference=r.digest()) for t, r in zip(gen.roster, refs))
    return roster, refs


@pytest.fixture(scope="module")
def example(held):
    words = c.scoring.Words(PronLexicon({"one": [SYMBOLS], "two": [SYMBOLS[::-1]]}),
                            {"one": -1., "two": -1.}, lambda _: -1.)
    refs = tuple(c.scoring.Reference(u, i // 17, IDS, "One!") for i, u in enumerate(gen.units))
    trials = tuple(c.paired.Trial(r.unit, r.digest(), 5, 1, 3, 30) for r in refs)
    val = c.selection.Validation(gen.units, c.selection._digest(trials), 722 * 5)
    pin = gen.token(9000)
    point = c.selection.Point("centered", 5750, 0, val.digest(), 722, val.phones, 0, 0., 1., pin)
    return dict(decoder=c.checkpoint.Decoder(point, None), checkpoint_sha256=pin, validation=val,
                trials=trials, words=words, roster=held[0],
                batches=[batch(refs[:207], trials[:207]), batch(refs[207:], trials[207:])])


def matrices(x, sess, lengths):
    return tuple(LP.copy() for _ in x)


@pytest.fixture(scope="module")
def fitted(example):
    saved, issued = [], []
    sdk = c.trust.calibrate

    def decode(*args):
        lp = matrices(*args)
        issued.extend(lp)
        return lp

    def observe(xs, texts, **kw):
        assert all(x is y for x, y in zip(xs, issued, strict=True))
        assert len(xs) == 722 and texts == ["one"] * 722 and kw["stream_texts"] == [SYMBOLS] * 722
        saved.append(sdk(xs, texts, **kw))
        return saved[-1]

    with patch.object(c.checkpoint.Decoder, "log_probs", side_effect=decode), \
            patch.object(c.trust, "calibrate", side_effect=observe), patch.object(c.scoring, "score") as score:
        evaluate = c.calibrate(**example)
        score.assert_not_called()
    guard, = saved
    return evaluate, guard


def test_sdk_calibration_and_deferred_arm(example, held, fitted):
    evaluate, guard = fitted
    assert guard._user_decode is example["words"]
    assert guard.config.recipe["frame_temperature"] == "fitted on stream_texts"
    assert guard.sheet.n_items == 722 and guard.sheet.seed == 0
    assert [(r.name, r.n, r.passed) for r in guard.sheet.controls] == [
        ("uniform", 300, True), ("shuffled", 300, True)]
    # Exercise the actual sorted decision path on one tiny generated posterior.
    r = c.scoring.Reference(gen.token(8000), 0, IDS, "one")
    t = c.paired.Trial(r.unit, r.digest(), 5, 1, 3, 30)
    with patch.object(c.checkpoint.Decoder, "log_probs", side_effect=matrices):
        row, = c.scoring.score(example["decoder"], *batch((r,), (t,))[:3], trials=(t,), references=(r,),
                               guard=guard, config_id=guard.config_id,
                               calibrated_checkpoint_sha256=example["checkpoint_sha256"])
    assert row.commit == "correct" and row.phone_edits == row.word_edits == 0
    # Stub only the large held scoring batches. Exercise the real safe-wpm/0.1 bridge.
    roster, refs = held
    rows = tuple(replace(row, trial=t) for row, t in zip(gen.arm(True).rows, roster))
    with patch.object(c.scoring, "score", side_effect=[rows[:100], rows[100:]]) as score:
        arm = evaluate([batch(refs[:100], roster[:100]), batch(refs[100:], roster[100:])])
    for call in score.call_args_list:
        assert call.args[0] is example["decoder"] and call.kwargs["guard"] is guard
        assert call.kwargs["calibrated_checkpoint_sha256"] == example["checkpoint_sha256"]
    order = tuple(np.random.default_rng(0).permutation(gen.units))
    assert arm.split == (order[:180], order[180:451], order[451:])
    assert arm.rows == rows and arm.sheet == guard.sheet.to_dict()
    assert arm.checkpoint_sha256 == arm.calibrated_checkpoint_sha256 == example["checkpoint_sha256"]
    assert c.paired._score(arm, "centered", roster)["future_ms"] == 80


@pytest.mark.parametrize("issue", ["checkpoint", "validation", "order", "duplicate", "overlap", "incomplete",
                                   "session", "length", "reference", "phones", "short", "extra", "missing"])
def test_reject_before_fit(example, issue):
    data = example.copy()
    first, last = data["batches"]
    x, sess, lengths, refs = last
    trials = data["trials"]
    if issue == "checkpoint":
        data["checkpoint_sha256"] = gen.token(2)
    elif issue == "validation":
        data["validation"] = replace(data["validation"], references_sha256=gen.token(3))
    elif issue == "order":
        data["batches"] = [last, first]
    elif issue == "duplicate":
        data["roster"] = data["roster"][:-1] + data["roster"][:1]
    elif issue == "overlap":
        data["roster"] = data["roster"][:-1] + (replace(data["roster"][-1], unit=gen.units[-1]),)
    elif issue == "incomplete":
        data["trials"] = trials[:-1]
    elif issue == "session":
        data["batches"] = [first, (x, sess + 1, lengths, refs)]
    elif issue == "length":
        data["batches"] = [first, (x, sess, lengths + 1, refs)]
    elif issue in ("reference", "phones"):
        bad = replace(refs[-1], **(dict(words="two") if issue == "reference" else dict(phones=(1,))))
        data["batches"] = [first, (x, sess, lengths, refs[:-1] + (bad,))]
    elif issue == "short":
        data["batches"] = [first]
    elif issue == "extra":
        data["batches"] = [first, last, first]
    else:
        data["batches"] = []
    with patch.object(c.checkpoint.Decoder, "log_probs", side_effect=matrices), \
            patch.object(c.trust, "calibrate") as fit, pytest.raises(ValueError):
        c.calibrate(**data)
    fit.assert_not_called()


@pytest.mark.parametrize("issue", ["arm", "pin", "uniform", "shuffled", "missing", "ltt", "split", "threshold", "lambda"])
def test_no_reuse_or_failed_controls(example, fitted, issue):
    _, guard = fitted
    data = example.copy()
    sh = guard.sheet
    if issue in ("arm", "pin"):
        p = data["decoder"].winner
        if issue == "arm":
            p = replace(p, smoothing="causal")
        else:
            data["checkpoint_sha256"] = gen.token(4)
            p = replace(p, checkpoint_sha256=data["checkpoint_sha256"])
        data["decoder"] = replace(data["decoder"], winner=p)
    elif issue in ("uniform", "shuffled"):
        sh = replace(sh, controls=tuple(replace(r, n_commit=16) if r.name == issue else r for r in sh.controls))
    elif issue == "missing":
        sh = replace(sh, controls=sh.controls[:1])
    elif issue == "threshold":
        sh = replace(sh, commit_threshold=.7)
    elif issue == "lambda":
        sh = replace(sh, lambda_hat=.1)
    elif issue == "ltt":
        sh = replace(sh, feasible=False)
    else:
        sh = replace(sh, n_policy=270, n_ltt=272)
    with patch.object(guard, "sheet", sh), patch.object(c, "_fit", return_value=guard), pytest.raises(ValueError):
        c.calibrate(**data)


@pytest.mark.parametrize("bad", [LP[:-1], LP + 1., LP.astype(float), LP * np.nan])
def test_posterior_checks(example, bad):
    with patch.object(c.checkpoint.Decoder, "log_probs", return_value=(bad,) * 207), \
            patch.object(c.trust, "calibrate") as fit, pytest.raises(ValueError):
        c.calibrate(**example)
    fit.assert_not_called()


def test_sdk_refusal_and_private_errors(example):
    for error in (c.trust.NullControlError("marker", []), OSError("marker")):
        with patch.object(c.trust, "calibrate", side_effect=error), \
                patch.object(c.checkpoint.Decoder, "log_probs", side_effect=matrices), pytest.raises(ValueError) as ex:
            c.calibrate(**example)
        assert ("null controls" in str(ex.value)) == isinstance(error, c.trust.NullControlError)
        assert "marker" not in str(ex.value) and ex.value.__context__ is ex.value.__cause__ is None


def test_missing_or_wrong_evaluation(held, fitted):
    evaluate, _ = fitted
    roster, refs = held
    with pytest.raises(ValueError):
        evaluate([])
    with patch.object(c.scoring, "score") as score, pytest.raises(ValueError):
        evaluate([batch(refs[::-1], roster)])
    score.assert_not_called()
