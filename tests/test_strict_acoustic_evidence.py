"""Generated acoustic frames, a two-choice decoder and a deterministic language prior."""

import json
import math
from collections import UserList, deque

import numpy as np
import pytest

import fidetype.trust as ft
from fidetype.lm.llm import rescore
from fidetype.trust.halluc_bound import UNGROUNDED, CommitGrounding


def labels(word):
    # Two acoustic labels for the homophones "to" and "two".
    return {"to": [[1, 2]], "two": [[1, 2]]}.get(word)


def frames(ids):
    return np.eye(4)[list(ids)] * 6.0


class Prior:
    def score(self, texts):
        return [0.0 if text == "to" else -1e6 for text in texts]


def candidates():
    return [{"text": "two", "score": 0.0}, {"text": "to", "score": -1.0}]


def decode(lp):
    # On calibration-length inputs the decoder recognizes a fixed pattern.
    # On other lengths it always proposes the LM winner, even without a signal.
    if len(lp) == 8 and tuple(lp.argmax(1)) not in {
        (0, 1, 1, 0, 0, 2, 2, 0), (0, 1, 1, 0, 0, 3, 3, 0),
    }:
        return []
    return rescore(candidates(), Prior(), 1.0)


GROUND = CommitGrounding(labels, name="generated")


def fit(*, grounding=GROUND, **kwargs):
    # Some calibration items support "te" despite the confident "to" proposal.
    xs = []
    for i in range(96):
        j = 3 if i % 5 == 0 else 2
        xs.append(frames([0, 1, 1, 0, 0, j, j, 0]))
    return ft.calibrate(
        xs, ["to"] * len(xs),
        alpha=0.2, delta=0.1, vocab=["_", "t", "o", "e"], blank=0, input_scale="logits",
        decode_fn=decode, null_trials=8, grounding=grounding, halluc_alpha=0.2,
        halluc_grid={"commit_p": [0.0, 0.9, 1.0], "tau_commit": [math.inf], "tau_word": [math.inf]},
        **kwargs,
    )


@pytest.fixture(scope="module")
def strict():
    return fit(strict_evidence=True)


def test_prior_can_resolve_acoustically_supported_homophones(strict):
    assert candidates()[0]["text"] == "two"
    decision = strict.decide(frames([0, 1, 0, 2, 0]))
    assert decision.action == "commit" and decision.text == "to"
    assert strict.sheet.halluc["strict_evidence"] is True
    assert 0 < strict.sheet.ltt_commits < strict.sheet.n_ltt
    assert sum(item.can_commit for item in strict.halluc_items["test"]) == strict.sheet.ltt_commits


def test_online_threshold_cannot_override_missing_support(strict):
    online = strict.online()
    decision, _ = online.decide(frames([0, 1, 0, 3, 0]))
    assert decision.action != "commit" and decision.text is None


def test_learned_confidence_still_requires_acoustic_evidence():
    guard = fit(strict_evidence=True, confidence="learned")
    good, bad = guard.decide_many([frames([0, 1, 0, 2, 0]), frames([0, 1, 0, 3, 0])])
    assert good.action == "commit" and good.text == "to"
    assert bad.action != "commit" and "positive acoustic evidence" in bad.reason


def test_separate_peaks_for_repeated_labels():
    grounding = CommitGrounding(lambda _: [[1, 1]])
    for ids, supported in [([0, 1, 0, 0, 0], False), ([0, 1, 0, 1, 0], True)]:
        stats = grounding.stats(frames(ids), "aa", strict_evidence=True)
        assert math.isfinite(stats.sentence_deficit) == supported


@pytest.mark.parametrize("x", [
    np.zeros((5, 4)), frames([0] * 5), frames([1] * 5), frames([0, 1, 0, 3, 0]),
    frames([0, 2, 0, 1, 0]), frames([0, 1, 0, 0, 0]), frames([0, 1, 0, 2, 0]) + [9, 0, 0, 0],
])
def test_prior_cannot_override_missing_support(strict, x):
    decision = strict.decide(x)
    assert decision.action != "commit" and decision.text is None
    assert "positive acoustic evidence" in decision.reason


def test_tied_label_is_not_a_peak(strict):
    x = frames([0, 1, 0, 2, 0])
    x[3, 3] = x[3, 2]
    assert strict.decide(x).action != "commit"


