"""Generated CPU checks for the BatchNorm probe. No torch import or smoke launch."""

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
@pytest.mark.parametrize("fault", [None, "forward", "backward", "sync", "nan", "missing", "wrong"])
def test_fallback_and_restoration(smoke, previous, fault, capsys):
    backend = SimpleNamespace(enabled=previous)
    steps = []

    def tensor(values, *, dtype, device="cpu", requires_grad=False):
        assert device == "cpu" and dtype == np.float32
        result = np.asarray(values, dtype=dtype).view(Tensor)
        result.requires_grad = requires_grad
        return result

    class BatchNorm2d:
        def __init__(self, channels):
            assert channels == 2 and backend.enabled is False
            self.weight = SimpleNamespace()
            self.bias = SimpleNamespace()

        def to(self, device):
            assert device == "cpu"
            return self

        def train(self):
            return self

        def __call__(self, x):
            assert backend.enabled is False and x.requires_grad
            steps.append("forward")
            if fault == "forward":
                raise RuntimeError("forward")
            axes = (0, 2, 3)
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
                self.weight.grad = (dy * y).sum(axis=axes).view(Tensor)
                self.bias.grad = dy.sum(axis=axes).view(Tensor)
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

    def synchronize():
        assert backend.enabled is False
        steps.append("sync")
        if fault == "sync":
            raise RuntimeError("sync")

    def compare(actual, expected, **tolerances):
        np.testing.assert_allclose(np.asarray(actual), np.asarray(expected), **tolerances)
        steps.append("checked")

    fake = SimpleNamespace(version=SimpleNamespace(hip="7.2"), backends=SimpleNamespace(cudnn=backend),
                           nn=SimpleNamespace(BatchNorm2d=BatchNorm2d), tensor=tensor, float32=np.float32,
                           cuda=SimpleNamespace(synchronize=synchronize), isfinite=np.isfinite,
                           testing=SimpleNamespace(assert_close=compare))
    if fault:
        with pytest.raises(AssertionError if fault == "wrong" else RuntimeError,
                           match=fault if fault in ("forward", "backward", "sync") else None):
            smoke(fake, "cpu", "gfx1101")
        assert "OK" not in capsys.readouterr().out
    else:
        smoke(fake, "cpu", "gfx1101:sramecc-:xnack-")
        assert steps == ["forward", "backward", "sync"] + ["checked"] * 4
        assert "MIOpen disabled" in capsys.readouterr().out
    assert backend.enabled is previous
