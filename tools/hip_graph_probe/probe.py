"""P2-20. Import-only adapter for a future, separately approved queue worker."""
from collections import Counter
from contextlib import nullcontext
import gc
import importlib.util
import math
import re
from pathlib import Path
import statistics
import sys
import time

BENCH = Path(__file__).resolve().parents[2] / "experiments/2026-11-28-training-speed-bench/bench.py"
STEPS, REPEAT, WINDOW = 75, 60, 25


class Reject(Exception):
    """Only literal, public diagnostics go in these exceptions."""


def _require(ok, reason):
    if not ok:
        raise Reject(reason)


def _capture(cuda, model, shape):
    # The trainer consumes each GRU's (sequence, state) and calls dropout
    # outside the layer. Shared pool order is 0..4 forward, 4..0 backward.
    layers = tuple(model.grus)
    eager = [g.forward for g in layers]
    samples = tuple((g.weight_ih_l0.new_zeros((*shape, g.input_size), requires_grad=True),)
                    for g in layers)
    cuda.make_graphed_callables(layers, samples, num_warmup_iters=3)
    cuda.synchronize()
    hits = [0] * len(layers)

    def route(i, layer, replay):
        _require(replay != eager[i], "graph API left the eager forward installed")

        def forward(x):
            if tuple(x.shape[:2]) != shape:
                return eager[i](x)
            _require(layer.training and x.requires_grad and x.shape[2] == layer.input_size
                     and x.dtype == layer.weight_ih_l0.dtype and x.device == layer.weight_ih_l0.device,
                     "unexpected replay input or layer mode")
            # The torch wrapper copies x and upstream gradients to its static
            # buffers. It reads the original parameters updated by AdamW.
            result = replay(x)
            hits[i] += 1
            return result
        return forward

    for i, layer in enumerate(layers):
        layer.forward = route(i, layer, layer.forward)
    return hits


def _relative(a, b):
    value = float((a - b).norm() / a.norm().clamp_min(1e-12))
    _require(math.isfinite(value), "nonfinite relative error")
    return value


def _compare(ref, got, tol):
    a, loss_a, ga = ref
    b, loss_b, gb = got
    _require(ga and ga.keys() == gb.keys(), "missing gradients")
    errors = {k: _relative(v, gb[k]) for k, v in ga.items()}
    worst = max(errors, key=errors.get)
    out = _relative(a, b)
    loss = abs(loss_a - loss_b) / max(1e-12, abs(loss_a))
    _require(math.isfinite(loss), "nonfinite loss comparison")
    return dict(out_rel=out, loss_rel=loss, grad_rel_max=errors[worst], grad_rel_worst=worst,
                n_grads=len(errors), ok=out <= tol["out_rel_tol"] and errors[worst] <= tol["grad_rel_tol"])


def _pair(bench, cfg, items, report, graph):
    """Mirror bench.grad_check, then change the signal on the same graph."""
    model, _ = bench.build(cfg, "cuda", bench.CFG["seed"], "native")
    model.eval()
    for g in model.grus:
        g.train()
    x, sess, lens, tg, tl = bench.M.collate(items, "cuda", False)
    if graph:
        report["stage"] = "gradient capture"
        hits = _capture(bench.torch.cuda, model, (len(items), cfg.n_steps(x.shape[1])))
        report["stage"] = "gradient replay"
    results = []
    for signal in (x, -x):
        model.zero_grad(set_to_none=True)
        lp = model(signal, sess, bench.CFG["lookahead_bins"], lens).log_softmax(-1)
        loss = bench.F.ctc_loss(lp.transpose(0, 1), tg, model.n_frames(lens).cpu(), tl.cpu(),
                                blank=0, reduction="sum", zero_infinity=True)
        loss.backward()
        grads = {k: p.grad.detach().float().cpu() for k, p in model.named_parameters()
                 if p.requires_grad and p.grad is not None}
        _require(len(grads) == sum(p.requires_grad for p in model.parameters()), "absent trainable gradient")
        results.append((lp.detach().float().cpu(), float(loss.detach()), grads))
    bench.torch.cuda.synchronize()
    if graph:
        _require(hits == [2] * 5, "both passes must replay every GRU")
    return results


