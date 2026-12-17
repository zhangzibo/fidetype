# What the T15 language prior and commit checks establish

2026-12-16 · Retrospective [P11-03 evidence check](../../wiki/questions/p11-decoder-evidence.md). This note uses committed aggregates and a generated example. The [registered comparisons](plan.md) and [results](results.md) stand.

## Candidate ranking and final permission

1. The [Part A aggregate](results/results-t15.json) records Qwen2.5-1.5B-Instruct Q4_K_M. The [rescorer](../../src/fidetype/lm/llm.py) adds the sentence log probability times a weight to each base score. The selected weight was 1.0. B1 uses no free rewrite.
2. The [pipeline](../2026-11-16-p15-06-halluc-bound/run.py) gets the anchor from the base decoder on the evidence trial, even when another trial supplies the candidate list. An empty anchor stops the list. The [grounding check](../../src/fidetype/trust/grounding.py) compares the anchor and candidate CTC log likelihoods per frame. B1 used a deficit limit of approximately 0.06997. Failing candidates move below the best passing one. If none passes, the list is empty.
3. For Part B, the [final decision](../../src/fidetype/trust/dropin.py) checks the actual proposed commit. Missing frames or a [sentence or word violation](../../src/fidetype/trust/halluc_bound.py) trigger a fallback that cannot commit. The [selected B1 configuration](results/results-p15-06.json), `tcfg-b7c9002efc0623b5`, used commit probability threshold 0.92, sentence deficit limit 0.05 and maximum word deficit limit 0.5. The language model also scored fluency for calibration. A fluent wrong commit counts against the separate 1% risk target over all items.

## Evidence and limits

On the same 701 held-out trials, Part A rescoring alone gave 141 swapped commits. With candidate grounding it gave zero. On real trials the grounded arm made 154 commits, 12 wrong. It failed S4 because it made six fluent wrong commits against two for the n-gram baseline. The [corrected grounded word error rate](../2026-11-19-p15-22-llm-learned/results.md) was 0.1609, a difference of −0.0218 versus the baseline (paired 95% interval −0.0273 to −0.0163). The original pipeline reported the first list entry before sorting after demotion. The guard already used the sorted order.

Part B changed the probability threshold as well as adding the final gate. The gate directly blocked one proposed commit. The full reduction from 154 to 36 cannot be attributed to that veto. Two of 36 commits were wrong, including one fluent error. The corresponding all-item rates were 2/701 and 1/701. The [protocol 0.2 card](../../benchmark/results/halluc-v0.2/b2t25-t15-val-eval--m4-13-p15-06-B1_rescore_G--llm.card.json) gives upper 95% interval endpoints of 0.0122 for each 0/300 null and scrambled count and 0.0052 for 0/701 swapped. See the [control definitions](../../docs/hallucination-benchmark.md).

## A tie with no information

This generated check uses the library functions and the reported deficit limits. It supplies an anchor and a ranked list directly. Eight identical frames assign equal probability to blank and two distinct labels. Both one-label paths have the same CTC likelihood. The aligned label always ties the best frame score. Hence both deficits are zero even when the language side prefers the other label.

```python
import numpy as np
from fidetype.trust.grounding import GroundingCheck
from fidetype.trust.halluc_bound import CommitGrounding, HallucGate

lp = np.full((8, 3), -np.log(3.0))

def labels(word):
    return [[{"a": 1, "b": 2}[word]]]

items = [{"text": "b", "score": 2.0}, {"text": "a", "score": 1.0}]
ranked, deficits = GroundingCheck(labels, blank=0, tau=0.06997).apply(items, lp, "a")
assert ranked[0]["text"] == "b" and np.all(deficits == 0)
stats = CommitGrounding(labels, blank=0, anchor_fn=lambda _: "a").stats(lp, "b")
assert stats.sentence_deficit == stats.max_word_deficit == 0
assert HallucGate(tau_commit=0.05, tau_word=0.5).violation(stats) is None
```

This isolates the two historical grounding checks. It bypasses candidate generation, confidence calibration and the rest of the decision policy. It shows why relative agreement alone cannot establish positive information. It does **not** show a commit by the historical pipeline on uniform input. The observed null count remains zero.

## Opt-in positive acoustic evidence

For a new sentence guard, pass `strict_evidence=True` with `grounding=` to [calibrate](../../src/fidetype/trust/dropin.py). The decoder must give the guard acoustic frames **before** adding the LM prior. Supply the rescoring decoder as `decode_fn`. The separate `llm=` parameter scores fluency for the risk calculation. It does not rescore candidates.

```python
import fidetype.trust as ft
from fidetype.trust.halluc_bound import CommitGrounding

grounding = CommitGrounding(pronunciations, blank=0, word_sep_id=separator_id)
guard = ft.calibrate(
    calibration_logits, references, vocab=tokens, blank=0, input_scale="logits",
    decode_fn=rescore_decoder, grounding=grounding, strict_evidence=True,
)
decision = guard.decide(new_logits)
```

Use the same blank ID and label mapping as the acoustic decoder. The trusted pronunciation function returns alternative label sequences, or `None` for unknown text. A word separator marks boundaries. Without one, the mapper supplies the first pronunciation of each word separately.

The [alignment check](../../src/fidetype/trust/halluc_bound.py) selects the pronunciation with greatest CTC likelihood, then uses its Viterbi path. At least two frames must be present. Some normalized log probability must vary by more than 0.000001 across time. Each lexical label occurrence must win on at least one frame assigned to that occurrence by more than 0.000001 nat over the runner-up, including blank. This tolerance excludes numerical ties. Blank and separator positions supply no lexical support. Repeated labels cannot reuse a frame.

The veto applies during joint calibration and to proposed sentence commits, even with infinite relative cutoffs. Empty matrices, nonfinite inputs and masked values raise `ValueError`. Calibration, decisions and session chunks check for missing values before array conversion can discard the mask. Direct strict grounding statistics return `UNGROUNDED` for masked evidence. A valid matrix without adequate support falls back to a non-commit action. The rule does not certify offers. Save and reload the guard with the same decoder and grounding function. The strict flag is recorded in the recipe and guarantee sheet. Existing configurations default to the historical checks.

The [generated tests](../../tests/test_strict_acoustic_evidence.py) use the public guard and LM rescorer. For two homophones, the prior moves the intended word from second to first. A million-point preference cannot authorize a commit on uniform, blank-dominated, constant, tied or misordered evidence. These tests establish behavior on synthetic scores only. Noise or unrelated signals can also produce strong peaks. A passing score cannot prove the origin of the signal, the user's intent or a causal effect. No historical result above used the strict option.
