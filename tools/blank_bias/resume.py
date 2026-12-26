"""Opt-in F3 pause receipts for capture(), under an exclusive private output root.

Supply identity=Identity(...) with independently authenticated SHA-256 manifests
for the validation export, runtime and pinned trainer tree (including imports).
publish(pins) must durably anchor the latest receipt outside the slot before
handing off a cooperative R8.Paused. Only the supervisor may supply that receipt
as resume_from on the same slot with freshly verified identity. It must prevent
rollback of the directory or removal of append-only spent markers. No recovery of crashes, periodic saves without
a matching pause, final-step stops or completed runs. No admission here.
"""
from dataclasses import asdict, dataclass
from hashlib import file_digest, sha256
import json
import math
import os
import re
from types import FunctionType, SimpleNamespace

import numpy as np

from .loader import _plain, _require


@dataclass(frozen=True, repr=False)
class Identity:
    inputs: str
    environment: str
    trainer: str


@dataclass(frozen=True, repr=False)
class Pins:
    binding: str
    checkpoint: str
    evidence: str
    step: int


def check_request(identity, publish, pins):
    _require(type(identity) is Identity and callable(publish)
             and (pins is None or type(pins) is Pins), "missing pause authority")
    fields = list(vars(identity).values())
    if pins is not None:
        fields.extend((pins.binding, pins.checkpoint, pins.evidence))
        _require(type(pins.step) is int and pins.step > 0, "invalid pause step")
    _require(all(type(v) is str and re.fullmatch("[0-9a-f]{64}", v) for v in fields), "invalid pause pins")


