"""CPU recovery tests. The synthetic world uses S10/S11 for the registered S26/S27 boundary."""

import os
import shutil
import sys
from pathlib import Path

os.environ["HIP_VISIBLE_DEVICES"] = "-1"
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
os.environ["OMP_NUM_THREADS"] = "1"

import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cg2
import synthetic as S

E = cg2.E


@pytest.fixture(scope="module")
def branch(tmp_path_factory):
    ctx = S.make_ctx(tmp_path_factory.mktemp("branch"))
    settings = cg2.fit_settings(ctx.cfg, S.GRID)
    fb = cg2.Run2(ctx, "FB", "U1", 2, settings, [E.SessionSpec(9), E.SessionSpec(10)], ctx.out / "fb")
    fb.run()
    path = ctx.out / "synthetic-harm.pt"
    torch.save({"name": "harm-s2", "last_sess": 10, "trained_on": [], "delta": fb.live.delta}, path)
    return fb, {"path": path, "sha256": cg2.sha256_file(path)}


@pytest.mark.parametrize("arm", ["HX0", "HX", "HT"])
def test_interrupt_before_first_branch_checkpoint(branch, tmp_path, monkeypatch, arm):
    fb, harm = branch
    ctx = fb.ctx
    bd = cg2.branch_dir(ctx.out, 2)
    digest = E.read_json(bd / "branch.json")["hash"]
    ledger = (bd / "ckpt" / "ledger.jsonl").read_bytes()

    def new_run():
        return cg2.Run2(ctx, arm, "U1", 2, fb.settings, [E.SessionSpec(11)], tmp_path / arm,
                        harm=harm if arm != "HX0" else None)

    first = new_run()

    def interrupt(spec):
        assert spec.name() == "S11"
        first.ledger_path.write_bytes(b"interrupted write")
        raise E.Paused()

    monkeypatch.setattr(first, "session", interrupt)
    with pytest.raises(E.Paused):
        first.run()

    ctx.tap = E.NBestTap()
    resumed = new_run()
    session = resumed.session

    def check_state(spec):
        assert resumed.rows == [] and resumed.extra["decode_log"] == []
        assert resumed.done == fb.done and E.jsonable(resumed.pool) == E.jsonable(fb.pool)
        assert resumed.extra["branch_hash"] == digest
        assert resumed.extra["frozen_v"].name == fb.live.name
        assert resumed.ledger_path.read_bytes() == ledger
        assert resumed.up.rng.bit_generator.state == fb.up.rng.bit_generator.state
        if arm == "HX0":
            assert resumed.extra["harm_sha256"] is None
        else:
            assert resumed.extra["harm_sha256"] == harm["sha256"] and resumed.harm_v.name == "harm-s2"
        if arm == "HT":
            assert resumed.nightly.name == fb.nightly.name
        else:
            assert resumed.nightly is None
        return session(spec)

    monkeypatch.setattr(resumed, "session", check_state)
    with pytest.raises(E.Paused):
        resumed.run(stop_after=len(fb.done) + 1)
    # A second restart must retain the published branch session.
    result = new_run().run()
    assert result["sessions"] == ["S11"] and result["h_id_pass"]
    assert cg2.dir_hash(bd / "ckpt") == digest


def test_legacy_branch_pointer_rechecks_source(branch, tmp_path):
    fb, _ = branch
    bd = cg2.branch_dir(tmp_path, 2)
    shutil.copytree(cg2.branch_dir(fb.ctx.out, 2), bd)
    run_dir = tmp_path / "HX0"
    shutil.copytree(bd / "ckpt", run_dir / "ckpt-branch")
    (run_dir / "LATEST").write_text("ckpt-branch", encoding="utf-8")
    (bd / "ckpt" / "start_guard.json").write_bytes(b"changed")
    ctx = cg2.Ctx(fb.ctx.cfg, tmp_path, "cpu", fb.ctx.log, store=fb.ctx.store, cmu=fb.ctx.cmu)
    with pytest.raises(cg2.HashFault, match="branch state hash"):
        cg2.Run2(ctx, "HX0", "U1", 2, fb.settings, [E.SessionSpec(11)], run_dir).run()


