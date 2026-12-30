"""Generated bins and words only. Unit metadata comes from the public SDK split."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from fidetype.benchmark import scorecard, tracks
from tools.t12_speed import full_track


@pytest.fixture
def roster():
    entries = tracks.load_split(full_track.TRACK)["entries"]
    return tuple([e for e in entries if e["s"] == role] for role in ("cal", "test"))


def forbidden(*args):
    pytest.fail("premature or forbidden access")


def bins(n):
    x = np.zeros((n, 512), dtype=np.float16)
    x[:, 0] = np.arange(1, n + 1)
    x[:, -1] = -x[:, 0]
    return x


def test_frozen_full_replay(roster):
    cal, test = roster
    rows = {e["h"]: (e["g"], 4 + i % 3) for i, e in enumerate(cal + test)}
    reads, labels, calls = [], [], []
    fits = 0

    def features(h):
        reads.append(h)
        g, n = rows[h]
        return h, g, n, bins(n)

    def reference(h):
        if len(labels) >= 880:
            assert len(calls) == 3 * 880
        labels.append(h)
        return h, "amber plum" if len(labels) <= 880 else "jade fig pear"

    def fit(stream):
        nonlocal fits
        fits += 1
        for (h, g, x, text), entry in zip(stream, cal, strict=True):
            assert (h, g, text) == (entry["h"], entry["g"], "amber plum")
            assert x.dtype == np.float32 and np.array_equal(x, bins(rows[h][1]))
        assert len(reads) == len(labels) == 880

        def policy(h, g, x):
            i, j = divmod(len(calls), 3)
            assert (h, g) == (test[i]["h"], test[i]["g"])
            assert x.dtype == np.float32 and len(labels) == 880
            calls.append(h)
            original = bins(rows[h][1])
            seed = int.from_bytes(hashlib.sha256(h.encode()).digest()[:4], "big")
            shuffled = np.random.default_rng(seed).permutation(original, axis=0)
            assert np.array_equal(x, (original, shuffled, np.zeros_like(original))[j])
            ordered = np.array_equal(x, original)
            x.fill(0)  # A decoder's scratch use must not corrupt the other conditions.
            if ordered:
                return scorecard.unit_row(h, ["jade fig pear"], commit_events=["jade", "fig"],
                                          complete=False)
            return scorecard.unit_row(h, ["melon"], action="offer")

        return policy

    result = full_track.replay(cal[::-1], test[::-1], features=features, reference=reference, fit=fit)
    assert fits == 1 and reads == labels == list(rows)
    assert result["generated_only"] and result["n_cal"] == result["coverage"]["n_covered"] == 880
    assert not result["coverage"]["partial"] and result["n_sessions"] == 24
    assert result["ci"]["unit_name"] == "session" and result["ci"]["B"] == 2000
    assert result["controls"]["passed"] and result["cer"]["value"] == 0
    speed = result["safe_wpm_v02"]
    assert speed["definition"] == "safe-wpm/0.2"
    assert speed["status"] == "not-certified" and speed["value"] is None
    assert speed["n_prefix_commits"] == speed["n_correct_commits"] == 880
    assert speed["committed_correct_words"] == 1760 and speed["total_words"] == 2640
    assert speed["minutes_reading"] == pytest.approx(880 * 1.6 / 60)
    seconds = sum(rows[e["h"]][1] for e in test) * .02
    assert speed["minutes_neural"] == pytest.approx(seconds / 60)
    assert speed["unguarded_wpm"] == pytest.approx(60 * 1760 / (seconds + 880 * 1.6))
    public = json.dumps(result, allow_nan=False)
    assert all(s not in public for s in ("jade", "plum", "melon", "pear"))
    assert all(e[k] not in public for e in cal + test for k in ("h", "g", "fp"))


def run(roster, policy, *, fit=None, features=None, reference=None):
    groups = {e["h"]: e["g"] for part in roster for e in part}

    def consume(stream):
        for _ in stream:
            pass
        return policy

    return full_track.replay(*roster, fit=fit or consume,
                             features=features or (lambda h: (h, groups[h], 4, bins(4))),
                             reference=reference or (lambda h: (h, "mint plum")))


@pytest.mark.parametrize("failure", ["null_commit", "shuffled", "zeros"])
def test_sdk_control_failure_and_wrong_prefix(roster, failure):
    def policy(h, group, x):
        zero = not x.any()
        if zero and failure == "null_commit":
            return scorecard.unit_row(h, ["other"])
        ordered = np.array_equal(x, bins(4))
        if zero and failure == "zeros":
            return scorecard.unit_row(h, ["mint plum"], action="offer")
        if ordered or (not zero and failure == "shuffled"):
            return scorecard.unit_row(h, ["mint plum"], commit_events=["wrong"], complete=False)
        return scorecard.unit_row(h, ["other"], action="offer")

    result = run(roster, policy)
    checks = result["controls"]
    assert not checks["passed"]
    for name in ("null_commit", "shuffled", "zeros"):
        assert checks[name]["status"] == ("fail" if name == failure else "pass")
    assert result["cer"]["value"] == 0
    speed = result["safe_wpm_v02"]
    assert speed["n_wrong_commits"] == 880 and speed["committed_correct_words"] == 0
    assert speed["minutes_correction"] > 0 and speed["value"] is None


@pytest.mark.parametrize("problem", ["old", "missing_cal", "missing_test", "duplicate_cal",
                                     "duplicate_test", "leak", "swapped", "session", "fingerprint"])
def test_bad_rosters_fail_before_fit_or_payloads(roster, problem):
    cal, test = roster
    if problem == "old":
        cal, test = test[:480], test[480:]
    elif problem.startswith("missing"):
        (cal if problem.endswith("cal") else test).pop()
    elif problem.startswith("duplicate"):
        part = cal if problem.endswith("cal") else test
        part[-1] = part[0]
    elif problem == "leak":
        cal[-1] = dict(test[0], s="cal")
    elif problem == "swapped":
        cal[0], test[0] = test[0], cal[0]
    else:
        test[0]["g" if problem == "session" else "fp"] = "changed"
    with pytest.raises(ValueError):
        full_track.replay(cal, test, fit=forbidden, features=forbidden, reference=forbidden)


def test_partial_fit_cannot_start_test(roster):
    def fit(stream):
        next(stream)
        return forbidden

    with pytest.raises(ValueError, match="complete calibration"):
        run(roster, forbidden, fit=fit)


@pytest.mark.parametrize("problem", ["identity", "group", "duration", "width", "inf", "masked", "dtype"])
def test_bad_features(roster, problem):
    cal, test = roster
    g = cal[0]["g"]

    def features(h):
        x = bins(4)
        if problem == "inf":
            x[-1, -1] = np.inf
        if problem == "masked":
            x = np.ma.array(x)
        if problem == "dtype":
            x = x.astype(int)
        return (test[0]["h"] if problem == "identity" else h, "" if problem == "group" else g,
                5 if problem == "duration" else 4, x[:, :-1] if problem == "width" else x)

    with pytest.raises(ValueError, match="feature"):
        run(roster, forbidden, features=features, reference=forbidden)


@pytest.mark.parametrize("problem", ["missing", "foreign"])
def test_control_output_required_before_truth(roster, problem):
    cal, test = roster
    allowed = {e["h"] for e in cal}

    def reference(h):
        assert h in allowed
        return h, "lime"

    def policy(h, group, x):
        if h == test[-1]["h"] and not x.any():
            return None if problem == "missing" else scorecard.unit_row(cal[0]["h"], ["lime"])
        return scorecard.unit_row(h, ["lime"])

    with pytest.raises(ValueError, match="policy output"):
        run(roster, policy, reference=reference)


@pytest.mark.parametrize("role", [0, 1])
def test_reference_mismatch(roster, role):
    def reference(h):
        if h == roster[role][0]["h"]:
            return roster[1 - role][0]["h"], "lime"
        return h, "mint"

    with pytest.raises(ValueError, match="reference"):
        run(roster, lambda h, g, x: scorecard.unit_row(h, ["mint"]), reference=reference)


def test_test_features_cannot_reuse_calibration_identity(roster):
    cal, test = roster
    groups = {e["h"]: e["g"] for e in cal}

    def features(h):
        if h == test[0]["h"]:
            return cal[0]["h"], test[0]["g"], 4, bins(4)
        return h, groups[h], 4, bins(4)

    with pytest.raises(ValueError, match="feature"):
        run(roster, forbidden, features=features)