def _json(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def bind(identity, env, slot, ids):
    # Also bind the actual prepared inputs and settings, not just their manifests.
    recipe = [slot["seed"], slot["budget"], 0, 3]  # append the zero-based step in F3
    directory = (env.out / slot["dir"]).stat()
    h = sha256(_json([vars(identity), slot, recipe, env.cfg, env.roles, asdict(env.trunk),
                      str(env.device), directory.st_dev, directory.st_ino]))
    for i in ids:
        h.update(_json([i, env.h2.meta[i], env.h2.length[i]]))
        for a in (env.h2.x20[i], env.h2.tgt[i]):
            h.update(_json([a.dtype.str, a.shape]))
            h.update(np.ascontiguousarray(a))
    return h.hexdigest()


def check_directory(dest, pins):
    """Verify the immutable prefix chain and every earlier consumption marker."""
    _plain(dest, directory=True)
    files = set(dest.iterdir())
    for path in files:
        _plain(path)
    expected = {dest / "latest.pt", dest / "licence.json"}
    step, digest, rows = pins.step, pins.evidence, None
    while True:
        path = dest / f"steps-{step}.json"
        _require(path in files, "missing pause history")
        expected.add(path)
        data = path.read_bytes()
        _require(sha256(data).hexdigest() == digest, "changed step evidence")
        binding, checkpoint, prefix, previous = json.loads(data)
        _require(binding == pins.binding and len(prefix) == step, "unmatched pause evidence")
        if rows is None:
            _require(checkpoint == pins.checkpoint, "unmatched checkpoint")
            rows = prefix
        else:
            marker = dest / f"spent-{step}"
            expected.add(marker)
            _require(marker in files and marker.read_bytes() == digest.encode()
                     and prefix == rows[:step], "invalid prior pause")
        if previous is None:
            break
        _require(type(previous[0]) is int and 0 < previous[0] < step, "invalid pause order")
        step, digest = previous
    _require(files == expected, "spent or nonexclusive slot")
    return [tuple(row) for row in rows]


def _exclusive(path, data):
    with path.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def bind_saves(f3, loop, dest, steps):
    """Hash F3's submitted bytes as torch writes them, before replace and logging."""
    submitted = {}

    def save(obj, tmp):
        step = obj["step"]
        _require(tmp == dest / "latest.tmp" and step == len(steps), "unexpected F3 save")
        digest = sha256()
        with tmp.open("xb") as stream:
            def write(data):
                digest.update(data)
                return stream.write(data)

            f3.torch.save(obj, SimpleNamespace(write=write, flush=stream.flush))
        submitted[step] = digest.hexdigest()

    # Keep R8's atomic replacement and this invocation's optional restore hook.
    fn = f3.R8.atomic_save
    writer = FunctionType(fn.__code__, dict(fn.__globals__, torch=SimpleNamespace(save=save)),
                          fn.__name__, fn.__defaults__, fn.__closure__)
    r8 = SimpleNamespace(atomic_save=writer, Paused=f3.R8.Paused)
    bound = FunctionType(loop.__code__, dict(loop.__globals__, R8=r8),
                         loop.__name__, loop.__defaults__, loop.__closure__)
    return bound, submitted


def publish_pause(dest, binding, steps, publish, prior, submitted):
    latest = dest / "latest.pt"
    _plain(latest)
    digest = submitted.get(len(steps))
    with latest.open("rb") as f:
        _require(file_digest(f, "sha256").hexdigest() == digest, "changed checkpoint before publication")
    previous = None if prior is None else (prior.step, prior.evidence)
    data = _json([binding, digest, steps, previous])
    _exclusive(dest / f"steps-{len(steps)}.json", data)
    pins = Pins(binding, digest, sha256(data).hexdigest(), len(steps))
    check_directory(dest, pins)
    publish(pins)


def _history(ck, steps):
    _require(type(ck) is dict and set(ck) == {"model", "opt", "step", "skipped", "recent", "curve", "block"}
             and type(ck["step"]) is int and ck["step"] == len(steps), "wrong checkpoint step")
    finite, block, curve = [], [], []
    for i, (n, value) in enumerate(steps, 1):
        _require(type(n) is int and n == i and (value is None or
                 type(value) is float and math.isfinite(value) and value >= 0), "invalid step evidence")
        if value is not None:
            finite.append(value)
            block.append(value)
        if i % 100 == 0:
            curve.append([float(i), float(np.mean(block)) if block else math.nan])
            block.clear()
    # F3 uses NaN only for the mean of an entirely skipped block.
    _require(type(ck["skipped"]) is int and ck["skipped"] == len(steps) - len(finite)
             and _json(ck["recent"]) == _json(finite[-100:]) and _json(ck["block"]) == _json(block)
             and json.dumps(ck["curve"]) == json.dumps(curve), "inconsistent loss history")


def read(dest, pins, binding, spec, f3, cfg, steps):
    _require(pins.binding == binding and pins.step < spec["steps"], "changed or completed slot")
    licence = json.loads((dest / "licence.json").read_bytes())
    _require(_json(licence) == _json(f3.licence("R", cfg)), "wrong licence")
    with (dest / "latest.pt").open("rb") as f:
        _require(file_digest(f, "sha256").hexdigest() == pins.checkpoint, "changed checkpoint")
        f.seek(0)
        ck = f3.torch.load(f, map_location="cpu", weights_only=True)
    _history(ck, steps)
    return ck


def restore(f3, ck, model, opt, spec, target, dest, pins):
    """Validate against the fresh scratch model and AdamW before F3 loads either."""
    def tensor(x, ref):
        _require(type(x) is f3.torch.Tensor and x.shape == ref.shape and x.dtype == ref.dtype
                 and x.isfinite().all(), "invalid checkpoint tensor")

    initial = model.state_dict()
    _require(ck["model"].keys() == initial.keys(), "changed model layout")
    for name, ref in initial.items():
        tensor(ck["model"][name], ref)
    n = ck["step"] - ck["skipped"]
    groups = opt.state_dict()["param_groups"]
    for group in groups:
        group["lr"] = f3.e1.lr_at(ck["step"] - 1, spec["steps"], spec["lr"], target["lr_min"], target["warmup"])
    saved = ck["opt"]
    _require(set(saved) == {"state", "param_groups"} and _json(saved["param_groups"]) == _json(groups),
             "changed AdamW groups")
    params = {i: p for g, live in zip(groups, opt.param_groups, strict=True)
              for i, p in zip(g["params"], live["params"], strict=True)}
    state = saved["state"]
    _require(type(state) is dict and all(type(i) is int for i in state)
             and set(state) == (set(params) if n else set()), "incomplete AdamW state")
    for i, item in state.items():
        _require(set(item) == {"step", "exp_avg", "exp_avg_sq"} and type(item["step"]) is f3.torch.Tensor
                 and item["step"].ndim == 0 and item["step"].dtype == f3.torch.float32
                 and item["step"].item() == n, "wrong AdamW step")
        for key in ("exp_avg", "exp_avg_sq"):
            tensor(item[key], params[i])
        _require((item["exp_avg_sq"] >= 0).all(), "negative AdamW variance")

    # Supply exactly the verified object through F3's own restore branch. A
    # failed continuation cannot reuse the old receipt to replay spent steps.
    def load(path, *, map_location, weights_only):
        _require(path == dest / "latest.pt" and weights_only is True, "unexpected checkpoint load")
        check_directory(dest, pins)
        with path.open("rb") as f:
            _require(file_digest(f, "sha256").hexdigest() == pins.checkpoint, "changed checkpoint")
        _exclusive(dest / f"spent-{pins.step}", pins.evidence.encode())
        return ck

    fn = f3.train_loop
    torch = SimpleNamespace(load=load, isfinite=f3.torch.isfinite, nn=f3.torch.nn)
    return FunctionType(fn.__code__, dict(fn.__globals__, torch=torch), fn.__name__, fn.__defaults__, fn.__closure__)
