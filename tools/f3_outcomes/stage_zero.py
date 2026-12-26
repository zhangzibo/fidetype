"""Generated P15-67 stage-zero counts only. No execution or admission grant.

In the isolated audit use
    receipt = audit(sessions, read_train, read_test, pins=h2_pins, test_sha256=test_pin)
An independent verifier checks the audit against the original pinned inputs
and retains receipt_digest(receipt). Never trust a digest supplied with a
candidate receipt. The training-side check takes no test reader:
    report(*source_inputs, sessions, read_train, controls=controls,
           metadata_sha256=metadata_pin, descriptors_sha256=files_pin,
           pins=h2_pins, receipt=receipt, receipt_sha256=verified_digest)

The caller authenticates all input pins, the injected controls module and its
public configuration. The public digest identifies the intended recipe and
checks the emitted schedule. It cannot attest which code ran or verify data.
"""

from typing import NamedTuple

from . import h2_admission as h2, source_admission as source

# Git contents at 7770d8f2, reference revision, and canonical digest of the
# P15-54 roles/trunk/model/target/rules/stability sections (plan overrides apply).
_PLAN = "2fccf8cdf1fe034dd349c6cf297fecf02c712f62e14567213ed610306084a037"
_CONTROLS = "0dfb2b55c9cf7f73971e688dd50a8a9ca5616a85a2eedcaa8ceaab6b9f3f566c"
_REFERENCE = "f22fb254d3bf136f1c509745e5590e0cb9716a71"
_TARGET = "2d393af788cb9be692579105933189ec8af213616b57388a8d9a0bc4b28139b9"
_CONFIG = "f25d0b834b0fa9e3f1f68d23ea84fd63cf482187d4fa44b52ea4caa7d9eeb0d3"
_BUDGETS = (3, 12, 24)


class Receipt(NamedTuple):
    pins: h2.Pins
    test_sha256: str
    counts: tuple[int, int, int]


def audit(sessions, read_train, read_test, *, pins, test_sha256):
    counts = h2.audit_overlap(sessions, read_train, read_test, pins=pins, test_sha256=test_sha256)
    return Receipt(pins, test_sha256, tuple(counts[b] for b in _BUDGETS))


def receipt_digest(receipt):
    return source.digest(["p15-67-overlap-v1", _CONFIG, _BUDGETS, receipt])


def _verify(receipt, expected, pins):
    if (type(receipt) is not Receipt or type(receipt.pins) is not h2.Pins or type(pins) is not h2.Pins
            or not all(map(h2._pin, (*receipt.pins, *pins, receipt.test_sha256, expected)))
            or receipt.pins != pins or type(receipt.counts) is not tuple
            or not all(type(n) is int for n in receipt.counts) or receipt.counts != (0, 0, 1)
            or receipt_digest(receipt) != expected):
        raise ValueError("unverified overlap audit")


def report(index, splits, producer, descriptors, sessions, read_train, *, controls,
           metadata_sha256, descriptors_sha256, pins, receipt, receipt_sha256):
    _verify(receipt, receipt_sha256, pins)
    _, counts = source.admit(index, splits, producer, descriptors, controls=controls,
                             metadata_sha256=metadata_sha256, descriptors_sha256=descriptors_sha256)
    config = source.digest(["p15-67-stage-zero-v1", _PLAN, _CONTROLS, _REFERENCE, _TARGET,
                            counts.pop("source_config_sha256"), list(controls.schedule("emg"))])
    if config != _CONFIG:
        raise ValueError("unexpected public configuration or schedule")
    budgets = h2.admit(sessions, read_train, pins=pins, vocab=index["vocab"], controls=controls)
    for b, n in zip(_BUDGETS, receipt.counts):
        budgets[b].update(test_trials=50, repeated_test_trials=n)
    return dict(generated_only=True, source=counts, target=budgets, config_sha256=config)
