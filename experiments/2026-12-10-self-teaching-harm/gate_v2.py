"""V2 replay roles and paired output-layer PER gate. No file or study entry point."""

from dataclasses import dataclass
from math import isfinite
from typing import Literal

import numpy as np
import torch

from fidetype.eval.metrics import edit_distance
from fidetype.pretrained.lmreadout import greedy_tokens
from update_v2 import Proposal, propose


# Phase-C sizes from the draft's frozen F-U1-s2 roster.
PHASE_C = {17: 130, 19: 56, 20: 11, 22: 193, 23: 179, 25: 96, 26: 179}


@dataclass(frozen=True)
class SessionRoles:
    local_check: tuple[str, ...]
    training: tuple[str, ...]
    evaluation: tuple[str, ...]


@dataclass(frozen=True)
class PairedCounts:
    incumbent_errors: int
    challenger_errors: int
    phones: int

    @property
    def delta_per(self):
        return (self.challenger_errors - self.incumbent_errors) / self.phones


@dataclass(frozen=True)
class GateResult:
    status: Literal["accepted", "refused", "invalid"]
    reason: str
    local: PairedCounts | None = None
    bank: PairedCounts | None = None

    def gated_error_delta(self, observed_delta: int | None) -> int | None:
        """Propagate missing evidence. Only a valid, evaluated refusal has zero deployed change."""
        if self.status == "invalid" or observed_delta is None:
            return None
        return observed_delta if self.status == "accepted" else 0


class ReplayGate:
    def __init__(self, rows_by_session):
        """Accept only the seven session streams, in frozen idx order, using si/idx/phase/id metadata."""
        if set(rows_by_session) != set(PHASE_C):
            raise ValueError("unexpected replay session roster")
        self._sessions = {}
        seen = set()
        for session, n_c in PHASE_C.items():
            ids = []
            for idx, row in enumerate(rows_by_session[session]):
                phase = "A" if idx < 24 else "B" if idx < 69 else "C"
                if row["si"] != session or row["idx"] != idx or row["phase"] != phase:
                    raise ValueError("session, phase or replay order mismatch")
                key = row["id"]
                if not isinstance(key, str) or not key or key in seen:
                    raise ValueError("missing or duplicate replay ID")
                seen.add(key)
                ids.append(key)
            if len(ids) != 69 + n_c:
                raise ValueError("incomplete or oversized session")
            phase_c = ids[69:]
            if session == 17:
                self._bank = tuple(phase_c[:48])
                phase_c = phase_c[48:]
            self._sessions[session] = SessionRoles(tuple(ids[:24]), tuple(phase_c[::2]), tuple(phase_c[1::2]))

    @property
    def bank(self):
        return self._bank

    def roles(self, session):
        return self._sessions[session]

    def propose_and_decide(self, session, replicate, arm_index, incumbent, load_training, load_check):
        """Fit once using this cell's training IDs and already assigned pseudo-labels.

        The caller constructs CL/PZ labels from this training pool only. Return the same
        proposal for the later ungated comparison; evaluation items never enter this path.
        """
        trials = (load_training(key) for key in self.roles(session).training)
        proposal = propose(*incumbent, trials, (replicate, session, arm_index))
        return proposal, self.decide(session, incumbent, proposal, load_check)

    @torch.no_grad()
    def decide(self, session, incumbent, proposal: Proposal, load_check):
        """load_check(id) returns (frozen hidden features, reference phones) for one allowed check ID."""
        local = self.roles(session).local_check
        if proposal.failure is not None or proposal.candidate is None:
            return GateResult("invalid", proposal.failure or "missing_candidate")
        if proposal.steps_completed < 1 or proposal.mean_loss is None or not isfinite(proposal.mean_loss):
            return GateResult("invalid", "invalid_fit")
        w0, b0 = incumbent
        if w0.ndim != 2 or b0.shape != (w0.shape[0],):
            raise ValueError("incompatible incumbent output layer")
        layers = (incumbent, proposal.candidate)
        for weight, bias in layers:
            if weight.device.type != "cpu" or bias.device.type != "cpu":
                raise ValueError("CPU output layers required")
            if weight.shape != w0.shape or bias.shape != b0.shape:
                raise ValueError("incompatible output layers")
            if not torch.isfinite(weight).all() or not torch.isfinite(bias).all():
                return GateResult("invalid", "check_parameters")
        totals = []
        for keys in (local, self.bank):
            errors = [0, 0]
            phones = 0
            for key in keys:
                features, reference = load_check(key)
                ref = np.asarray(reference)
                if (ref.ndim != 1 or not ref.size or ref.dtype.kind not in "iu"
                        or np.any(ref <= 0) or np.any(ref >= w0.shape[0])):
                    raise ValueError("invalid reference phones")
                if features.device.type != "cpu" or features.ndim != 2 or not features.shape[0]:
                    raise ValueError("expected nonempty time by feature CPU tensor")
                if not torch.isfinite(features).all():
                    return GateResult("invalid", "check_features")
                for i, (weight, bias) in enumerate(layers):
                    logits = features @ weight.T + bias
                    if not torch.isfinite(logits).all():
                        return GateResult("invalid", "check_logits")
                    errors[i] += edit_distance(ref.tolist(), greedy_tokens(logits.numpy()))
                phones += int(ref.size)
            totals.append(PairedCounts(*errors, phones))
        # Integer comparison keeps equality at the 0.01 margin exact.
        added = sum(t.challenger_errors - t.incumbent_errors for t in totals)
        accepted = 100 * added <= sum(t.phones for t in totals)
        return GateResult("accepted" if accepted else "refused", "per_margin", *totals)
