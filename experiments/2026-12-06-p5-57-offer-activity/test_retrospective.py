"""Generated matrices only. No pretrained weights, participant files or live checkpoints."""

import importlib.util
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import numpy as np
import pytest


HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("retrospective", HERE / "retrospective.py")
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


class Guard:
    config_id = "fixture"

    def __init__(self, gated=False):
        from fidetype.trust import OfferGate, offer_gate_id

        self.offer_gates = [OfferGate("handwriting_letters", 3)] if gated else []
        self.offer_gate_id = offer_gate_id(self.offer_gates)
        self.guard_id = ("tcfg-39aac48688b8bd12+ogate-3f39cc94f648400e"
                         if not gated else "fixture-with-gate")
        self.audit_log = []
        self.calls = 0
        self.stop_at = None

    def decide(self, matrix):
        self.calls += 1
        if self.calls == self.stop_at:
            raise InterruptedError
        offer = matrix[0, 1] < 0 and (not self.offer_gates or matrix[0, 2] < 0)
        return SimpleNamespace(action="offer" if offer else "withhold", raw_action="OFFER" if offer else "ABSTAIN",
                               choices=("abc",) if offer else (), text=None, complete=None, n_words_committed=None)


def test_interrupted_comparison_matches_registered_evaluator(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(HERE))
    import demo

    rng = np.random.default_rng(911)
    matrices = [rng.normal(size=(9 + i % 3, 98)).astype(np.float32) for i in range(80)]
    sessions = [(3 * i) % 10 for i in range(80)]
    path = tmp_path / "generated.sqlite"
    db = runner.open_checkpoint(path, "software-A")
    before, after = Guard(), Guard(True)
    after.stop_at = 122
    with pytest.raises(InterruptedError):
        runner.compare(db, sessions, matrices, before, after)
    db.close()
    with pytest.raises(ValueError, match="different run"):
        runner.open_checkpoint(path, "software-B")
    db = runner.open_checkpoint(path, "software-A")
    before, after = Guard(), Guard(True)
    changed = matrices[0].copy()
    changed[0, 0] += 1
    with pytest.raises(ValueError, match="matrix content"):
        runner.score(db, "target", 0, changed, before, after)
    from fidetype.benchmark import hallucination

    original = hallucination.make_nontarget

    def replaced_generator(*args, **kwargs):
        track = original(*args, **kwargs)
        track.segments["rest"][0][0, 0] += 1
        return track

    with monkeypatch.context() as local:
        local.setattr(hallucination, "make_nontarget", replaced_generator)
        with pytest.raises(ValueError, match="matrix content"):
            runner.compare(db, sessions, matrices, before, after)
    assert before.calls == after.calls == 0
    got = runner.compare(db, sessions, matrices, before, after)
    assert before.calls == after.calls == 980 - 121
    assert runner.compare(db, sessions, matrices, before, after) == got
    assert before.calls == after.calls == 980 - 121
    db.close()
    expected = demo.evaluate_bank(Guard(), Guard(True), zip(sessions, matrices), scope="exposed target bank")
    assert {k: v for k, v in got.items() if k != "eligibility_commit"} == expected


def test_runtime_imports_registered_package_in_fresh_process(tmp_path):
    # A different fidetype installation takes precedence on sys.path before
    # bootstrap. It must never supply a guard, generator or readout.
    (tmp_path / "fidetype.py").write_text("raise AssertionError('wrong implementation')\n")
    directory = tmp_path / "frozen"
    code = """
import sys
from pathlib import Path
sys.path[:0] = sys.argv[1:3]
import retrospective as runner
directory = Path(sys.argv[3])
archive = runner.frozen_runtime(directory)
from fidetype.benchmark import hallucination
from fidetype.pretrained import lmreadout
from fidetype.trust import dropin
import demo
assert len(archive) == 64
assert all(Path(m.__file__).is_relative_to(directory) for m in (hallucination, lmreadout, dropin, demo))
"""
    subprocess.run([sys.executable, "-B", "-I", "-c", code, str(tmp_path), str(HERE), str(directory)], check=True)


def test_unpublished_evaluator_stops_before_opening_inputs(monkeypatch):
    monkeypatch.setattr(runner, "git_bytes", lambda *args: b"different published evaluator")
    with pytest.raises(ValueError, match="published version"):
        runner.published_runner()
