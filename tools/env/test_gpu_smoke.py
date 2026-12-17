"""Generated CPU checks for the BatchNorm probe. No torch import or smoke launch."""

import ast
from contextlib import contextmanager, nullcontext
from pathlib import Path
import runpy
from types import SimpleNamespace

import numpy as np
import pytest


@pytest.fixture
def smoke():
    namespace = runpy.run_path(str(Path(__file__).with_name("gpu_smoke.py")))
    check = namespace["check_batchnorm"]
    check.__globals__["sys"] = SimpleNamespace(platform="win32")
    return check


@pytest.mark.parametrize("platform,hip,arch", [
    ("linux", "7.2", "gfx1101"), ("win32", None, "gfx1101"),
    ("win32", "7.2", "gfx11010"), ("win32", "7.2", ""),
])
def test_unsupported_target_does_not_touch_backend(smoke, platform, hip, arch, capsys):
    smoke.__globals__["sys"].platform = platform
    smoke(SimpleNamespace(version=SimpleNamespace(hip=hip)), "cpu", arch)
    assert "not checked" in capsys.readouterr().out


class Tensor(np.ndarray):
    def detach(self):
        return self

    def cpu(self):
        return self


@pytest.mark.parametrize("previous", [True, False])
@pytest.mark.parametrize("fault", [None, "forward", "backward", "sync", "nan", "missing", "wrong",
                                   "cnn", "linear"])
def test_fallback_and_restoration(smoke, previous, fault, capsys):
    backend = SimpleNamespace(enabled=previous)
    steps = []

    def tensor(values, *, dtype, device="cpu", requires_grad=False):
        assert device == "cpu" and dtype == np.float32
        result = np.asarray(values, dtype=dtype).view(Tensor)
        result.requires_grad = requires_grad
        return result

    class BatchNorm:
        def __init__(self, channels, affine=True):
            assert channels == 2 and backend.enabled is False
            self.affine = affine
            if affine:
                self.weight = SimpleNamespace()
                self.bias = SimpleNamespace()

        def to(self, device):
            assert device == "cpu"
            return self

        def train(self):
            return self

        def __call__(self, x):
            assert backend.enabled is False and x.requires_grad
            assert x.ndim == (4 if isinstance(self, BatchNorm2d) else 3 if self.affine else 2)
            steps.append(x.ndim)
            if fault == "forward":
                raise RuntimeError("forward")
            axes = (0, *range(2, x.ndim))
            a = np.asarray(x)
            inv = 1 / np.sqrt(a.var(axis=axes, keepdims=True) + 1e-5)
            y = (a - a.mean(axis=axes, keepdims=True)) * inv

            # Compute the full BatchNorm derivative independently of the smoke's constants.
            def backward(index):
                assert backend.enabled is False
                steps.append("backward")
                if fault == "backward":
                    raise RuntimeError("backward")
                dy = np.zeros_like(y)
                dy[index] = 1
                dx = inv * (dy - dy.mean(axis=axes, keepdims=True)
                            - y * (dy * y).mean(axis=axes, keepdims=True))
                x.grad = dx.view(Tensor)
                if self.affine:
                    self.weight.grad = (dy * y).sum(axis=axes).view(Tensor)
                    self.bias.grad = dy.sum(axis=axes).view(Tensor)
                if (fault, x.ndim) in (("cnn", 3), ("linear", 2)):
                    x.grad[0] += 1
                if fault == "missing":
                    x.grad = None
                if fault == "nan":
                    self.weight.grad[0] = np.nan
                if fault == "wrong":
                    self.bias.grad[1] += 1

            class Output(Tensor):
                def __getitem__(self, index):
                    return SimpleNamespace(sum=lambda: SimpleNamespace(backward=lambda: backward(index)))

            return y.view(Output)

    class BatchNorm2d(BatchNorm):
        pass

    def synchronize():
        assert backend.enabled is False
        steps.append("sync")
        if fault == "sync":
            raise RuntimeError("sync")

    def compare(actual, expected, **tolerances):
        np.testing.assert_allclose(np.asarray(actual), np.asarray(expected), **tolerances)
        steps.append("checked")

    fake = SimpleNamespace(version=SimpleNamespace(hip="7.2"), backends=SimpleNamespace(cudnn=backend),
                           nn=SimpleNamespace(BatchNorm2d=BatchNorm2d, BatchNorm1d=BatchNorm),
                           tensor=tensor, float32=np.float32,
                           cuda=SimpleNamespace(synchronize=synchronize), isfinite=np.isfinite,
                           testing=SimpleNamespace(assert_close=compare))
    if fault:
        with pytest.raises(AssertionError if fault in ("wrong", "cnn", "linear") else RuntimeError,
                           match=fault if fault in ("forward", "backward", "sync") else None):
            smoke(fake, "cpu", "gfx1101")
        assert "OK" not in capsys.readouterr().out
    else:
        smoke(fake, "cpu", "gfx1101:sramecc-:xnack-")
        assert steps == [step for rank in (4, 3, 2)
                         for step in [rank, "backward", "sync"] + ["checked"] * (2 if rank == 2 else 4)]
        assert "MIOpen disabled" in capsys.readouterr().out
    assert backend.enabled is previous


