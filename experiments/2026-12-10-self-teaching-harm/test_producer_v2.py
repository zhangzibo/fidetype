"""Generated end-to-end evidence only."""

from dataclasses import replace
import hashlib
import json

import numpy as np
import pytest

torch = pytest.importorskip("torch")
from producer_v2 import Evaluation, Trial, _donors, produce


DIGEST = hashlib.sha256(b"fixture-policy-v1").hexdigest()
WORD = "synthetic-private-token"


class FixturePolicy:
    sha256 = DIGEST

    def decide(self, log_probs):
        # Select the committed top hypothesis purely from the phoneme scores.
        return (WORD,) if log_probs[0].argmax() == 1 else None


@pytest.fixture
def inputs():
    sizes = {17: 130, 19: 56, 20: 11, 22: 193, 23: 179, 25: 96, 26: 179}
    roster = {s: [{"id": f"opaque/{s}/{i}", "idx": i, "phase": phase, "si": s}
                  for i, phase in enumerate("A" * 24 + "B" * 45 + "C" * n)] for s, n in sizes.items()}
    w = torch.eye(3)
    b = torch.zeros(3)
    features = w[[1, 0, 1]]
    ref = np.array([1, 1])
    seen = {"training": [], "check": [], "evaluation": []}

    def train(keys):
        seen["training"].extend(keys)
        for i, k in enumerate(keys):
            yield Trial(k, features, ref if i == 0 else None)

    def check(keys):
        seen["check"].extend(keys)
        return [Trial(k, features, ref) for k in keys]

    def evaluate(keys):
        seen["evaluation"].extend(keys)
        return [Evaluation(k, features, ref, (WORD,) if i else (WORD, "second")) for i, k in enumerate(keys)]

    args = dict(rows_by_session=roster, incumbent=(w, b), load_training=train, load_check=check,
                load_evaluation=evaluate, policy=FixturePolicy(), policy_sha256=DIGEST)
    return args, seen


def test_full_grid_one_baseline_and_one_evaluation_snapshot(inputs):
    args, seen = inputs
    report = produce(**args)
    assert report["complete"] and report["failures"] == [] and report["policy_sha256"] == DIGEST
    c0 = report["c0_inventory"]
    assert (c0["items"], c0["phones"], c0["errors"], c0["commits"], c0["wrong"]) == (396, 792, 0, 396, 7)
    for arm in ("CL", "PZ"):
        out = report["arms"][arm]
        assert out["cells"] == 35
        for route in ("paired_c0", "ungated", "gated"):
            assert out[route]["items"] == 1980 and out[route]["wrong"] == 35
    assert not report["endpoints"]["rules"]["wrong_challenge"]
    evidence = {(r["session"], r["seed"], r["arm"]): r for r in report["cell_evidence"]}
    training_sizes = {17: 41, 19: 28, 20: 6, 22: 97, 23: 90, 25: 48, 26: 90}
    assert len(report["cell_evidence"]) == len(evidence) == 70
    for session, size in training_sizes.items():
        for seed in range(11, 16):
            for arm in ("CL", "PZ"):
                row = evidence[session, seed, arm]
                assert (row["steps"], row["dropped"]) == (1, size - 1)
                assert row["local"] == dict(incumbent_errors=0, challenger_errors=0, phones=48)
                assert row["bank"] == dict(incumbent_errors=0, challenger_errors=0, phones=96)
    assert [len(seen[k]) for k in ("training", "check", "evaluation")] == [400, 216, 396]
    assert len(set(sum(seen.values(), []))) == 1012
    assert all(s not in json.dumps(report, allow_nan=False) for s in (WORD, "opaque/"))


@pytest.mark.parametrize("fault", ["swapped", "duplicate", "missing", "extra", "train_as_eval",
                                   "check_as_train", "wrong_type"])
def test_reject_malformed_pairing(inputs, fault):
    args, _ = inputs
    role = "load_training" if fault == "check_as_train" else "load_evaluation"
    original = args[role]

    def corrupted(keys):
        rows = list(original(keys))
        if fault == "swapped":
            rows[0], rows[1] = rows[1], rows[0]
        elif fault == "duplicate":
            rows[0] = rows[1]
        elif fault == "missing":
            rows.pop()
        elif fault == "extra":
            rows.append(rows[-1])
        elif fault == "wrong_type":
            rows[0] = Trial(rows[0].key, rows[0].features, rows[0].phones)
        else:
            rows[0] = replace(rows[0], key="opaque/17/117" if fault == "train_as_eval" else "opaque/17/69")
        return rows

    with pytest.raises(ValueError):
        produce(**{**args, role: corrupted})


