"""Exercise the Toronto trainer's process recovery without training.

The child substitutes numeric operations and JSON serialization. The trainer
owns splits, epoch order, checkpoint publication, restore, skip and finalization.
A separate optional check replays a single CPU dropout mask with Torch.
"""
from contextlib import nullcontext
import importlib.util
import json
import os
from pathlib import Path
import random
import subprocess
import sys
from types import ModuleType, SimpleNamespace

import numpy as np
import pytest


TRAINER = Path(__file__).resolve().parents[1] / "experiments/2026-11-11-emg-toronto/train.py"
FIRST, SECOND = "xsession_linear", "xsession"
INTERRUPTED = 73


class Array(np.ndarray):
    def to(self, device):
        assert device.type == "cpu"
        return self

    def float(self):
        return self.astype(np.float32)

    def detach(self):
        return self

    def cpu(self):
        return self

    def numpy(self):
        return np.asarray(self)


class Generator(random.Random):
    def manual_seed(self, seed):
        self.seed(seed)
        return self

    def get_state(self):
        version, state, gaussian = self.getstate()
        return [version, list(state), gaussian]

    def set_state(self, state):
        version, values, gaussian = state
        self.setstate((version, tuple(values), gaussian))


class Counter:
    def __init__(self, *args, **kwargs):
        self.steps = 0

    def step(self):
        self.steps += 1

    def state_dict(self):
        return {"steps": self.steps}

    def load_state_dict(self, state):
        self.steps = state["steps"]

    def zero_grad(self, **kwargs):
        pass


class Model(Counter):
    def __init__(self, dropout=0):
        super().__init__()
        self.dropout = dropout

    def to(self, device):
        assert device.type == "cpu"
        return self

    def parameters(self):
        return ()

    def train(self):
        self.active = True

    def eval(self):
        self.active = False
        return self

    def __call__(self, x):
        # No parameter updates. Count forward calls and expose the shuffled,
        # jittered batch in the synthetic loss via the first logit.
        if self.active:
            self.step()
            if self.dropout:
                # Like Torch dropout, consume the default RNG independently
                # of the generator supplied to randperm and augmentation.
                keep = [DEFAULT.random() >= self.dropout for _ in range(len(x))]
                x = x * np.array(keep)[:, None, None] / (1 - self.dropout)
        scores = np.zeros((len(x), 27), dtype=np.float32)
        scores[:, 0] = self.steps + x[:, 0, 0]
        return scores.view(Array)


class Loss(float):
    def backward(self):
        pass


DEFAULT = Generator()


def install_backend():
    torch = ModuleType("torch")
    torch.nn = ModuleType("torch.nn")
    torch.nn.Module = object
    torch.nn.functional = ModuleType("torch.nn.functional")
    torch.nn.functional.cross_entropy = lambda x, y, weight: Loss(x[0, 0])
    torch.no_grad = lambda: lambda fn: fn
    torch.device = lambda name: SimpleNamespace(type=name)
    torch.cuda = SimpleNamespace(is_available=lambda: False)
    torch.manual_seed = DEFAULT.manual_seed
    torch.get_rng_state = DEFAULT.get_state
    torch.set_rng_state = DEFAULT.set_state
    torch.Generator = Generator
    torch.randperm = lambda n, generator: np.array(generator.sample(range(n), n)).view(Array)
    torch.optim = SimpleNamespace(AdamW=Counter, lr_scheduler=SimpleNamespace(OneCycleLR=Counter))
    torch.float32 = np.float32
    torch.from_numpy = torch.as_tensor = torch.tensor = (
        lambda x, dtype=None, device=None: np.asarray(x, dtype=dtype).view(Array))
    torch.zeros = lambda *shape, device: np.zeros(shape).view(Array)
    torch.save = lambda obj, path: path.write_text(json.dumps(obj, allow_nan=False))

    def load(path, **kwargs):
        if path.name == "latest.pt":
            assert kwargs["map_location"] == "cpu"
        return json.loads(path.read_bytes())

    torch.load = load
    sys.modules.update({"torch": torch, "torch.nn": torch.nn, "torch.nn.functional": torch.nn.functional})


def load_trainer():
    spec = importlib.util.spec_from_file_location("toronto", TRAINER)
    trainer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(trainer)
    return trainer


