"""Generated P15-67 crash reconciliation before restarting either scheduler.

The independent meter supplies readings, a nonempty tuple of cumulative
validate_clock stamps since study start, one per crash against the SAME
latest parent. Include active work through shutdown, never downtime. Verify
its latest full history externally. Supply expected_sha256 from the meter as
digest(["crash-clock-v1", study_sha256, parent_sha256, readings]) using
source_admission.digest. The parent is the retained source file SHA256 or
target Boundary.pin(study_sha256), including its active receipt if present.

Keep the parent immutable. Atomically advance custody against both the latest
parent and meter history before accepting a child. Resolve uncertain writes,
missing charges and competing heads externally. A hash alone cannot prove
freshness, custody, meter correctness or execution authority. No live use.

Source: supply a new private working path, the admitted zero-argument factory
and frozen lr_at. retain(child_receipt, parent_sha256) independently verifies
and preserves the child before returning its file digest. Pass the working
path and previous=child to source_run.run. Reconfirm any changed source pin.
Target: use a fresh target_store.Store context. Pass the returned boundary
and pin as resume and expected_sha256 to target_run.run in that context,
with (Clock(now_ns, state=boundary.clock), authorized_initializer). Start
the live interval only on resume. Carry forward that one clock.
"""

from copy import deepcopy

from . import session_restart as restart, target_run
from .session_clock import Clock, validate_clock
from .source_admission import digest


def _reconcile(parent, study, pin, readings, expected):
    restart._check(study, pin, expected)
    validate_clock(parent)
    if type(readings) is not tuple or not readings:
        raise ValueError("missing cumulative crash readings")
    last = parent
    for stamp in readings:
        validate_clock(stamp)
        if (stamp["phase"] != parent["phase"] or stamp["total_ns"] < last["total_ns"]
                or parent["phase"] == "target" and stamp["source_ns"] != parent["source_ns"]):
            raise ValueError("clock rewind or substitution")
        last = stamp
    if digest(["crash-clock-v1", study, pin, readings]) != expected:
        raise ValueError("unverified crash history")
    # Repeated recoveries share an origin. Never sum cumulative readings.
    return last.copy()


def source(path, child_path, *, previous, study_sha256, readings, expected_sha256,
           new_model, lr_at, replace_retry, retain):
    """Publish a clock-only successor without updating model or optimizer."""
    if type(previous) is not restart.Receipt:
        raise ValueError("expected a source receipt")
    parent = previous.file_sha256
    stamp = _reconcile(previous.clock, study_sha256, parent, readings, expected_sha256)
    if stamp["phase"] != "source":
        raise ValueError("wrong source phase")
    fit = restart.restore_source(path, study_sha256=study_sha256, expected=previous,
                                 new_model=new_model, sampler=None, lr_at=lr_at, now_ns=lambda: 0)
    # The source snapshot pin covers its clock. Capture the verified state
    # again offline so only the new file binds the reconciled time.
    fit.clock = Clock(lambda: 0, state=stamp)
    child = restart.save_source(child_path, fit, study_sha256=study_sha256, replace_retry=replace_retry)
    ack = retain(deepcopy(child), parent)
    if type(ack) is not str or ack != child.file_sha256:
        raise ValueError("unconfirmed source clock publication")
    return child


def target(store, *, parent_sha256, study_sha256, source_sha256, roster, controls,
           readings, expected_sha256):
    """Publish the reconciled boundary, preserving the original active file."""
    restart._check(study_sha256, source_sha256, parent_sha256, expected_sha256)
    if store.study != study_sha256:
        raise ValueError("wrong target study")
    parent = store.resume(parent_sha256)
    stamp = _reconcile(parent.clock, study_sha256, parent_sha256, readings, expected_sha256)
    history, reason = target_run._history(parent, parent_sha256, study_sha256, source_sha256,
                                          roster, stamp)
    _, pending = target_run.prefix(tuple(a.result for a in history), controls=controls,
                                   source_sha256=source_sha256)
    target_run._stopping_point(parent, pending, reason)
    if reason != "interruption":
        raise ValueError("expected interrupted target")
    archive = parent.archive
    if Clock(lambda: 0, state=stamp).capped:
        archive = target_run.session_archive.encode(history, roster=roster, source_sha256=source_sha256,
                                                    reason="cap")
    child = parent._replace(clock=stamp, archive=archive)
    pin = child.pin(study_sha256)
    ack = store.publish(child, parent_sha256)
    if type(ack) is not str or ack != pin or child.pin(study_sha256) != pin:
        raise ValueError("unconfirmed target clock publication")
    return child, pin
