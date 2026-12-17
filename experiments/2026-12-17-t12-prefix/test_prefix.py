"""Generated signals, views and decisions only."""
import json
import math
from pathlib import Path
import runpy
from types import SimpleNamespace

import numpy as np
import pytest

M = SimpleNamespace(**runpy.run_path(str(Path(__file__).with_name("run.py"))))
P = M.module(M.P28/"run.py")
P.P527.TIMING = M.TIMING


def test_patch_clock_and_latency():
    assert M.S.checkpoint_frames(13, M.STEP) == [6, 12, 13]
    assert M.S.checkpoint_time_s(6, **M.TIMING) == pytest.approx(1.04)
    x = np.full((3, 41), -40.)
    x[np.arange(3), [2, 1, 3]] = 0
    assert P.P527.word_ends(x, [2, 1, 3], 2) == pytest.approx([.64, .80])
    assert P.P527.word_ends(x, [2, 1, 3], 3) is None
    row = dict(action="commit", text="one two", truth="one two", n_words_committed=2)
    assert P.P527.latency([row], [[.64, .80]], [.86])["right_committed_words"]["mean"] == pytest.approx(.14)


def test_early_prefix_and_complete_loss():
    vs = [M.S.CheckpointView(n, end, w, np.zeros((len(w), 16)), True)
          for n, end, w in [(6, False, ("a",)), (7, True, ("a", "b"))]]
    events = [dict(n_words_committed=i+1, words_added=1, checkpoint=i, n_frames=v.n_frames,
                   at_end=v.at_end, complete=v.at_end) for i, v in enumerate(vs)]
    row = dict(text="a b", complete=True, n_commits=2, events=events)
    M.validate(dict(row, truth="a b"), vs)
    M.validate(dict(row, truth="a b c"), vs)
    with pytest.raises(ValueError):
        M.validate(dict(row, truth="a b", text="z b"), vs)


def test_metric_accounting():
    controls = [dict(n=300, n_commit=0, allowed=15, passed=True, name=s) for s in ("uniform", "shuffled")]
    guard = SimpleNamespace(sheet=dict(controls=controls), guarantee=lambda: dict(
        alpha=.05, delta=.10, n_cal=180, method="ltt", risk="wrong-stream-commit", feasible=True))
    row = dict(action="commit", text="a b", truth="a b", complete=True, n_words_committed=2, n_commits=2,
               commits=[dict(k_from=0, k_to=1, at_end=False, t_s=1.04),
                        dict(k_from=1, k_to=2, at_end=True, t_s=1.12)])
    row["events"] = row["commits"]
    r = M.metrics(P, "stream", [row]*2, guard, [[.8, 1.12]]*2, [1.16]*2)
    assert r["events"] == 4 and r["primary"]["n_commits"] == 2
    assert r["primary"]["value"] == pytest.approx(120/(1.16+1+.6))
    assert r["no_read"]["value"] == pytest.approx(120/1.16)
    json.dumps(r, allow_nan=False)


def test_fixed_mid_and_refusal(monkeypatch):
    assert M._split(480) == (120, 180, 180)
    base = SimpleNamespace(commit_score=SimpleNamespace(threshold=.8))
    sentinel = object()
    calls = []

    def stream(*args, **kwargs):
        raise M.trust.NullControlError("fake", [])

    def hybrid(g, model, *args, **kwargs):
        assert model is sentinel
        calls.append((kwargs["lam_mid"], kwargs["frame_timing"]))
        return SimpleNamespace(sheet={"lam_end": .8})

    monkeypatch.setattr(M.S, "calibrate_streaming", stream)
    monkeypatch.setattr(M.H, "calibrate_hybrid", hybrid)
    monkeypatch.setattr(M.H, "HybridPrefixGuard", lambda *args, **kw: None)
    monkeypatch.setitem(M.fit.__globals__, "refit", lambda *args: sentinel)
    out = {}
    guards, _, _ = M.fit(base, [], [], [], [], out)
    assert list(guards) == ["hybrid"] and out["stream"]["status"] == "refused"
    assert calls == [(.99, M.TIMING), (math.inf, M.TIMING)]


def test_sdk_joint_certification_and_chain():
    rng = np.random.default_rng(734)
    end = M.S.LearnedCommitScore.fit(rng.normal(size=(20, 16)), np.arange(20) % 2,
                                     unit="prefix").with_threshold(.95, {})
    base = SimpleNamespace(input_kind="logits", commit_score=end, config_id="fixture")
    views = [[M.S.CheckpointView(n, final, ("a",), rng.normal(size=(1, 16)), True)
              for n, final in ((6, False), (8, True))] for _ in range(480)]
    empty = [M.S.CheckpointView(2, True, (), np.zeros((0, 16)), False)]
    controls = [(name, empty) for name in ("shuffled", "uniform") for _ in range(300)]
    guards, ref, _ = M.fit(base, [None]*480, ["a", "z"]*240, views, controls, {})
    assert guards["hybrid"].sheet["lam_mid"] == .99
    assert math.isinf(ref.lam_mid)
    for k, g in guards.items():
        assert g.sheet["n_certify"] == 180
        assert [c["n"] for c in g.sheet["controls"]] == [300, 300]
        row = P.P527.decide_with(g, views[0], "fake", "a")
        M.validate(row, views[0])
        report = M.metrics(P, k, [row], g, [[.8]], [1.2])
        json.dumps(report, allow_nan=False)
