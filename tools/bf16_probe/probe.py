"""P2-22 queue worker body. No launcher, benchmark output directory or model export."""

import hashlib
import json
import math
import os
import re
import statistics
import time
import traceback
from types import SimpleNamespace
from unittest.mock import patch


def _variant(name, steps, amp=None):
    return dict(name=name, steps=steps, batch=64, feed="base", amp=amp,
                gru="hybrid" if amp else "native", priority="below_normal", load=False)


BASE = _variant("A_base", 300)
REPEAT = _variant("A_repeat", 60)
CANDIDATE = _variant("F_hybrid_sync_bf16", 100, "bf16")


def _encode(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()


def _require(condition):
    if not condition:
        raise ValueError("invalid bf16 probe setup or evidence")


def _finite(x):
    return type(x) in (float, int) and math.isfinite(x)


def _measurement(record, variant):
    _require(record["status"] == "done" and
             _encode({k: record[k] for k in variant}) == _encode(variant))
    times = record["window_s_per_step"]
    steps = variant["steps"]
    _require(isinstance(times, list) and len(times) == (steps + 24) // 25
             and all(_finite(t) and t > 0 for t in times))
    median, peak = record["s_per_step_median"], record["peak_mem_gb"]
    _require(_finite(median) and median == statistics.median(times[1:]) and _finite(peak) and peak > 0)
    losses = record["losses"]
    _require(isinstance(losses, list) and len(losses) == steps)
    nonfinite = sum(not _finite(x) for x in losses)
    _require(type(record["nonfinite"]) is int and record["nonfinite"] == nonfinite)
    return dict(variant, status="done", window_s_per_step=times, s_per_step_median=median,
                peak_mem_gb=peak, nonfinite=nonfinite, losses=[x if _finite(x) else None for x in losses])


def _floor(bench, base, repeat):
    _require(not base["nonfinite"] and not repeat["nonfinite"])
    check = bench.curve_check(base["losses"], repeat["losses"], 25, bench.CFG["curve_check"], None, False)
    floor = check["window_rel_max"]
    _require(check["finite"] is True and check["steps_compared"] == 60 and len(check["window_rel"]) == 2
             and _finite(floor) and floor >= 0 and math.isfinite(9 * floor))
    return floor


def _check_gradients(bench, model, sample):
    # bench.grad_check discards the per-parameter errors after max(rel, key=rel.get).
    # Observe that reduction only in the worker's bench module. If the bench changes
    # and we miss the vector, _grad rejects the incomplete evidence.
    errors = []

    def collect_max(*args, **kwargs):
        if len(args) == 1 and isinstance(args[0], dict) and kwargs.get("key") == args[0].get:
            errors.extend(args[0].values())
        return max(*args, **kwargs)

    with patch.object(bench, "max", collect_max, create=True):
        result = bench.grad_check(model, "cuda", 0, sample, "hybrid", 0, bench.CFG["grad_check"])
    return dict(result, grad_rel=errors)


def _grad(bench, result):
    tol = bench.CFG["grad_check"]
    _require(result["mode"] == "hybrid" and result["ok"] is True and result["missing"] == []
             and type(result["n_grads"]) is int and result["n_grads"] > 0)
    for field, limit in (("out_rel", "out_rel_tol"), ("grad_rel_max", "grad_rel_tol")):
        _require(_finite(result[field]) and 0 <= result[field] <= tol[limit])
    errors = result.get("grad_rel")
    _require(isinstance(errors, list) and len(errors) == result["n_grads"]
             and all(_finite(e) and 0 <= e <= tol["grad_rel_tol"] for e in errors)
             and max(errors) == result["grad_rel_max"])
    return {k: result[k] for k in ("mode", "ok", "missing", "n_grads", "out_rel", "grad_rel_max", "grad_rel")}


def _read_controls(bench, raw, digest, setup):
    _require(type(raw) is bytes and len(raw) <= 65536 and hashlib.sha256(raw).hexdigest() == digest)
    data = json.loads(raw)
    _require(_encode(data) == raw and data["status"] == "controls_ready" and data["phase"] == "controls"
             and type(data["pid"]) is int and 0 < data["pid"] != os.getpid()
             and type(data["items"]) is int and data["items"] >= 16
             and _encode(data["setup"]) == _encode(setup))
    base = _measurement(data["base"], BASE)
    repeat = _measurement(data["repeat"], REPEAT)
    floor = _floor(bench, base, repeat)
    _require(_finite(data["floor"]) and data["floor"] == floor)
    return base, floor, _grad(bench, data["grad"]), data["items"]


def _failure(cuda, message, oom):
    # Never persist exception text, tracebacks, file paths or training examples.
    if not oom and not re.search(r"\b(?:HIP|CUDA)(?: error:)? out of memory\b", message, re.I):
        return {"status": "error"}
    match = re.search(r"tried to allocate (\d+(?:\.\d+)?\s*(?:[KMGT]i?B|bytes?))\b", message, re.I)
    result = dict(status="oom", requested=match[1] if match else None)
    for key, method in (("allocated", "memory_allocated"), ("reserved", "memory_reserved"),
                        ("free", "mem_get_info"), ("peak", "max_memory_allocated")):
        try:
            value = getattr(cuda, method)()
            result[key + "_bytes"] = int(value[0] if key == "free" else value)
        except Exception:
            result[key + "_bytes"] = None
    return result


class _Progress:
    """The two callbacks run_variant uses. Never construct bench.Out."""

    def __init__(self, remaining):
        self.remaining = remaining
        self.step = 0
        self.operation = "setup"

    def curve(self, row):
        _require(row["step"] == self.step)

    def flag(self):
        return "stop" if self.remaining() <= 0 else None


def _measure(bench, variant, env, progress, estimate):
    progress.step, progress.operation = 0, "admission"
    if progress.remaining() < variant["steps"] * estimate * 1.1:
        raise bench.Paused("budget")
    step_base, hybrid = bench.step_base, bench.hybrid_gru_forward
    torch = bench.torch
    observed = False

    def forward(layer, x, h0=None):
        # The raw fused cell also takes biases and state outside autocast's linear ops.
        nonlocal observed
        dtype = torch.bfloat16
        _require(x.is_cuda and torch.is_autocast_enabled("cuda") and torch.get_autocast_dtype("cuda") == dtype)
        view = SimpleNamespace(weight_ih_l0=layer.weight_ih_l0, weight_hh_l0=layer.weight_hh_l0,
                               bias_ih_l0=layer.bias_ih_l0.to(dtype), bias_hh_l0=layer.bias_hh_l0.to(dtype))
        output, state = hybrid(view, x.to(dtype), None if h0 is None else h0.to(dtype))
        _require(output.dtype == state.dtype == dtype)
        observed = True
        return output, state

    def step(*args):
        nonlocal observed
        progress.step += 1
        progress.operation = "step_base"
        observed = False
        loss = step_base(*args)
        _require(not variant["amp"] or observed)
        progress.operation = "between_steps"
        return loss

    progress.operation = "build"
    with patch.object(bench, "step_base", step), patch.object(
        bench, "hybrid_gru_forward", forward if variant["amp"] else hybrid
    ):
        record = bench.run_variant(dict(variant), env, progress)
    progress.operation = "measurement"
    return _measurement(record, variant)


def run_phase(bench, phase, *, manifest_sha256, seconds_left, controls=None, controls_sha256=None):
    """Return strict JSON bytes for one admitted worker. The queue owns process and receipt lifetimes."""
    torch, cfg = bench.torch, bench.CFG
    cuda = torch.cuda
    _require(phase in ("controls", "candidate") and re.fullmatch("[0-9a-f]{64}", manifest_sha256))
    _require(not bench.DRY and not cuda.is_initialized() and torch.version.hip and not torch.backends.cudnn.enabled)
    _require((cfg["seed"], cfg["window"], cfg["data"]["item_stride"], cfg["lookahead_bins"],
              cfg["priority"], bench.TC["batch"], bench.TC["seed"]) == (0, 25, 4, 0, "below_normal", 64, 0))
    _require(cfg["curve_check"] == dict(first_steps=10, first_step_rel_tol=0.01,
                                        window_rel_tol_min=0.03, floor_factor=3.0))
    _require(cfg["grad_check"] == dict(items=8, out_rel_tol=1e-4, grad_rel_tol=1e-3))
    start = time.monotonic()

    def remaining():
        left = seconds_left()
        _require(_finite(left))
        return min(left, 60 * cfg["gpu_cap_min"] - (time.monotonic() - start))

    _require(remaining() > 0 and cuda.is_available())
    setup = dict(probe="P2-22-v1", manifest=manifest_sha256, torch=str(torch.__version__), hip=torch.version.hip,
                 seed=0, window=25, stride=4, lookahead=0, threads=cfg["torch_threads"])
    report = dict(phase=phase, setup=setup, pid=os.getpid())
    try:
        setup["device"] = cuda.get_device_name(0)
    except RuntimeError as exc:
        return _encode(dict(report, operation="device", step=0,
                            **_failure(cuda, str(exc), isinstance(exc, cuda.OutOfMemoryError))))
    if phase == "candidate":
        base, floor, grad, count = _read_controls(bench, controls, controls_sha256, setup)
        report.update(controls_sha256=controls_sha256, floor=floor)
    else:
        _require(controls is controls_sha256 is None)

    progress = _Progress(remaining)
    try:
        estimate = cfg["default_s_per_step_estimate"] if phase == "controls" else base["s_per_step_median"]
        if remaining() < (360 if phase == "controls" else 100) * estimate * 1.1:
            raise bench.Paused("budget")
        torch.set_num_threads(cfg["torch_threads"])
        bench.set_priority(cfg["priority"])
        items = bench.load_items(4, None)
        report["items"] = len(items)
        _require(len(items) >= 16 and (phase == "controls" or count == len(items)))
        model = bench.model_cfg(len(bench.T.sessions()), None)
        env = dict(dev="cuda", cfg=model, tr=items, la=0, seed=0, window=25, batch=64, base_batch=64,
                   priority=cfg["priority"], grad={})
        bench.M.bucket_batch.by_id = {id(x): x for x in items}
        if phase == "controls":
            progress.operation = "grad_check"
            mid = len(items) // 2
            sample = sorted(items, key=lambda x: x[1].shape[0])[mid:mid + 8]
            if progress.flag():
                raise bench.Paused("budget")
            check = _check_gradients(bench, model, sample)
            if "error" in check:
                error = check["error"]
                return _encode(dict(report, operation="grad_check", step=0,
                                    **_failure(cuda, error, error.startswith("OutOfMemoryError:"))))
            report["grad"] = _grad(bench, check)
            report["variant"] = BASE["name"]
            base = _measure(bench, BASE, env, progress, estimate)
            report["variant"] = REPEAT["name"]
            repeat = _measure(bench, REPEAT, env, progress, base["s_per_step_median"])
            del report["variant"]
            report.update(status="controls_ready", base=base, repeat=repeat, floor=_floor(bench, base, repeat))
        else:
            report["variant"] = CANDIDATE["name"]
            env["grad"]["hybrid"] = grad
            row = _measure(bench, CANDIDATE, env, progress, base["s_per_step_median"])
            progress.operation = "curve_check"
            check = {"ok": False, "finite": False, "loose": True}
            if not row["nonfinite"]:
                check = bench.curve_check(base["losses"], row["losses"], 25, cfg["curve_check"], floor, True)
                _require(check["steps_compared"] == 100 and len(check["window_rel"]) == 4 and check["loose"])
            report.update(status="pass" if check["ok"] and check["finite"] else "curve_failed",
                          candidate=row, curve_check=check,
                          speedup_vs_A=base["s_per_step_median"] / row["s_per_step_median"])
        if progress.flag():
            raise bench.Paused("budget")
        return _encode(report)
    except bench.Paused:
        report["status"] = "stopped"
    except Exception as exc:
        report.update(_failure(cuda, str(exc), isinstance(exc, cuda.OutOfMemoryError)))
        # Innermost benchmark call site, e.g. collate vs CTC vs backward. No paths or frame contents.
        for frame, line in traceback.walk_tb(exc.__traceback__):
            if frame.f_globals is vars(bench):
                report["bench_line"] = line
    return _encode(dict(report, operation=progress.operation, step=progress.step))