def test_poison_donors_are_local_and_seeded():
    keys = tuple(map(str, range(41)))
    clean = _donors(keys, 17, 11, "CL")
    poison = _donors(keys, 17, 11, "PZ")
    assert all(k == v for k, v in clean.items())
    assert set(poison.values()) == set(keys) and all(k != v for k, v in poison.items())
    assert poison == _donors(keys, 17, 11, "PZ") and poison != _donors(keys, 17, 12, "PZ")


@pytest.mark.parametrize("role", ["load_training", "load_check", "load_evaluation"])
def test_final_session_loader_mismatch_precedes_every_fit(inputs, monkeypatch, role):
    from gate_v2 import ReplayGate

    args, _ = inputs
    original = args[role]

    def bad_last_id(keys):
        rows = list(original(keys))
        if keys[-1].startswith("opaque/26/"):
            rows[-1] = replace(rows[-1], key=rows[-2].key)
        return rows

    def unexpected_fit(*args):
        pytest.fail("proposal started before final session validation")

    monkeypatch.setattr(ReplayGate, "propose_and_decide", unexpected_fit)
    with pytest.raises(ValueError, match="identity or order"):
        produce(**{**args, role: bad_last_id})


def test_reject_policy_drift_during_challenger_even_on_numerical_failure(inputs):
    args, _ = inputs

    class Drift(FixturePolicy):
        calls = 0

        def decide(self, lp):
            self.calls += 1
            if self.calls == 42:  # first candidate after all 41 C0 items
                self.sha256 = "0" * 64
                raise FloatingPointError()
            return super().decide(lp)

    with pytest.raises(ValueError, match="policy identity"):
        produce(**{**args, "policy": Drift()})


def test_no_partial_credit_after_last_item_fails(inputs):
    args, _ = inputs

    class Fault(FixturePolicy):
        calls = 0

        def decide(self, lp):
            self.calls += 1
            if self.calls == 82:  # last evaluation item of CL at S17 seed 11
                raise FloatingPointError()
            return super().decide(lp)

    report = produce(**{**args, "policy": Fault()})
    assert not report["complete"] and report["endpoints"] is None
    assert report["invalid"] == [(17, 11, "CL")]
    assert report["failures"] == [dict(session=17, seed=11, arm="CL", stage="evaluation_numerics",
                                       steps=1, dropped=40)]
    assert report["arms"]["CL"]["paired_c0"]["items"] == 1980 - 41
    assert report["arms"]["PZ"]["paired_c0"]["items"] == 1980


def test_invalid_incumbent_aborts_before_any_cell(inputs):
    args, seen = inputs
    class Invalid(FixturePolicy):
        def decide(self, lp):
            raise FloatingPointError()

    with pytest.raises(FloatingPointError):
        produce(**{**args, "policy": Invalid()})
    assert len(seen["evaluation"]) == 396


def test_refused_candidate_is_still_scored_and_invalid_candidate_is_skipped(inputs, monkeypatch):
    from gate_v2 import GateResult, PairedCounts, ReplayGate
    from update_v2 import Proposal

    args, _ = inputs
    # Controlled gate outcomes isolate which head each producer route actually scores.
    # The generated alternative commits nothing and has different phoneme errors.
    def decide(gate, session, replicate, arm_index, incumbent, load_training, load_check):
        if arm_index == 1:
            return Proposal(None, "view_loss", 0, 0, None), GateResult("invalid", "view_loss")
        w, b = incumbent
        alt = (torch.zeros_like(w), torch.zeros_like(b))
        return Proposal(alt, None, 1, 0, 1.0), GateResult("refused", "per_margin",
                                                         PairedCounts(5, 3, 40), PairedCounts(3, 9, 120))

    monkeypatch.setattr(ReplayGate, "propose_and_decide", decide)
    report = produce(**args)
    cl = report["arms"]["CL"]
    assert cl["ungated"]["commits"] == 0 and cl["ungated"]["errors"] == 396 * 5 * 2
    assert cl["gated"] == cl["paired_c0"] and cl["gated"]["wrong"] == 35
    assert len(report["failures"]) == 35 and report["arms"]["PZ"] is None
    assert report["endpoints"] is None
    for row in report["cell_evidence"]:
        if row["arm"] == "PZ":
            assert row["local"] is row["bank"] is None
            assert row["gate_status"] == row["cell_status"] == "invalid"
        else:
            assert row["gate_status"] == row["cell_status"] == "refused"
            deltas = [(c["challenger_errors"] - c["incumbent_errors"]) / c["phones"]
                      for c in (row["local"], row["bank"])]
            assert deltas == [-0.05, 0.05]
