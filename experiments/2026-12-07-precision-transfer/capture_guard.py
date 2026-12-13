"""Snapshot one cg2 prefix_out view before the loop decides or observes feedback."""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from produce_counterbalanced import digest, require


def capture_guard(item, view, loop):
    """Return a detached private score_assessment row. Takes no reference or feedback."""
    try:
        require(digest(item), "invalid item")
        monitor, precision = loop.monitor.alarmed, loop.e_alarm.alarmed
        require(type(monitor) is bool and type(precision) is bool, "invalid alarm state")
        top, risk = view["top1"], view["risk"]
        words, mono = view["words"], view["mono"]
        require(isinstance(top, str) and isinstance(words, list) and
                all(isinstance(w, str) and w.split() == [w] for w in words), "invalid words")
        require(type(view["word_mismatch"]) is bool and mono.ndim == 1, "invalid prefix view")
        # Same call as cg2.gate_ok, including decisions that require evidence of risk.
        gate = loop.gate_violation(top or None, risk, bool(top), need_risk=True) is None
        score = view["score"]
        require(type(score) is float, "invalid prefix score")
        if view["word_mismatch"] or not mono.size or not math.isfinite(score):
            score = None
        else:
            require(words and score == mono[0], "score differs from first prefix")
        return dict(id=item, words=words.copy(), score=score, gate=gate, alarm_clear=not (monitor or precision))
    except Exception:
        # A caller-provided loop or view may include private values in an exception.
        pass
    raise ValueError("Incomplete or invalid frozen guard capture.")
