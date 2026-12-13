# Generated P11 replay of the joint hallucination bound

Call `p11_bound.replay_generated` in memory. The generated integration fixture in
[test_p11_bound.py](test_p11_bound.py) shows every argument and computes the
unmodified arm-P base configuration ID separately. The adapter returns pooled
counts, marginal rates, exact 95% binomial intervals and the SDK feasibility
flag. A policy with zero commits can have both observed rates equal to zero.

Supply personal split metadata for the eight ordered test users, independent
track roles, checkpoint digests, full per-session P11-09 JSONL bytes, prompt
rows, ordered unit bindings, stream digests and independent references. Supply
the arm-P status with both split counts and digests. The in-memory
[P11 reader](../2026-11-16-p5-01-personal/p11_personal.py) checks headers,
licence and research flags, frame times, segment boundaries, weights and prompt
windows. All first held sessions calibrate in user and prompt order. All second
held sessions evaluate. Input-shuffled decoder windows must match the seed-0
calibration draw. The SDK performs its usual fit, policy-order and LTT split and
null tests. The adapter verifies the base guard identity before evaluating.

The [P15-06 configuration](config.json) supplies the joint grid and selection
rule. The SDK keeps the arm-P cutoff floor and the wrong fallback offer term
in calibration. Evaluation counts wrong commits and fluent wrong commits over
**all** held prompts, including offers and withholds in the denominator.
The generated grammar uses lowercase letter groups separated by one Space key.
This makes exact key equality equivalent to exact word-string equality. The
scorer receives those rendered words. Supply total log probability from the
fixture scorer, a fixed finite per-word threshold, and the base decoder's
language-model-free top-1 anchor on the matrix passed to grounding. The adapter
uses the SDK CTC sentence and per-word deficits on key columns and the SDK
inclusive fluency test. Unknown scorer values count conservatively as fluent.

## Conditions for a measured comparison

The [P11-09 plan](../2026-11-19-p11-09-emg-trust/plan.md) defines literal key
truth. Its primary split has 1,224 calibration and 1,221 evaluation prompts.
The 240 real-time replay prompts cover only part of evaluation. A measured run
needs all scored windows, original input-level shuffled controls and a verified
base configuration match. Rounded stream log probabilities may differ from
the original calibration arrays.

The [P15-06 loss](plan.md) concerns exact word strings, a frozen Qwen per-word
threshold from true T15 calibration sentences, and phoneme grounding against a
base top-1 anchor. Backspace, Enter and whitespace normalization can map
different P11 key sequences to the same intended text. A measured comparison
needs a specified truth and rendering policy for those cases, a justified
fluency scorer, prompt and threshold, and a specified key-domain word alignment
and anchor. The generated grammar cannot select or discard measured prompts.
The arm-P no-LM beam supplies no historical Qwen language intervention or
CMUdict phoneme evidence. The older pooled decisions alone cannot recover
counterfactual grounding deficits or fluent-wrong labels. A measured bound,
unsupported-word comparison and deployed usefulness remain open.

Pass the complete independent session-to-user roster as `session_owners`. The
adapter reconstructs the P11-01 salted top eight and chronological personal
and generic splits before calibration. Pass `control_receipts` separately
from the selected matrices. Obtain these receipts from the identified
P11-09 input-shuffled decode export. Each selected unit binds its source
`u<i>-s0-shuf33.npy`, session, checkpoint SHA-256, unit, half-open frame
bounds and SHA-256 of the sliced matrix in row-major little-endian float32.
Computing a receipt from the candidate being checked cannot establish origin.
