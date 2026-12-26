"""P15-67 generated target attempts only, at boundaries between updates.

One writer in a caller-owned private directory. Authenticate admission, code,
model layout and optimizer settings under the study pin. Supply the ordered
session_report evidence pin independently. Retain the latest whole-file digest
outside this directory and reconcile interrupted publication before continuing.
A stale trusted digest cannot detect rollback. The caller owns clock admission,
the ten-minute and pause/stop saves, and exit 3. No device or trainer access.

Synthetic model and Adam moments are parallel flat float lists. Loss history
uses None for skipped updates so recent, block and curve can be reconstructed.
Frozen F3 reseeds every step. Store its next NumPy generator state before the
two augmentation/dropout seed draws, or None when only evaluation remains.
"""

from hashlib import sha256
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from typing import NamedTuple

import numpy as np

from . import session_pair, session_report
from .session_clock import Clock, validate_clock
from .session_prefix import prefix


class Pins(NamedTuple):
    study: str
    source: str
    evidence: str


def _encode(obj):
    return json.dumps(obj, sort_keys=True, allow_nan=False, separators=(",", ":")).encode("ascii")


def rng_state(pending, step):
    j, a = pending["j"], pending["attempt"]
    key = [pending["seed"], pending["budget"], 0 if j is None else j + 1, 2]
    return np.random.default_rng(key + ([a] if a else []) + [step]).bit_generator.state


def _validate(state, pending, controls):
    if type(state) is not dict or set(state) != {
            "pending", "draw", "step", "model", "optimizer", "rng", "clock", "losses"}:
        raise ValueError("incomplete target state")
    clock = state["clock"]
    validate_clock(clock)
    if clock["phase"] != "target":
        raise ValueError("expected target clock")
    b, j = pending["budget"], pending["j"]
    draw = list(range(5 * b)) if j is None else controls.assignment(b, pending["seed"], j)
    if _encode([state["pending"], state["draw"]]) != _encode([pending, draw]):
        raise ValueError("wrong attempt or draw")
    step, losses, opt = state["step"], state["losses"], state["optimizer"]
    end = controls.STEPS[b]
    if type(step) is not int or not 0 <= step <= end:
        raise ValueError("invalid step")
    rng = None if step == end else rng_state(pending, step)
    if _encode(state["rng"]) != _encode(rng):
        raise ValueError("wrong next generator state")
    if (type(losses) is not list or len(losses) != step
            or any(v is not None and (type(v) is not float or v < 0) for v in losses)
            or type(opt) is not dict or set(opt) != {"step", "exp_avg", "exp_avg_sq"}
            or type(opt["step"]) is not int or opt["step"] != step - losses.count(None)):
        raise ValueError("inconsistent optimizer progress")
    model = state["model"]
    for vec in (model, opt["exp_avg"], opt["exp_avg_sq"]):
        if type(vec) is not list or not vec or len(vec) != len(model) or any(type(v) is not float for v in vec):
            raise ValueError("invalid synthetic parameter vector")
    if any(v < 0 for v in opt["exp_avg_sq"]):
        raise ValueError("invalid second moment")


def _bind(state, attempts, roster, pins, controls):
    if type(pins) is not Pins or any(type(p) is not str or not re.fullmatch("[0-9a-f]{64}", p) for p in pins):
        raise ValueError("invalid pins")
    roster = tuple(roster)
    session_pair._references(roster)
    evidence = tuple(session_report._snapshot(a, roster) for a in tuple(attempts))
    if session_report.evidence_digest(roster, evidence) != pins.evidence:
        raise ValueError("changed ordered evidence")
    _, pending = prefix(tuple(a.result for a in evidence), controls=controls, source_sha256=pins.source)
    if pending is None or session_report.evidence_digest(roster, evidence) != pins.evidence:
        raise ValueError("no pending attempt or changed evidence")
    _validate(state, pending, controls)
    return dict(version=1, pins=pins._asdict(), completed_attempts=len(evidence), state=state), evidence


def _read(path, pin):
    data = path.read_bytes()
    if type(pin) is not str or sha256(data).hexdigest() != pin:
        raise ValueError("checkpoint pin mismatch")
    record = json.loads(data)
    if (type(record) is not dict or data != _encode(record)
            or set(record) != {"version", "pins", "completed_attempts", "state"}
            or type(record["completed_attempts"]) is not int or record["completed_attempts"] < 0):
        raise ValueError("invalid checkpoint encoding")
    return record


def restore(path, attempts, *, roster, pins, controls, checkpoint_sha256):
    """Return a detached state only for the next required attempt."""
    record = _read(Path(path), checkpoint_sha256)
    expected, _ = _bind(record.get("state"), attempts, roster, pins, controls)
    if _encode(record) != _encode(expected):
        raise ValueError("wrong checkpoint identity")
    return record["state"]


def save(path, state, attempts, *, roster, pins, controls, replace_retry, previous_sha256=None):
    """Atomically publish one snapshot and return its externally retainable digest."""
    path, roster = Path(path), tuple(roster)
    record, evidence = _bind(json.loads(_encode(state)), attempts, roster, pins, controls)
    if previous_sha256 is None:
        if path.exists():
            raise ValueError("previous checkpoint pin required")
    else:
        old = _read(path, previous_sha256)
        n = old["completed_attempts"]
        if n > len(evidence):
            raise ValueError("ordered evidence rewind")
        prior = pins._replace(evidence=session_report.evidence_digest(roster, evidence[:n]))
        expected, _ = _bind(old["state"], evidence[:n], roster, prior, controls)
        a, b = old["state"], record["state"]
        if (_encode(old) != _encode(expected) or a["clock"]["source_ns"] != b["clock"]["source_ns"]
                or a["clock"]["total_ns"] > b["clock"]["total_ns"]
                or len(a["model"]) != len(b["model"])):
            raise ValueError("checkpoint rewind or fork")
        # A step can cross the cap, but no work can start after it.
        if (n < len(evidence) or b["step"] > a["step"]) and Clock(lambda: 0, state=a["clock"]).capped:
            raise ValueError("progress after clock cap")
        if n == len(evidence):
            if b["losses"][:a["step"]] != a["losses"]:
                raise ValueError("attempt rewind or fork")
            if a["step"] == b["step"] and _encode(dict(a, clock=b["clock"])) != _encode(b):
                raise ValueError("changed state at the same step")
        elif a["step"] == controls.STEPS[a["pending"]["budget"]]:
            # Section 4 counts skipped steps toward the window. Prefix already
            # checked the training flag and retry order against the reported loss.
            recent = [v for v in a["losses"][-100:] if v is not None]
            mean = float(np.mean(recent)) if recent else None
            if evidence[n].result["final_train_loss"] != mean:
                raise ValueError("final loss contradicts checkpoint")
    data = _encode(record)
    tmp = NamedTemporaryFile(dir=path.parent, delete=False)
    name = Path(tmp.name)
    try:
        with tmp:
            tmp.write(data)
            tmp.flush()
            os.fsync(tmp.fileno())
        replace_retry(name, path, log=None)
        if path.read_bytes() != data:
            raise OSError("checkpoint publication mismatch")
    finally:
        name.unlink(missing_ok=True)
    return sha256(data).hexdigest()