def child(root, stop, patience):
    install_backend()
    trainer = load_trainer()
    trainer.RUNS = trainer.CACHE = root
    trainer.LOGF = root / "train.log"
    trainer.CONFIG = {"seed": 7, "xsubject_folds": 2}
    trainer.TC = dict(val_fraction=.5, epochs=3, batch_size=2, patience=patience,
                      dropout=.3, lr=.01, weight_decay=0)
    trainer.CROP = 2
    trainer.keep_awake = lambda log: nullcontext()
    trainer.time = SimpleNamespace(time=lambda: 0, strftime=lambda fmt: "fixture ")
    trainer.ConvNet = trainer.LinearNet = Model
    trainer.crop = lambda x, train, gen: x
    trainer.augment = lambda x, gen: x + gen.random()

    # Observe each successfully published checkpoint before the trainer
    # removes latest.pt on completion. Exit before status.json catches up.
    publish = trainer.save_checkpoint

    def capture(state, target):
        publish(state, target)
        if target.name == "latest.pt":
            run, epoch = target.parent.name, state["epoch"]
            with (root / f"{run}-{epoch}.json").open("xb") as f:
                f.write(target.read_bytes())
            if run == SECOND and epoch == stop:
                os._exit(INTERRUPTED)

    trainer.save_checkpoint = capture
    sys.argv = [str(TRAINER), "--cpu", "--runs", f"{FIRST},{SECOND}"]
    trainer.main()


def prepare(root):
    root.mkdir()
    files = [dict(participant="p1", session=s, order=1, key=str(i))
             for i, s in enumerate(["T1"] * 8 + ["T2"] * 2)]
    (root / "files.json").write_text(json.dumps(files))
    np.savez(root / "windows.npz", X=np.arange(20).reshape(10, 1, 2),
             label=np.array([0, 1] * 4 + [0, 26]), file_idx=np.arange(10))


