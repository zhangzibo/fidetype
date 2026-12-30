"""Generated P15-67 target scheduling, after the verified source handoff only.

Pass (clock, initialize) from source_gate, immutable admitted pools by budget,
held kwargs for TargetAttempt.finish, and path_for(n) for the private tensor
checkpoint after n finished attempts. publish(boundary, previous_sha256)
must atomically retain the private boundary against its predecessor, verify
it and return boundary.pin(study_sha256). Never continue on uncertain writes.

Resume with the independently retained boundary and expected_sha256, the
authorized initializer and a Clock rebased on the retained stamp plus any
reconciled active time. Acknowledge no attempt twice. The caller verifies
study, source commitment, code, inputs, latest pins, exclusive writes and
clock/crash accounting. No execution authority. Returns (exit_code, JSON,
Markdown) with exit_code 3 on pause/stop and None otherwise.
"""

from hashlib import sha256
import json
from typing import NamedTuple

from . import session_archive, session_report, session_restart as restart, session_summary, target_state
from .session_clock import Clock, validate_clock
from .session_pair import Row
from .session_prefix import prefix
from .source_admission import digest
from .target_step import _STEPS


class Boundary(NamedTuple):
    archive: bytes
    clock: dict
    active: restart.Receipt | None
    failed: bool  # nonfinite scoring, no attempt credit or automatic retry

    @property
    def archive_sha256(self):
        return sha256(self.archive).hexdigest()

    def pin(self, study_sha256):
        return digest(["target-run-v1", study_sha256, self.archive_sha256,
                       self.clock, self.active, self.failed])


def _verify(boundary, expected, study):
    if (type(boundary) is not Boundary or type(expected) is not str or type(boundary.archive) is not bytes
            or type(boundary.failed) is not bool or boundary.pin(study) != expected):
        raise ValueError("unverified target boundary")
    validate_clock(boundary.clock)
    if boundary.clock["phase"] != "target":
        raise ValueError("wrong clock phase")
    if boundary.active is not None:
        if type(boundary.active) is not restart.Receipt or boundary.failed:
            raise ValueError("unexpected active checkpoint")
        saved = boundary.active.clock
        validate_clock(saved)
        if (saved["phase"] != "target" or saved["source_ns"] != boundary.clock["source_ns"]
                or saved["total_ns"] > boundary.clock["total_ns"]):
            raise ValueError("inconsistent checkpoint clock")


def _stopping_point(boundary, pending, reason):
    capped = Clock(lambda: 0, state=boundary.clock).capped
    if (pending is None and (reason is not None or boundary.active is not None or boundary.failed)
            or pending is not None and reason != ("cap" if capped else "interruption")):
        raise ValueError("inconsistent archived stopping point")


def render(boundary, *, expected_sha256, study_sha256, source_sha256, controls, rules):
    """Offline aggregate replay. Only the full boundary pin authenticates failure."""
    restart._check(study_sha256, source_sha256)
    _verify(boundary, expected_sha256, study_sha256)
    report = session_archive.replay(boundary.archive, expected_sha256=boundary.archive_sha256,
                                    source_sha256=source_sha256, controls=controls, rules=rules)
    pending = report.get("pending")
    _stopping_point(boundary, pending, report.get("reason"))
    public = session_summary._public(report)
    markdown = session_summary._markdown(public)
    if boundary.failed:
        # The archive records the interruption or cap. Only the comparisons
        # depending on this missing fit also have a direct evaluation failure.
        failure = "nonfinite evaluation"
        public["reasons"] = [public["reason"], failure]
        for name, cell in public["cells"].items():
            arm, budget = name.split("_")
            if int(budget) == pending["budget"] and pending["arm"] in ("R", arm):
                cell["reasons"] = (*cell["reasons"], failure)
        markdown += "\n**Nonfinite evaluation** left the current attempt unscored.\n"
    return json.dumps(public, ensure_ascii=False, indent=2, allow_nan=False) + "\n", markdown


