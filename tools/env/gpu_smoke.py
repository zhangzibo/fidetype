"""GPU smoke test for the Fidetype ROCm environment.

Usage: <venv>\\Scripts\\python.exe tools/env/gpu_smoke.py

The script checks that torch sees the AMD GPU, that GEMM works in fp32
and bf16, that a small training loop runs in bf16 autocast, and that the
fidetype package imports. On Windows ROCm gfx1101 it also checks the
BatchNorm1d and BatchNorm2d workaround. It exits with code 1 if one check fails.
"""

import platform
import sys
import time

FAILURES: list[str] = []


def fail(msg: str) -> None:
    print(f"FAIL: {msg}")
    FAILURES.append(msg)


def check_batchnorm(torch, dev, arch: str) -> None:
    """Check the native fallback only on the Windows ROCm architecture seen in A1."""
    if (sys.platform != "win32" or not getattr(torch.version, "hip", None)
            or arch.split(":", 1)[0] != "gfx1101"):
        print("BatchNorm2d and BatchNorm1d workaround not checked (requires Windows ROCm gfx1101)")
        return

    # A1 (5f51e28) hit miopenStatusUnknownError on the first forward pass.
    # Do not try the failing kernel first or change the existing training check.
    backend = torch.backends.cudnn
    previous = backend.enabled
    try:
        backend.enabled = False
        # A1 image features, Toronto convolution features and Toronto log-RMS.
        _check_layer(torch, dev, torch.nn.BatchNorm2d(2), 4)
        _check_layer(torch, dev, torch.nn.BatchNorm1d(2), 3)
        _check_layer(torch, dev, torch.nn.BatchNorm1d(2, affine=False), 2)
    finally:
        backend.enabled = previous
    print("BatchNorm2d and BatchNorm1d fp32 forward and backward OK (MIOpen disabled for this check)")


def _check_layer(torch, dev, layer, rank):
    # Each channel has population variance 1. The channel means are 0 and 2.
    layer = layer.to(dev).train()
    if rank == 2:
        values = [[-1., 1.], [1., 3.]] * 2
        output = [[-1., -1.], [1., 1.]] * 2
        gradient = [[v, v] for v in (0.5, 0., -0.5, 0.)]
    elif rank == 3:
        values = [[[-1., 1.], [1., 3.]]] * 2
        output = [[[-1., 1.], [-1., 1.]]] * 2
        gradient = [[[v, 0.], [v, 0.]] for v in (0.5, -0.5)]
    else:
        values = [[[[-1., 1.]], [[1., 3.]]]] * 2
        output = [[[[-1., 1.]], [[-1., 1.]]]] * 2
        gradient = [[[[v, 0.]], [[v, 0.]]] for v in (0.5, -0.5)]
    x = torch.tensor(values, device=dev, dtype=torch.float32, requires_grad=True)
    y = layer(x)
    y[(0, slice(None)) + (0,) * (rank - 2)].sum().backward()
    torch.cuda.synchronize()
    checks = [("output", y, output), ("input gradient", x.grad, gradient)]
    if layer.affine:
        checks.extend([("weight gradient", layer.weight.grad, [-1., -1.]),
                       ("bias gradient", layer.bias.grad, [1., 1.])])
    # Ignoring epsilon changes these references by less than 1e-5.
    for name, actual, expected in checks:
        if actual is None or not torch.isfinite(actual).all():
            raise RuntimeError(f"missing or non-finite rank-{rank} {name}")
        torch.testing.assert_close(actual.detach().cpu(), torch.tensor(expected, dtype=torch.float32),
                                   rtol=0, atol=1e-5)


