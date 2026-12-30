"""Synthetic selection and endpoint counts with public M4-13 aggregate checks."""
from dataclasses import replace
from hashlib import sha1
import json
from pathlib import Path
import sys
from unittest.mock import patch

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.t15_smoothing import selection as s, test_paired as generated  # noqa: E402


def aggregate(name, blob):
    folder = ROOT / "experiments/2026-11-15-m4-13-long-train/results"
    raw = (folder / name).read_bytes().replace(b"\r\n", b"\n")
    assert sha1(b"blob %d\0" % len(raw) + raw).hexdigest() == blob
    return raw


@pytest.fixture(scope="module")
def evidence():
    raw = aggregate("val_select_curve.jsonl", "a390216f2da4bd9421d765f0c9c178faa8e035fd")
    curve = [json.loads(line) for line in raw.splitlines()]
    # Generated integer counts matching the 20 public ratios. The common
    # denominator is compatible with the curve, not authenticated by it.
    edits = (5117, 3816, 3220, 2955, 2796, 2725, 2611, 2565, 2519, 2514,
             2503, 2496, 2469, 2474, 2432, 2436, 2434, 2429, 2432, 2418)
    val = s.Validation(generated.units, generated.token(6000), 20083)
    causal, offline = [], []
    for i, (row, n) in enumerate(zip(curve, edits, strict=True)):
        assert row["step"] == (i + 1) * 5750
        assert row["score"] == row["val_per"]["0"] == n / val.phones
        point = s.Point("causal", row["step"], 0, val.digest(), 722, val.phones,
                        n, row["score"], row["val_loss"]["0"], s._BEST if i == 19 else None)
        causal.append(point)
        # An exact tie separated by one edit. Later loss is lower.
        k = 2100 if i in (7, 19) else 2101
        offline.append(replace(point, smoothing="centered", edits=k, per=k / val.phones,
                               loss=20.0 - i, checkpoint_sha256=generated.token(7000 + i)))
    return s.Evidence(val, tuple(causal), tuple(offline))


def arms():
    order = np.random.default_rng(0).permutation(generated.units).tolist()
    split = tuple(map(tuple, (order[:180], order[180:451], order[451:])))

    def bind(arm, pin):
        return replace(arm, checkpoint_sha256=pin, calibrated_checkpoint_sha256=pin, split=split)

    return bind(generated.arm(), s._BEST), bind(generated.arm(True), generated.token(7007))


def test_full_selection_and_aggregate_comparison(evidence):
    pin = evidence.digest()
    a, b = s.select(evidence, expected_sha256=pin)
    # Only verify published checkpoint metadata after choosing both winners.
    meta = json.loads(aggregate("eval.json", "1c8c2adc1c0d408e50dbfa358dfde2dcde5680f3"))
    assert a.step == meta["step"] == 115000
    assert a.checkpoint_sha256 == meta["checkpoint_sha256"]
    assert a.per == meta["val_select_per"]["0"] == 2418 / 20083
    assert b.step == 46000 and b.edits == 2100
    assert b.checkpoint_sha256 == generated.token(7007)
    report = s.compare(*arms(), evidence=evidence, expected_sha256=pin, roster=generated.roster)
    assert report["selection"]["centered"] == dict(step=46000, trials=722, phones=20083,
                                                    edits=2100, per=2100 / 20083)
    assert report["centered_offline"]["future_ms"] == 80
    assert report["causal"]["sorted_exact"] == 257
    text = json.dumps(report, allow_nan=False)
    for private in (pin, a.checkpoint_sha256, b.checkpoint_sha256, generated.units[0], evidence.validation.digest()):
        assert private not in text


def test_one_edit_beats_tie_even_when_display_per_equal(evidence):
    last = replace(evidence.centered[-1], edits=2099, per=2099 / 20083)
    assert round(last.per, 3) == round(evidence.centered[7].per, 3)
    changed = replace(evidence, centered=evidence.centered[:-1] + (last,))
    with pytest.raises(ValueError):
        s.select(changed, expected_sha256=evidence.digest())
    assert s.select(changed, expected_sha256=changed.digest())[1] is last
    first = replace(evidence.centered[0], edits=2099, per=2099 / 20083)
    tied = replace(changed, centered=(first,) + changed.centered[1:])
    assert s.select(tied, expected_sha256=tied.digest())[1] is first