@pytest.mark.parametrize("bad", [
    None, [], np.empty((0, 4)), np.zeros((4, 3)), np.ones((4, 4), dtype=bool),
    frames([0, 1, 0, 2, 0]).astype(str), np.full((3, 4), np.nan),
    np.full((3, 4), np.inf), np.full((3, 4), -np.inf),
])
def test_malformed_frames_cannot_reuse_a_previous_decision(strict, bad):
    assert strict.decide(frames([0, 1, 0, 2, 0])).action == "commit"
    with pytest.raises(ValueError, match="strict_evidence"):
        strict.decide(bad)
    with pytest.raises(ValueError, match="strict_evidence"):
        strict.session().push(bad)


@pytest.mark.parametrize("container", [np.ma.asarray, list, tuple, deque, UserList])
@pytest.mark.parametrize("mask_all", [True, False])
def test_masked_evidence_is_rejected_before_conversion(strict, tmp_path, container, mask_all):
    x = frames([0, 1, 0, 2, 0])
    bad = container(np.ma.array(x, mask=True if mask_all else x > 0))
    assert GROUND.stats(bad, "to", strict_evidence=True) is UNGROUNDED
    restored = ft.load(strict.save(tmp_path / "guard.json"), decode_fn=decode, grounding=GROUND)
    for guard in (strict, restored):
        assert guard.decide(x).text == "to"
        with pytest.raises(ValueError, match="masked"):
            guard.decide(bad)
        with pytest.raises(ValueError, match="masked"):
            guard.online().decide(bad)
        session = guard.session()
        with pytest.raises(ValueError, match="masked"):
            session.push(bad)
        assert session.n_frames == 0
        session.push(x)
        assert session.end().text == "to"
    with pytest.raises(ValueError, match="masked"):
        ft.calibrate([bad] * 32, ["to"] * 32, vocab=["_", "t", "o", "e"], blank=0,
                     input_kind="logits", decode_fn=decode, grounding=GROUND, strict_evidence=True)


@pytest.mark.parametrize("container", [np.ma.asarray, list, tuple, deque, UserList])
def test_no_missing_entries_in_masked_container(strict, container):
    x = np.ma.array(frames([0, 1, 0, 2, 0]), mask=False)
    assert strict.decide(container(x)).text == "to"


def test_opaque_conversion_and_nested_mask_are_rejected(strict):
    class Opaque:
        def __array__(self, *args, **kwargs):
            raise AssertionError("unverified object reached array conversion")

    rows = deque(UserList(row) for row in frames([0, 1, 0, 2, 0]))
    rows[1][1] = np.ma.masked
    for bad in (Opaque(), rows, "invalid"):
        with pytest.raises(ValueError, match="strict_evidence"):
            strict.decide(bad)
        assert GROUND.stats(bad, "to", strict_evidence=True) is UNGROUNDED


@pytest.mark.parametrize("mapping", [None, [], [[]], [[-1]], [[0]], [[4]], [[True]], [[1.5]], [[1, 1]]])
def test_no_valid_support_even_with_infinite_cutoffs(strict, tmp_path, mapping):
    saved = strict.save(tmp_path / "guard.json")
    grounding = CommitGrounding(lambda _: mapping, name="generated")
    loaded = ft.load(saved, decode_fn=decode, grounding=grounding)
    assert loaded.decide(frames([0, 1, 0, 2, 0])).action != "commit"


def test_strict_calibration_and_load_require_grounding(strict, tmp_path):
    with pytest.raises(ValueError, match="grounding"):
        fit(strict_evidence=True, grounding=None)
    with pytest.raises(ValueError, match="matching blank"):
        fit(strict_evidence=True, grounding=CommitGrounding(labels, blank=1))
    saved = strict.save(tmp_path / "guard.json")
    with pytest.raises(ValueError, match="grounding"):
        ft.load(saved, decode_fn=decode)
    data = strict.to_dict()
    del data["halluc_gate"]
    saved.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="strict_evidence"):
        ft.load(saved, decode_fn=decode, grounding=GROUND)
    data = json.loads(json.dumps(strict.to_dict()))
    del data["config"]["recipe"]["halluc_bound"]["strict_evidence"]
    saved.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="strict_evidence"):
        ft.load(saved, decode_fn=decode, grounding=GROUND)


def test_save_load_session_and_defaults(strict, tmp_path):
    legacy = fit()
    assert "strict_evidence" not in json.dumps(legacy.to_dict())
    assert legacy.config_id != strict.config_id
    assert legacy.decide(np.zeros((5, 4))).action == "commit"
    path = strict.save(tmp_path / "guard.json")
    restored = ft.load(path, decode_fn=decode, grounding=GROUND)
    assert restored.config_id == strict.config_id
    for x, expected in [(frames([0, 1, 0, 2, 0]), True), (np.zeros((5, 4)), False)]:
        session = restored.session()
        session.push(x[:2])
        session.push(x[2:])
        assert (session.end().action == "commit") == expected
