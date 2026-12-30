"""Pinned source and generated aggregates only. No trainer imports or run files."""
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.t15_budget import schedule as s


def test_logged_minimum_is_not_applied(monkeypatch):
    def forbidden(*args):
        pytest.fail("unexpected run access")

    monkeypatch.setattr(s.c, "inputs", forbidden)
    report = s.check()
    assert report["run"] == "m4-13-long0-p1576-short"
    assert report["updates"] == 57500 and report["validations"] == 20
    assert report["quarters"] == [14375, 28750, 43125, 57500]
    assert report["final_logged_lr"] == 0.0001
    assert report["final_applied_lr"] == pytest.approx(0.00010000000378738038, abs=1e-18)
    assert report["excess"] == pytest.approx(3.787380375682228e-12, abs=1e-18)
    assert report["applied_minimum_met"] is False


def test_warmup_and_stretched_cosine():
    _, _, cfg = s._recipe()
    assert s._rate(0, cfg) == 0.005 / 1000
    assert s._rate(998, cfg) < s._rate(999, cfg) == s._rate(1000, cfg) == 0.005
    assert s._rate(1001, cfg) < 0.005
    assert s._rate(29250, cfg) == pytest.approx(0.00255)
    assert s._rate(57498, cfg) > s._rate(57499, cfg) > s._rate(57500, cfg)


@pytest.fixture(scope="module")
def generated():
    return s._generated(*s._recipe())


def test_validation_output_and_log_order(generated):
    log, raw = generated
    lines = log.splitlines()
    assert len(lines) == 1 + 575 + 20 + 1
    assert lines[-1].endswith(b" done")
    assert b'"train_loss"' in lines[-3] and lines[-2].endswith(b" best 0.1250@2875")
    rows = [json.loads(line) for line in raw.splitlines()]
    assert [r["step"] for r in rows] == list(range(2875, 57501, 2875))
    assert all(r["score"] == r["val_per"]["0"] for r in rows)
    assert rows[-1]["score"] > min(r["score"] for r in rows)
    assert s.c.duration(log, raw, 57500)["active_s"] == 57520


@pytest.mark.parametrize("bad", ["suffix", "split", "lookahead", "quarter", "field", "applied", "missing"])
def test_incompatible_evidence(generated, bad):
    log, raw = generated
    if bad == "missing":
        raw = b"\n".join(raw.splitlines()[:-1])
    else:
        old, new = {
            "suffix": (b"-p1576-short", b""),
            "split": (b"val_select", b"val_eval"),
            "lookahead": (b'"val_per": {"0"', b'"val_per": {"1"'),
            "quarter": (b'"report_point": true', b'"report_point": false'),
            "field": (b'"eval_sec"', b'"evaluation_seconds"'),
            "applied": (b'"lr": 0.0001,', b'"lr": 0.00010000000378738038,'),
        }[bad]
        assert old in log
        log, raw = log.replace(old, new), raw.replace(old, new)
    # duration indexes eval_sec before the full budget schema check.
    with pytest.raises(KeyError if bad == "field" else ValueError):
        s.c.duration(log, raw, 57500)


def test_nonfinite_warning_is_rejected_even_if_done(generated):
    log, raw = generated
    header, rest = log.split(b"\n", 1)
    warning = b"2000-01-01 00:00:01 non-finite loss at step 0"
    with pytest.raises(ValueError):
        s.c.duration(b"\n".join((header, warning, rest)), raw, 57500)


def test_offset_in_unlogged_update(monkeypatch):
    original = s.c.b.lr_at
    monkeypatch.setattr(s.c.b, "lr_at", lambda i, cfg: original(i + (i == 57499), cfg))
    with pytest.raises(ValueError):
        s.check()


def test_source_pin_before_parse(monkeypatch):
    read = Path.read_bytes

    def changed(path):
        data = read(path)
        return data + b"\n" if path.name == "train.py" else data

    monkeypatch.setattr(Path, "read_bytes", changed)
    with pytest.raises(ValueError, match="historical input changed"):
        s.check()
