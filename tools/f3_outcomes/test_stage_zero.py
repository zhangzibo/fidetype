"""One in-memory integration of both generated stage-zero fixtures."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from test_h2_admission import controls, data, digest, forbidden, pins
from test_source_admission import pins as source_pins, source

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.f3_outcomes import stage_zero as stage  # noqa: E402


def test_generated_report_and_audit_isolation(source, data, monkeypatch):
    sessions, train, test = data
    trusted = pins(sessions, train)
    test_pin = digest(test)
    seen = []

    def read_train(key):
        seen.append(key)
        return key, train[key]

    def read_test(key):
        seen.append(key)
        return key, test[key]

    receipt = stage.audit(sessions, read_train, read_test, pins=trusted, test_sha256=test_pin)
    assert seen == [*train, *test]
    # Independent expected receipt, separate from the candidate passed to report.
    expected = stage.receipt_digest(stage.Receipt(trusted, test_pin, (0, 0, 1)))
    # An equivalent mapped cue still requires an independently audited raw pin.
    changed = train.copy()
    changed[next(iter(train))] = " aa."
    newer = pins(sessions, changed)
    updated = stage.audit(sessions, lambda k: (k, changed[k]), read_test, pins=newer, test_sha256=test_pin)
    new_digest = stage.receipt_digest(stage.Receipt(newer, test_pin, (0, 0, 1)))
    seen.clear()
    monkeypatch.setattr(stage.h2, "audit_overlap", forbidden)
    options = dict(controls=controls, pins=trusted, receipt=receipt, receipt_sha256=expected,
                   **source_pins(source))

    def report(reader=forbidden, **changes):
        return stage.report(*source, sessions, reader, **(options | changes))

    result = report(read_train)
    assert seen == list(train)
    assert result == dict(
        generated_only=True,
        source=dict(users=108, excluded_users=8, train_users=100, train_sessions=1036,
                    train_frames=sum(range(413, 1449)), train_keys=3108),
        target={b: dict(trials=5*b, frames=40*b, characters=20*b, frames_per_character=2.,
                        test_trials=50, repeated_test_trials=int(b == 24)) for b in (3, 12, 24)},
        config_sha256="f25d0b834b0fa9e3f1f68d23ea84fd63cf482187d4fa44b52ea4caa7d9eeb0d3")
    json.dumps(result, allow_nan=False)

    # Changes to private inputs and pins must not change the public recipe.
    with pytest.raises(ValueError, match="audit"):
        report(pins=newer)
    assert report(lambda k: (k, changed[k]), pins=newer, receipt=updated, receipt_sha256=new_digest) == result

    for bad in (None, receipt._replace(test_sha256="a" * 64), receipt._replace(counts=(0, 0, 0))):
        with pytest.raises(ValueError, match="audit"):
            report(receipt=bad)
    for changes in (dict(receipt_sha256=""), dict(metadata_sha256=None), dict(descriptors_sha256="f" * 64)):
        with pytest.raises(ValueError):
            report(**changes)

    drift = SimpleNamespace(session_layers=controls.session_layers,
                            schedule=lambda mode: list(controls.schedule(mode))[:-1])
    with pytest.raises(ValueError, match="schedule"):
        report(controls=drift)
    sessions[0].timestamps[-1] += 0.001
    with pytest.raises(ValueError, match="metadata"):
        report()
