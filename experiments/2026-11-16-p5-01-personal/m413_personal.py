"""In-memory, single-participant M4-13 guard replay. See m413-personal.md."""

from collections import deque
from dataclasses import dataclass
import re

import numpy as np

from fidetype.adapters.b2t25 import SYMBOL_VOCAB
from fidetype.trust.adaptive import GuardedUpdateLoop
from fidetype.trust.personal import PersonalTrust
from fidetype.utils.binomial import clopper_pearson


PHONE_SYMBOLS = frozenset(SYMBOL_VOCAB[1:])  # includes the space for SIL


@dataclass(frozen=True)
class Partition:
    """Columns from load_part(..., with_keys=True), plus source metadata."""

    participant: str
    checkpoint_sha256: str
    matrices: tuple
    words: tuple
    phones: tuple
    keys: tuple


def _validate(part, split, roster, ranks, checkpoint):
    if part.participant != "T15" or part.checkpoint_sha256 != checkpoint:
        raise ValueError("participant or checkpoint mismatch")
    n = len(roster)
    if (not n or tuple(part.keys) != tuple(roster)
            or any(len(column) != n for column in (part.matrices, part.words, part.phones))):
        raise ValueError("incomplete or mispaired partition")
    previous = (-1, -1)
    sessions = []
    for key, matrix, words, phones in zip(part.keys, part.matrices, part.words, part.phones):
        fields = key.split("|")
        if (len(fields) != 4 or fields[0] not in ranks or fields[1] != split
                or not re.fullmatch(r"0|[1-9][0-9]*", fields[2]) or fields[3] != "L0"):
            raise ValueError("invalid M4-13 trial key")
        order = (ranks[fields[0]], int(fields[2]))
        if order <= previous:
            raise ValueError("duplicate or out-of-order trial")
        previous = order
        sessions.append(order[0])
        if (not isinstance(matrix, np.ndarray) or matrix.dtype != np.float32 or matrix.ndim != 2
                or matrix.shape[1] != len(SYMBOL_VOCAB) or not len(matrix)
                or np.isnan(matrix).any() or np.isposinf(matrix).any()
                or not np.isfinite(matrix).any(axis=1).all()):
            raise ValueError("invalid phoneme log-probability matrix")
        if not isinstance(words, str) or not words.strip():
            raise ValueError("missing paired reference")
        if (not isinstance(phones, str) or not phones or phones != " ".join(phones.split())
                or not PHONE_SYMBOLS.issuperset(phones)):
            raise ValueError("invalid phoneme-symbol reference")
    return sessions


@dataclass
class Counts:
    items: int = 0
    commits: int = 0
    wrong: int = 0
    offers: int = 0
    withholds: int = 0

    def observe(self, decision, truth):
        if decision.action == "commit":
            self.commits += 1
            self.wrong += " ".join(decision.text.lower().split()) != " ".join(truth.lower().split())
        elif decision.action == "offer":
            self.offers += 1
        elif decision.action == "withhold":
            self.withholds += 1
        else:
            raise ValueError("unexpected guard action")
        self.items += 1

    def report(self):
        return {**vars(self), "wrong_commit_rate": self.wrong / self.items,
                "cp95": clopper_pearson(self.wrong, self.items),
                "precision": (self.commits - self.wrong) / self.commits if self.commits else None,
                "coverage": self.commits / self.items}


def replay(select, held, *, session_order, select_keys, held_keys, checkpoint_sha256,
           decode_fn, initial_count, n_recal, seed, arm):
    """Fit/adapt on select, then score a fixed guard on eval. Return counts only."""
    if not callable(decode_fn):
        raise ValueError("a callable M4-13 word decoder is required")
    if arm not in ("static", "drift", "drift_guard_risk"):
        raise ValueError("unknown replay arm")
    if not re.fullmatch("[0-9a-f]{64}", checkpoint_sha256):
        raise ValueError("expected the admitted checkpoint digest")
    ranks = {session: i for i, session in enumerate(session_order)}
    if not ranks or len(ranks) != len(session_order):
        raise ValueError("invalid session roster")
    days = _validate(select, "val_select", select_keys, ranks, checkpoint_sha256)
    held_days = _validate(held, "val_eval", held_keys, ranks, checkpoint_sha256)
    if not 20 <= initial_count < len(days) or n_recal < 20:
        raise ValueError("reserve a valid SDK fit prefix and a later calibration stream")
    extra_test = arm == "drift_guard_risk"
    settings = dict(vocab=list(SYMBOL_VOCAB), blank=0, input_scale="log_probs", frame_period=0.08,
                    decode_fn=decode_fn, decoder_name="m4-13-long0", decoder_version=checkpoint_sha256,
                    modality="intracortical", audit_text=False, seed=seed,
                    stream_texts=select.phones[:initial_count])
    controller = PersonalTrust.from_calibration(
        "T15", select.matrices[:initial_count], select.words[:initial_count],
        alpha=0.05, delta=0.1, calibrate_kwargs=settings, seed=seed,
        loop=GuardedUpdateLoop(alpha=0.05, delta=0.1, n_check=48),
        n_recal=n_recal, max_buffer=n_recal + 48,
        guard_risk_test=extra_test, level_scores=0.0025 if extra_test else 0.005,
        level_guard_risk=0.0025, level_risk=0.005,
    )
    # The public updater refits the decoder using a new block. Its frame
    # temperature needs the phone references for that exact fit, not the prefix.
    phone_history = deque(maxlen=controller.labels_needed)
    adaptive = arm != "static"
    calibration_counts = Counts()
    accepted = rejected = tightened_items = 0
    proposals = []
    alarms = []
    for i in range(initial_count, len(days)):
        matrix, truth = select.matrices[i], select.words[i]
        tightened_items += controller.tightened
        history_start = len(controller.profile.history)
        decision = controller.decide(matrix) if adaptive else controller.guard.decide(matrix)
        calibration_counts.observe(decision, truth)
        if adaptive:
            controller.feedback(decision, truth)
            for event in controller.profile.history[history_start:]:
                if event["event"] == "drift_alarm":
                    alarms.append({"select_position": i, "session_rank": days[i], "test": event["test"]})
            phone_history.append(select.phones[i])
            if controller.proposal_reason is not None and controller.n_labels >= controller.labels_needed:
                controller.calibrate_kwargs["stream_texts"] = list(phone_history)[:n_recal]
                outcome = controller.maybe_recalibrate(session=days[i])
                proposals.append({"after_select_position": i, "session_rank": days[i], "accepted": outcome.accepted})
                if outcome.accepted:
                    accepted += 1
                else:
                    rejected += 1

    total = Counts()
    daily = {}
    for matrix, truth, day in zip(held.matrices, held.words, held_days):
        decision = controller.guard.decide(matrix)
        total.observe(decision, truth)
        daily.setdefault(day, Counts()).observe(decision, truth)
    return {"participant": "T15", "arm": arm, "initial_fit_items": initial_count,
            "selection_replay": calibration_counts.report(), "accepted": accepted, "rejected": rejected,
            "proposals": proposals, "alarms": alarms, "tightened_selection_items": tightened_items,
            "recal_fit_labels_spent": n_recal * (accepted + rejected),
            "check_labels_spent": 48 * (accepted + rejected), "held": total.report(),
            "held_by_session_rank": {day: counts.report() for day, counts in daily.items()},
            "held_days_above_alpha": sum(counts.wrong / counts.items > 0.05 for counts in daily.values())}
