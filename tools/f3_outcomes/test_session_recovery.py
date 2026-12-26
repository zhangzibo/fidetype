"""Generated target checkpoints and one isolated, CPU-only restart."""

from copy import deepcopy
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.f3_outcomes import session_recovery as rec  # noqa: E402
from tools.f3_outcomes.session_clock import Clock, HOUR  # noqa: E402
from tools.f3_outcomes.test_session_report import ROSTER, SOURCE, controls, evidence_digest, study  # noqa: E402

spec = importlib.util.spec_from_file_location("atomic", ROOT / "src/fidetype/utils/atomic.py")
atomic = importlib.util.module_from_spec(spec)
spec.loader.exec_module(atomic)


def context(cut):
    attempts = study()[:cut]
    pins = rec.Pins("b" * 64, SOURCE, evidence_digest(ROSTER, attempts))
    return dict(attempts=attempts, roster=ROSTER, pins=pins, controls=controls)


def start(cut):
    row = study()[cut].result
    p = {k: row[k] for k in ("arm", "budget", "seed", "j", "attempt")}
    b, j = p["budget"], p["j"]
    draw = list(range(5*b)) if j is None else controls.assignment(b, p["seed"], j)
    return dict(pending=p, step=0, draw=draw, rng=rec.rng_state(p, 0), losses=[],
                model=[0.5], optimizer=dict(step=0, exp_avg=[0.], exp_avg_sq=[0.]),
                clock=dict(phase="target", source_ns=100, total_ns=1000))


def advance(state, end, stop=False):
    # Arithmetic fixture only. Consume the restored generator and all saved
    # fields. Restart with a different time origin, excluding downtime.
    now = 900000 if state["step"] else 0
    clock = Clock(lambda: now, state=state["clock"])
    p, opt = state["pending"], state["optimizer"]

    def tick():
        nonlocal now
        step = state["step"]
        gen = np.random.PCG64(0)
        gen.state = state["rng"]
        a, b = map(int, np.random.Generator(gen).integers(2**62, size=2))
        value = float((a + b + state["draw"][step % len(state["draw"])]) % 19)
        now += 1 + a % 13
        skip = step % 41 == 0
        state["losses"].append(None if skip else value)
        if not skip:
            opt["step"] += 1
            opt["exp_avg"][0] = 0.5 * opt["exp_avg"][0] + value
            opt["exp_avg_sq"][0] += value**2
            state["model"][0] += opt["exp_avg"][0] / (1 + opt["exp_avg_sq"][0])
        state["step"] += 1
        state["rng"] = (None if step + 1 == controls.STEPS[p["budget"]]
                        else rec.rng_state(p, step + 1))

    while state["step"] < end:
        clock.run("step", tick, phase="target")
    if stop:
        clock.request("stop")
        assert clock.exit_code == 3
    state["clock"] = clock.snapshot()
    return state


def child(path, cut, pin):
    state = rec.restore(path, checkpoint_sha256=pin, **context(cut))
    assert state["step"] == 137 and state["pending"]["j"] == 1
    final = advance(state, 500)
    print(sha256(rec._encode(final)).hexdigest())


def test_stop_fresh_process_exact_continuation(tmp_path):
    cut = next(i for i, a in enumerate(study()) if a.result["budget"] == 3 and a.result["j"] == 1)
    path = tmp_path / "checkpoint"
    uninterrupted = advance(start(cut), 500)
    stopped = advance(start(cut), 137, stop=True)
    pin = rec.save(path, stopped, replace_retry=atomic.replace_retry, **context(cut))
    stopped["model"].clear()
    env = dict(os.environ, HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1",
               OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    code = ("import sys; sys.path.insert(0, '.'); "
            "from tools.f3_outcomes.test_session_recovery import child; "
            "child(sys.argv[1], int(sys.argv[2]), sys.argv[3])")
    result = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(path), str(cut), pin],
                            cwd=ROOT, env=env, text=True, capture_output=True, timeout=30)
    assert result.returncode == 0
    assert result.stdout.strip() == sha256(rec._encode(uninterrupted)).hexdigest()


