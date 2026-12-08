"""Compare generated Plan B training checkpoints across fresh processes."""
import argparse
import json
import math
import multiprocessing
import struct
import sys
import time
from pathlib import Path

import torch

HERE = Path(__file__).resolve().parent
PLAN_B = HERE.parent / "2026-11-28-f3-emg-vs-scratch-seeds"
STEPS = 4
SLOT = "F/E-b12-s45"


def train_leg(root, leg, device):
    # Use the Plan B suite's generated store, tiny E source and genuine model.
    sys.path[:0] = [str(PLAN_B), str(HERE.parents[1] / "src")]
    import test_emgseeds as fixture

    torch.set_num_threads(1)
    directory = root / ("interrupted" if leg in ("pause", "resume") else leg)
    source = root / "fake_e.pt"
    if leg == "control-a":
        fixture._fake_ckpt(root)
    env = fixture._tiny_env(directory, source)
    env.device = device
    # The partial endpoint retains the real optimizer checkpoint before evaluation.
    env.cfg["target"]["steps"]["12"] = STEPS + 1
    spec = dict(stage="s2", arm="E", budget=12, seed=45, j=None, sessions=env.roles["groups"]["F"]["test"],
                lr=fixture.B.lr_of(env.cfg, "E"), dir=SLOT)
    marker = directory / "pause"
    if leg == "pause":
        marker.touch(exist_ok=False)
        try:
            fixture.f3s.slot_run(env, spec, STEPS)
        except fixture.f3s.R8.Paused:
            return
        raise AssertionError("training ignored the pause request")
    if leg == "resume":
        marker.unlink()  # Only the probe's own marker in its fresh private directory.
    updates = STEPS - 1 if leg == "resume" else STEPS
    result = fixture.f3s.slot_run(env, spec, updates)
    if not result.get("partial") or result["step"] != STEPS:
        raise AssertionError("training did not reach the comparison step")


def read_checkpoint(directory, step):
    state = torch.load(directory / SLOT / "latest.pt", weights_only=True, map_location="cpu")
    if (state["step"] != step or state["skipped"] != 0 or len(state["recent"]) != step
            or not state["model"] or not state["opt"]["state"] or not state["opt"]["param_groups"]):
        raise ValueError("missing updates or incomplete checkpoint")
    for slot in state["opt"]["state"].values():
        if slot["step"].item() != step or not {"exp_avg", "exp_avg_sq"} <= slot.keys():
            raise ValueError("incomplete AdamW checkpoint")
    return state


def compare(a, b, resumed, *, exact):
    """Check every leaf against the matching two-control envelope; report its largest errors."""
    peaks = {"controls": 0.0, "resumed": 0.0}

    def visit(x, y, z, path):
        if type(x) is not type(y) or type(x) is not type(z):
            raise ValueError(f"{path}: type changed")
        if isinstance(x, dict):
            if x.keys() != y.keys() or x.keys() != z.keys():
                raise ValueError(f"{path}: fields changed")
            for key in x:
                visit(x[key], y[key], z[key], f"{path}.{key}")
            return
        if isinstance(x, (list, tuple)):
            if not len(x) == len(y) == len(z):
                raise ValueError(f"{path}: length changed")
            for i, (v, w, r) in enumerate(zip(x, y, z)):
                visit(v, w, r, f"{path}[{i}]")
            return
        if isinstance(x, torch.Tensor):
            if any(t.dtype != x.dtype or t.shape != x.shape for t in (y, z)):
                raise ValueError(f"{path}: tensor layout changed")
            if not x.is_floating_point():
                if not torch.equal(x, y) or not torch.equal(x, z):
                    raise ValueError(f"{path}: discrete state changed")
                return
            if not all(t.isfinite().all() for t in (x, y, z)):
                raise ValueError(f"{path}: nonfinite value")
            bits = [t.contiguous().reshape(-1).view(torch.uint8) for t in (x, y, z)]
            same = all(torch.equal(bits[0], t) for t in bits[1:])
            errors = [float((x.double() - t.double()).abs().max()) if x.numel() else 0.0 for t in (y, z)]
        elif isinstance(x, float):
            if not all(math.isfinite(t) for t in (x, y, z)):
                raise ValueError(f"{path}: nonfinite value")
            same = all(struct.pack("!d", x) == struct.pack("!d", t) for t in (y, z))
            errors = [abs(x-y), abs(x-z)]
        else:
            if not x == y == z:
                raise ValueError(f"{path}: discrete state changed")
            return
        peaks["controls"] = max(peaks["controls"], errors[0])
        peaks["resumed"] = max(peaks["resumed"], errors[1])
        if (exact and not same) or errors[1] > errors[0]:
            raise ValueError(f"{path}: checkpoint differs (controls {errors[0]}, resumed {errors[1]})")

    visit(a, b, resumed, "checkpoint")
    return peaks


def run(root, device):
    start = time.monotonic()
    root = Path(root).resolve()
    if root.is_relative_to(HERE.parents[1]):
        raise ValueError("use a new scratch directory outside the checkout")
    root.mkdir(parents=True, exist_ok=False)
    for leg in ("control-a", "control-b", "pause", "resume"):
        child = multiprocessing.get_context("spawn").Process(target=train_leg, args=(root, leg, device))
        child.start()
        child.join()
        if child.exitcode != 0:
            raise RuntimeError(f"{leg} failed in the training process (exit {child.exitcode})")
        if leg == "pause":
            read_checkpoint(root / "interrupted", 1)
    checkpoints = [read_checkpoint(root / name, STEPS) for name in ("control-a", "control-b", "interrupted")]
    peaks = compare(*checkpoints, exact=device == "cpu")
    return {"device": device, "gpu": torch.cuda.get_device_name() if device == "cuda" else None,
            "torch": str(torch.__version__), "hip_version": torch.version.hip, "cuda_version": torch.version.cuda,
            "wall_seconds": time.monotonic() - start, "steps": STEPS, "pause_step": 1,
            "model_tensors": len(checkpoints[0]["model"]), "optimizer_slots": len(checkpoints[0]["opt"]["state"]),
            "losses": checkpoints[0]["recent"], "max_abs_difference": peaks}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--device", choices=["cpu", "cuda"], default="cpu", help="cuda is for an approved queue run")
    args = parser.parse_args()
    print(json.dumps(run(args.out, args.device), allow_nan=False))