def _grad_gate(bench, cfg, tr, report, check):
    tol = bench.CFG["grad_check"]
    mid = len(tr) // 2
    items = sorted(tr, key=lambda row: row[1].shape[0])[mid:mid + tol["items"]]
    _require(len(items) == 8, "incomplete gradient batch")
    report["stage"] = "native gradients"
    ref = _pair(bench, cfg, items, report, False)
    check()
    got = _pair(bench, cfg, items, report, True)
    report["grad_checks"] = [_compare(a, b, tol) for a, b in zip(ref, got)]
    _require(all(r["ok"] for r in report["grad_checks"]), "output or gradient mismatch")
    for pair in (ref, got):
        _require(_relative(pair[0][0], pair[1][0]) > tol["out_rel_tol"], "unchanged replay output")


def _windows(cuda, step, steps, check):
    losses, times = [], []
    for start in range(0, steps, WINDOW):
        check()
        count = min(WINDOW, steps - start)
        cuda.synchronize()
        t0 = time.perf_counter()
        values = [step(i) for i in range(start, start + count)]
        cuda.synchronize()
        seconds = (time.perf_counter() - t0) / count
        _require(math.isfinite(seconds) and seconds > 0, "invalid synchronized time")
        _require(all(map(math.isfinite, values)), "nonfinite step loss")
        losses.extend(values)
        if count == WINDOW:
            times.append(seconds)
    return losses, times


def _variant(bench, cfg, tr, report, check, name, target=None):
    report["stage"] = name
    check()
    # M.patch_model closes over its model. Release old cycles and graph pools.
    gc.collect()
    bench.torch.cuda.empty_cache()
    bench.M._EPOCHS.clear()
    cuda = bench.torch.cuda
    model, opt = bench.build(cfg, "cuda", bench.CFG["seed"], "native")
    model.train()
    cuda.reset_peak_memory_stats()
    if target:
        check()
        report["stage"] = "training capture"
        cuda.synchronize()
        t0 = time.perf_counter()
        hits = _capture(cuda, model, target)
        report["capture_s"] = time.perf_counter() - t0
        report["stage"] = "training replay"
    schedule = []
    model.grus[0].register_forward_pre_hook(lambda _, args: schedule[-1].append(tuple(args[0].shape[:2])))

    def step(i):
        schedule.append([])
        b, rng = bench.M.bucket_batch(tr, i)
        lr = bench.lr_at(i, bench.TC["total_steps"])
        return bench.step_base(model, opt, b, rng, "cuda", bench.CFG["lookahead_bins"], lr, nullcontext)

    steps = REPEAT if name == "A_repeat" else STEPS
    losses, times = _windows(cuda, step, steps, check)
    report[name] = dict(steps=steps, window_s_per_step=times, peak_bytes=cuda.max_memory_allocated())
    if target:
        total = sum(row.count(target) for row in schedule)
        measured = schedule[WINDOW:]
        count = sum(row.count(target) for row in measured)
        report[name].update(replays_per_layer=hits, timed_graph_chunks=count, timed_chunks=sum(map(len, measured)))
        _require(hits == [total] * 5 and count >= 2, "insufficient timed graph coverage")
    return losses, schedule


def _curve(bench, base, losses, floor=None):
    n = REPEAT if floor is None else STEPS
    _require(len(base) == STEPS and len(losses) == n, "incomplete loss trajectory")
    result = bench.curve_check(base, losses, WINDOW, bench.CFG["curve_check"], floor, False)
    value = result["window_rel_max"]
    _require(result["finite"] and result["steps_compared"] == n and len(result["window_rel"]) == n // WINDOW
             and value is not None and value >= 0 and math.isfinite(value * bench.CFG["curve_check"]["floor_factor"])
             and math.isfinite(result["tol"]), "invalid curve or noise floor")
    return result


