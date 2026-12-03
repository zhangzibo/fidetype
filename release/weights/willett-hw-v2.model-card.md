# Model card: `willett-hw-v2`

Implant handwriting decoder for participant T5 of Willett et al. 2021. A causal TCN with a CTC output over 98 character tokens. Version 2: a tuned training recipe of the same model and data split as `willett-hw` version 1.

**Descriptive only.** This is an offline replay of one participant. It is not a user study and not a clinical claim.

## Files

| File | Role | Licence |
|---|---|---|
| `willett-hw-v2.weights.npz` | decoder weights (NumPy, no pickle) | CC0-1.0 |
| `willett-hw-v2.guard.json` | trust guard on the greedy (built-in beam) readout | CC0-1.0 |
| `willett-hw-v2.lm.guard.json` | trust guard on the LM readout | CC0-1.0 |
| `eng_tatoeba_6gram_mkn_noWillett.npz` | character 6-gram LM (LM readout and the direction offer gate) | CC-BY-2.0-FR (attribution required) |

SHA-256 and sizes: `SHA256SUMS` next to this card, and the manifest `src/fidetype/pretrained/manifests/willett-hw-v2.json`. The loader checks each file before use. Licences and attribution lines: `LICENSE-WEIGHTS.md`.

## Use

```python
import fidetype.pretrained as p

m = p.load("willett-hw-v2", weights="path/to/the/release/folder")
stream = m.decode(x, session="t5.2020.01.15")   # x: (T, 192) threshold-crossing counts, 10 ms bins
text = m.text(stream)                             # greedy readout
text_lm = m.text(stream, readout="lm")            # opt-in LM readout (a suggestion only, see the limits)
g = m.guard()                                     # offer gates on by default
decision = g.decide(stream.log_probs)             # OFFER or WITHHOLD (this guard never commits)
```

## Input and output
- Input: threshold crossings of two 96-electrode Utah arrays (192 channels), 10 ms bins. The runtime z-scores them with fixed statistics per session.
- Sessions: only the 10 sessions of the dataset (`t5.2019.05.08` to `t5.2020.01.15`). A new session needs its own statistics. These are not in this model.
- Output: CTC log-probabilities (T, 98), one frame per 10 ms. The Willett texts use letters, space and `. , ' ?` only.

## Training
- Data: Willett handwriting 2021, 10 sessions, 781 sentences of the training pool (506.0 min of writing). Data licence CC0 1.0.
- Split: test = the last block of each session (80 sentences, 3,448 characters). Validation = one other block per session (106 sentences). Training = the rest.
- Recipe: random initialisation, learning rate 5e-4, 6,000 steps. The checkpoint is the best of 10 stored checkpoints of 5 seeds by validation character error rate. No test number was read for the choice.
- Code: our own (Apache-2.0). No third-party code was copied.

## Results (test blocks, 80 sentences, 3,448 characters)

| Measure | Value |
|---|---|
| Greedy character error rate (no LM) | 0.1798 (version 1: 0.3051) |
| Difference v1 - v2 | 0.1253, paired bootstrap 95 % interval [0.109, 0.142] |
| Validation character error rate | 0.1363 (106 sentences) |
| LM readout, with its no-signal gate | 0.0821 (3 of 80 inputs stopped, counted as empty text) |
| LM readout, without the gate | 0.0780 |
| Guard decisions | 0 commits on every input. Offers on real input: 77 / 80 (greedy guard), 75 / 80 (LM guard) |

The published real-time decoder of Willett et al. 2021 is better (another recipe).

## Trust guards
- **The guards never commit.** They only OFFER choices or WITHHOLD. The 106 validation sentences give 40 Learn-then-Test items. Alpha 0.05 with delta 0.1 needs at least 45. So no commit threshold is certified. Safe WPM v0.1 is 0.00 (vacuous). A guard that can commit needs about 120 or more calibration sentences.
- So the commit-side checks (0 commits on null input, 0 / 80 wrong commits) pass trivially. They show nothing yet.
- **The offer null control fails without the offer gates.** Each guard file's own guarantee sheet says "offer null control FAILED": on frame-shuffled decoder frames the guard offers on 297 / 300 (greedy guard) and 296 / 300 (LM guard), as often as on real input (40 / 40). The manifest verdict "pass" holds **only with the offer gates** (the default):
  1. `coherence`: withhold an offer when the frame-order coherence is below a threshold fitted on 66 validation sentences.
  2. `lm_beam_direction >= 0`: withhold an offer when the frames decode better time-reversed than forward. The threshold 0 is fixed, not fitted. This gate needs the LM file.

  With both gates, the validation re-check gives 0 / 300 offers on frame-shuffled frames, 0 / 300 on uniform frames and 0 / 106 on time-shuffled input, for both guards. On test: 0 / 80 offers on time-shuffled, zero, uniform, frame-shuffled and time-reversed input.
- `m.guard(offer_gate=False)` switches the gates off. Then the offers do not depend on the signal: do not show them as a suggestion of the user's intent.
- Guard identities (`config_id`): greedy guard `tcfg-c1064e56428da12e`, LM guard `tcfg-42b527a6b5b076d5`. The offer gates are not part of `config_id`. `guard.guard_id` names the guard with its gate list.

## Limits
- One participant (T5), 10 sessions, offline replay.
- Unstable recipe: with the same recipe, only 2 of 5 seeds trained. The other 3 stayed on a high-loss plateau (test error 0.887-0.942). This checkpoint is the best of the 5 by validation error. One good seed is not a reliable method.
- The no-signal gate of the LM readout does not catch frame-shuffled decoder frames: the gated readout gives text on 77 / 80 of them, as on real input. Its features ignore the frame order. Only the guards' offer gates stop these inputs. Treat a text from `m.text(stream, readout="lm")` as a suggestion, not as evidence that the signal was read.
- The direction gate was tested on the 781 sentences that trained the decoder (weak evidence: the dataset has no unused sentences).
- Other split than the benchmark track `willett-hw` (last 3 sessions): 193 of that track's 254 test trials are in this model's training pool. Score this model only on its own test blocks, or retrain it on the track's training split first.

## Licence and credit
- Weights and guard files: CC0-1.0. Data: Willett, Avansino, Hochberg, Henderson, Shenoy, Nature 593, 249-254 (2021), Dryad doi:10.5061/dryad.wh70rxwmv, CC0 1.0.
- LM file: CC BY 2.0 FR. "Sentences from Tatoeba (https://tatoeba.org), by the Tatoeba contributors, CC BY 2.0 FR." The build removed every Willett text (0 exact and 0 containment matches) and read no emg2qwerty file.