def test_progress_retry_conditional_and_completed_slots(tmp_path):
    path = tmp_path / "checkpoint"
    old = None
    for cut in (0, 2, 3, 6, 7, 8):
        state = start(cut)
        state["clock"]["total_ns"] += cut
        ctx = context(cut)
        old = rec.save(path, state, previous_sha256=old, replace_retry=atomic.replace_retry, **ctx)
        assert rec.restore(path, checkpoint_sha256=old, **ctx) == state
    with pytest.raises(ValueError):
        rec.restore(path, checkpoint_sha256=old, **context(2))
    with pytest.raises(ValueError):
        rec.save(path, start(2), previous_sha256=old, replace_retry=atomic.replace_retry, **context(2))
    with pytest.raises(ValueError):
        rec.restore(path, checkpoint_sha256=old, **context(len(study())))


def test_retry_rng_and_last_step_before_evaluation(tmp_path):
    state = start(2)
    assert state["rng"] == np.random.default_rng([60, 12, 0, 2, 1, 0]).bit_generator.state
    path = tmp_path / "checkpoint"
    ctx = context(2)
    final = advance(state, 800)
    assert final["rng"] is None
    pin = rec.save(path, final, replace_retry=atomic.replace_retry, **ctx)
    assert rec.restore(path, checkpoint_sha256=pin, **ctx) == final


def test_ordered_history_fork_rejected_even_with_new_evidence_pin(tmp_path):
    path = tmp_path / "checkpoint"
    first = rec.save(path, start(2), replace_retry=atomic.replace_retry, **context(2))
    ctx = context(3)
    ctx["attempts"][0].result["final_train_loss"] = 2.5
    ctx["pins"] = ctx["pins"]._replace(evidence=evidence_digest(ROSTER, ctx["attempts"]))
    with pytest.raises(ValueError, match="rewind or fork"):
        rec.save(path, start(3), replace_retry=atomic.replace_retry, previous_sha256=first, **ctx)
    assert sha256(path.read_bytes()).hexdigest() == first


def test_atomic_interrupt_and_rewind(tmp_path):
    path = tmp_path / "checkpoint"
    ctx = context(2)
    first = advance(start(2), 12)
    pin = rec.save(path, first, replace_retry=atomic.replace_retry, **ctx)
    original = path.read_bytes()
    later = advance(deepcopy(first), 29)

    def interrupt(src, dst, **kwargs):
        assert src.parent == dst.parent and src.read_bytes() != original
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        rec.save(path, later, replace_retry=interrupt, previous_sha256=pin, **ctx)
    assert list(tmp_path.iterdir()) == [path] and path.read_bytes() == original
    assert rec.restore(path, checkpoint_sha256=pin, **ctx) == first
    current = rec.save(path, later, replace_retry=atomic.replace_retry, previous_sha256=pin, **ctx)
    for bad in [dict(first, clock=later["clock"]), dict(later, clock=first["clock"]), dict(later, model=[9.])]:
        with pytest.raises(ValueError):
            rec.save(path, bad, replace_retry=atomic.replace_retry, previous_sha256=current, **ctx)
    for stale in (None, pin):
        with pytest.raises(ValueError):
            rec.save(path, later, replace_retry=atomic.replace_retry, previous_sha256=stale, **ctx)
    path.write_bytes(original)
    with pytest.raises(ValueError, match="pin"):
        rec.restore(path, checkpoint_sha256=current, **ctx)


@pytest.mark.parametrize("issue", ["study", "source", "evidence", "order", "tamper", "clock", "phase",
                                   "model", "moments", "counter", "step", "rng", "draw", "attempt", "loss"])
