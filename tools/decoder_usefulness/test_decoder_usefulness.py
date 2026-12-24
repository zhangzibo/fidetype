"""Generated features and SDK replay, plus the two published aggregate files."""
from hashlib import sha256
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import pytest
from fidetype.trust.precision_bound import PrecisionItem, precision_ltt

HERE = Path(__file__).resolve().parent
EX = HERE.parents[1] / "experiments"
with patch.object(sys, "path", sys.path[:]):
    # Reuse the reviewed adapter's generated session/role fixture.
    fixture = runpy.run_path(str(EX / "2026-11-16-p5-01-personal/test_p11_personal.py"))
inputs, personal = fixture["inputs"], fixture["P"]
vocab = runpy.run_path(str(EX / "2026-11-16-p11-01-emg-decoder/prep.py"))["VOCAB"]
prefix_control = runpy.run_path(str(HERE / "prefix.py"))["prefix_control"]
counts = runpy.run_path(str(HERE / "precision.py"))


def test_aggregate_result():
    report = counts["historical"]()
    assert report["data.research_only"]
    tests = report["frozen_arm_P"]
    assert [t["minimum_all_right"] for t in tests.values()] == [4, 11, 22, 45]
    assert [t["top1_only_commit_ceiling"] for t in tests.values()] == [4, 2, 2, 2]
    assert all(t["eligible_cutoffs"] == 71 and t["p_if_tested"] == 1 and not t["selectable"]
               for t in tests.values())
    pair = report["offline_and_aci"]
    assert pair["reported_prompts"] == 240 and pair["precision"] is None
    assert pair["wrong_per_prompt_cp95"] == pytest.approx([0, 1 - .025 ** (1/240)])


@pytest.mark.parametrize("target", counts["TARGETS"])
def test_sdk_can_certify_below_floor_but_never_select_it(target):
    low = [PrecisionItem(True, .29, False)] * 50
    high = [PrecisionItem(True, .30, False)] * 50
    for order in (low, high):
        out = precision_ltt(order, low, target_precision=target, delta=.1, min_commit_p=.30)
        assert out.selected is None and all(c < .30 for c in out.certified)
        if order is low:
            assert out.certified
    assert precision_ltt(high, high, target_precision=target, delta=.1, min_commit_p=.30).selected == .30


@pytest.fixture
def example(inputs):
    session = next(s for s, role in inputs["track_roles"].items() if role == "val")
    rows = inputs["exports"][session].prompts
    stop = rows[inputs["initial_count"] - 1]["end"]
    n = inputs["bindings"][session]["n_frames"]
    features = np.zeros((n, 32, 12), np.float16)
    features[:, 0, 0] = np.arange(n)
    features[stop:] = np.nan
    store = SimpleNamespace(n_frames=lambda s: n, feat=lambda s: features, vocab=list(vocab))
    seen = []

    def decode(model, x, device):
        assert device == "cpu" and np.isfinite(x).all()
        seen.append(x[:, 0, 0].copy())
        lp = np.full((len(x), 98), -12., np.float32)
        lp[:, 0] = x[:, 0, 0].astype(np.float32) / 500
        return lp - np.logaddexp.reduce(lp, axis=1, keepdims=True)

    def produce():
        return prefix_control(store, None, decode, rows, session=session,
                              weights_sha256=inputs["weights_by_user"][inputs["user"]],
                              initial_count=inputs["initial_count"])
    return produce, seen, session, rows, stop, store


def test_prefix_to_personal_replay(example, inputs):
    produce, seen, session, rows, stop, _ = example
    windows, receipt = produce()
    seed = int.from_bytes(sha256(f"fidetype-p11-09-2026-11-19|shuffle|{session}".encode()).digest()[:4], "big")
    expected = np.random.default_rng(seed).permutation(stop)
    assert len(seen) == 1
    np.testing.assert_array_equal(seen[0], expected)
    assert receipt["source_end"] == stop and receipt["data.research_only"]
    assert receipt["permutation_sha256"] == sha256(expected.astype("<i8").tobytes()).hexdigest()
    assert list(windows) == [r["unit"] for r in rows[:inputs["initial_count"]]]
    # Compare the complete window against a separate full-prefix merge.
    logits = np.full((stop, len(vocab)), -12., np.float32)
    logits[:, 0] = expected.astype(np.float32) / 500
    logits -= np.logaddexp.reduce(logits, axis=1, keepdims=True)
    merged = personal.emg.merge_to_key_ctc(logits, vocab)
    for row in rows[:inputs["initial_count"]]:
        np.testing.assert_array_equal(windows[row["unit"]], merged[row["lo"]:row["end"]])
    inputs["shuffled_prefix"] = windows
    inputs["bindings"][session]["shuffled_control"] = receipt
    assert personal.replay(**inputs)["adaptation_labels"] == 2
    windows[rows[0]["unit"]][0, 0] -= 1e-5
    with pytest.raises(ValueError, match="digest"):
        personal.replay(**inputs)


@pytest.mark.parametrize("reason", ["overlap", "test", "reordered", "wrong_tail", "vocab", "nonfinite"])
def test_refuse_before_decoder(example, reason):
    produce, seen, session, rows, stop, store = example
    if reason == "overlap":
        rows[24]["lo"] = stop - 1
    elif reason == "test":
        rows[0]["split"] = "test"
    elif reason == "reordered":
        rows[1]["prompt_index"] = 0
    elif reason == "vocab":
        store.vocab.reverse()
    elif reason == "nonfinite":
        store.feat(session)[stop - 1, 0, 0] = np.nan
    else:
        rows[2]["end"] += 1
    with pytest.raises(ValueError):
        produce()
    assert not seen
