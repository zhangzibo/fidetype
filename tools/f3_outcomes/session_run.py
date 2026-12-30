"""P15-67 generated CPU handoff. No launcher, data loader or run authority.

Use one exclusive private writer, a source file and a separate empty target
directory. latest(study_sha256) must independently return (source Receipt
or None, target Boundary pin or None). Supply these explicitly as previous
and target_sha256 on restart. Never derive them by looking at the files.
Use source_run's confirm and retain contracts for confirm and retain_source.
retain_target must atomically check the previous pin and retain the next
as required by target_store. Bind both heads and the commitments to the same
study externally. Reconcile crashes with crash_clock BEFORE resuming.

request() polls the source. At handoff bind_stop(clock.request) connects
the supervisor's pause/stop handler for the duration of target_run. Poll
once more for a pending signal. Propagate exit 3. Only target results have
an aggregate (JSON, Markdown) pair. Keep checkpoint receipts private.
Caller verifies code, admission, immutable pools and held inputs, latest
pins, active time and approvals. Stop on any exception or uncertain write.
"""
from copy import deepcopy
from pathlib import Path
from typing import NamedTuple

from . import session_restart as restart, source_run, target_run, target_store
from .session_clock import Clock, validate_clock
from .source_admission import digest


class Result(NamedTuple):
    stage: str  # source pause/stop/cap or target
    exit_code: int | None
    checkpoint: restart.Receipt
    receipt: dict | None = None
    summary: tuple[str, str] | None = None


def run(source_path, target_root, *, study_sha256, admission, read_moments, store,
        new_model, lr_at, now_ns, request, bind_stop, replace_retry, confirm,
        latest, retain_source, retain_target, roster, pools, held, f3, rules,
        previous=None, target_sha256=None):
    restart._check(study_sha256)
    root = Path(target_root).resolve(strict=True)
    if not root.is_dir() or Path(source_path).resolve().is_relative_to(root):
        raise ValueError("expected a separate target directory")

    def check_heads(checkpoint):
        source, target = latest(study_sha256)
        for value in (source, checkpoint):
            if value is not None:
                if type(value) is not restart.Receipt:
                    raise ValueError("expected source receipt")
                validate_clock(value.clock)
                restart._check(value.file_sha256, value.snapshot_sha256)
        if target is not None:
            restart._check(target)
        if source != checkpoint or target != target_sha256:
            raise ValueError("stale study heads")
        if target is None and any(root.iterdir()):
            raise ValueError("unexpected target state")

    previous = deepcopy(previous)
    check_heads(previous)
    resuming = target_sha256 is not None
    if resuming:
        restart._check(target_sha256)
        began = now_ns()
        # Revalidate ONLY a completed source on target restart. Never run a
        # source step, replace its receipt or charge target time to source.
        if previous is None or len(restart.load_source(
                source_path, study_sha256=study_sha256, expected=previous)["losses"]) != 30_000:
            raise ValueError("target requires completed source")

    committed = None

    def verify(kind, aggregate):
        nonlocal committed
        pin, ok = confirm(kind, aggregate)
        if kind == "source" and ok is True:
            committed = pin
        return pin, ok

    result = source_run.run(
        source_path, admission=admission, study_sha256=study_sha256, confirm=verify,
        read_moments=read_moments, store=store, new_model=new_model, lr_at=lr_at,
        now_ns=(lambda: began) if resuming else now_ns, request=(lambda: None) if resuming else request,
        replace_retry=replace_retry, retain=retain_source, previous=previous)
    checkpoint = result.checkpoint
    if result.reason != "ready":
        return Result(result.reason, result.exit_code, checkpoint)

    # R never receives a source argument. Check the commitment, latest
    # physical file and snapshot identity here, before even opening R.
    check_heads(checkpoint)
    if (type(committed) is not str or digest(result.receipt) != committed
            or result.receipt["source_sha256"] != checkpoint.snapshot_sha256
            or resuming and checkpoint != previous):
        raise ValueError("unverified source handoff")
    restart.load_source(source_path, study_sha256=study_sha256, expected=checkpoint)
    clock, initialize = result.handoff
    with target_store.Store(root, study_sha256=study_sha256, replace_retry=replace_retry,
                            retain=retain_target) as disk:
        boundary = None
        if resuming:
            boundary = disk.resume(target_sha256)
            if boundary.clock["source_ns"] < checkpoint.clock["source_ns"]:
                raise ValueError("target predates source")

            def ticks():
                yield began
                while True:
                    yield now_ns()

            clock = Clock(ticks().__next__, state=boundary.clock)
            if clock.capped or boundary.failed:
                summary = target_run.render(
                    boundary, expected_sha256=target_sha256, study_sha256=study_sha256,
                    source_sha256=checkpoint.snapshot_sha256, controls=admission["controls"], rules=rules)
                return Result("target", None, checkpoint, result.receipt, summary)
        bind_stop(clock.request)
        signal = request()
        if signal is not None:
            clock.request(signal)
        code, text, markdown = target_run.run(
            (clock, initialize), study_sha256=study_sha256, source_sha256=checkpoint.snapshot_sha256,
            roster=roster, pools=pools, held=held, controls=admission["controls"], f3=f3, rules=rules,
            path_for=disk.path_for, replace_retry=replace_retry, publish=disk.publish,
            resume=boundary, expected_sha256=target_sha256)
        return Result("target", code, checkpoint, result.receipt, (text, markdown))