def test_reject_mismatch_even_with_recomputed_file_pin(tmp_path, issue):
    ctx = context(6)
    path = tmp_path / "checkpoint"
    state = advance(start(6), 43)
    pin = rec.save(path, state, replace_retry=atomic.replace_retry, **ctx)
    if issue in rec.Pins._fields:
        ctx["pins"] = ctx["pins"]._replace(**{issue: "c"*64})
    elif issue == "order":
        ctx["attempts"].reverse()
    elif issue == "tamper":
        path.write_bytes(path.read_bytes() + b" ")
    else:
        record = json.loads(path.read_bytes())
        s = record["state"]
        if issue == "clock":
            s["clock"]["total_ns"] = 99
        elif issue == "phase":
            s["clock"]["phase"] = "source"
        elif issue == "model":
            s["model"] = [True]
        elif issue == "moments":
            s["optimizer"]["exp_avg_sq"] = [-1.]
        elif issue == "counter":
            s["optimizer"]["step"] += 1
        elif issue == "step":
            s["step"] = 801
        elif issue == "rng":
            s["rng"]["state"]["state"] += 1
        elif issue == "draw":
            s["draw"].reverse()
        elif issue == "attempt":
            s["pending"]["attempt"] = 1
        elif issue == "loss":
            s["losses"].pop()
        data = rec._encode(record)
        path.write_bytes(data)
        pin = sha256(data).hexdigest()
    with pytest.raises(ValueError):
        rec.restore(path, checkpoint_sha256=pin, **ctx)


def test_final_loss_cannot_skip_retry_even_with_pinned_evidence(tmp_path):
    path = tmp_path / "checkpoint"
    final = advance(start(0), 800)
    recent = [v for v in final["losses"][-100:] if v is not None]
    assert len(recent) == 98 and np.mean(recent) > 4.
    pin = rec.save(path, final, replace_retry=atomic.replace_retry, **context(0))
    for cut in (1, 3):
        nxt = start(cut)
        nxt["clock"] = final["clock"]
        with pytest.raises(ValueError, match="final loss"):
            rec.save(path, nxt, previous_sha256=pin, replace_retry=atomic.replace_retry, **context(cut))
    assert rec.restore(path, checkpoint_sha256=pin, **context(0)) == final


@pytest.mark.parametrize("cut,loss", [(0, 4.), (1, None), (1, 5.)])
def test_last_100_steps_include_skips_and_bind_exact_mean(tmp_path, cut, loss):
    path = tmp_path / "checkpoint"
    final = start(cut)
    final.update(step=800, rng=None, losses=[99.] * 700 + [loss, None] * 50)
    final["optimizer"]["step"] = 800 - final["losses"].count(None)
    pin = rec.save(path, final, replace_retry=atomic.replace_retry, **context(cut))
    nxt, ctx = start(cut + 1), context(cut + 1)
    # The wrong mean passes the same training flag and schedule check.
    def publish(reported):
        ctx["attempts"][cut].result["final_train_loss"] = reported
        ctx["pins"] = ctx["pins"]._replace(evidence=evidence_digest(ROSTER, ctx["attempts"]))
        return rec.save(path, nxt, previous_sha256=pin, replace_retry=atomic.replace_retry, **ctx)

    with pytest.raises(ValueError, match="final loss"):
        publish(3.99 if cut == 0 else 6.)
    new = publish(loss)
    assert rec.restore(path, checkpoint_sha256=new, **ctx) == nxt


@pytest.mark.parametrize("over", [0, 1])
def test_crossing_cap_is_saved_but_blocks_further_steps_and_attempts(tmp_path, over):
    path = tmp_path / "checkpoint"
    ctx = context(0)
    before = advance(start(0), 4)
    delta = advance(deepcopy(before), 5)["clock"]["total_ns"] - before["clock"]["total_ns"]
    before["clock"]["total_ns"] = 24 * HOUR + over - delta
    first = rec.save(path, before, replace_retry=atomic.replace_retry, **ctx)
    capped = advance(before, 5)
    assert capped["clock"]["total_ns"] == 24 * HOUR + over
    pin = rec.save(path, capped, previous_sha256=first, replace_retry=atomic.replace_retry, **ctx)
    for cut, later in [(0, advance(start(0), 6)), (1, start(1))]:
        later["clock"]["total_ns"] = capped["clock"]["total_ns"] + 1
        with pytest.raises(ValueError, match="cap"):
            rec.save(path, later, previous_sha256=pin, replace_retry=atomic.replace_retry, **context(cut))
    assert rec.restore(path, checkpoint_sha256=pin, **ctx) == capped
