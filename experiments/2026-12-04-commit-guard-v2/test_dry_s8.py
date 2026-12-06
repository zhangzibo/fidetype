"""Focused CPU checks with generated inputs only."""

import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dry_s8 as dry  # noqa: E402
import synthetic  # noqa: E402


def test_private_scratch_retries_and_log(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setattr(sys, "argv", ["dry_s8.py"])

    def fail_before_data():
        print("synthetic private message")
        raise RuntimeError("synthetic private exception")

    monkeypatch.setattr(dry, "check_route_inputs", fail_before_data)
    root = tmp_path / "fidetype-scratch" / "commit-guard-v2-s8"
    for _ in range(2):
        assert dry.main() == 1
        console = capsys.readouterr()
        assert "synthetic private" not in console.out + console.err
        child = Path(console.out.strip().removeprefix("S8 scratch: "))
        assert child.parent == root
        assert "synthetic private exception" in (child / "run.log").read_text()
    assert len(list(root.iterdir())) == 2


def test_s8_only_real_decoder_on_generated_features(tmp_path):
    import numpy as np

    sessions = [f"day{i}" for i in range(10)]
    (tmp_path / "sessions.json").write_text(json.dumps(sessions))
    labels = {"train": ["test"], "val_select": [], "val_eval": []}
    shared = {"day7": {"train": ["before"]}, "day8": labels, "day9": {"train": ["after"]}}
    (tmp_path / "texts.json").write_text(json.dumps(shared))
    np.savez(tmp_path / "day8.npz", train_n=1, train_known=[True],
             train_X0=np.zeros((64, 512), dtype=np.float16), train_ph0=[2])
    store = dry.S8Store(tmp_path)
    assert store.texts == {"day8": labels}
    item, = store.items(8)
    for day in (7, 9):
        with pytest.raises(ValueError, match="S8"):
            store.items(day)
        with pytest.raises(ValueError, match="S8"):
            store.X(dict(item, si=day))

    model_cfg = dry.E.LookaheadGRUConfig(n_sessions=9, layers=1, hidden=8)
    ckpt = tmp_path / "base.pt"
    dry.torch.save({"model_config": model_cfg.to_dict(), "model": dry.E.build_torch_model(model_cfg).state_dict()},
                   ckpt)
    ctx = dry.cg2.Ctx(dry.cg2.merged_config(), tmp_path, "cpu", print, store=store, cmu={})
    ctx.cfg["frozen"]["sha256"] = {str(ckpt): dry.cg2.sha256_file(ckpt)}
    ctx.ensure_model(ckpt)
    version = dry.E.with_day(ctx.base_version(), ctx.base_last, 8)
    lp, = ctx.lps(version, [item])
    assert lp.shape == (model_cfg.n_steps(64), 41)
    np.testing.assert_allclose(np.exp(lp).sum(axis=1), 1, atol=1e-6)
    assert not dry.torch.cuda.is_initialized()


@pytest.mark.parametrize("session", ["S08a", "S08b"])
@pytest.mark.parametrize("stage", ["u1", "nightly"])
@pytest.mark.parametrize("bad_fit", [{"broken": True}, {"n_labels": 0}, {"loss": float("nan")}, {"loss": float("inf")}])
def test_fb_rejects_unsuccessful_session_fit(monkeypatch, session, stage, bad_fit):
    fits = {s: dict(broken=False, n_labels=2, loss=0.1) for s in ("u1", "nightly")}
    fits[stage].update(bad_fit)
    monkeypatch.setattr(dry.cg2.Run2, "session", lambda self, spec: {"fits": fits})
    runner = dry.DryRun.__new__(dry.DryRun)
    runner.arm = "FB"
    with pytest.raises(RuntimeError, match=f"{session} {stage}"):
        runner.session(dry.E.SessionSpec(8, tag=session))


@pytest.mark.parametrize("failure", ["all fits broken", "no labels"])
def test_dry_run_cannot_pass_on_failed_fb_fits(tmp_path, failure):
    ctx = synthetic.make_ctx(tmp_path)
    if failure == "all fits broken":
        fit = ctx.fit_fn

        def broken_fit(*args, **kwargs):
            delta, _, loss = fit(*args, **kwargs)
            return delta, True, loss

        ctx.fit_fn = broken_fit
    else:
        ctx.cmu = {}
    with pytest.raises(RuntimeError, match="S08a u1"):
        dry.run_sessions(ctx, synthetic.GRID)
    assert not (ctx.out / "FB" / "result.json").exists()


def test_synthetic_s8_checkpoint(tmp_path, monkeypatch):
    ctx = synthetic.make_ctx(tmp_path)
    original_route = ctx.route_fn
    decode_counts = []

    def legacy_route():
        for var in dry.THREAD_LIMITS:
            os.environ[var] = "2"
        dry.torch.set_num_threads(2)
        decoder = original_route()
        i = len(decode_counts)
        decode_counts.append(0)

        def decode(inputs):
            assert all(os.environ[var] == "1" for var in dry.THREAD_LIMITS)
            assert dry.torch.get_num_threads() == dry.torch.get_num_interop_threads() == 1
            decode_counts[i] += 1
            return decoder(inputs)

        return decode

    monkeypatch.setattr(dry.E, "word_route", legacy_route)
    ctx.route_fn = dry.single_thread_word_route
    ctx.tap = dry.E.NBestTap()
    dry.run_sessions(ctx, synthetic.GRID)
    assert len(decode_counts) == 2 and all(decode_counts)  # fresh and restored NBestTap
    assert all(os.environ[var] == "1" for var in dry.THREAD_LIMITS)
    result = dry.E.read_json(tmp_path / "FB-resume" / "result.json")
    assert result["sessions"] == ["S08a", "S08b"]
    assert [r["items"] for r in result["per_session"]] == [31, 31]
    assert result["h_id"]["commit_word_count_is_1"]