def launch(root, stop=-1, patience=4):
    env = dict(os.environ, OMP_NUM_THREADS="1", HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1",
               MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", FIDETYPE_BCI_DATA=str(root))
    result = subprocess.run([sys.executable, "-I", "-B", str(Path(__file__).resolve()),
                             str(root), str(stop), str(patience)],
                            cwd=root, env=env, timeout=60)
    assert result.returncode == (INTERRUPTED if stop >= 0 else 0)


@pytest.mark.parametrize("stop,patience", [(1, 4), (2, 4), (1, 1)])
def test_toronto_restart(tmp_path, stop, patience):
    full, resumed = tmp_path / "full", tmp_path / "resumed"
    for folder in (full, resumed):
        prepare(folder)
    launch(full, patience=patience)
    launch(resumed, stop, patience)
    assert not (resumed / "ALL_DONE").exists()
    assert not (resumed / "summary.json").exists()
    assert json.loads((resumed / FIRST / "status.json").read_bytes())["status"] == "done"
    saved = resumed / SECOND / "latest.pt"
    assert saved.read_bytes() == (full / f"{SECOND}-{stop}.json").read_bytes()
    assert json.loads((resumed / SECOND / "status.json").read_bytes()) == {
        "status": "running", "epoch": stop - 1}
    assert not (resumed / SECOND / "preds.npz").exists()
    previous = {p.name: p.read_bytes() for p in (resumed / FIRST).iterdir()}

    launch(resumed, patience=patience)
    assert (resumed / "ALL_DONE").exists() and not saved.exists()
    assert previous == {p.name: p.read_bytes() for p in (resumed / FIRST).iterdir()}
    log = (resumed / "train.log").read_text()
    assert f"{FIRST}: already done, skip" in log
    assert f"{SECOND}: resume at epoch {stop + 1}" in log
    for name in ("splits.json", "summary.json"):
        assert (resumed / name).read_bytes() == (full / name).read_bytes()
    epochs = min(3, patience + 1)
    for run in (FIRST, SECOND):
        assert not (resumed / f"{run}-{epochs}.json").exists()
        for epoch in range(epochs):
            name = f"{run}-{epoch}.json"
            assert (resumed / name).read_bytes() == (full / name).read_bytes()
        for name in ("best.pt", "metrics.json", "status.json"):
            assert (resumed / run / name).read_bytes() == (full / run / name).read_bytes()
        with np.load(full / run / "preds.npz") as a, np.load(resumed / run / "preds.npz") as b:
            for name in ("idx", "logits", "zero_logits"):
                np.testing.assert_array_equal(a[name], b[name])
    last = json.loads((resumed / f"{SECOND}-{epochs - 1}.json").read_bytes())
    assert last["model"] == last["sched"] == last["opt"]
    assert last["model"]["steps"] > 0 and last["bad"] == epochs - 1
    assert [row["epoch"] for row in last["hist"]] == list(range(epochs))
    first = json.loads((resumed / f"{SECOND}-0.json").read_bytes())
    assert last["gen"] != first["gen"]
    assert last["rng"]["cpu"] != first["rng"]["cpu"]
    if patience == 1:
        assert "early stop already reached at epoch 1" in log


@pytest.mark.parametrize("patience", [1, 4])
def test_legacy_checkpoint(tmp_path, patience):
    root = tmp_path / "legacy"
    prepare(root)
    launch(root, stop=1, patience=patience)
    latest = root / SECOND / "latest.pt"
    old = json.loads(latest.read_bytes())
    del old["rng"]
    latest.write_text(json.dumps(old))
    launch(root, patience=patience)
    assert "exact dropout replay unavailable" in (root / "train.log").read_text()
    history = json.loads((root / SECOND / "metrics.json").read_bytes())["history"]
    assert history[:2] == old["hist"]
    assert len(history) == (2 if patience == 1 else 3)
    assert (root / "ALL_DONE").exists() and not latest.exists()
    if patience == 4:
        assert "cpu" in json.loads((root / f"{SECOND}-2.json").read_bytes())["rng"]


def test_device_generator_is_separate(monkeypatch):
    # String tokens only. Never query a device or initialize a backend.
    monkeypatch.setattr(sys, "path", sys.path.copy())
    monkeypatch.setenv("TORCH_ROCM_AOTRITON_ENABLE_EXPERIMENTAL", "1")
    restored = []
    dev = SimpleNamespace(type="cuda")
    backend = ModuleType("torch")
    backend.nn = ModuleType("torch.nn")
    backend.nn.Module = object
    backend.nn.functional = ModuleType("torch.nn.functional")
    backend.no_grad = lambda: lambda fn: fn
    backend.get_rng_state = lambda: "host"
    backend.set_rng_state = restored.append
    backend.cuda = SimpleNamespace(get_rng_state=lambda d: "device" if d is dev else None,
                                   set_rng_state=lambda state, d: restored.append((state, d)))
    for module in (backend, backend.nn, backend.nn.functional):
        monkeypatch.setitem(sys.modules, module.__name__, module)
    trainer = load_trainer()
    state = trainer._rng_state(dev)
    assert state == {"cpu": "host", "cuda": "device"}
    assert trainer._restore_rng(state, dev)
    assert restored == ["host", ("device", dev)]
    assert not trainer._restore_rng({"cpu": "host"}, dev)
    assert not trainer._restore_rng(state, SimpleNamespace(type="cpu"))


def test_cpu_dropout_state(tmp_path, monkeypatch):
    torch = pytest.importorskip("torch")
    monkeypatch.setattr(sys, "path", sys.path.copy())
    monkeypatch.setenv("TORCH_ROCM_AOTRITON_ENABLE_EXPERIMENTAL", "1")
    trainer = load_trainer()
    dev = torch.device("cpu")
    x = torch.ones(128, device=dev)
    with torch.random.fork_rng(devices=[]):
        torch.default_generator.manual_seed(91)
        checkpoint = tmp_path / "rng.pt"
        trainer.save_checkpoint(trainer._rng_state(dev), checkpoint)
        expected = torch.nn.functional.dropout(x, p=.3)
        assert not torch.equal(torch.nn.functional.dropout(x, p=.3), expected)
        state = torch.load(checkpoint, map_location="cpu", weights_only=True)
        assert set(state) == {"cpu"}
        assert trainer._restore_rng(state, dev)
        assert torch.equal(torch.nn.functional.dropout(x, p=.3), expected)


if __name__ == "__main__":
    child(Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]))