def main() -> int:
    import torch
    import torch.nn as nn

    print(f"python {platform.python_version()} | torch {torch.__version__}")
    print(f"torch.version.hip: {getattr(torch.version, 'hip', None)}")
    avail = torch.cuda.is_available()
    print(f"torch.cuda.is_available(): {avail}")
    if not avail:
        fail("torch.cuda.is_available() is False")
        return 1

    dev = torch.device("cuda")
    props = torch.cuda.get_device_properties(0)
    print(f"device name: {torch.cuda.get_device_name(0)}")
    print(f"arch: {getattr(props, 'gcnArchName', '?')} | "
          f"total mem: {props.total_memory / 2**30:.1f} GiB")
    bf16 = torch.cuda.is_bf16_supported()
    print(f"bf16 supported: {bf16}")
    if not bf16:
        fail("bf16 is not supported")

    # 1. GEMM timings. The fp32 result is compared against the CPU.
    n = 4096
    torch.manual_seed(0)
    for dtype in (torch.float32, torch.bfloat16):
        try:
            a = torch.randn(n, n, device=dev, dtype=dtype)
            b = torch.randn(n, n, device=dev, dtype=dtype)
            t = time.perf_counter()
            c = a @ b
            torch.cuda.synchronize()
            first = time.perf_counter() - t
            iters = 10
            t = time.perf_counter()
            for _ in range(iters):
                c = a @ b
            torch.cuda.synchronize()
            dt = (time.perf_counter() - t) / iters
            tflops = 2 * n**3 / dt / 1e12
            print(f"matmul {n} {str(dtype):15s}: {dt * 1000:7.2f} ms "
                  f"({tflops:5.1f} TFLOPS), first call {first * 1000:.0f} ms")
            if not torch.isfinite(c.float()).all():
                fail(f"matmul {dtype} result has non-finite values")
            if dtype == torch.float32:
                ref = a.cpu() @ b.cpu()
                err = (c.cpu() - ref).abs().max().item()
                scale = ref.abs().max().item()
                rel = err / scale
                print(f"fp32 GPU vs CPU: max abs err {err:.3e}, "
                      f"relative to max {rel:.3e}")
                if rel > 1e-3:
                    fail(f"fp32 GPU result differs from CPU (rel {rel:.3e})")
            del a, b, c
        except Exception as e:  # noqa: BLE001
            fail(f"matmul {dtype}: {e!r}")
    torch.cuda.empty_cache()
    torch.cuda.reset_peak_memory_stats()

    # 2. Ten training steps of a small Conv1d + Transformer in bf16 autocast.
    class Net(nn.Module):
        def __init__(self, c_in: int = 270, d: int = 128, n_cls: int = 10):
            super().__init__()
            self.conv = nn.Sequential(
                nn.Conv1d(c_in, d, 7, padding=3), nn.GELU(),
                nn.Conv1d(d, d, 5, padding=2, stride=2), nn.GELU())
            layer = nn.TransformerEncoderLayer(
                d, 4, 4 * d, dropout=0.1, batch_first=True)
            self.tf = nn.TransformerEncoder(layer, 4)
            self.head = nn.Linear(d, n_cls)

        def forward(self, x):
            h = self.conv(x).transpose(1, 2)
            return self.head(self.tf(h).mean(1))

    try:
        torch.manual_seed(0)
        model = Net().to(dev)
        opt = torch.optim.AdamW(model.parameters(), lr=1e-3)
        x = torch.randn(64, 270, 100, device=dev)
        y = torch.randint(0, 10, (64,), device=dev)
        lossf = nn.CrossEntropyLoss()
        times, losses = [], []
        for _ in range(10):
            t = time.perf_counter()
            opt.zero_grad()
            with torch.autocast(device_type="cuda", dtype=torch.bfloat16):
                loss = lossf(model(x), y)
            loss.backward()
            opt.step()
            losses.append(float(loss.detach().cpu()))  # forces a sync
            times.append(time.perf_counter() - t)
        steady = sorted(times[1:])[len(times[1:]) // 2]
        print(f"train bf16 autocast (64 x 270 x 100), 10 steps: "
              f"first step {times[0] * 1000:.0f} ms, "
              f"median of steps 2-10 {steady * 1000:.1f} ms, "
              f"loss {losses[0]:.3f} -> {losses[-1]:.3f}")
        if not all(map(lambda v: v == v and abs(v) != float("inf"), losses)):
            fail("training loss is not finite")
        elif losses[-1] >= losses[0]:
            fail("training loss did not go down")
    except Exception as e:  # noqa: BLE001
        fail(f"training: {e!r}")

    print(f"peak memory allocated (training): "
          f"{torch.cuda.max_memory_allocated() / 2**30:.2f} GiB")

    # 3. Exercise the Windows ROCm BatchNorm workaround separately.
    try:
        check_batchnorm(torch, dev, getattr(props, "gcnArchName", "") or "")
    except Exception as e:  # noqa: BLE001
        fail(f"BatchNorm: {e!r}")

    # 4. The repo package must import.
    try:
        import fidetype
        print(f"import fidetype OK: version {fidetype.__version__} "
              f"from {fidetype.__file__}")
    except Exception as e:  # noqa: BLE001
        fail(f"import fidetype: {e!r}")

    return 1 if FAILURES else 0


if __name__ == "__main__":
    try:
        code = main()
    except Exception as e:  # noqa: BLE001
        fail(f"unexpected error: {e!r}")
        code = 1
    print("SMOKE TEST " + ("PASSED" if code == 0 else
                           f"FAILED ({len(FAILURES)} failures)"))
    sys.exit(code)
