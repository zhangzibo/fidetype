"""Generated CPU replay, using the label tests' synthetic registry and readers."""
import json
from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from tools.t12_speed import compare
from tools.t12_speed.test_labels import digest, generated, inputs, pin as label_pin, raw  # noqa: F401


def schedule(n):
    return tuple(compare.Checkpoint(digest("candidate"), i, digest(i)) for i in range(1, n + 1))


def pin(keys, kw):
    return digest(["t12-per-v1", kw["source_sha256"], kw["expected_sha256"], keys])


@pytest.fixture
def data(inputs):
    args, examples = inputs
    calls = dict(raw=0, labels=0)

    def read(file, i):
        day, role, p, _ = examples[file, i]
        assert role in ("selection_history", "selection")
        calls["raw"] += 1
        return file, i, raw(day, i, p.bins)

    def label(file, i):
        _, role, p, case = examples[file, i]
        assert role == "selection"
        calls["labels"] += 1
        return file, i, p.unit, case[0]

    return dict(args("selection"), read=read, read_label=label), calls


def predictions(batch):
    # The fixture has 24 eligible trials of each length, in stable session order.
    lengths = np.repeat([32, 36, 44], 24)[batch * 32:(batch + 1) * 32]
    frames = (lengths[-1] - 32) // 4 + 1
    paths = np.full((len(lengths), frames), 9)  # wrong nonblank in padding
    for i, length in enumerate(lengths):
        if length == 32:
            paths[i, 0] = 40
        elif length == 36:
            paths[i, :2] = [2, 2]  # collapse once
        else:
            paths[i, :] = [2, 0, 2, 1]  # blank separates the repeats
    return lengths, paths


def log_probs(paths):
    lp = np.eye(41, dtype=np.float32)[paths] * 10
    return lp - np.log(np.exp(lp).sum(axis=-1, keepdims=True))


def test_v2_order_padding_and_patience(data):
    kw, calls = data
    keys = schedule(22)
    seen = []

    def predict(key, batch, x, sessions):
        assert calls == dict(raw=960, labels=480)
        seen.append((key, batch))
        lengths, paths = predictions(batch)
        assert x.shape == (len(lengths), lengths[-1], 512) and x.dtype == np.float32
        assert sessions.dtype == np.int64
        assert sessions.tolist() == [i % 24 for i in range(32 * batch, 32 * batch + len(x))]
        for row, length in zip(x, lengths, strict=True):
            assert np.any(row[:length]) and not np.any(row[length:])
        x.fill(np.nan)  # do not corrupt cached rows
        if key.epoch == 1:
            paths.fill(0)
        return key, batch, log_probs(paths)

    winner, report = compare.select(keys, schedule_sha256=pin(keys, kw), predict=predict, **kw)
    assert seen == [(k, i) for k in keys for i in range(3)]
    assert winner == keys[1] and winner.checkpoint_sha256 == digest(2)
    assert repr(winner) == "<private T12 checkpoint>"
    assert json.loads(json.dumps(report, allow_nan=False)) == dict(
        epochs=22, best_epoch=2, early_stopped=True, eligible=72,
        excluded=dict(unknown=48, short=336, empty=24), phones=168, edits=48, per=48 / 168)


def test_pooled_not_mean_trial_per(data):
    kw, _ = data
    keys = schedule(22)

    def predict(key, batch, x, sessions):
        lengths, paths = predictions(batch)
        # Epoch 1 wins the trial average, epoch 2 wins the pooled edit count.
        omit = lengths == 44 if key.epoch == 1 else lengths != 44
        paths[omit] = 0
        return key, batch, log_probs(paths)

    winner, report = compare.select(keys, schedule_sha256=pin(keys, kw), predict=predict, **kw)
    assert winner == keys[1] and report["edits"] == 96