def _history(boundary, expected, study, source, roster, stamp):
    _verify(boundary, expected, study)
    if stamp["source_ns"] != boundary.clock["source_ns"] or stamp["total_ns"] < boundary.clock["total_ns"]:
        raise ValueError("target clock rewind or substitution")
    # Reconstitute only the typed rows needed by prefix. Canonical encoding
    # rechecks roster, source, trial pairing, counts and the evidence digest.
    doc = json.loads(boundary.archive)
    history = tuple(session_report.Attempt(meta, tuple(Row(*x) for x in rows), tuple(Row(*x) for x in c1))
                    for meta, rows, c1 in doc["attempts"])
    if boundary.archive != session_archive.encode(history, roster=roster, source_sha256=source, reason=doc["reason"]):
        raise ValueError("changed target archive")
    return history, doc["reason"]


def _fresh(initialize, pending, source, controls, f3):
    model = initialize(pending.copy(), source, f3=f3)
    b, j = pending["budget"], pending["j"]
    draw = list(range(5*b)) if j is None else controls.assignment(b, pending["seed"], j)
    progress = dict(pending=pending, draw=draw, step=0, losses=[])
    return model, target_state._recipe(model, progress, f3), progress


def run(released, *, study_sha256, source_sha256, roster, pools, held, controls, f3, rules,
        path_for, replace_retry, publish, resume=None, expected_sha256=None):
    clock, initialize = released
    restart._check(study_sha256, source_sha256)
    stamp = clock.snapshot()
    if stamp["phase"] != "target" or clock.signal == "error" or (resume is None) != (expected_sha256 is None):
        raise ValueError("expected released target clock and matching resume pin")
    history, active, failed, reason = (), None, False, None
    if resume is not None:
        history, reason = _history(resume, expected_sha256, study_sha256, source_sha256, roster, stamp)
        active, failed = resume.active, resume.failed
    _, pending = prefix(tuple(a.result for a in history), controls=controls, source_sha256=source_sha256)
    if resume is not None:
        _stopping_point(resume, pending, reason)
    job = None

    def open_slot(p, source):
        if active is None:
            return _fresh(initialize, p, source, controls, f3)
        # Restore inside the existing clock's slot admission. Opening a second
        # clock would drop reconciled charges and any pending pause.
        snap = restart._load(path_for(len(history)), active, restart._target(pins))
        return target_state.restore(snap["state"], expected_sha256=active.snapshot_sha256, pending=p,
                                    new_model=lambda: f3.Net(f3.e1.TrunkCfg(), {"h2": (192, 5)}),
                                    f3=f3, controls=controls)

    while pending is not None and not failed and reason != "cap":
        try:
            if not clock.signal:
                if job is None:
                    pins = restart.Pins(study_sha256, source_sha256, session_report.evidence_digest(roster, history))
                    job = restart.Target(history, pools[pending["budget"]], pins=pins, roster=roster,
                                         open_slot=open_slot, clock=clock, controls=controls, f3=f3)
                for _ in range(job.progress["step"], _STEPS[pending["budget"]]):
                    job.step()
                attempt = job.finish(**held)
                if attempt is None:
                    failed = True
                else:
                    history += (attempt,)
                    pending = job.replay[1]
                job = active = None
        except RuntimeError as exc:
            if clock.signal not in ("save", "pause", "stop", "cap") or exc.args != (clock.signal,):
                raise

        if job is not None:
            active = restart.save_target(path_for(len(history)), job, replace_retry=replace_retry, previous=active)
            stamp = active.clock.copy()
        else:
            stamp = clock.snapshot()
        while True:
            # Pause can land during either publication. Preserve the closed
            # clock against the acknowledged prefix without repeating work.
            if clock.exit_code == 3:
                stamp = clock.snapshot()
            reason = None if pending is None else "cap" if clock.capped else "interruption"
            data = session_archive.encode(history, roster=roster, source_sha256=source_sha256, reason=reason)
            resume = Boundary(data, stamp, active, failed)
            pin = resume.pin(study_sha256)
            ack = publish(resume, expected_sha256)
            if type(ack) is not str or ack != pin or resume.pin(study_sha256) != pin:
                raise ValueError("target publication unconfirmed")
            expected_sha256 = ack
            if clock.exit_code != 3 or clock.snapshot() == stamp:
                break
        clock.saved(stamp)
        if clock.signal:
            break

    text, markdown = render(resume, expected_sha256=expected_sha256, study_sha256=study_sha256,
                            source_sha256=source_sha256, controls=controls, rules=rules)
    return clock.exit_code, text, markdown
