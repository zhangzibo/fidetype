"""Synthetic roster, paired-count boundary and v2 proposal integration tests."""

import numpy as np
import pytest

torch = pytest.importorskip("torch")
from gate_v2 import PairedCounts, ReplayGate
from update_v2 import Proposal, propose


def roster():
    sizes = {17: 130, 19: 56, 20: 11, 22: 193, 23: 179, 25: 96, 26: 179}
    return {s: [{"id": f"{s}/{i}", "si": s, "idx": i, "phase": phase}
                for i, phase in enumerate("A" * 24 + "B" * 45 + "C" * n)] for s, n in sizes.items()}


def test_split_and_fixed_bank():
    streams = roster()
    gate = ReplayGate(streams)
    assert gate.bank == tuple(f"17/{i}" for i in range(69, 117))
    seen = set(gate.bank)
    totals = [0, 0, 0]
    for s, rows in streams.items():
        roles = gate.roles(s)
        assert roles.local_check == tuple(r["id"] for r in rows[:24])
        start = 117 if s == 17 else 69
        assert roles.training == tuple(r["id"] for r in rows[start::2])
        assert roles.evaluation == tuple(r["id"] for r in rows[start+1::2])
        for i, group in enumerate((roles.local_check, roles.training, roles.evaluation)):
            assert seen.isdisjoint(group)
            seen.update(group)
            totals[i] += len(group)
    assert totals == [168, 400, 396]


@pytest.mark.parametrize("fault", ["excluded_session", "missing", "wrong_phase", "future_session",
                                   "duplicate_across_roles", "out_of_order"])
def test_reject_unusable_roster(fault):
    rows = roster()
    if fault == "excluded_session":
        rows[27] = rows.pop(26)
    elif fault == "missing":
        rows[20].pop()
    elif fault == "wrong_phase":
        rows[17][68]["phase"] = "C"
    elif fault == "future_session":
        rows[17][69]["si"] = 26
    elif fault == "duplicate_across_roles":
        rows[26][-1]["id"] = rows[17][70]["id"]
    else:
        rows[17][70], rows[17][71] = rows[17][71], rows[17][70]
    with pytest.raises(ValueError):
        ReplayGate(rows)


@pytest.mark.parametrize(("n_double", "expected"), [(27, "refused"), (28, "accepted")])
def test_pooled_counts_and_exact_margin(n_double, expected):
    gate = ReplayGate(roster())
    local = gate.roles(19).local_check
    w = torch.eye(3)
    b = torch.zeros(3)
    changed = w.clone()
    changed[1, 2] = 2
    proposal = Proposal((changed, b), None, 1, 0, 0.7)
    loaded = []

    def load(key):
        loaded.append(key)
        if key in gate.bank[:n_double]:
            return w[[1, 0, 1]], [1, 1]
        token = 2 if key == local[0] else 1
        return w[[token]], [token]

    result = gate.decide(19, (w, b), proposal, load)
    assert loaded == list(local + gate.bank)
    assert result.local == PairedCounts(0, 1, 24)
    assert result.bank == PairedCounts(0, 0, 48 + n_double)
    assert result.status == expected
    assert result.gated_error_delta(-4) == (-4 if expected == "accepted" else 0)
    assert result.gated_error_delta(None) is None


def test_kernel_proposal_and_broken_cell():
    gate = ReplayGate(roster())
    w, b = torch.eye(3), torch.zeros(3)
    h, ph = w[[1, 0, 1]], np.array([1, 1])
    training, checks = [], []

    def record(keys):
        def load(key):
            keys.append(key)
            return h, ph
        return load

    valid, decision = gate.propose_and_decide(20, 11, 0, (w, b), record(training), record(checks))
    assert valid.steps_completed == 6 and decision.status == "accepted"
    assert training == list(gate.roles(20).training)
    assert checks == list(gate.roles(20).local_check + gate.bank)
    broken = propose(w, b, [(h, ph), (h * float("nan"), ph)], (11, 19, 0))
    assert broken.steps_completed == 1
    result = gate.decide(19, (w, b), broken, lambda key: pytest.fail("read check data for invalid proposal"))
    assert result.status == "invalid" and result.reason == "features"
    assert result.local is result.bank is None
    assert result.gated_error_delta(-5) is result.gated_error_delta(5) is None


def test_invalid_bank_score_discards_partial_counts():
    gate = ReplayGate(roster())
    w, b = torch.eye(3), torch.zeros(3)
    proposal = Proposal((w, b), None, 1, 0, 1.0)
    result = gate.decide(17, (w, b), proposal,
                         lambda k: (w * float("nan") if k == gate.bank[-1] else w, [1]))
    assert result.status == "invalid" and result.reason == "check_features"
    assert result.local is result.bank is result.gated_error_delta(0) is None
