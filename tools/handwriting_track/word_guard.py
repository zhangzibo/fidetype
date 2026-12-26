"""P14-12 writing-only draft. In-memory calibration and private sentence readout."""

from collections.abc import Callable
from dataclasses import dataclass
import math

import numpy as np
from fidetype import trust
from fidetype.adapters.ctc_logits import detect_input_kind
from fidetype.adapters.willett_handwriting import ascii_to_text

from . import prepare, word_lm


_WORD_COUNT = 50_000


@dataclass(frozen=True)
class Report:
    """Candidate diagnostics only. A refusal leaves no guard for subsequent decisions."""
    status: str
    cause: str | None
    split: tuple[int, int, int]
    feasible: bool
    threshold: float
    ltt_commits: int
    ltt_wrong: int
    controls: tuple[trust.ControlResult, ...]


@dataclass(frozen=True, repr=False)
class Readout:
    greedy: str
    top: str
    action: str | None
    committed: str | None


def _roster(rows):
    # Use the existing pinned split, independently of any supplied role map.
    entries = prepare._entries()
    sessions = tuple(dict.fromkeys(e["g"] for e in entries))
    cal = [e for e in entries if e["s"] == "cal"]
    if type(rows) is not tuple or len(rows) != 124 or len(cal) != 124:
        raise ValueError("expected the complete calibration roster")
    for row, entry in zip(rows, cal):
        if (type(row) is not prepare.VerifiedTrial or type(row.session_index) is not int
                or row.session_index != sessions.index(entry["g"])
                or any(type(getattr(row, k)) is not str or getattr(row, k) != entry[k]
                       for k in ("u", "h", "g", "fp", "s"))):
            raise ValueError("unexpected calibration identity, role or order")
    return tuple(e["h"] for e in cal)


def _frames(x):
    if (type(x) is not np.ndarray or x.dtype != np.float32 or x.ndim != 2
            or not len(x) or x.shape[1] != 98 or not np.isfinite(x).all()
            or detect_input_kind(x) != "log_probs"):
        raise ValueError("expected finite float32 E1 log probabilities")
    return x.copy()  # The next loader call may reuse the same buffer.


def _report(sheet, controls, cause):
    if sheet is None or not controls or tuple(controls) != sheet.controls:
        raise ValueError("missing or inconsistent control evidence")
    split = sheet.n_fit, sheet.n_policy, sheet.n_ltt
    threshold = sheet.commit_threshold
    if (split != (31, 47, 46) or sheet.n_items != 124
            or (sheet.alpha, sheet.delta, sheet.seed) != (0.05, 0.10, 0)
            or any(type(n) is not int for n in (*split, sheet.ltt_commits, sheet.ltt_wrong_commits))
            or not 0 <= sheet.ltt_wrong_commits <= sheet.ltt_commits <= 46
            or not (0 <= threshold <= 1 or threshold == math.inf)
            or type(sheet.feasible) is not bool):
        raise ValueError("unexpected calibration sheet")
    if (tuple(c.name for c in controls) != ("uniform", "shuffled")
            or any(c.n != 300 or c.allowed != 15 or type(c.n_commit) is not int
                   or not 0 <= c.n_commit <= 300 for c in controls)
            or (cause is not None) != any(not c.passed for c in controls)):
        raise ValueError("unexpected null controls")
    usable = sheet.feasible and math.isfinite(threshold)
    status = "refused" if cause else ("feasible" if usable else "vacuous")
    return Report(status, cause, split, sheet.feasible, threshold,
                  sheet.ltt_commits, sheet.ltt_wrong_commits, sheet.controls)


def freeze(cal: tuple[prepare.VerifiedTrial, ...],
           load_cal: Callable[[str], tuple[str, np.ndarray, str]],
           words: dict[str, int]) -> tuple[Report, Callable[[np.ndarray], Readout]]:
    """Supply verified cal metadata, observed hash/frames/intended text, and frozen words.

    The caller verifies payload provenance and the corpus pin. Read out one sentence
    at a time. Only the report is aggregate. No test reference is accepted.
    """
    keys = _roster(cal)
    if type(words) is not dict or len(words) != _WORD_COUNT:
        raise ValueError("unexpected retained vocabulary size")
    decode = word_lm.decoder(words.copy())
    inputs, texts = [], []
    for key in keys:
        observed, lp, text = load_cal(key)
        if type(observed) is not str or observed != key or type(text) is not str:
            raise ValueError("unexpected calibration input")
        text = ascii_to_text(text)
        if not text.strip() or not set(text).issubset(word_lm.VOCAB[1:]):
            raise ValueError("invalid calibration target")
        inputs.append(_frames(lp))
        texts.append(text)

    try:
        guard = trust.calibrate(
            inputs, texts, alpha=0.05, delta=0.10, vocab=list(word_lm.VOCAB), blank=0,
            input_scale="log_probs", frame_period=0.01, decode_fn=decode, seed=0,
            decoder_name="willett-writing-only", modality="intracortical",
            name="p14-12-word", audit_text=False,
        )
    except trust.NullControlError as exc:
        if exc.cause != "commit":
            raise ValueError("missing or unexpected refusal cause") from None
        report = _report(exc.sheet, exc.report, exc.cause)
        guard = None
    else:
        if guard.sheet is None or guard.config.frame_temperature != 1.0:
            raise ValueError("unexpected sentence guard")
        report = _report(guard.sheet, guard.sheet.controls, None)

    def readout(lp):
        x = _frames(lp)
        greedy = word_lm.greedy(x)
        if guard is None:
            choices = decode(x.astype(np.float64))
            return Readout(greedy, choices[0][0] if choices else "", None, None)
        # SDK 0.2 captures the actual decoder list even when it shows no choices.
        previous = guard._last_nb
        result = guard.decide(x)
        nb = guard._last_nb
        if nb is None or nb is previous:
            raise ValueError("missing fresh decoder output")
        top = nb.candidates[0].text if len(nb) else ""
        if (result.action not in ("commit", "offer", "withhold")
                or not math.isfinite(result.p_top1) or not math.isfinite(result.guard_risk)
                or (result.action == "commit") != (result.text is not None)
                or (result.action == "commit" and (not result.text or report.status == "vacuous"))):
            raise ValueError("inconsistent sentence decision")
        return Readout(greedy, top, result.action, result.text)

    return report, readout
