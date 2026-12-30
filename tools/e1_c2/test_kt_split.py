"""Generated metadata and in-memory packets only. No holdout payload exists."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
try:
    from tools.e1_c2 import kt_labels, kt_split as kt
    from tools.e1_c2.test_kt_noise import evidence, signal  # noqa: F401
finally:
    sys.path.pop(0)


# Deliberately different run-number, UTC and delivery orders.
ORDER = (20, 3, 17, 7, 4, 18, 2, 8, 5, 9, 13, 10, 6, 11, 12, 1)
RESERVED = (14, 15, 16, 19, 22, 23)


@pytest.fixture(scope="module")
def runs(evidence):
    sessions, pins, noise = evidence
    train = tuple(kt.Run(i, "train", True, s.origin_us, p.n_samples, p.source_sha256,
                         p.samples_sha256, p.labels_sha256, h)
                  for i, s, p, h in zip(ORDER[:-1], sessions, pins, noise, strict=True))
    held = kt.Run(1, "holdout", True, 75_000_000, 200, "c" * 64, "d" * 64)
    return train + (held,)


def pin(runs):
    return kt.digest(runs, reserved=RESERVED)


def forbidden(*args, **kwargs):
    pytest.fail("unexpected access")


def refused(runs, expected, reserved=RESERVED):
    with pytest.raises(ValueError):
        kt.paired(runs, forbidden, forbidden, reserved=reserved, expected_sha256=expected)


def test_utc_order_and_paired_pools(runs, evidence):
    sessions, pins, _ = evidence
    delivered = tuple(sorted(runs, key=lambda r: r.number))
    train, held = kt.split(delivered, reserved=RESERVED, expected_sha256=pin(runs))
    assert tuple(r.number for r in train) == ORDER[:-1]
    assert held.number == ORDER[-1]
    labels, packets = [], []

    def read_labels(number):
        assert number == ORDER[len(labels)] and number != held.number
        labels.append(number)
        return sessions[len(labels) - 1]

    def read_packets(source):
        assert tuple(labels) == ORDER[:-1]
        i = len(packets)
        assert source == pins[i].source_sha256 and source != held.source_sha256
        packets.append(i)
        yield source, 0, signal(i, pins[i].n_samples)

    pools = kt.paired(delivered, read_labels, read_packets, reserved=RESERVED, expected_sha256=pin(runs))
    assert packets == list(range(15))
    assert pools.signal.lengths == pools.noise.lengths == tuple(range(401, 416))
    assert pools.signal._labels == pools.noise._labels


@pytest.mark.parametrize("number", [0, 14, 15, 16, 19, *range(21, 31), True, 20.0])
def test_protected_and_invalid_numbers_even_if_pinned(runs, number):
    bad = (replace(runs[0], number=number), *runs[1:])
    refused(bad, kt.digest(bad, reserved=()), reserved=())


@pytest.mark.parametrize("reserved", [None, [14], (True,), (30,), (22, 22), (20,), (1,), (7, 23)])
def test_conflict_or_malformed_hold(runs, reserved):
    expected = kt.digest(runs, reserved=reserved) if reserved is not None else pin(runs)
    refused(runs, expected, reserved)


@pytest.mark.parametrize("index,change", [
    (0, {"cleared": 1}), (-1, {"cleared": False}), (0, {"number": 3}),
    (0, {"role": "holdout"}), (-1, {"role": "train"}), (0, {"role": "validation"}),
    (3, {"labels_sha256": None}), (-1, {"labels_sha256": "e" * 64}),
    (-1, {"noise_sha256": "a" * 64}), (5, {"noise_sha256": "invalid"}),
    (1, {"source_sha256": "c" * 64}), (2, {"samples_sha256": "d" * 64}),
    (3, {"noise_sha256": "d" * 64}), (1, {"origin_us": 0}),
    (0, {"origin_us": False}), (0, {"origin_us": -1}),
    (0, {"n_samples": 8063}), (2, {"n_samples": 8064.0}), (-1, {"n_samples": 63}),
])
def test_bad_metadata_even_if_pinned(runs, index, change):
    bad = list(runs)
    bad[index] = replace(bad[index], **change)
    refused(tuple(bad), pin(tuple(bad)))


def test_touching_allowed_one_microsecond_overlap_fails(runs):
    end = runs[-2].origin_us + 500 * runs[-2].n_samples
    valid = (*runs[:-1], replace(runs[-1], origin_us=end))
    assert kt.split(valid, reserved=RESERVED, expected_sha256=pin(valid))[1] == valid[-1]
    bad = (*runs[:-1], replace(runs[-1], origin_us=end - 1))
    refused(bad, pin(bad))


def test_no_fallback_or_stale_pins(runs):
    for rows in (runs[:-1], runs + runs[:1]):
        refused(rows, pin(rows))
    refused(runs, None)
    refused(runs, pin(runs), reserved=())
    for field in ("samples_sha256", "labels_sha256", "noise_sha256"):
        refused((replace(runs[0], **{field: "f" * 64}), *runs[1:]), pin(runs))
    refused((*runs[:-1], replace(runs[-1], origin_us=runs[-1].origin_us + 1)), pin(runs))


@pytest.mark.parametrize("fault", ["role", "labels", "source", "clock", "length", "exception"])
def test_last_session_checked_before_pairing(runs, evidence, monkeypatch, fault):
    sessions = dict(zip(ORDER[:-1], evidence[0], strict=True))
    last = ORDER[-2]
    s = sessions[last]
    if fault == "role":
        s = replace(s, role="test")
    elif fault == "labels":
        s = replace(s, events=s.events[:-1])
    elif fault == "source":
        s = replace(s, source_sha256=sha256(b"other").hexdigest())
    elif fault == "clock":
        s = replace(s, origin_us=s.origin_us - 1)
    elif fault == "length":
        s = replace(s, n_samples=s.n_samples + 1)
    if fault != "labels":  # label pin alone must not override the source metadata
        runs = (*runs[:-2], replace(runs[-2], labels_sha256=kt_labels.digest(s)), runs[-1])
    sessions[last] = s
    seen = []

    def read(number):
        seen.append(number)
        if number == last and fault == "exception":
            raise RuntimeError(s.source_sha256)
        return sessions[number]

    monkeypatch.setattr(kt.kt_noise, "paired", forbidden)
    with pytest.raises(ValueError, match="unverified") as exc:
        kt.paired(runs, read, forbidden, reserved=RESERVED, expected_sha256=pin(runs))
    assert tuple(seen) == ORDER[:-1]
    assert exc.value.__context__ is None and s.source_sha256 not in str(exc.value)
