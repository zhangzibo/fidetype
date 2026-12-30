"""P15-67 §6. Generated CPU only. One private file per source or target attempt.

The sole writer independently authenticates the study (code, immutable inputs,
factories and admission), source handoff, ordered evidence and latest Receipt.
Use session_recovery.Pins for targets, including scratch. Retain the returned
receipt externally before calling clock.saved(receipt.clock). Pause/stop exits
3 after publication. Reconcile uncertain writes, crash charges and any elapsed
time outside the saved clock externally. Never continue after an error.

For source_gate.complete use load_source and receipt.snapshot_sha256. For a
target use Target with the admitted open_slot, then save_target between steps.
restore_target replays the same history and returns (job, clock). No execution
approval, automatic retry, completion decision or evidence publication.
"""

import re
from typing import NamedTuple

import torch

from . import session_store, source_fit, source_gate, target_state
from .session_clock import Clock, validate_clock
from .session_recovery import Pins
from .session_state import _keys
from .target_attempt import TargetAttempt


class Receipt(NamedTuple):
    file_sha256: str
    snapshot_sha256: str
    clock: dict


def _check(*pins):
    if any(type(p) is not str or not re.fullmatch("[0-9a-f]{64}", p) for p in pins):
        raise ValueError("invalid restart pin")


def _target(pins):
    if type(pins) is not Pins:
        raise ValueError("expected study, source and evidence pins")
    _check(*pins)
    return pins._asdict()


def _load(path, receipt, identity):
    if type(receipt) is not Receipt:
        raise ValueError("expected independent receipt")
    _check(*identity.values(), receipt.file_sha256, receipt.snapshot_sha256)
    validate_clock(receipt.clock)
    record = session_store.load(path, expected_sha256=receipt.file_sha256)
    _keys(record, ("identity", "snapshot", "pin"))
    snap = record["snapshot"]
    source = "evidence" not in identity
    _keys(snap, ("clock", "state", "losses") if source else ("clock", "state"))
    validate_clock(snap["clock"])
    if (record["identity"] != identity or record["pin"] != receipt.snapshot_sha256
            or receipt.clock["phase"] != ("source" if source else "target")
            or snap["clock"] != receipt.clock):
        raise ValueError("checkpoint identity or clock mismatch")
    return snap


def _same(a, b):
    # Same step with a later clock may be saved again, but no tensor can change.
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    if type(a) is torch.Tensor:
        return a.shape == b.shape and torch.equal(a.view(-1).view(torch.int32), b.view(-1).view(torch.int32))
    return a == b


def _save(path, identity, snap, pin, replace_retry, previous):
    _check(*identity.values(), pin)
    clock = snap["clock"]
    source = "evidence" not in identity
    validate_clock(clock)
    if clock["phase"] != ("source" if source else "target"):
        raise ValueError("wrong checkpoint phase")
    if previous is not None:
        old = _load(path, previous, identity)
        stamp = old["clock"]
        a, b = (old, snap) if source else (old["state"]["progress"], snap["state"]["progress"])
        k = len(a["losses"])
        if (clock["total_ns"] < stamp["total_ns"]
                or not source and (clock["source_ns"] != stamp["source_ns"] or a["pending"] != b["pending"])
                or b["losses"][:k] != a["losses"]
                or k == len(b["losses"]) and not _same(old["state"], snap["state"])
                or k < len(b["losses"]) and Clock(lambda: 0, state=stamp).capped):
            raise ValueError("checkpoint rewind or fork")
    record = dict(identity=identity, snapshot=snap, pin=pin)
    file_pin = session_store.save(path, record, replace_retry=replace_retry,
                                  previous_sha256=None if previous is None else previous.file_sha256)
    return Receipt(file_pin, pin, clock.copy())


def save_source(path, fit, *, study_sha256, replace_retry, previous=None):
    """Accept a SourceFit or the pending source_gate handoff."""
    if type(fit) not in (source_fit.SourceFit, source_gate._Pending):
        raise ValueError("expected a source boundary")
    snap, pin = fit.snapshot()
    return _save(path, dict(study=study_sha256), snap, pin, replace_retry, previous)


def load_source(path, *, study_sha256, expected):
    """Authenticated bytes for source_fit.restore or source_gate.complete to validate."""
    return _load(path, expected, dict(study=study_sha256))


def restore_source(path, *, study_sha256, expected, new_model, sampler, lr_at, now_ns):
    snap = load_source(path, study_sha256=study_sha256, expected=expected)
    return source_fit.restore(snap, expected_sha256=expected.snapshot_sha256,
                              new_model=new_model, sampler=sampler, lr_at=lr_at, now_ns=now_ns)


class Target(TargetAttempt):
    """Keep the exact pins used for admission with the attempt through capture."""

    def __init__(self, history, pool, *, pins, roster, open_slot, clock, controls, f3):
        _target(pins)
        self._pins = pins
        super().__init__(history, pool, roster=roster, evidence_sha256=pins.evidence,
                         source_sha256=pins.source, open_slot=open_slot, clock=clock, controls=controls, f3=f3)


def save_target(path, job, *, replace_retry, previous=None):
    if type(job) is not Target or job._closed or job._clock.signal == "error":
        raise ValueError("expected an open target boundary")
    state, pin = target_state.capture(job.model, job.opt, job.progress, f3=job._f3, controls=job._controls)
    snap = dict(state=state, clock=job._clock.snapshot())
    return _save(path, _target(job._pins), snap, pin, replace_retry, previous)


def restore_target(path, history, pool, *, expected, pins, roster, new_model, now_ns, controls, f3):
    snap = _load(path, expected, _target(pins))
    clock = Clock(now_ns, state=snap["clock"])

    def resume(pending, source):
        return target_state.restore(snap["state"], expected_sha256=expected.snapshot_sha256,
                                    pending=pending, new_model=new_model, f3=f3, controls=controls)

    job = Target(history, pool, pins=pins, roster=roster, open_slot=resume,
                 clock=clock, controls=controls, f3=f3)
    return job, clock
