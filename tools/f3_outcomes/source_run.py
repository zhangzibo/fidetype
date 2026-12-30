"""P15-67 generated source orchestration only. No launcher or run authority.

Pass stage_zero.report keyword arguments as admission. The caller authenticates
the code, lazy SessionSampler store, immutable inputs, study identity (including all
admission pins), latest restart receipt and clock. new_model(mean, std) builds
a fresh SessionCRT. request() returns None, 'pause' or 'stop' at boundaries.
Return exit code 3 to the supervisor for pause/stop. Cap ends the source run.

confirm(kind, aggregate) returns (independent digest, committed bool) from the
external record, for 'admission' and 'source'. Never sign a candidate on sight.
retain(restart_receipt) returns the file SHA-256 only after independently
verifying publication and durably retaining all pins. Errors propagate and
stop the run. Reconcile crashes, uncertain writes and uncharged time externally.

Only 'ready' returns source_gate's (clock, initialize). Keep that clock across
target slots. Inside each target slot use initialize(pending, source, f3=f3)
with None for R or result.receipt["source_sha256"] for E0 and E.
"""

from copy import deepcopy
from pathlib import Path
from typing import NamedTuple

from . import session_moments, session_restart, session_sampler, source_fit, source_gate, stage_zero
from .session_clock import Clock
from .source_admission import digest


class Result(NamedTuple):
    reason: str
    exit_code: int | None
    checkpoint: session_restart.Receipt
    receipt: dict | None = None
    handoff: tuple | None = None


def run(path, *, admission, study_sha256, confirm, read_moments, store, new_model,
        lr_at, now_ns, request, replace_retry, retain, previous=None):
    def verified(kind, report):
        expected, committed = confirm(kind, deepcopy(report))
        if committed is not True or type(expected) is not str or expected != digest(report):
            raise ValueError("unverified " + kind + " commitment")
        return expected

    def save(boundary):
        nonlocal previous
        current = session_restart.save_source(path, boundary, study_sha256=study_sha256,
                                              replace_retry=replace_retry, previous=previous)
        retained = retain(deepcopy(current))
        if type(retained) is not str or retained != current.file_sha256:
            raise ValueError("unconfirmed checkpoint publication")
        previous = current

    def poll():
        signal = request()
        if signal is not None and (type(signal) is not str or signal not in ("pause", "stop")):
            raise ValueError("invalid source request")
        return signal

    session_restart._check(study_sha256)
    if previous is None and Path(path).exists():
        raise ValueError("missing source restart receipt")
    report = stage_zero.report(**admission)
    verified("admission", report)
    counts, config = report["source"], report["config_sha256"]
    source_pin = digest([counts, config])

    # Anchor both clocks at the last charged instant. Include preparation
    # and final checkpoint publication/reload in source time, exactly once.
    last = now_ns()

    def ticks():
        nonlocal last
        yield last
        while True:
            last = now_ns()
            yield last

    snapshot = None
    if previous is not None:
        snapshot = session_restart.load_source(path, study_sha256=study_sha256, expected=previous)
        if Clock(lambda: 0, state=previous.clock).capped:
            return Result("cap", None, previous)

    layers = admission["controls"].session_layers(admission["index"], admission["splits"])
    stats = session_moments.normalization(layers, read_moments)

    def factory():
        return new_model(stats.mean, stats.std)

    k = 0 if snapshot is None else len(snapshot["losses"])
    if k < 30_000:
        args = dict(new_model=factory, sampler=session_sampler.SessionSampler(store, layers),
                    lr_at=lr_at, now_ns=ticks().__next__)
        fit = (source_fit.SourceFit(**args) if snapshot is None else
               source_fit.restore(snapshot, expected_sha256=previous.snapshot_sha256, **args))
        del snapshot, args
        while True:
            requested = poll()
            if requested:
                fit.clock.request(requested)
            if not fit.clock.signal and k < 30_000:
                try:
                    k = fit.step().step
                    continue
                except RuntimeError as exc:
                    # Admission itself can first observe a save or cap.
                    if fit.clock.signal not in ("save", "cap") or exc.args != (fit.clock.signal,):
                        raise
            save(fit)
            fit.clock.saved(previous.clock)
            if fit.clock.signal:
                return Result(fit.clock.signal, fit.clock.exit_code, previous)
            if k == 30_000:
                break
        del fit
        snapshot = session_restart.load_source(path, study_sha256=study_sha256, expected=previous)

    receipt, release = source_gate.complete(
        snapshot, expected_sha256=previous.snapshot_sha256, source=counts, config_sha256=config,
        admission_sha256=source_pin, new_model=factory, lr_at=lr_at, now_ns=ticks().__next__)
    del snapshot
    while True:
        signal = poll()
        if not signal:
            expected = verified("source", receipt)
            signal = poll()
        if not signal:
            try:
                handoff = release(expected_receipt_sha256=expected, committed=True)
                return Result("ready", None, previous, receipt, handoff)
            except RuntimeError as exc:
                if exc.args not in (("save",), ("cap",)):
                    raise
                signal = exc.args[0]
        save(release)
        if signal in ("pause", "stop"):
            return Result(signal, 3, previous)
        if signal == "cap" or Clock(lambda: 0, state=previous.clock).capped:
            return Result("cap", None, previous)
        receipt = release.saved(expected_sha256=previous.snapshot_sha256, published=True)
