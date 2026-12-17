"""Generated arrays and fabricated records only."""
import hashlib
import json
from collections import Counter
from pathlib import Path
import runpy

import numpy as np
import pytest


audit = runpy.run_path(str(Path(__file__).with_name("run.py")))


def test_actual_guard_delivers_renormalized_float32():
    from fidetype.adapters.ctc_logits import to_log_probs

    capture = audit["guard_input"](["_", "a", "b"])
    x = np.log(np.array([[0.7, 0.1, 0.2], [0.25, 0.65, 0.1]], dtype=np.float32)) + np.float32(2e-5)
    before = x.copy()
    y = capture(x)
    assert y.dtype == np.float64
    assert np.array_equal(y, to_log_probs(x, "log_probs").astype(np.float32))
    assert not np.array_equal(x, y)
    assert np.array_equal(x, before)


def test_overflow_has_no_decoder_callback():
    capture = audit["guard_input"](["_", "a", "b"])
    assert capture(np.log(np.full((15001, 3), 1 / 3))) is None


@pytest.mark.parametrize("shared", [True, False])
@pytest.mark.parametrize("tuned", [True, False])
def test_cache_order(shared, tuned):
    # A direct fit precedes guard calibration on the tuning subset.
    cache = {}
    direct_key = 0
    guard_key = 0 if shared else 1
    if tuned:
        cache.setdefault(direct_key, 0)
    cache.setdefault(guard_key, 1)
    cache.setdefault(direct_key, 0)
    delta = np.array([-1.25, 0.0, 0.125])
    for raw_key, key in [(True, direct_key), (False, guard_key)]:
        assert np.array_equal(audit["prediction"](delta, shared, tuned, raw_key=raw_key), delta * cache[key])


def test_signed_delta_checks_every_rank_and_empty():
    first = ("ok", (("a", -2), ("b", -3), ("c", -4)))
    second = ("ok", (("a", -2), ("b", -3.25), ("c", -3.875)))
    diff = audit["difference"](first, second)
    assert diff.tolist() == [0, -0.25, 0.125]
    stats = Counter()
    audit["compare"](stats, diff, np.abs(diff))
    assert stats["residual_ranks"] == 1 and stats["max_residual"] == 0.5
    empty = audit["native"](None)
    assert audit["difference"](empty, empty).size == 0
    for bad in [empty, ("ok", first[1][::-1]), ("ok", first[1][:-1]), ("oov", ())]:
        with pytest.raises(ValueError, match="mismatch"):
            audit["difference"](first, bad)


def test_draw_membership_uses_session_a_positions(tmp_path):
    root = tmp_path / "p11-20"
    root.mkdir()
    rows = [{"j": s} for s in "babaabaa"]
    (root / "prompts-ab.json").write_text(json.dumps(rows))
    for draw in (1, 2):
        seed = int(hashlib.sha256(f"p11-20|emg|m|{draw}".encode()).hexdigest()[:8], 16)
        order = np.random.default_rng(seed).permutation(5).tolist()
        digest = hashlib.sha256(json.dumps(order).encode()).hexdigest()[:16]
        record = {"seed": seed, "status": "guard", "draw_info": {"split": [1, 2, 2], "sha_desired": digest}}
        (root / f"draw-M{draw:02}.json").write_text(json.dumps(record))
    result = audit["first_writers"](tmp_path)
    for members in result.values():
        assert len(members) == 3 and all(rows[i]["j"] == "a" for i in members)
    record["draw_info"]["sha_desired"] = "invalid"
    (root / "draw-M02.json").write_text(json.dumps(record))
    with pytest.raises(ValueError, match="unexpected first draw"):
        audit["first_writers"](tmp_path)


def test_no_writes_or_raw_reads():
    import os

    for args in [("derived/memo", "w", os.O_WRONLY), ("raw/input", "r", os.O_RDONLY)]:
        with pytest.raises(PermissionError):
            audit["readonly"]("open", args)
    with pytest.raises(PermissionError):
        audit["readonly"]("os.mkdir", ())


def test_worker_merge_preserves_last_copy(tmp_path):
    import pickle

    root = tmp_path / "p11-20"
    root.mkdir()
    for w in range(4):
        record = {"status": "ok", "native": [("a", -float(w))]}
        with (root / f"feat-w{w}.pkl").open("wb") as f:
            pickle.dump({"shared": record, "unused": None} if w % 2 else {}, f)
    workers = audit["refs"](tmp_path, 20, {"shared"})
    merged = {k: v for worker in workers for k, v in worker.items()}
    assert workers[1]["shared"] == ("ok", (("a", -1.0),))
    assert merged == {"shared": ("ok", (("a", -3.0),))}