@pytest.mark.parametrize("platform,hip,arch,cpu,expected", [
    ("win32", "7.2", "gfx1101:sramecc-:xnack-", False, True),
    ("win32", "7.2", "gfx1101", False, True),
    ("win32", "7.2", "gfx1101", True, False),
    ("linux", "7.2", "gfx1101", False, False),
    ("win32", None, "gfx1101", False, False),
    ("win32", "7.2", "gfx11010", False, False),
    ("win32", "7.2", None, False, False),
])
@pytest.mark.parametrize("previous,fault", [(True, False), (True, True), (False, False)])
def test_toronto_entry(platform, hip, arch, cpu, expected, previous, fault):
    # Extract only the entry point and its context manager. Never load the trainer,
    # its config, checkpoints or data. All file operations use an in-memory sink.
    path = (Path(__file__).resolve().parents[2] / "experiments" /
            "2026-11-11-emg-toronto" / "train.py")
    tree = ast.parse(path.read_text(encoding="utf-8"))
    tree.body = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                 and node.name in ("main", "_batchnorm_backend")]
    backend = SimpleNamespace(enabled=previous)
    calls = []
    logs = []

    class Sink:
        def mkdir(self, **kwargs):
            pass

        def __truediv__(self, name):
            return self

        def write_text(self, text):
            pass

    def properties(dev):
        assert platform == "win32" and hip and dev.type == "cuda"
        return SimpleNamespace(gcnArchName=arch)

    def run_one(name, split, x, y, files, file_idx, dev):
        assert backend.enabled is (previous and not expected)
        assert dev.type == ("cpu" if cpu else "cuda")
        calls.append(name)
        if fault:
            raise RuntimeError("training failed")
        return {}

    parser = SimpleNamespace(add_argument=lambda *a, **kw: None,
                             parse_args=lambda: SimpleNamespace(cpu=cpu, runs="xsession,xsession_linear"))
    tensor = SimpleNamespace(shape=(2, 2), to=lambda dev: tensor)
    torch = SimpleNamespace(version=SimpleNamespace(hip=hip), backends=SimpleNamespace(cudnn=backend),
                            cuda=SimpleNamespace(is_available=lambda: True, get_device_properties=properties),
                            device=lambda kind: SimpleNamespace(type=kind), from_numpy=lambda x: tensor)
    scope = dict(contextmanager=contextmanager, sys=SimpleNamespace(platform=platform), torch=torch,
                 argparse=SimpleNamespace(ArgumentParser=lambda: parser), RUNS=Sink(), log=logs.append,
                 os=SimpleNamespace(getpid=lambda: 1), time=SimpleNamespace(strftime=lambda fmt: ""),
                 json=SimpleNamespace(dumps=lambda *a, **kw: ""), keep_awake=nullcontext,
                 load=lambda: (None,) * 4, run_one=run_one,
                 splits=lambda *a: ({"xsession": [], "xsession_linear": []}, {}))
    exec(compile(tree, str(path), "exec"), scope)
    if fault:
        with pytest.raises(RuntimeError, match="training failed"):
            scope["main"]()
    else:
        scope["main"]()
        assert calls == ["xsession", "xsession_linear"]
    assert any("MIOpen disabled" in line for line in logs) is expected
    assert backend.enabled is previous
