"""Generated features and public metadata only."""
import json
import math
from pathlib import Path
import runpy

import numpy as np
import pytest

from fidetype.benchmark import tracks
from fidetype.trust.policy import Action, DecisionPolicy, PolicyConfig, PolicyInputs

api = runpy.run_path(str(Path(__file__).with_name("run.py")))


def test_calibration_orders_bursts_and_excludes_short_pieces(tmp_path):
    entries = []
    for i, n in enumerate((30, 30, 29)):
        rid = f"run{i}"
        entries.append(dict(s="cal", u="run", h=tracks.id_hash("kt-semg", rid)))
        times = np.concatenate(([0., 1.], 5 + np.arange(n)[:, None].repeat(5, axis=1).ravel() * 10
                                + np.tile(np.arange(5), n)))
        np.savez(tmp_path / f"{rid}.npz", t=times)
        for j in range(n):
            entries.append(dict(s="cal", u="segment", h=tracks.id_hash("kt-semg", f"{rid}#{j}"),
                                g=tracks.group_hash("kt-semg", rid)))
    entries.reverse()
    spans = api["calibration"](tmp_path, entries)
    assert len(spans) == 89
    assert spans[0] == (tmp_path / "run2.npz", 142, 147)
    assert spans[-1] == (tmp_path / "run0.npz", 2, 7)
    entries[0]["g"] = "wrong"
    with pytest.raises(ValueError, match="group"):
        api["calibration"](tmp_path, entries)
    entries[0]["h"] = "wrong"
    with pytest.raises(ValueError, match="IDs"):
        api["calibration"](tmp_path, entries)


def test_transform_blank_between_keys():
    x = api["key_transform"]()(np.log([[.3, .7], [.6, .4]]))
    assert x.shape == (3, 3) and x.dtype == np.float32
    np.testing.assert_allclose(np.exp(x).sum(axis=1), 1., atol=1e-6)
    np.testing.assert_allclose(np.exp(x[:, 0]), [.001, .9999, .001], atol=1e-6)


def test_threshold_cannot_override_guard():
    for threshold in (0., .5, 1., math.inf):
        policy = DecisionPolicy(PolicyConfig(commit_p=threshold, commit_max_risk=.1), use_guard=True)
        x = PolicyInputs(texts=("a",), p_top1=1., set_indices=(0,), includes_other=False, guard_risk=.8)
        assert policy.decide(x, final_attempt=True).action != Action.COMMIT


def test_veto_check_is_strict_and_label_independent():
    out = api["audit"]([.8] * 34, .1)
    assert out["eligible"] == 0 and out["crc_threshold"] == "infinity"
    assert out["ltt_best_p"] > .1 and out["crc_bound"] == pytest.approx(1 / 35)
    for value in (.1, .09, math.nan):
        with pytest.raises(ValueError, match="veto"):
            api["audit"]([.8] * 33 + [value], .1)


def test_published_choices_cannot_supply_a_correct_subset():
    path = api["CARD"]
    guard = json.loads(path.read_bytes())
    always = json.loads(path.with_name(path.name.replace("__guard", "__always-commit")).read_bytes())
    assert always["decoder"] == guard["decoder"]
    assert always["track_info"]["split_digest"] == guard["track_info"]["split_digest"]
    assert always["safe_wpm"]["n_wrong_commits"] == always["n_trials"] == 172
    assert guard["safe_wpm"]["n_commits"] == 0
    assert "threshold" in guard["notes"][0]
