"""Fresh-interpreter queue runner checks using disposable generated private-format files."""

import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import torch
from torch.optim.optimizer import register_optimizer_step_post_hook

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import runner as job
import inputs
import prepare_inputs
from inputs import CACHE, E_PATH, I_PATH, SALT, digest, e1, f3, file_hash, verify


def source_models(root):
    torch.manual_seed(82)
    cfg = e1.TrunkCfg(d=8, kernel=3, dilations=(1,))
    for key, model in [(E_PATH, e1.XBody(cfg, "text")), (I_PATH, f3.i_model(cfg, 512, 41))]:
        path = root / key
        path.parent.mkdir(parents=True)
        torch.save({"model": model.state_dict(), "step": 30000}, path)


def generated(root):
    source_models(root)
    rng = np.random.default_rng(55)
    cache = root / CACHE
    cache.mkdir(parents=True)
    meta, off, xs = [], [0], []
    for i in range(12):
        x = rng.integers(0, 5, size=(16 + i, e1.N_W), dtype=np.uint8)
        meta.append({"ok": True, "session_name": "generated", "session": 0, "block": i // 3,
                     "trial": i, "row": i, "text": "xy" if i % 2 else "yx", "n_write": 12, "T": len(x)})
        xs.append(x)
        off.append(off[-1] + len(x))
    splits = e1.make_splits(meta, SALT)
    for name, value in (("meta", meta), ("splits", splits),
                        ("DONE", {"n_" + k: len(splits[k]) for k in ("pool", "val", "test")})):
        job.write(cache / (name + ".json"), value)
    np.savez(cache / "sess0.npz", x=np.concatenate(xs), off=off)
    train = np.concatenate([xs[i] for i in range(len(xs)) if i not in splits["test"]])
    np.savez(cache / "norm.npz", mean=train.mean(0, keepdims=True), std=train.std(0, keepdims=True))
    pins = {key: file_hash(root / key) for key in [E_PATH, I_PATH, *(
        p.relative_to(root).as_posix() for p in cache.iterdir())]}
    order = {k: [("generated", i // 3, i) for i in splits[k]] for k in ("pool", "val", "test")}
    pin = root / "p15-62-admission" / "inputs.json"
    pin.parent.mkdir()
    job.write(pin, {"format": 1, "study": "p15-62", "generated": True, "sha256": pins,
                    "order_sha256": digest(order), "vocab_sha256": digest(e1.VOCAB)})
    return pin


def run(root, *args):
    env = dict(os.environ, HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1", OMP_NUM_THREADS="1",
               OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    return subprocess.run([sys.executable, "-IB", str(HERE / "runner.py"), "--fixture-root",
                           str(root), *args], env=env, timeout=150, capture_output=True)


def test_resume_and_seal(tmp_path):
    generated(tmp_path)
    out = tmp_path / "p15-62"
    first = run(tmp_path, "--fixture-pause-step", "7")
    assert first.returncode == 3, first.stderr
    ck = out / "70-E-normal" / "0" / "latest.pt"
    assert torch.load(ck, weights_only=True)["step"] == 7
    assert not (out / "selection.json").exists() and not list(out.rglob("score.json"))
    before = job.read(out / "clock.json")
    assert before["opened"] is None and before["used"] > 0
    resumed = run(tmp_path)
    assert resumed.returncode == 0, resumed.stderr
    after = job.read(out / "summary.json")
    assert after["generated"] and after["disposition"] == "complete"
    assert after["charged_seconds"] > before["used"]
    assert len(after["slots"]) == 16 and len(after["primary"]["scores"]) == 16
    assert after["primary"]["pairs"]["H1"]["n_seeds"] == 2
    assert after["attempt_zero"]["pairs"]["H4"]["n_seeds"] == 2
    ck_resumed = torch.load(ck, weights_only=True)
    assert ck_resumed["step"] == len(ck_resumed["tail"]) == 100
    # An independent uninterrupted attempt must land on exactly the same model and optimizer.
    _, store, sources = verify(tmp_path, True)
    ctx = job.R8.ctx_from_config(job.RECIPE, out, "cpu", tmp_path / CACHE)
    ctx.trunk = e1.TrunkCfg(d=8, kernel=3, dilations=(1,))
    ctx.ft.max_frames = 75
    ref = tmp_path / "control"
    ref.mkdir()
    job.write(ref / "start.json", {"elapsed": 0})
    class FixedClock:
        def elapsed(self):
            return 1
    job.fit(ctx, store, sources, job.head_start(store), 70, "E", None, 0, ref, FixedClock(), 100, "control", None)
    direct = torch.load(ref / "latest.pt", weights_only=True)
    assert ck_resumed["tail"] == direct["tail"]
    assert all(torch.equal(ck_resumed["model"][k], v) for k, v in direct["model"].items())
    for group, values in direct["opt"]["state"].items():
        assert all(torch.equal(v, ck_resumed["opt"]["state"][group][k]) for k, v in values.items())


@pytest.mark.parametrize("legacy,near_cap", [(False, False), (True, False), (False, True)])
def test_periodic_checkpoint_and_resume(tmp_path, monkeypatch, legacy, near_cap):
    generated(tmp_path)
    out = tmp_path / "p15-62"
    out.mkdir()
    manifest = out / "manifest.json"
    if legacy:
        verified, store, _ = verify(tmp_path, True)
        job.write(manifest, {"inputs": verified, "start": job.head_start(store), "generated": True,
                             "seeds": [70, 71], "steps": 100, "recipe": file_hash(job.RECIPE),
                             "protocol": file_hash(HERE / "plan.md")})
    seconds = 0
    saves = []
    save = job.R8.atomic_save

    def record_save(payload, path):
        saves.append(payload["step"])
        if legacy and payload["step"] == 11:
            # Write the exact 75a00f57 checkpoint schema, independently of any
            # metadata the current writer adds, before testing the old reader path.
            payload = {key: payload[key] for key in ("model", "opt", "step", "skipped", "tail")}
            payload["signature"] = [digest(job.read(manifest)), 70, "E", None, 0, 100]
        save(payload, path)

    def advance_clock(*args):
        nonlocal seconds
        seconds += 60

    monkeypatch.setattr(job, "time", SimpleNamespace(monotonic=lambda: seconds))
    monkeypatch.setattr(job.R8, "atomic_save", record_save)
    clock = job.Clock(out, job.CAP)
    if near_cap:
        monkeypatch.setattr(clock, "elapsed", lambda: job.CAP - 720 + seconds)
    try:
        with register_optimizer_step_post_hook(advance_clock):
            with pytest.raises(job.Paused):
                job.execute(out, tmp_path, True, clock, fixture_pause=11)
            assert saves == ([2, 4, 6, 8, 10, 11] if legacy or near_cap else [10, 11])
            identity = job.read(manifest)
            if legacy:
                assert "checkpoint_minutes" not in identity
            else:
                assert identity["checkpoint_minutes"] == 10
            saves.clear()
            with pytest.raises(job.Paused):
                job.execute(out, tmp_path, True, clock, fixture_pause=12)
            assert saves == [12]
            ck = torch.load(out / "70-E-normal/0/latest.pt", weights_only=True)
            assert ck["signature"][0] == digest(identity)
            assert ck["step"] == len(ck["tail"]) == 12
            if legacy:
                # Continue the historical payload against an uninterrupted attempt.
                direct = tmp_path / "direct"
                direct.mkdir()
                job.write(direct / "start.json", {"elapsed": 0})
                _, store, sources = verify(tmp_path, True)
                ctx = job.R8.ctx_from_config(job.RECIPE, direct, "cpu", tmp_path / CACHE)
                ctx.trunk = e1.TrunkCfg(d=8, kernel=3, dilations=(1,))
                ctx.ft.max_frames = 75
                with pytest.raises(job.Paused):
                    job.fit(ctx, store, sources, identity["start"], 70, "E", None, 0, direct, clock,
                            100, digest(identity), fixture_pause=12, checkpoint_minutes=2)
                expected = torch.load(direct / "latest.pt", weights_only=True)
                for key in ("model", "opt", "step", "skipped", "tail"):
                    torch.testing.assert_close(ck[key], expected[key], rtol=0, atol=0)
    finally:
        clock.close()


def test_refuses_same_size_split_swap_and_mismatched_sources(tmp_path):
    pin = generated(tmp_path)
    cache = tmp_path / CACHE
    original = job.read(cache / "splits.json")
    swapped = job.read(cache / "splits.json")
    swapped["pool"][0], swapped["test"][0] = swapped["test"][0], swapped["pool"][0]
    job.write(cache / "splits.json", swapped)
    with pytest.raises(ValueError, match="digest"):
        verify(tmp_path, True)
    receipt = job.read(pin)
    receipt["sha256"][CACHE + "/splits.json"] = file_hash(cache / "splits.json")
    job.write(pin, receipt)
    with pytest.raises(ValueError, match="source-derived"):
        verify(tmp_path, True)
    job.write(cache / "splits.json", original)
    receipt["sha256"][CACHE + "/splits.json"] = file_hash(cache / "splits.json")
    receipt["sha256"][I_PATH] = receipt["sha256"][E_PATH]
    job.write(pin, receipt)
    failure = run(tmp_path)
    assert failure.returncode == 2 and (tmp_path / "p15-62" / "FAILED").exists()
    assert not list((tmp_path / "p15-62").rglob("latest.pt"))


def test_durable_cap_and_reentry(tmp_path):
    generated(tmp_path)
    out = tmp_path / "p15-62"
    out.mkdir()
    job.write(out / "clock.json", {"cap": job.CAP, "used": job.CAP, "opened": None})
    assert run(tmp_path).returncode == 0
    report = job.read(out / "summary.json")
    assert report["disposition"] == "hard cap" and report["primary"]["pairs"]["H1"]["verdict"] == "incomplete"
    assert not list(out.rglob("latest.pt"))
    baseline = (out / "summary.json").read_bytes()
    assert run(tmp_path).returncode == 0 and (out / "summary.json").read_bytes() == baseline


def test_preflight_checks_original_row_signal_label_and_statistics(tmp_path):
    generated(tmp_path)
    cache = tmp_path / CACHE
    meta = job.read(cache / "meta.json")
    raw = tmp_path / "original"
    path = raw / "t5.fixture" / "sentences.mat"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"synthetic source")
    with np.load(cache / "sess0.npz") as z:
        off, data = z["off"], z["x"]
    rows = []
    for i, row in enumerate(meta):
        row.update(session_name="t5.fixture", cond="generated")
        rows.append({**row, "excluded": False, "x": data[off[i]:off[i+1]].copy()})
    job.write(cache / "meta.json", meta)
    samples = np.concatenate([r["x"] for i, r in enumerate(rows) if i not in job.read(cache / "splits.json")["test"]])
    np.savez(cache / "norm.npz", mean=samples.mean(0).astype(np.float32)[None],
             std=np.maximum(samples.std(0), 0.1).astype(np.float32)[None])
    pins = {"session_sha256": {"t5.fixture": file_hash(path)},
            "checkpoint_sha256": {k: file_hash(tmp_path / k) for k in (E_PATH, I_PATH)}}
    record = prepare_inputs.reconcile(tmp_path, raw, pins, lambda _: rows)
    assert record["original_evidence_sha256"] == digest(pins)
    rows[0]["x"][0, 0] += 1
    with pytest.raises(ValueError, match="cached example"):
        prepare_inputs.reconcile(tmp_path, raw, pins, lambda _: rows)
    rows[0]["x"][0, 0] -= 1
    rows[0]["text"] = "zz"
    with pytest.raises(ValueError, match="cached example"):
        prepare_inputs.reconcile(tmp_path, raw, pins, lambda _: rows)


def test_unclean_elapsed_is_charged_before_admission(tmp_path):
    import time
    job.write(tmp_path / "clock.json", {"used": 20, "opened": time.time() - 8, "cap": job.CAP})
    clock = job.Clock(tmp_path, job.CAP)
    assert clock.elapsed() >= 28
    clock.close()
    assert job.read(tmp_path / "clock.json")["opened"] is None


def test_historical_mat_reader_consumes_verified_private_copy(tmp_path, monkeypatch):
    sio = pytest.importorskip("scipy.io")
    root = tmp_path / "bci-data/derived"
    source_models(root)
    raw = tmp_path / "bci-data/raw/willett-handwriting/extracted/handwritingBCIData/Datasets"
    original = raw / "t5.generated" / "sentences.mat"
    original.parent.mkdir(parents=True)
    counts = [4, 5, 6]
    labels = np.array(["ab", "bc", "cd"], dtype=object).reshape(-1, 1)
    sig = np.arange(sum(counts) * e1.N_W, dtype=np.uint8).reshape(-1, e1.N_W)
    sio.savemat(original, {"neuralActivityTimeSeries": sig, "blockNumsTimeSeries": np.repeat([1, 2, 3], counts),
                           "goCueOnsetTimeBin": [1, 5, 10], "numTimeBinsPerSentence": counts,
                           "sentenceBlockNums": [1, 2, 3], "excludedSentences": [0, 0, 0],
                           "intendedText": labels, "sentenceCondition": labels})
    ctx = job.R8.ctx_from_config(job.RECIPE, root, "cpu", root / CACHE)
    job.R8.stage_prep(ctx, raw)
    pins = {"session_sha256": {original.parent.name: file_hash(original)},
            "checkpoint_sha256": {k: file_hash(root / k) for k in (E_PATH, I_PATH)}}
    pin = tmp_path / "independent-pins.json"
    job.write(pin, pins)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    monkeypatch.setattr(sys, "argv", ["prepare_inputs.py", "--trusted-pins", str(pin)])
    # Full production preflight reads a genuine MAT and reaches the registered real-size
    # gate. This deliberately small generated cohort must never receive an admission receipt.
    with pytest.raises(ValueError, match="registered pool mismatch"):
        prepare_inputs.main()
    assert not (root / "p15-62-admission" / "inputs.json").exists()
    real_decode = e1.load_willett_session
    def decode(path):
        assert path != original and path.is_relative_to(root / "p15-62-admission")
        original.write_bytes(b"changed after verification")
        return real_decode(path)
    result = prepare_inputs.reconcile(root, raw, pins, decode)
    assert result["original_evidence_sha256"] == digest(pins)
    assert not list((root / "p15-62-admission").rglob("*.mat"))


def test_fit_consumes_verified_split_after_atomic_replacement(tmp_path, monkeypatch):
    generated(tmp_path)
    out = tmp_path / "p15-62"
    out.mkdir()
    original = job.read(tmp_path / CACHE / "splits.json")
    snap = inputs.snapshot
    def replace_after_read(path, expected):
        data = snap(path, expected)
        if path.name == "splits.json":
            swapped = json.loads(data)
            swapped["pool"][0], swapped["test"][0] = swapped["test"][0], swapped["pool"][0]
            job.write(path, swapped)
        return data
    monkeypatch.setattr(inputs, "snapshot", replace_after_read)
    def inspect_fit(ctx, store, *args):
        assert store.splits == original and job.read(tmp_path / CACHE / "splits.json") != original
        raise job.Paused
    monkeypatch.setattr(job, "fit", inspect_fit)
    clock = job.Clock(out, job.CAP)
    try:
        with pytest.raises(job.Paused):
            job.execute(out, tmp_path, True, clock, None)
    finally:
        clock.close()


def test_expiry_publishes_saved_scores_without_bootstrap(tmp_path, monkeypatch):
    generated(tmp_path)
    out = tmp_path / "p15-62"
    d = out / "70-E-normal" / "0"
    d.mkdir(parents=True)
    job.write(d / "fit.json", {"trained": True})
    job.write(d / "score.json", {"test_cer_final": 0.5, "test_ref": [2, 2],
                                 "test_edits_final": [1, 1], "c1_shuffled_cer": 1.0})
    frozen = {"pairs": {h: {"verdict": "failed"} for h in ("H1", "H4", "I_vs_E")}}
    job.write(out / "primary.json", frozen)
    job.write(out / "clock.json", {"cap": job.CAP, "used": job.CAP, "opened": None})
    import report
    monkeypatch.setattr(report, "comparison", lambda *a, **kw: pytest.fail("scoring after cap"))
    assert job.main(["--fixture-root", str(tmp_path)]) == 0
    result = job.read(out / "summary.json")
    assert result["primary"] == frozen and result["disposition"] == "hard cap"
    partial = result["attempt_zero"]
    assert partial["scores"]["70-E-normal"]["characters"] == 4
    assert partial["scores"]["70-E-normal"]["c1_shuffled_cer"] == 1.0
    assert partial["pairs"]["H1"]["verdict"] == "incomplete"
    assert job.main(["--fixture-root", str(tmp_path)]) == 0