def _probe(bench, report, check):
    check()  # Import can outlast admission. Even device discovery can initialize HIP.
    torch = bench.torch
    cuda = torch.cuda
    report.update(torch=str(torch.__version__), hip=torch.version.hip, platform=sys.platform)
    _require(sys.platform == "win32" and report["torch"] == "2.9.1+rocm7.2.1" and report["hip"]
             and not bench.DRY and cuda.is_available(), "requires the registered Windows ROCm build")
    report["arch"] = getattr(cuda.get_device_properties(cuda.current_device()), "gcnArchName", "").split(":")[0]
    _require(report["arch"] == "gfx1101" and not torch.backends.cudnn.enabled, "requires gfx1101 with MIOpen off")
    _require(bench.CFG["window"] == WINDOW and bench.TC["batch"] == 64, "benchmark settings changed")
    report["stage"] = "graph API"
    if not callable(getattr(cuda, "make_graphed_callables", None)):
        raise Reject("torch.cuda.make_graphed_callables unavailable")
    report["stage"] = "benchmark inputs"
    check()
    cfg = bench.model_cfg(len(bench.T.sessions()), None)
    _require((cfg.layers, cfg.hidden, cfg.n_sessions) == (5, 768, 45), "unexpected M4-13 model")
    tr = bench.load_items(bench.CFG["data"]["item_stride"], None)
    bench.M.bucket_batch.by_id = {id(x): x for x in tr}
    check()
    _grad_gate(bench, cfg, tr, report, check)

    def variant(name, target=None):
        return _variant(bench, cfg, tr, report, check, name, target)

    base, schedule = variant("A_base")
    repeat, prefix = variant("A_repeat")
    _require(prefix == schedule[:REPEAT], "repeat shape schedule mismatch")
    report["repeat_curve"] = _curve(bench, base, repeat)
    floor = report["repeat_curve"]["window_rel_max"]
    shapes = Counter(shape for row in schedule[WINDOW:] for shape in row)
    _require(shapes and max(shapes.values()) >= 2, "no repeated timed shape")
    target = shapes.most_common(1)[0][0]
    report["batch_frames"] = target
    graph, actual = variant("graph", target)
    _require(schedule == actual, "candidate shape schedule mismatch")
    report["curve"] = _curve(bench, base, graph, floor)
    _require(report["curve"]["ok"], "loss curve mismatch")
    a, b = (statistics.median(report[k]["window_s_per_step"][1:]) for k in ("A_base", "graph"))
    _require(math.isfinite(a / b) and a / b > 0, "invalid speed ratio")
    check()
    report.update(status="measured", stage="complete", speedup_vs_A=a / b)


def _diagnostic(exc):
    if isinstance(exc, RuntimeError):
        message = str(exc)
        for code in ("hipErrorStreamCaptureUnsupported", "hipErrorStreamCaptureInvalidated", "hipErrorNotSupported"):
            if re.search(rf"\b{code}\b", message, re.IGNORECASE):
                return code
        if re.search(r"\bTried to instantiate dummy base class _?CUDAGraph\b", message):
            return "dummy base class"
        match = re.search(r"\b(?:hip|cuda)(?: error:)? (operation not permitted when stream is capturing|"
                          r"operation not supported|out of memory|invalid device function)\b", message.lower())
        if match:
            return match[1]
    return "unclassified exception"


def run_queued(allowed):
    """Return one aggregate record. A fresh queue worker owns admission, stop and persistence."""
    report = dict(status="error", stage="admission")

    def check():
        if allowed() is not True:
            report["status"] = "stopped"
            raise Reject("queue guard denied work")

    try:
        check()
        report["stage"] = "benchmark import"
        spec = importlib.util.spec_from_file_location("hip_probe_bench", BENCH)
        bench = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bench)
        report["stage"] = "build"
        _probe(bench, report, check)
    except Reject as exc:
        report["error"] = str(exc)
    except Exception as exc:
        # Backend errors may contain private paths or input details. Only
        # retain known diagnostics, never publish raw tracebacks.
        report["exception"] = type(exc).__name__
        report["error"] = _diagnostic(exc)
    return report