def test_improvement_after_19_ties_and_last_epoch(data):
    kw, _ = data
    keys = schedule(120)

    def predict(key, batch, x, sessions):
        lengths, paths = predictions(batch)
        paths[(lengths == 44) & (sessions >= key.epoch // 20)] = 0
        return key, batch, log_probs(paths)

    winner, report = compare.select(keys, schedule_sha256=pin(keys, kw), predict=predict, **kw)
    assert winner == keys[-1] and not report["early_stopped"]
    assert report["epochs"] == 120 and report["edits"] == 48 + 18 * 3


@pytest.mark.parametrize("n", [21, 23])
def test_premature_end_or_extra_epoch(data, n):
    kw, _ = data
    keys = schedule(n)
    seen = []

    def predict(key, batch, x, sessions):
        seen.append(key.epoch)
        _, paths = predictions(batch)
        if key.epoch == 1:
            paths.fill(0)
        return key, batch, log_probs(paths)

    with pytest.raises(ValueError, match="incomplete|after early stop"):
        compare.select(keys, schedule_sha256=pin(keys, kw), predict=predict, **kw)
    assert max(seen) == min(n, 22)


@pytest.mark.parametrize("bad", ["gap", "candidate", "reuse", "bool", "changed", "partial", "extra"])
def test_bad_schedule_before_access(data, bad):
    kw, calls = data
    keys = schedule(21)
    expected = pin(keys, kw)
    if bad == "partial":
        keys = keys[:-1]
    elif bad == "extra":
        keys = schedule(121)
    else:
        change = dict(gap=dict(epoch=2), candidate=dict(candidate_sha256=digest("other")),
                      reuse=dict(checkpoint_sha256=keys[1].checkpoint_sha256), bool=dict(epoch=True),
                      changed=dict(checkpoint_sha256=digest("swap")))
        keys = (keys[0]._replace(**change[bad]), *keys[1:])
    with pytest.raises(ValueError, match="schedule"):
        compare.select(keys, schedule_sha256=expected if bad == "changed" else pin(keys, kw),
                       predict=None, **kw)
    assert calls == dict(raw=0, labels=0)


@pytest.mark.parametrize("bad", ["wrong_candidate", "wrong_epoch", "wrong_pin", "wrong_batch",
                                  "omission", "dtype", "width", "frames", "nan", "logits", "exception"])
def test_invalid_prediction_cannot_select(data, bad):
    kw, _ = data
    keys = schedule(21)

    def predict(key, batch, x, sessions):
        _, paths = predictions(batch)
        lp = log_probs(paths)
        if batch != 2 or key.epoch != 21:
            return key, batch, lp
        if bad == "exception":
            raise RuntimeError("private-marker") from KeyError("private-detail")
        if bad == "wrong_candidate":
            key = key._replace(candidate_sha256=digest("other"))
        if bad == "wrong_epoch":
            key = keys[0]
        if bad == "wrong_pin":
            key = key._replace(checkpoint_sha256=digest("swap"))
        if bad == "nan":
            lp[-1, -1, 0] = np.nan
        lp = dict(omission=lp[:-1], dtype=lp.astype(float), width=lp[:, :, :-1],
                  frames=lp[:, :-1], logits=lp + 1).get(bad, lp)
        return key, batch + (bad == "wrong_batch"), lp

    with pytest.raises(ValueError, match="prediction|mismatch|probabilities") as exc:
        compare.select(keys, schedule_sha256=pin(keys, kw), predict=predict, **kw)
    assert exc.value.__cause__ is exc.value.__context__ is None
    assert "private" not in repr(exc.value)


def test_missing_last_label_before_any_prediction(data):
    kw, calls = data
    keys = schedule(21)
    label = kw["read_label"]

    def incomplete(file, i):
        result = label(file, i)
        if calls["labels"] != 480:
            return result

    kw["read_label"] = incomplete
    with pytest.raises(ValueError, match="label"):
        compare.select(keys, schedule_sha256=pin(keys, kw), predict=None, **kw)
    assert calls == dict(raw=960, labels=480)


def test_no_eligible_denominator(data, inputs):
    kw, calls = data
    _, examples = inputs
    keys = schedule(21)
    dictionary = b"unused AA"
    proofs = [(p.unit, digest([p.file_sha256, p.index, p.unit, case[0], not case[1], ()]))
              for _, role, p, case in examples.values() if role == "selection"]
    kw.update(cmu_bytes=dictionary, evidence=tuple(proofs),
              expected_sha256=label_pin("selection", kw["source_sha256"], proofs, dictionary))
    with pytest.raises(ValueError, match="empty selection"):
        compare.select(keys, schedule_sha256=pin(keys, kw), predict=None, **kw)
    assert calls == dict(raw=960, labels=480)
