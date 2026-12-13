"""Opt-in native GRU benchmarks with fp32 inputs and host CTC lengths."""

from functools import partial
import json
import math
from pathlib import Path
import sys
from unittest.mock import patch


NAME = "B3_pageable_fp32"
RUN = "pageable-fp32-v1"
ASYNC_NAME = "B4_async_fp32"
ASYNC_RUN = "async-fp32-v1"


class PinnedStep:
    """Own every H2D source until the current stream reaches the step readback."""

    def __init__(self, stream):
        self.stream = stream
        self.sources = []

    def copy(self, tensor, dev):
        source = tensor.pin_memory()
        self.sources.append(source)  # retain before submitting even a partially failed copy
        return source.to(dev, non_blocking=True)

    def release(self, completed):
        if self.sources and not completed:
            try:
                self.stream.synchronize()
            except RuntimeError as exc:
                # A failed drain makes reuse in this benchmark process unsafe.
                raise SystemExit("unable to drain asynchronous benchmark transfers") from exc
        self.sources.clear()


def collate(trainer, chunk, rng, dev, staging=None):
    import torch

    limit = trainer.TC["random_cut_bins"]
    rows = []
    for row in chunk:
        cut = int(rng.integers(0, limit + 1)) if limit > 0 else 0
        rows.append((row[0], row[1][cut:], *row[2:]))
    # Original padding, conversion and target concatenation. Keep the two
    # length vectors on the host for CTC.
    x, sessions, lengths, targets, target_lengths = trainer.collate(rows, "cpu", False)
    def transfer(tensor):
        return tensor.to(dev) if staging is None else staging.copy(tensor, dev)

    x = transfer(x)
    device_lengths = transfer(lengths)
    noise = trainer.TC["white_noise_sd"] * torch.randn_like(x)
    noise = noise + trainer.TC["offset_sd"] * torch.randn(len(rows), 1, 512, device=dev)
    valid = (torch.arange(x.shape[1], device=dev)[None, :] < device_lengths[:, None]).unsqueeze(-1)
    return x + noise * valid, transfer(sessions), device_lengths, transfer(targets), lengths, target_lengths


def step(trainer, model, opt, b, b_rng, dev, la, lr, amp, *, asynchronous=False):
    import torch

    for group in opt.param_groups:
        group["lr"] = lr
    opt.zero_grad()
    parts, weights = [], []
    staging = PinnedStep(torch.cuda.current_stream(dev)) if asynchronous else None
    completed = False
    try:
        for chunk in trainer.micro_chunks(b):
            x, sessions, lengths, targets, host_lengths, target_lengths = collate(trainer, chunk, b_rng, dev, staging)
            with amp():
                lp = model(x, sessions, la, lengths).log_softmax(-1)
            loss = torch.nn.functional.ctc_loss(
                lp.float().transpose(0, 1), targets, model.n_frames(host_lengths), target_lengths,
                blank=0, reduction="mean", zero_infinity=True,
            )
            weight = len(chunk) / len(b)
            (loss * weight).backward()
            parts.append(loss.detach())
            weights.append(weight)
        values = torch.stack(parts).cpu().tolist()
        completed = True
    finally:
        if staging is not None:
            staging.release(completed)
    total = 0.0
    for value, weight in zip(values, weights):
        total += value * weight
    torch.nn.utils.clip_grad_norm_(model.parameters(), trainer.TC["grad_clip"])
    opt.step()
    return total


def control_floor(bench, folder):
    controls = {}
    for name in ("A_base", "A_repeat"):
        expected = next(v["steps"] for v in bench.CFG["variants"] if v["name"] == name)
        try:
            record = json.loads((folder / f"{name}.json").read_text(encoding="utf-8"))
        except (OSError, UnicodeError, ValueError) as exc:
            raise bench.DataStop(f"unreadable {name} control") from exc
        if not isinstance(record, dict) or record.get("name") != name or record.get("status") != "done":
            raise bench.DataStop(f"missing completed {name} control")
        losses = record.get("losses")
        if (record.get("steps") != expected or not isinstance(losses, list) or len(losses) != expected
                or record.get("nonfinite") != 0
                or not all(type(x) in (float, int) and math.isfinite(x) for x in losses)):
            raise bench.DataStop(f"incomplete or nonfinite {name} trajectory")
        controls[name] = record

    # A_repeat supplies the noise floor even when its finite deviations exceed
    # the minimum tolerance. Use the same comparison that produced its record.
    settings = bench.CFG["curve_check"]
    repeat = controls["A_repeat"]["losses"]
    measured = bench.curve_check(controls["A_base"]["losses"], repeat, bench.CFG["window"], settings, None, False)
    saved = controls["A_repeat"].get("curve_check")
    floor = saved.get("window_rel_max") if isinstance(saved, dict) else None
    if (type(floor) not in (float, int) or not math.isfinite(floor) or floor < 0
            or not math.isfinite(settings["floor_factor"] * floor)
            or saved.get("finite") is not True or saved.get("steps_compared") != len(repeat)
            or not measured["finite"] or floor != measured["window_rel_max"]):
        raise bench.DataStop("invalid A_repeat noise floor")
    return floor


def run(bench, *, asynchronous=False):
    template = next(v for v in bench.CFG["variants"] if v["name"] == "B2_nosync_fixed")
    name, run_id = (ASYNC_NAME, ASYNC_RUN) if asynchronous else (NAME, RUN)
    candidate = dict(template, name=name, feed="async_fp32" if asynchronous else "pageable_fp32",
                     what=("Step-owned pinned fp32 input" if asynchronous else "Blocking pageable fp32 input")
                     + ", host CTC lengths and one loss read per step")
    argv = ["--only", f"A_base,A_repeat,{name}", "--run", run_id]
    folder = bench.out_dir_of(bench.parse_args(argv)) / "variants"
    fresh_after_controls = all((folder / f"{name}.json").is_file() for name in ("A_base", "A_repeat"))
    # The harness resumes a saved variant without invoking run_variant. Validate
    # its references before the harness can regenerate missing controls or publish DONE.
    # A finished run retains the harness's existing refusal.
    if not (folder.parent / "DONE").exists() and (folder / f"{name}.json").is_file():
        control_floor(bench, folder)
    original = bench.run_variant

    def run_variant(v, env, out):
        if v["name"] != candidate["name"]:
            return original(v, env, out)
        if not fresh_after_controls:
            raise bench.Paused("controls saved; restart this entry point for a fresh candidate process")
        env["floor"] = control_floor(bench, folder)
        with patch.object(bench, "step_base", partial(step, bench.M, asynchronous=asynchronous)):
            return original(v, env, out)

    with patch.dict(bench.CFG, variants=[*bench.CFG["variants"], candidate]), patch.object(
        bench, "run_variant", run_variant
    ):
        return bench.main(argv)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--async-pinned", action="store_true", help="select the step-owned pinned feed")
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import bench

    try:
        rc = run(bench, asynchronous=args.async_pinned)
    except bench.DataStop as exc:
        print(f"data stop: {exc}", file=sys.stderr)
        rc = 5
    bench.hard_exit(rc)
