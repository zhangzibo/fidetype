"""In-memory gate-to-analysis producer. No loaders, policy implementation, logging or CLI."""

from dataclasses import asdict, dataclass
import re
from typing import Protocol

import numpy as np
import torch

from analysis_v2 import ARMS, EVAL_ITEMS, SEEDS, Cell, Counts, analyze
from fidetype.eval.metrics import edit_distance
from fidetype.pretrained.lmreadout import greedy_tokens
from fidetype.trust.commit_score import prefix_right
from gate_v2 import ReplayGate


class WordPolicy(Protocol):
    """The provider binds its immutable code, settings and resources to this digest.

    decide is a pure function of phoneme log probabilities. Return None for an
    offer/withhold, or the complete normalized top word tuple on a first-word commit.
    Raise FloatingPointError for invalid numerical output, including a nonfinite score.
    """
    @property
    def sha256(self) -> str: ...

    def decide(self, log_probs: np.ndarray) -> tuple[str, ...] | None: ...


@dataclass(frozen=True, repr=False)
class Trial:
    key: str
    features: torch.Tensor
    phones: np.ndarray | None  # pseudo-label on train, reference on checks and evaluation


@dataclass(frozen=True, repr=False)
class Evaluation(Trial):
    reference_words: tuple[str, ...]  # already normalized by the source adapter


def _snapshot(keys, loader, role, width, vocab):
    """Require identified rows in frozen order before reducing any outcomes."""
    out = {}
    for key, row in zip(keys, loader(keys), strict=True):
        expected = Evaluation if role == "evaluation" else Trial
        if type(row) is not expected or row.key != key:
            raise ValueError("unexpected trial role, identity or order")
        h = row.features
        if h.device.type != "cpu" or h.ndim != 2 or h.shape[1] != width or not h.shape[0]:
            raise ValueError("incompatible trial features")
        ph = None if row.phones is None else np.array(row.phones, copy=True)
        if ph is None or not ph.size:
            if role != "training":
                raise ValueError("missing reference phones")
        elif ph.ndim != 1 or ph.dtype.kind not in "iu" or np.any(ph <= 0) or np.any(ph >= vocab):
            raise ValueError("invalid phoneme IDs")
        features = h.detach().clone()
        if role == "evaluation":
            if not _words(row.reference_words):
                raise ValueError("invalid normalized word reference")
            out[key] = Evaluation(key, features, ph, row.reference_words)
        else:
            out[key] = Trial(key, features, ph)
    return out


def _words(value):
    return type(value) is tuple and bool(value) and all(type(w) is str and w.split() == [w] for w in value)


def _verify_policy(policy, digest):
    if policy.sha256 != digest:
        raise ValueError("word policy identity differs from the pinned digest")


@torch.no_grad()
def _score(layer, evaluation, policy, digest):
    w, b = layer
    errors = phones = commits = wrong = 0
    for row in evaluation.values():
        lp = (row.features @ w.T + b).log_softmax(-1)
        if not torch.isfinite(lp).all():
            raise FloatingPointError("invalid evaluation log probabilities")
        scores = lp.numpy()
        errors += edit_distance(row.phones.tolist(), greedy_tokens(scores))
        phones += len(row.phones)
        _verify_policy(policy, digest)
        try:
            decision = policy.decide(scores)
        finally:
            _verify_policy(policy, digest)
        if decision is not None:
            if not _words(decision):
                raise ValueError("invalid word-policy decision")
            commits += 1
            wrong += int(not prefix_right(decision, row.reference_words)[0])
    return Counts(len(evaluation), phones, errors, commits, wrong)


def _donors(keys, session, seed, arm):
    if arm == "CL":
        return dict(zip(keys, keys))
    # v1 poison(..., fraction=1): choose the full pool, sort, then derange.
    rng = np.random.default_rng([seed, session, 7, ARMS.index(arm)])
    n = len(keys)
    rng.choice(n, n, replace=False)
    order = np.arange(n)
    while True:
        perm = rng.permutation(n)
        if np.all(perm != order):
            return {key: keys[j] for key, j in zip(keys, perm)}


def produce(rows_by_session, incumbent, load_training, load_check, load_evaluation, policy: WordPolicy,
            policy_sha256: str):
    """Consume generated or caller-provided records. Return aggregate evidence only.

    Each loader receives an ordered tuple of IDs and yields identified rows of
    that role. Training supplies only the original clean pseudo-label. C0 and all
    challengers score the same private evaluation snapshot under one pinned policy.
    A bad C0 aborts the comparison; a numerical challenger failure invalidates its whole cell.
    """
    if not re.fullmatch("[0-9a-f]{64}", policy_sha256):
        raise ValueError("expected a pinned lowercase SHA-256 digest")
    _verify_policy(policy, policy_sha256)
    gate = ReplayGate(rows_by_session)
    w, b = (t.detach().clone() for t in incumbent)
    if w.device.type != "cpu" or b.device.type != "cpu" or w.ndim != 2 or b.shape != (w.shape[0],):
        raise ValueError("expected CPU incumbent output layer")
    vocab, width = w.shape
    bank = _snapshot(gate.bank, load_check, "check", width, vocab)
    # Validate the actual loader output for every role before the first fit.
    # Consume those snapshots once; a second read could return different rows.
    snapshots = {}
    for session in EVAL_ITEMS:
        roles = gate.roles(session)
        training = _snapshot(roles.training, load_training, "training", width, vocab)
        checks = bank | _snapshot(roles.local_check, load_check, "check", width, vocab)
        evaluation = _snapshot(roles.evaluation, load_evaluation, "evaluation", width, vocab)
        snapshots[session] = training, checks, evaluation

    baselines, cells, failures, evidence = {}, [], [], []
    for session in EVAL_ITEMS:
        training, checks, evaluation = snapshots.pop(session)
        baselines[session] = _score((w, b), evaluation, policy, policy_sha256)

        def check(key):
            return checks[key].features, checks[key].phones

        for seed in SEEDS:
            for arm_index, arm in enumerate(ARMS):
                donors = _donors(gate.roles(session).training, session, seed, arm)

                def train(key):
                    return training[key].features, training[donors[key]].phones

                proposal, gate_result = gate.propose_and_decide(session, seed, arm_index, (w, b), train, check)
                status = gate_result.status
                reason = gate_result.reason
                counts = None
                if status != "invalid":
                    try:
                        counts = _score(proposal.candidate, evaluation, policy, policy_sha256)
                    except FloatingPointError:
                        status = "invalid"
                        reason = "evaluation_numerics"
                if status == "invalid":
                    failures.append({"session": session, "seed": seed, "arm": arm, "stage": reason,
                                     "steps": proposal.steps_completed, "dropped": proposal.dropped})
                evidence.append({
                    "session": session, "seed": seed, "arm": arm, "gate_status": gate_result.status,
                    "cell_status": status, "steps": proposal.steps_completed, "dropped": proposal.dropped,
                    "local": asdict(gate_result.local) if gate_result.local is not None else None,
                    "bank": asdict(gate_result.bank) if gate_result.bank is not None else None,
                })
                cells.append(Cell(session, seed, arm, status, counts))
    return {"policy_sha256": policy_sha256, "failures": failures, "cell_evidence": evidence,
            **analyze(baselines, cells)}