@pytest.mark.parametrize("which", ["causal", "centered"])
@pytest.mark.parametrize("bad", ["missing", "duplicate", "extra", "swap", "early", "late"])
def test_schedule(evidence, which, bad):
    rows = getattr(evidence, which)
    changed = dict(missing=rows[:-1], duplicate=(rows[1],) + rows[1:], extra=rows + rows[:1],
                   swap=(rows[1], rows[0]) + rows[2:], early=(replace(rows[0], step=5749),) + rows[1:],
                   late=rows[:-1] + (replace(rows[-1], step=115001),))[bad]
    e = replace(evidence, **{which: changed})
    with pytest.raises(ValueError):
        s.select(e, expected_sha256=e.digest())


@pytest.mark.parametrize("change", [
    dict(lookahead_bins=False), dict(lookahead_bins=4),
    dict(step=5750.), dict(trials=721), dict(trials=722.), dict(phones=20084),
    dict(edits=True), dict(edits=-1), dict(edits=2101.), dict(per=.105), dict(loss=-1.),
    dict(smoothing="causal"), dict(checkpoint_sha256=None), dict(checkpoint_sha256="bad"),
    dict(checkpoint_sha256=s._BEST), dict(checkpoint_sha256=generated.token(7007)),
    dict(val_select_sha256=generated.token(80)),
])
def test_malformed_or_substituted_nonwinning_point(evidence, change):
    e = replace(evidence, centered=(replace(evidence.centered[0], **change),) + evidence.centered[1:])
    with pytest.raises(ValueError):
        s.select(e, expected_sha256=e.digest())


@pytest.mark.parametrize("field", ["per", "loss"])
def test_nonfinite(evidence, field):
    bad = replace(evidence.centered[0], **{field: float("nan")})
    with pytest.raises(ValueError):
        s.select(replace(evidence, centered=(bad,) + evidence.centered[1:]), expected_sha256=evidence.digest())


@pytest.mark.parametrize("change", [dict(checkpoint_sha256=generated.token(72)), dict(loss=1.),
                                     dict(edits=2417, per=2417 / 20083)])
def test_published_history_cannot_be_replaced(evidence, change):
    e = replace(evidence, causal=evidence.causal[:-1] + (replace(evidence.causal[-1], **change),))
    with pytest.raises(ValueError):
        s.select(e, expected_sha256=e.digest())


@pytest.mark.parametrize("change", [
    dict(units=generated.units[::-1]), dict(units=generated.units[:-1] + generated.units[:1]),
    dict(units=generated.units[1:]), dict(references_sha256=generated.token(18)), dict(phones=20084),
])
def test_validation_identity(evidence, change):
    e = replace(evidence, validation=replace(evidence.validation, **change))
    with pytest.raises(ValueError):
        s.select(e, expected_sha256=e.digest())


@pytest.mark.parametrize("bad", ["swap", "calibration", "decode", "later_tie", "same_wrong_split"])
def test_fail_before_endpoint_scoring(evidence, bad):
    a, b = arms()
    later = evidence.centered[-1].checkpoint_sha256
    if bad == "swap":
        a, b = b, a
    elif bad == "calibration":
        b = replace(b, calibrated_checkpoint_sha256=later)
    elif bad == "decode":
        b = replace(b, checkpoint_sha256=later)
    elif bad == "later_tie":
        b = replace(b, checkpoint_sha256=later, calibrated_checkpoint_sha256=later)
    else:
        a, b = (replace(x, split=generated.split) for x in (a, b))
    with patch.object(s.paired, "compare") as score, pytest.raises(ValueError):
        s.compare(a, b, evidence=evidence, expected_sha256=evidence.digest(), roster=())
    score.assert_not_called()


def test_evaluation_overlap(evidence):
    roster = (replace(generated.roster[0], unit=generated.units[0]),) + generated.roster[1:]
    with patch.object(s.paired, "_score") as score, pytest.raises(ValueError):
        s.compare(*arms(), evidence=evidence, expected_sha256=evidence.digest(), roster=roster)
    score.assert_not_called()
