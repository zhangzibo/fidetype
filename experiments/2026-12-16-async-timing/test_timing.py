"""Generated checks. Never open a recording or checkpoint."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

spec = importlib.util.spec_from_file_location("async_timing", Path(__file__).with_name("run.py"))
a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)


@pytest.mark.parametrize("name,seed,reason", [
    ("m1-09-r5-medium", 0, "checkpoint run"),
    (a.RUN, 1, "training seed"),
])
def test_checkpoint_identity_with_identical_architecture(name, seed, reason):
    recipe = dict(model=dict(conv_dim=320))
    config = dict(run_name=a.RUN, train=dict(seed=0), data=dict(pad_multiple=100))
    ck = dict(config=config, model_config=dict(recipe["model"]))
    a.check_checkpoint(ck, recipe)
    config.update(run_name=name, train=dict(seed=seed))
    with pytest.raises(ValueError, match=reason):
        a.check_checkpoint(ck, recipe)


def test_participant_indices_follow_sorted_unique_people():
    people = [f"person-{i:02d}" for i in range(19)]
    segments = [SimpleNamespace(participant=p) for p in reversed(people + people[:2])]
    mapping = {p: i for i, p in enumerate(people)}
    a.check_subject_map(segments, mapping)
    mapping[people[0]], mapping[people[1]] = 1, 0
    with pytest.raises(ValueError, match="participant index"):
        a.check_subject_map(segments, mapping)


def test_fixed_recording_shared_samples():
    x = np.zeros((3, 5000))
    real, left = a.inputs(x, 1, 4080, 4110)
    changed, right = a.inputs(x + 1, 1, 4090, 4120)
    assert not real.any() and changed.all()
    np.testing.assert_array_equal(left[:, 10:], right[:, :20])
    assert not np.array_equal(left, a.inputs(x, 2, 4080, 4110)[1])
    with pytest.raises(ValueError):
        a.inputs(x, 1, 0, 5001)


def test_order_identity_and_score():
    segs = [SimpleNamespace(subject="s", participant="p", block="b", session="q", trial_idx=i,
                            split="test", target_text="abc", typed_text="ab") for i in range(2)]
    labels = [dict(file=a.filename(s), subject="s", target_text="abc", typed_text="ab") for s in segs]
    old = [dict(lab, participant="p", hyp="abc", cer_target=0.) for lab in labels]
    a.check_rows(segs, labels, old, [0, 0])
    for rows, labs, history, scores in [(segs[::-1], labels, old, [0, 0]),
                                        (segs, labels, old[::-1], [0, 0]),
                                        (segs, labels, old, [0, 1]),
                                        (segs * 2, labels * 2, old * 2, [0] * 4)]:
        with pytest.raises(ValueError):
            a.check_rows(rows, labs, history, scores)


def test_paired_person_resampling():
    r = a.summarize(["b", "a", "a"], [[0, 2], [1, 1], [0, 0]])
    assert r["exact"] == [2, 1]
    assert r["mean_cer"] == [1 / 3, 1.]
    assert r["participant_mean_cer"] == [.25, 1.25]
    assert r["null_minus_real"] == 2 / 3
    assert r["paired_ci95"] == [0, 2] and r["timing_ambiguous"]
    assert not a.summarize(["a", "b"], [[0, 1], [0, 1]])["timing_ambiguous"]


def test_forward_inputs():
    import torch

    assert torch.__version__ == "2.9.1+cpu"

    def model(x, length, subject):
        assert x.shape == (1, 306, 200) and length.tolist() == [101] and subject.tolist() == [3]
        assert (x[:, :, :101] == 1).all() and not x[:, :, 101:].any()
        logits = torch.zeros(1, 2, 28)
        logits[0, 1, 1] = 1
        return dict(logits=logits, out_lengths=torch.tensor([1]))

    assert a.decode(model, np.ones((306, 101), dtype=np.float32), 3) == ""
