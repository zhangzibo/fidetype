"""Complete generated schedules only. No model, recordings or trial files."""

import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.f3_outcomes.session_pair import Row  # noqa: E402
from tools.f3_outcomes.session_report import Attempt, evidence_digest, report  # noqa: E402


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / "experiments" / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


controls = load("controls", "2026-12-17-training-controls/controls.py")
rules = load("rules", "2026-11-28-f3-emg-vs-scratch-seeds/emg_seeds_rules.py")
SOURCE = "a" * 64
ROSTER = tuple((910000 - i, 100 + 100 * (i % 2)) for i in range(50))


def study(mode="mixed"):
    attempts = []
    for slot in controls.schedule("emg"):
        arm, b, seed, j = (slot[k] for k in ("arm", "budget", "seed", "j"))
        if slot["conditional"] and arm != "E0":
            continue
        retry = (arm, b, seed, j) == ("E0", 12, 60, None)
        flag = ((mode == "mixed" and (arm, b, seed, j) == ("E0", 3, 60, 0))
                or (mode == "unstable" and (arm, b, seed, j) == ("R", 24, 64, None))
                or (mode == "unstable_primary" and (arm, b, seed, j) == ("E0", 12, 64, None)))
        for k in range(3 if flag else 2 if retry else 1):
            trained = not flag and not (retry and k == 0)
            result = {x: slot[x] for x in ("stage", "arm", "sessions", "budget", "lr", "seed", "j", "steps")}
            result.update(run=slot["dir"] + (f"-a{k}" if k else ""), attempt=k, init_seed=seed + k * 1000,
                          label_deranged=j is not None, n_train=5*b, blank_bias=9.6, copy_head=arm == "E",
                          source_sha256=None if arm == "R" else SOURCE, prior_loss=3.,
                          final_train_loss=4. if trained else None, trained=trained)
            if j is None:
                pct = 60 if mode == "tie" else {"R": 60, "E0": 40, "E": 80}[arm]
                if retry and k == 0:
                    pct = 70
            else:
                pct = 75 if arm == "E0" and j == 0 and k == 0 else 97

            def rows(control, rate):
                return tuple(Row(arm, b, seed, i, uid, n, rate*n//100, k, control, j)
                             for i, (uid, n) in enumerate(ROSTER))

            result["test_cer_final"] = pct / 100
            c1 = ()
            if j is None and pct <= 70:
                result["c1_shuffled_cer"] = 0.85
                c1 = rows("C1", 85)
            attempts.append(Attempt(result, rows("normal" if j is None else "C2", pct), c1))
    return attempts


def replay(attempts, *, roster=ROSTER, pin=None, module=controls):
    result = report(attempts, roster=roster, source_sha256=SOURCE, controls=module, rules=rules,
                    expected_sha256=evidence_digest(roster, attempts) if pin is None else pin)
    for key, cell in result["cells"].items():
        assert result["comparisons"][key]["raw_verdict"] == cell["raw"]
        assert result["comparisons"][key]["verdict"] == cell["verdict"]
    return result


def test_complete_snapshot_retries_conditional_draws_and_public_output():
    attempts = study()
    roster = list(ROSTER)
    # Preserve the pooled edit count while changing the mean of trial CERs.
    a, b, *tail = attempts[2].trials
    attempts[2] = attempts[2]._replace(trials=(a._replace(edits=0), b._replace(edits=120), *tail))

    def validate(*args, **kwargs):
        # Caller's mutable input must no longer be consulted after snapshot.
        attempts[0].result["sessions"].clear()
        attempts[1].result["test_cer_final"] = 0.9
        attempts.clear()
        roster.clear()
        return controls.validate_attempts(*args, **kwargs)

    out = replay(attempts, roster=roster, module=SimpleNamespace(validate_attempts=validate))
    assert out["status"] == "complete" and out["primary"] == "success"
    assert out["d_core"] is out["d_all"] is False
    assert out["counts"] == dict(attempts=123, retries=3, normals=45, c1_applicable=30,
                                 first_draws=45, extras=30, flagged=1)
    assert len(out["controls"]) == 9 and len(out["comparisons"]) == len(out["cells"]) == 6
    assert out["controls"]["E0_3"]["seeds"][60]["flagged_draws"] == [0]
    assert out["cells"]["E0_3"]["verdict"] == "invalid-win"
    assert out["comparisons"]["E0_3"]["raw_verdict"] == "WIN"
    assert out["comparisons"]["E0_3"]["verdict"] == "invalid-win"
    assert out["cells"]["E_12"]["verdict"] == "neg"
    assert out["comparisons"]["E0_12"]["d_seeds"] == [0.2] * 5
    assert out["controls"]["E_24"]["applicable"] == 0
    raw = json.dumps(out, allow_nan=False)
    for private in ("uid", "edits", "test_ref", "sessions", "910000", "session-emg/", "trial"):
        assert private not in raw


def test_changed_attempt_during_validation():
    def validate(mode, rows, **kwargs):
        retained = controls.validate_attempts(mode, rows, **kwargs)
        rows[0]["test_cer_final"] = 0.61
        return retained

    with pytest.raises(ValueError, match="changed attempt"):
        replay(study(), module=SimpleNamespace(validate_attempts=validate))


def test_complete_tie_and_unstable_normal():
    tied = replay(study("tie"))
    assert tied["coverage"] == "D" and tied["d_core"] is tied["d_all"] is True
    assert tied["primary"] == "not-supported"
    bad = replay(study("unstable"))
    assert bad["status"] == "unstable" and bad["cells"]["E0_12"]["verdict"] == "H"
    assert bad["cells"]["E_24"]["verdict"] == bad["cells"]["E0_24"]["verdict"] == "unstable"
    assert bad["comparisons"]["E0_24"]["raw_verdict"] == "WIN"
    assert bad["comparisons"]["E_24"]["raw_verdict"] == "NEG"
    assert not {"primary", "coverage", "d_core", "d_all"}.intersection(bad)


def test_flagged_transfer_withholds_primary_despite_raw_win():
    bad = replay(study("unstable_primary"))
    assert bad["status"] == "unstable"
    assert bad["comparisons"]["E0_12"]["raw_verdict"] == "WIN"
    assert bad["comparisons"]["E0_12"]["verdict"] == "unstable"
    assert bad["comparisons"]["E_12"]["verdict"] == "neg"
    assert not {"primary", "coverage", "d_core", "d_all"}.intersection(bad)


@pytest.mark.parametrize("control,change", [
    ("normal", dict(attempt=1)), ("normal", dict(arm="E")), ("normal", dict(seed=61)),
    ("normal", dict(budget=3)), ("normal", dict(index=False)), ("normal", dict(edits=-1)),
    ("C1", dict(uid=1)), ("C1", dict(ref=101)), ("C1", dict(control="normal")),
    ("C1", dict(attempt=1)), ("C2", dict(draw=False)), ("C2", dict(draw=1)),
    ("C2", dict(edits=True)), ("C2", dict(control="C1")),
])
def test_wrong_binding_even_if_repinned(control, change):
    attempts = study()
    i = next(i for i, a in enumerate(attempts) if a.trials[0].control == ("C2" if control == "C2" else "normal"))
    key = "c1" if control == "C1" else "trials"
    rows = getattr(attempts[i], key)
    attempts[i] = attempts[i]._replace(**{key: (rows[0]._replace(**change), *rows[1:])})
    with pytest.raises(ValueError):
        replay(attempts)


@pytest.mark.parametrize("issue", ["cap", "extra", "retry", "order", "c1", "foreign", "short", "stale",
                                   "c1_cer", "c2_cer", "normal_cer", "source", "duplicate", "missing_draw"])
def test_refuse_inconsistent_study(issue):
    attempts = study()
    pin = None
    roster = list(ROSTER)
    if issue == "cap":
        attempts.pop()
    elif issue == "extra":
        attempts.append(attempts[-1])
    elif issue == "retry":
        del attempts[1]
    elif issue == "order":
        attempts[2], attempts[3] = attempts[3], attempts[2]
    elif issue == "c1":
        attempts[1] = attempts[1]._replace(c1=())
    elif issue == "foreign":
        attempts[-1] = attempts[-1]._replace(c1=attempts[0].c1)
    elif issue == "short":
        attempts[1] = attempts[1]._replace(trials=attempts[1].trials[:-1])
    elif issue == "stale":
        pin = evidence_digest(roster, attempts)
        a, b, *rest = attempts[1].c1
        attempts[1] = attempts[1]._replace(c1=(a._replace(edits=a.edits+1), b._replace(edits=b.edits-1), *rest))
    elif issue == "c1_cer":
        attempts[1].result["c1_shuffled_cer"] = 0.84
    elif issue == "c2_cer":
        attempts[-1].result["test_cer_final"] = 0.95
    elif issue == "normal_cer":
        attempts[1].result["test_cer_final"] = 0.7000000000000001
    elif issue == "source":
        attempts[1].result["source_sha256"] = "b" * 64
    elif issue == "duplicate":
        roster[-1] = roster[0]
    elif issue == "missing_draw":
        attempts.pop(next(i for i, a in enumerate(attempts) if a.result["j"] == 2))
    with pytest.raises(ValueError):
        replay(attempts, roster=roster, pin=pin)