@pytest.mark.parametrize("file", ["state.pt", "ledger.jsonl", "live_guard.json", "start_guard.json"])
def test_harm_stage_checks_full_snapshot_before_load_or_fit(branch, tmp_path, monkeypatch, file):
    fb, _ = branch
    bd = cg2.branch_dir(tmp_path, 2)
    shutil.copytree(cg2.branch_dir(fb.ctx.out, 2), bd)
    (bd / "ckpt" / file).write_bytes(b"changed")
    ctx = cg2.Ctx(fb.ctx.cfg, tmp_path, "cpu", fb.ctx.log, store=fb.ctx.store, cmu=fb.ctx.cmu)
    ws = cg2.encode_word_set({"ok": True, "W": [], "sigma": {}, "counts": {}}, ctx.cmu)
    E.save_json({"seeds": {}, "word_set": ws}, tmp_path / "harm" / "harm.json")

    def unexpected(*args, **kwargs):
        pytest.fail("Consumed a corrupt branch before checking its digest")

    monkeypatch.setattr(torch, "load", unexpected)
    monkeypatch.setattr(ctx, "fit", unexpected)
    with pytest.raises(cg2.HashFault, match="branch state hash"):
        cg2.stage_harm(ctx, E.Clock(tmp_path / "clock.json"), 2)


@pytest.mark.parametrize("consumer", ["branch", "harm"])
@pytest.mark.parametrize("mismatch", ["copied_seed", "relabeled_seed", "manifest_session", "earlier",
                                      "missing_first", "reordered", "stale_rows", "stale_loop"])
def test_valid_digest_wrong_branch_identity(branch, tmp_path, monkeypatch, consumer, mismatch):
    fb, _ = branch
    seed = 3 if mismatch in ("copied_seed", "relabeled_seed") else 2
    bd = cg2.branch_dir(tmp_path, seed)
    shutil.copytree(cg2.branch_dir(fb.ctx.out, 2), bd)
    meta = E.read_json(bd / "branch.json")
    checkpoint = bd / "ckpt"
    if mismatch == "relabeled_seed":
        meta["run"] = cg2.run_name("FB", "U1", seed)
    elif mismatch == "manifest_session":
        meta["after"] = "S09"
    elif mismatch != "copied_seed":
        path = checkpoint / "state.pt"
        state = torch.load(path, map_location="cpu", weights_only=False)
        if mismatch == "stale_loop":
            state["loop"].session = "S09"
        else:
            indices = {"earlier": [0], "missing_first": [1], "reordered": [1, 0], "stale_rows": [0]}[mismatch]
            if mismatch != "stale_rows":
                state["done"] = [state["done"][i] for i in indices]
            state["rows"] = [state["rows"][i] for i in indices]
        torch.save(state, path)
        meta["hash"] = cg2.dir_hash(checkpoint)
    E.save_json(meta, bd / "branch.json")
    assert cg2.dir_hash(checkpoint) == meta["hash"]

    ctx = cg2.Ctx(fb.ctx.cfg, tmp_path, "cpu", fb.ctx.log, store=fb.ctx.store, cmu=fb.ctx.cmu)

    def unexpected(*args, **kwargs):
        pytest.fail("Used a checkpoint with the wrong branch identity")

    if consumer == "branch":
        run = cg2.Run2(ctx, "HX0", "U1", seed, fb.settings, [E.SessionSpec(11)], tmp_path / "HX0")
        monkeypatch.setattr(run, "_restore_checkpoint", unexpected)
        with pytest.raises(cg2.HashFault):
            run.run()
    else:
        ws = cg2.encode_word_set({"ok": True, "W": [], "sigma": {}, "counts": {}}, ctx.cmu)
        E.save_json({"seeds": {}, "word_set": ws}, tmp_path / "harm" / "harm.json")
        monkeypatch.setattr(cg2, "harm_training_data", unexpected)
        monkeypatch.setattr(ctx, "fit", unexpected)
        with pytest.raises(cg2.HashFault):
            cg2.stage_harm(ctx, E.Clock(tmp_path / "clock.json"), seed)
