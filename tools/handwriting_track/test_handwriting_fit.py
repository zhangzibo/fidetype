"""Generated CPU checks. No data reader, checkpoint or full training run."""
from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest
from fidetype.benchmark import tracks

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.handwriting_track import fit, prepare, word_guard  # noqa: E402
from tools.handwriting_track.test_handwriting_cuts import roster  # noqa: E402,F401


@pytest.fixture(scope="module")
def run():
    pytest.importorskip("torch")
    base = ROOT / "experiments/2026-11-19-p15-08-e1-cross-body"
    # f3ad0230. Import only verified definitions, never call main or a reader.
    for source, digest in (
        (base / "run.py", "f366a8b17f3d796732d7f7268e4fc9b82b08f2ff04a3d38263378fec01da93ff"),
        (base / "e1.py", "a49264d8ed4e30131d5c28eb854289b4906d10b839ab459b127ff467eca64615"),
        (base.parent / "2026-11-16-p11-01-emg-decoder/emgdec.py",
         "d02806b83ae8a80b194ba12172b1fde7f63a2937b56868f17357a9e9625e0074"),
    ):
        assert sha256(source.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == digest
    with pytest.MonkeyPatch.context() as m:
        m.setattr(sys, "path", sys.path.copy())
        for key in ("e1", "emgdec"):
            m.setitem(sys.modules, key, None)
            del sys.modules[key]
        spec = importlib.util.spec_from_file_location("_writing_reference", base / "run.py")
        module = importlib.util.module_from_spec(spec)
        m.setitem(sys.modules, spec.name, module)
        spec.loader.exec_module(module)
    return module


@pytest.fixture
def release(roster):
    sessions, manifest, pins = roster
    cuts = list(manifest)
    payloads = {}
    for j, (cut, entry) in enumerate(zip(manifest, prepare._entries(), strict=True)):
        r = cut.trial
        if r.s == "train":
            k = r.session_index
            name = sessions[k].name
            entry["fp"] = tracks.fingerprint("willett-hw", f"{name}|{cut.index}", "a #.|4")
            cuts[j] = replace(cut, trial=replace(r, fp=entry["fp"]))
            payloads[r.h] = (name, cut.index, np.full((4, 192), k, np.uint8), "a>#~")
    return (sessions, tuple(cuts), pins), payloads


def test_stop_before_any_release(roster):
    load = Mock()
    for denied in (False, None, 1):
        with pytest.raises(InterruptedError):
            fit.fit(*roster, load, run=None, proceed=lambda n: denied)
    load.assert_not_called()


def test_order_target_and_same_snapshot(run, release):
    args, payloads = release
    seen = []
    buffer = np.empty((4, 192), np.uint8)

    def read(h):
        seen.append(h)
        name, i, x, text = payloads[h]
        buffer[:] = x
        return name, i, buffer, text

    stats, items, pool = fit._training(run.e1, *args, read, lambda n: True)
    assert seen == list(payloads) and len(seen) == 527
    assert all(np.all(x == k) and not x.flags.writeable and run.e1.decode(y) == "a #."
               for x, y, k in items)
    ordered = [(c.trial.session_index, c.index) for c in args[1] if c.trial.s == "train"]
    assert pool == sorted(range(527), key=lambda j: sha256(
        f"fidetype-p15-08-2026-11-19|budget|0|{ordered[j][0]}|{ordered[j][1]}".encode()).digest())
    np.testing.assert_array_equal(stats.mean[:7, 0], np.arange(7))


def test_invalid_release_before_first_step(run, release):
    args, payloads = release
    sessions, manifest, pins = args
    loader = Mock()
    with pytest.raises(ValueError, match="pin"):
        fit.fit(sessions, manifest, {}, loader, run=run, proceed=lambda n: True)
    loader.assert_not_called()
    name, i, x, text = next(iter(payloads.values()))
    for bad in [(name, i + 1, x, text), ("other", i, x, text), (name, i, x, "a>~"),
                (name, i, x + 1, text), (name, i, x.astype(float), text)]:
        loader.return_value = bad
        with pytest.raises(ValueError):
            fit.fit(*args, loader, run=run, proceed=lambda n: True)
    assert loader.call_count == 5
    fp = tracks.fingerprint("willett-hw", f"{name}|{i}", "aaab|4")
    prepare._entries()[0]["fp"] = fp
    first = replace(manifest[0], trial=replace(manifest[0].trial, fp=fp))
    with pytest.raises(ValueError, match="CTC"):
        fit.fit(sessions, (first,) + manifest[1:], pins, lambda h: (name, i, x, "aaab"),
                run=run, proceed=lambda n: True)


def test_fit_stops_after_one_tiny_step_and_restores_rng(run, release, monkeypatch):
    import torch
    args, payloads = release
    cfg = run.e1.TrunkCfg(d=8, dilations=(1,))
    monkeypatch.setattr(run.e1, "TrunkCfg", lambda: cfg)
    seen = []
    prior = torch.get_rng_state()
    with pytest.raises(InterruptedError):
        fit.fit(*args, payloads.__getitem__, run=run, proceed=lambda n: seen.append(n) or n == 0)
    assert seen[-1] == 1 and set(seen) == {0, 1}
    assert torch.equal(prior, torch.get_rng_state())


def test_reference_update_and_replay_inference(run):
    import torch
    e = run.e1
    cfg = e.FTCfg(max_frames=100)
    rng = np.random.default_rng(47)
    items = [(rng.integers(0, 12, (n, 192), dtype=np.uint8), e.encode("ab#"), k)
             for k, n in enumerate((38, 31, 46, 39))]
    lengths = {i: len(x) for i, (x, _, _) in enumerate(items)}
    ctx = SimpleNamespace(trunk=e.TrunkCfg(d=8, dilations=(1,)), device="cpu")
    stats = SimpleNamespace(mean=np.arange(1920, dtype=np.float32).reshape(10, 192) / 200,
                            std=np.full((10, 192), 3, np.float32), n_sessions=10)
    with torch.random.fork_rng(devices=[]):
        ref = run.init_model(ctx, stats, "R", 0)
        model = deepcopy(ref)
        a, b = (run.make_optim(m, .01, .0005) for m in (ref, model))
        for step in (0, 1):
            # Direct transcription of the reference draw and update order.
            rng = np.random.default_rng([0, run.budget_code("all"), 0, step])
            gen = torch.Generator().manual_seed(int(rng.integers(2**62)))
            torch.random.default_generator.manual_seed(int(rng.integers(2**62)))
            batch = e.collate([items[j] for j in e.pack_batch(range(4), lengths, 100, rng)])
            t = {key: torch.from_numpy(value) for key, value in batch.items()}
            x = e.augment_w(ref.normalise(t["x"], t["sess"]), t["lengths"], cfg, gen)
            lp = ref(x, t["sess"], normalised=True)
            loss = torch.nn.functional.ctc_loss(lp.transpose(0, 1), t["targets"], t["lengths"],
                                                t["target_lengths"], reduction="mean", zero_infinity=True)
            for group in a.param_groups:
                group["lr"] = .0005 * (step + 1) / 100
            a.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(ref.parameters(), 1.)
            a.step()
            assert fit._step(e, cfg, model, b, items, range(4), lengths, step) == loss.item()
            for actual, expected in zip(model.parameters(), ref.parameters(), strict=True):
                assert torch.equal(actual, expected)

    infer = fit._freeze(e, model)
    assert all(not p.requires_grad and p.grad is None for p in model.parameters())
    raw = items[0][0]
    with torch.autocast("cpu"), pytest.raises(ValueError, match="float32"):
        infer(raw, 0)
    for k in (0, 9):
        got = word_guard._frames(infer(raw, k))
        np.testing.assert_array_equal(got, e.sentence_log_probs(ref, raw, k, "cpu"))
    for bad, k in ((raw, True), (raw, 10), (raw[:, :-1], 0), (raw.astype(float), 0)):
        with pytest.raises(ValueError):
            infer(bad, k)


@pytest.mark.parametrize("fault", ["skip", "moment", "loss"])
def test_no_skips_or_nonfinite_state(run, monkeypatch, fault):
    import torch
    e = run.e1
    with torch.random.fork_rng(devices=[]):
        m = e.XBody(e.TrunkCfg(d=8, dilations=(1,)), "willett")
        opt = run.make_optim(m, .01, .0005)
        original = opt.step

        def faulty():
            if fault == "moment":
                original()
                next(iter(opt.state.values()))["exp_avg"].fill_(float("inf"))

        if fault == "loss":
            monkeypatch.setattr(torch.nn.functional, "ctc_loss", lambda *a, **k: torch.tensor(float("nan")))
        else:
            monkeypatch.setattr(opt, "step", faulty)
        items = [(np.zeros((8, 192), np.uint8), e.encode("#"), 0)]
        with pytest.raises((RuntimeError, FloatingPointError)):
            fit._step(e, e.FTCfg(), m, opt, items, [0], {0: 8}, 0)
