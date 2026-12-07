"""Run from the repository root with Python: experiments/2026-12-06-p5-57-offer-activity/demo.py.

This generated software demonstration takes no arguments and prints aggregate counts only.
"""

import json
from dataclasses import dataclass

import numpy as np

import fidetype.trust as ft
from fidetype.benchmark.hallucination import FAIL, INSUFFICIENT, NONTARGET_KINDS, PASS, make_nontarget, unintended_verdict
from fidetype.utils.binomial import clopper_pearson


VOCAB = ["<blank>", "a", "b", "c", "1", " "]


def frames(tokens):
    p = np.full((len(tokens), len(VOCAB)), 0.01)
    p[np.arange(len(tokens)), [VOCAB.index(t) for t in tokens]] = 0.95
    return np.log(p)


def readout(_frames):
    # Deliberately offer the same choices even at rest, to exercise the guard rather than a trained decoder.
    return [("cab", -0.2), ("abc", -0.3)]


def demo_guard():
    return ft.calibrate([frames("abc")] * 32, ["cab", "abc"] * 16, vocab=VOCAB, decode_fn=readout,
                        input_kind="logits", input_scale="log_probs", null_trials=4, audit_text=False)


@dataclass
class Counts:
    segments: int = 0
    baseline: int = 0
    gated: int = 0
    retained: int = 0
    violations: int = 0

    def add(self, a, b):
        before = a.action == "offer" and any(choice.strip() for choice in a.choices)
        after = b.action == "offer" and any(choice.strip() for choice in b.choices)
        self.segments += 1
        self.baseline += before
        self.gated += after
        self.retained += before and after
        if a.action == "offer" and b.raw_action == "ABSTAIN" and not b.choices and b.text is None:
            return
        self.violations += (a.raw_action, a.text, a.choices, a.complete, a.n_words_committed) != (
            b.raw_action, b.text, b.choices, b.complete, b.n_words_committed)

    def target_report(self):
        lost = self.baseline - self.retained
        return {"segments": self.segments, "baseline_offers": self.baseline, "gated_offers": self.gated,
                "retained_offers": self.retained, "lost_offers": lost, "invariance_failures": self.violations,
                "loss_among_baseline_offers": lost / self.baseline if self.baseline else None,
                "offer_rate_decrease": (self.baseline - self.gated) / self.segments if self.segments else None}

    def control_report(self):
        n = self.segments
        return {"segments": n, "baseline_offers": self.baseline, "gated_offers": self.gated,
                "baseline_rate": self.baseline / n, "gated_rate": self.gated / n,
                "baseline_cp95": clopper_pearson(self.baseline, n), "gated_cp95": clopper_pearson(self.gated, n),
                "invariance_failures": self.violations,
                "gated_rule": unintended_verdict(self.gated, n, rate_max=0.05, alpha=0.05 / 3)}


def overall_verdict(target, controls):
    rules = [row["gated_rule"]["verdict"] for row in controls.values()]
    loss = target["loss_among_baseline_offers"]
    if (target["invariance_failures"] or any(row["invariance_failures"] for row in controls.values())
            or FAIL in rules or (loss is not None and loss > 0.10)):
        return FAIL
    complete = set(controls) == set(NONTARGET_KINDS)
    return PASS if complete and loss is not None and all(rule == PASS for rule in rules) else INSUFFICIENT


def evaluate_bank(baseline, gated, trials, *, scope):
    """Compare frozen guards on ordered (session, frame matrix) pairs from a preverified bank.

    For real inputs the caller must first publish the eligibility manifest described in plan.md.
    Session indices in the report follow first appearance. No identifiers or choices are returned.
    """
    sizes = {"independent target study": 300, "exposed target bank": 80, "generated demonstration": 2}
    if scope not in sizes:
        raise ValueError("unknown bank scope")
    trials = list(trials)
    if len(trials) != sizes[scope]:
        raise ValueError(f"this bank needs exactly {sizes[scope]} target attempts")
    activity = ft.OfferGate("handwriting_letters", 3)
    expected_gates = ft.offer_gate_id([*baseline.offer_gates, activity])
    if baseline.config_id != gated.config_id or gated.offer_gate_id != expected_gates:
        raise ValueError("expected the same configuration and baseline gates plus the registered activity gate")
    generated = scope == "generated demonstration"
    if not generated and baseline.guard_id != "tcfg-39aac48688b8bd12+ogate-3f39cc94f648400e":
        raise ValueError("expected the frozen willett-hw v1 built-in guard with both shipped gates")
    matrices = [matrix for _, matrix in trials]
    if not generated and any(matrix.ndim != 2 or matrix.shape[1] != 98 or not len(matrix) for matrix in matrices):
        raise ValueError("the registered system needs complete 98-column target matrices")
    track = make_nontarget(matrices, seed=1 if generated else 57, n_segments=8 if generated else 300)
    target = Counts()
    sessions = {}
    for session, matrix in trials:
        a, b = baseline.decide(matrix), gated.decide(matrix)
        target.add(a, b)
        sessions.setdefault(session, Counts()).add(a, b)
    controls = {}
    for kind, segments in track.segments.items():
        counts = Counts()
        for matrix in segments:
            counts.add(baseline.decide(matrix), gated.decide(matrix))
        controls[kind] = counts.control_report()
    targets = target.target_report()
    return {"scope": scope, "baseline_guard_id": baseline.guard_id, "gated_guard_id": gated.guard_id,
            "generator_seed": track.seed, "segments_sha256": track.digest(), "controls": controls,
            "target": targets, "target_by_session": [counts.target_report() for counts in sessions.values()],
            "verdict_for_this_bank": overall_verdict(targets, controls) if not generated else None}


def demonstrate():
    baseline, gated = demo_guard(), demo_guard()
    gated.set_offer_gate([*gated.offer_gates, ft.OfferGate("handwriting_letters", 3)])
    return evaluate_bank(baseline, gated, [(0, frames("cab")), (1, frames("ab"))], scope="generated demonstration")


if __name__ == "__main__":
    print(json.dumps(demonstrate(), indent=2, allow_nan=False))
