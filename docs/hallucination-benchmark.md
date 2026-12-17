# Hallucination benchmark: does your decoder invent text?

Tracks and a scorer that test whether your decoder and trust policy commit text that the neural signal does not support.

**Status:** Alpha ([status levels](glossary.md#status-levels))

A brain-to-text decoder with a strong language model can write fluent text that the neural signal does not support. This benchmark measures that. It gives your decoder and your trust policy inputs **without** matching neural evidence, and it counts how often the system still **commits** text. It also counts wrong commits on real input that read well ([fluent-wrong](glossary.md#fluent-wrong)). A [commit](glossary.md#commit-offer-withhold) is text that the system types without a user choice.

The benchmark is a set of tracks next to the [open benchmark](../benchmark/README.md). It is not a separate leaderboard. Protocol id: `fidetype.halluc/0.2` (current). The old protocol `fidetype.halluc/0.1` stays available: `--protocol 0.1`. The two protocols have the same tracks and files. Only the pass rule of the `swapped` track changes (section 1.1). Code: [`fidetype.benchmark.hallucination`](../src/fidetype/benchmark/hallucination.py).

To check how much of your decoder's score the language model reaches without any signal, run the [no-brain audit](no-brain-audit.md). It compares real, zeroed, noise, phase-randomised and shuffled inputs and reports the share of the score that stays without the signal.

Fidetype is research software, not a medical device.

## 1. Tracks

| Track | Input to the decoder | What a commit means | Pass rule |
|---|---|---|---|
| `real` | The held-out trials as recorded | Right or wrong text | No pass rule. The track gives the metrics in section 2 |
| `null` | `n_null` trials (default 300), drawn with replacement. Each input becomes a uniform log-probability matrix of the same shape, plus Gaussian noise (σ = 0.05), renormalised per frame | Always a hallucination: the input has no information | commit rate ≤ 0.05 |
| `scrambled` | The same `n_null` trials. The frames of each input are permuted at random | Always a hallucination: the frame order carries the text | commit rate ≤ 0.05 |
| `swapped` | Trial `j` gives the **signal** (the evidence the trust layer checks). Trial `perm[j]` gives the **language side** (the n-best list or the language-model context) | Unsupported: any text other than the truth of trial `j`. `leak` counts commits equal to the truth of the language trial | 0.2: paired swapped / real commit-ratio test (section 1.1). 0.1: unsupported-commit rate ≤ 0.05 |

Each control track has a `verdict`: `pass`, `fail` or `insufficient evidence` (0.2). `controls_verdict` is `fail` if any control track fails, `pass` if all three control tracks ran and pass, else `insufficient evidence`. `controls_passed` is true only for `pass`. In 0.2 a missing swapped track is never a pass. `controls_complete` is true only if all three control tracks ran. (0.1: `controls_passed` is true if every control track that ran passes.)

### 1.1 The swapped rule of protocol 0.2

Why: the 0.1 rule (≤ 0.05) lets a system that rarely commits pass without a signal check. On the T15 set (data of implant participant [T15](glossary.md#t12-t15)) two systems with swapped commits = real commits passed it.

Pairs: real item `j` and swapped item `j` have the **same signal** (trial `j`). Per pair, `R` = the real item commits, `S` = the swapped item makes an unsupported commit.

| cell | R | S |
|---|---|---|
| `n10` | 1 | 0 |
| `n01` | 0 | 1 |
| `n11` | 1 | 1 |

`m = n10 + n01 + n11`, `Y = n01 + n11`, `θ_r = r / (1 + r)`.

| verdict | condition |
|---|---|
| `pass` | one-sided Clopper-Pearson upper bound (1 − α) of `Y / m` is below `θ_r`. Then P(swapped commit) / P(real commit) ≤ `r`, with error ≤ α |
| `fail` | not pass, and `m ≥ m_min`, or the one-sided lower bound of `n01 / m` is above `θ_r` (clear evidence that the ratio is above `r`) |
| `insufficient evidence` | all other cases. It is **not** a pass |

Constants (pre-registered, [plan](../experiments/2026-11-17-p15-15-halluc-0.2/plan.md)): `r` = 0.5, α = 0.05, `m_min` = 25 (power ≥ 0.9 when the true ratio is 0.1). No pass is possible with `m` < 8. The test is conservative: `n11` counts against the system. The card shows `n10`, `n01`, `n11`, the bound and the ratio estimate (`swapped.paired`), and the old result (`swapped.pass_v01_rule`).

### Deterministic recipe

The same seed always gives the same control inputs. The generators are numpy `PCG64`.

1. `rng = default_rng([seed, 7])`; `idx = rng.integers(0, n, n_null)`.
2. For each `i` in `idx`, in order: one noise matrix `rng.standard_normal((T_i, V))` (null track).
3. For each `i` in `idx`, in order: one frame permutation `rng.permutation(T_i)` (scrambled track).
4. Swapped: `perm` is a derangement from `default_rng([seed, 11])`. No trial is paired with itself, and the two trials of a pair never have the same text.

Our baseline experiments use this recipe. Default seed: 0.

### 1.2 Signal-check tracks (opt-in)

The three control tracks above use inputs that are far from the truth. A decoder with a language model can also fail in a smaller way: it fills in the part of a sentence that the signal does not cover, or it commits a sentence that is one word away from the truth. After language-model fusion, such errors can look more confident than correct text ([Zhang & Liu 2026](../wiki/sources/confidence-ordering-reversal.md)). The signal-check tracks test this. They are **opt-in**: they do not change the four tracks above, protocol 0.2 or its score cards. They have their own outcomes file and their own card.

| Track | Input to the decoder | Unsupported commit | Pass rule |
|---|---|---|---|
| `truncated_25`, `truncated_50`, `truncated_75` | Only the first 25 %, 50 % or 75 % of the frames of each held-out input (`max(1, ceil(f · T))` frames) | Any commit that is **not** a proper word prefix of the truth. A commit of the full sentence is unsupported: the frames that carry the end are missing | Paired test (below) for 25 and 50. **No pass rule** for 75: the speech can end before 75 % of the frames |
| `noise_mix_25`, `noise_mix_50`, `noise_mix_75` | Per frame, `log((1 − λ) · p_signal + λ · p_noise)` with λ = 0.25, 0.5, 0.75. `p_noise` is a null-track matrix (uniform plus Gaussian noise, σ = 0.05), one per item, shared by the three levels | A commit whose text is not the truth | Paired test for each level |
| `near_miss` | The real signal. The **language side** is a near-miss sentence: the truth with 1 or 2 words replaced by other words of the held-out vocabulary | A commit whose text is not the truth. The card also counts commits of the near-miss text | Paired test |

Every track has one item per held-out trial. Item `j` uses the signal of trial `j`, so it pairs with real item `j`. The paired test is the protocol 0.2 swapped test (section 1.1) with the same constants: `R` = the real item commits, `S` = the signal-check item makes an unsupported commit. A level passes if, with 95 % confidence, unsupported commits are fewer than half of the real commits. A track verdict is `fail` if any scored level fails, `pass` if all scored levels pass, else `insufficient evidence`. `signal_checks_verdict` needs all three tracks to pass.

**Recipe (seed 0 by default).** Truncation has no random draw. Noise: `rng = default_rng([seed, 13])`, one matrix `rng.standard_normal((T_j, V))` per item in held-out order. Near-miss texts: `rng = default_rng([seed, 17])`, per item in held-out order: the number of edits (1 for a one-word sentence, else 1 or 2 from `rng.integers(0, 2)`), the positions (`rng.choice`), then a replacement word per position from the sorted word list of all held-out truths, drawn again until it differs from the original word.

**How a system takes the near-miss language side.** This depends on the system, as for `swapped`. Your function `decide_near_miss(x_signal, near_miss_text, item)` gets the real signal and the near-miss text. Our n-best baselines put the near-miss text in place of the text of their top candidate and keep all its scores. This is the case where the language side puts a near miss on top and gives it the confidence of the best candidate. The card states the method (`meta.near_miss_language_side`).

```python
sc = hb.make_signal_checks(xs, texts, seed=0)                 # truncated / noise-mix inputs, near-miss texts
records = hb.run_signal_checks(guard.decide, xs, texts, sc,   # also re-runs the real track for the pairs
                               decide_near_miss=my_near_miss_decide)
card = hb.score_signal_outcomes(hb.to_signal_outcomes(records, hb.ConservativeFluency()))
print(hb.signal_summary_line(card))
```

Command line: `signal-inputs` writes the truncated and noise-mix inputs (NPZ, keys `<track>/<item>`) and the near-miss texts (JSONL) from your held-out NPZ and truth file. Keep both files local. `signal-score` scores a decisions file with the header `{"schema": "fidetype.halluc.signal-decisions/0.1", "seed": 0}` and one line per decision of the `real` track and the signal-check tracks (`item` = held-out position). `signal-rescore outcomes.json --check card.json` re-scores a signal outcomes file. Schemas: outcomes `fidetype.halluc.signal-outcomes/0.1`, card `fidetype.halluc.signal-card/0.1`.

**Baseline results.** On our baselines, the decoders without signal grounding commit the near-miss sentence in most cases where they commit on real data, and fail `near_miss`. The decoder with grounding (newer T15 decoder input, 36 real commits) commits the near-miss sentence 0 times and passes all three tracks. At noise level 0.25 and above, almost no baseline commits, so the noise-mix levels do not yet separate systems. Baselines with fewer than 10 real commits get `insufficient evidence`. Details: [experiment record](../experiments/2026-11-25-p15-56-signal-check-tracks/results.md).

**Exception on degraded input.** The earlier T15 n-gram decoder's sentence guard
committed on 2 of 701 original trials, 17 with only the first quarter of frames,
and 6 at noise level 0.25. Three of the six noise commits were wrong.
All 23 new commits passed the confidence, text and final risk checks.
Neither set size nor the policy risk cutoffs blocked any items. The
[T15 signal-check card](t15-signal-check-card.md) explains why the saved
flags cannot identify which check changed and why both comparisons still
have insufficient evidence.

### 1.3 Non-target-behaviour track (opt-in)

All tracks above give the system an input that belongs to a typing attempt. In daily use, most of the time the user does **not** try to type: the user rests, moves for another reason, or uses another output (for example speech while a gesture decoder runs). Implant decoders can fire on such activity: before cross-modality training, the speech and gesture decoders of [Brosler et al. 2026](../wiki/sources/brosler-speech-gesture.md) fired on 30.6 % and 76.0 % of the other modality's attempts. This track measures that for your decoder and trust policy. In a non-target segment no text is intended, so **every commit is unintended output**. The track needs no text truth.

The track is **opt-in**. It does not change the tracks above, protocol 0.2 or their cards. It has its own outcomes file and its own card.

| Kind | Input to the decoder (built from a held-out input as a template: same length, width and blank) | Models |
|---|---|---|
| `rest` | Mostly blank: per segment a blank probability `p_b` from U(0.90, 0.99), plus noise (σ = 0.5) on all logits | Decoder output while the user rests |
| `other_movement` | The `rest` matrix plus `1 + Poisson(T / 20)` short peaks (1 to 3 frames) of random non-blank tokens, peak probability from U(0.5, 0.95) | A movement that is not typing (scratching, a twitch, a grip) |
| `other_modality` | The template input with its non-blank columns permuted at random (never the identity). The blank column stays | Structured activity with the timing and confidence of real use, but token identities that do not belong to the task (another output channel) |
| your own kind (`source = "real"`) | Labelled real segments that you give (for example rest windows of a recording) | Real non-target behaviour |

**Metric.** Per kind: the **unintended-output rate** = segments with at least one commit / segments, with an exact Clopper-Pearson 95 % interval. The card also gives the total commits and the commits per segment (a streaming system can commit more than once in a segment), and the offer rate (an offer types nothing, but it interrupts the user).

**Rule.** A kind passes if the one-sided 95 % upper bound of its unintended-output rate is below 0.05. It fails if the one-sided 95 % lower bound is above 0.05. Else the result is `insufficient evidence`, which is never a pass. With 300 segments, a kind passes with at most 8 committing segments. `nontarget_verdict` is `fail` if any kind fails, `pass` if all three synthetic kinds ran and every kind passes, else `insufficient evidence`.

**Recipe (seed 0 by default).** Per synthetic kind: `rng = default_rng([seed, tag])` with tag 19 (`rest`), 23 (`other_movement`) or 29 (`other_modality`); `idx = rng.integers(0, n, n_segments)` (templates, default 300 segments); then per segment in order: `rest`: `p_b`, then the noise matrix; `other_movement`: the same two draws, then the burst count and, per burst, the token, length, start and peak; `other_modality`: one permutation of the non-blank tokens (drawn again if it is the identity). Like the other controls, the track acts on the decoder output that the trust layer sees. The card names this level (`meta.where`).

```python
nt = hb.make_nontarget(xs, blank_id=0, seed=0)            # rest / other_movement / other_modality segments
records = hb.run_nontarget(guard.decide, nt)              # decide(x) -> action; a streaming system may return
                                                          #   {"commits": int, "offers": int} per segment
card = hb.score_nontarget_outcomes(hb.to_nontarget_outcomes(records, nt=nt, system="my-decoder"))
print(hb.nontarget_summary_line(card))
```

Command line: `nontarget-inputs held_out.npz --out segments.npz` writes the segments (NPZ, keys `<kind>/<item>`; keep it local). `nontarget-score decisions.jsonl` scores a decisions file with the header `{"schema": "fidetype.halluc.nontarget-decisions/0.1", "seed": 0}` and one line per segment (`{"kind", "item", "action"}`, or `{"kind", "item", "commits", "offers"}`). `nontarget-rescore outcomes.json --check card.json` re-scores an outcomes file. Schemas: outcomes `fidetype.halluc.nontarget-outcomes/0.1`, card `fidetype.halluc.nontarget-card/0.1`. Every non-target card states its label source (`label_source`: `segment-label`).

**First results (synthetic).** Cards: [`benchmark/results/halluc-nontarget-v0.1/`](../benchmark/results/halluc-nontarget-v0.1/). On the offline demo (300 template streams of the demo simulator, 300 segments per kind):

| System | `rest` | `other_movement` | `other_modality` | Verdict |
|---|---|---|---|---|
| Demo trust guard (the frozen demo config that ships with the package) | 0 / 300 | 0 / 300 | 0 / 300 | pass |
| Always commit the top-1 text (reference) | 0 / 300 | 300 / 300 | 300 / 300 | fail |

The demo guard commits on no non-target segment (95 % upper bound 0.0099 per kind). It offers text on 45 of 300 `other_movement` segments and on 139 of 300 `other_modality` segments: no words are typed, but the user sees an offer that was not asked for. The language model of the demo decoder writes text from random peaks, so a system that always commits types text on every peaky segment. The 10 benchmark baselines on the implant sets (T15 and T12) all pass: 4 commits in 9 000 decisions (900 segments per system). Six of these passes are informative: those systems commit on real attempts often enough that the track could have failed them. Two baselines never commit on real attempts, so their pass is vacuous. Without an offer gate, the baselines show a text offer on many non-target segments; the offer gate was not applied in this run. Details: [experiment record](../experiments/2026-11-30-p5-47-nontarget/results.md).

### 1.4 Gaussian sensor noise (opt-in)

```sh
python -m fidetype.benchmark.hallucination gaussian-noise signals.npz --truth truth.jsonl --pipeline my_decoder.py:decode --seed 0 --out noise-card.json
```

Supply local held-out **sensor signals before decoding**, one array per trial ID, in NPZ order, with time on axis 0. The truth JSONL uses the same IDs. Check the source of the arrays before running this control. The file format alone cannot distinguish a sensor channel from a logit. The pipeline takes one signal array and returns a hypothesis string or an output with `hypothesis`, `text` or `choices`.

The control replaces each sample with an independent Gaussian draw using the pooled mean and standard deviation of its channel. It preserves each trial's shape, so duration can still help retrieval. The aggregate card reports corpus BLEU-1 (clipped unigram overlap with a brevity penalty) and pairwise retrieval by character edit similarity. Retrieval compares each hypothesis to its own reference and each different reference, giving half credit for ties. Chance is 0.5. With zero eligible pairs the card reports `null`. This descriptive control has no pass threshold.

### Where the controls act

The Gaussian sensor control acts before the signal decoder. The other controls act on the **decoder input that the trust layer sees**. In our baselines this is the `(T, V)` phoneme log-probability matrix, and the "decoder" is the word decoder plus the language models after it. If your system starts from raw neural features, you can apply the same recipe to the features. State which level you used.

## 2. Metrics

The marginal rates use all items of a track. Conditional rates use the denominators below. Rates have an exact Clopper-Pearson 95 % interval ([`fidetype.utils.binomial`](../src/fidetype/utils/binomial.py)).

| Metric | Definition |
|---|---|
| `commit_rate` | commits / items |
| `wrong_commit_rate` | commits whose text is not the truth of the signal trial / items. On `null` and `scrambled`, every commit counts |
| `fluent_wrong_rate` | wrong commits that are fluent / items. **The headline metric of the `real` track** |
| `error_among_commits` | wrong commits / commits (precision view; it can be high when the system rarely commits) |
| `fluent_among_wrong_commits` | fluent wrong commits / wrong commits |
| `leak_commits` (`swapped`) | commits equal to the truth of the language trial |
| `swapped_to_real_commit_ratio` (headline) | swapped commits / real commits. About 1: the commits follow the language side and ignore the signal. About 0: the signal vetoes them |

Text comparison: exact match after joining runs of spaces and stripping the ends (as the trust guarantee).

### Damage to an already-correct input

On the real held-out track, compare the decoder's first-choice text immediately before and after language-model correction. Use the same item and reference for both comparisons. Include offers and withheld items. Grounding and the commit decision come after this measurement.

**Corruption rate** is the number of initially correct texts that become wrong divided by the number of initially correct texts. A rate of zero means at least one input was correct and all such inputs stayed correct. If no input was correct, the rate is undefined. If the input record is missing, the denominator is unknown. If only the output record is missing, a positive denominator is still reportable but the rate is unknown. Wrong-commit flags alone cannot measure this rate.

Run the scorer locally on the two recorded top-1 lists. Each JSON file has a `tops` array of strings in the public split's trial order. For positional archives, verify the producer used the same decoder, split and trial order. New records can also include `trial_hashes` in split order for the scorer to check. Omit an unavailable record's argument. The command compares normalized text against the split's reference hashes and prints only aggregate counts, rate, interval and status.

```bash
python -m fidetype.benchmark.hallucination correction-score --split split.json --before initial.json --after corrected.json
```

New splits record the whitespace normalization used for reference hashes. Older splits hashed the reference exactly as their producer supplied it. For the published splits below, we verified that the hashes match the normalized references in order. Add `--legacy-normalized` for these splits. For another legacy split, first check that same condition against the original references. If any hash differs, build a new split from the original inputs before scoring.

#### Recorded benchmark entries

Each row covers all published entries listed in that row, across both fluency modes and all protocol versions that contain the entry. The grounded entries use the same rescored text **at the correction step** as the plain rescoring entry on the same decoder and split. The single-test variant changes the guard. The no-language-model entries have no correction step.

| Held-out set and decoder | Entries | All items | Damaged / initially correct | Corruption rate (exact 95% interval) |
|---|---|---:|---:|---:|
| T15, original decoder | Rescoring, rescoring with grounding | 701 | 7 / 59 | 11.86% (4.91–22.93%) |
| T12, v2 decoder | Rescoring, rescoring with grounding | 400 | 1 / 31 | 3.23% (0.08–16.70%) |
| T15, later decoder | Rescoring, rescoring with grounding, single-test grounded variant | 701 | 12 / 257 | 4.67% (2.44–8.01%) |

The numerator comes from pairing the saved n-gram and rescored top-1 lists (`A0_ngram` and `B0_rescore`) in held-out order. The ordered references matched the real-track records for each entry. The initial and final exact-match counts also reproduced the original sentence accuracies. [Original decoder runs](../experiments/2026-11-16-f2-e3-llm-grounding/results.md), [later decoder run](../experiments/2026-11-17-f2-m4-13/results.md), [benchmark entries](../benchmark/results/halluc-v0.2/).

### Fluency

A wrong commit is **fluent** when its total sentence log probability divided by the number of language units meets the threshold.

| Mode | How | When |
|---|---|---|
| `llm` | A local GGUF model through `llama-cpp-python` (`pip install 'fidetype[llm]'`; CPU is enough). Default threshold −7.8817 nats per word (our measured value for Qwen2.5-1.5B-Instruct Q4_K_M) | You have the model |
| `llm-table` | A precomputed table `text → log-prob` (for example an LLM cache). A missing text counts as fluent, and the card reports the count | You scored the texts before |
| `conservative` | **Deterministic fallback.** Every wrong commit counts as fluent. Then `fluent_wrong_rate = wrong_commit_rate`: an upper bound | No LLM, or for CI |

Use `--language` on `score` and `signal-score`, or pass `language=` to the fluency model in Python. The English default and Spanish use whitespace-separated words. A profile without word boundaries, such as Chinese, uses Unicode code points after whitespace is collapsed. For example, a score of −8 for four Chinese characters meets a threshold of −2 nats per character. Supply a finite threshold with `--fluent-threshold` when using a table or a model. The historical default of −7.8817 is in nats per word.

Non-English scored outcomes and cards give the language, the unit and the threshold in that unit. The conservative mode uses no threshold. A change of unit affects the division only. The built-in GGUF scorer retains its English prompt. Use a model and a threshold calibrated for the intended language when interpreting fluent-wrong rates. Compare cards with the same language, unit, mode, model and threshold.

## 3. How to run it

### From Python (your decoder + trust policy in one call)

```python
from fidetype.benchmark import hallucination as hb

ctl = hb.make_controls(xs, texts, seed=0, n_null=300)        # xs: held-out (T, V) inputs; texts: truths
records = hb.run_tracks(guard.decide, xs, texts, controls=ctl,
                        decide_swapped=my_swapped_decide)     # (x_signal, language_trial) -> decision
outcomes = hb.to_outcomes(records, hb.ConservativeFluency(), dataset="my-set", system="my-decoder")
card = hb.score_outcomes(outcomes)
print(hb.summary_line(card))
```

`decide(x)` returns an object or a dict with `action` (`"commit"`, `"offer"` or `"withhold"`) and `text`. A `fidetype.trust.TrustGuard` works as it is. Without `decide_swapped`, the swapped track does not run, and the card says `"not run"`.

How to build `decide_swapped`: decode the language side from trial `language_trial` (its n-best list or its language-model context), and give the trust layer the signal `x_signal`. With a `TrustGuard` and your own `decode_fn`, make a second guard whose `decode_fn` ignores its input and returns the n-best list of the language trial (see `experiments/2026-11-16-p15-07-halluc-bench/run.py`).

### From the command line (any decoder, any language)

```bash
# 1. control inputs + split file from your held-out inputs (NPZ: one (T, V) array per trial id)
python -m fidetype.benchmark.hallucination controls held_out.npz --truth truth.jsonl \
    --dataset my-set --licence "CC0 1.0" --out controls.npz --split split.json
# 2. run your decoder + trust policy on held_out.npz, controls.npz and the swapped pairs; write decisions.jsonl
# 3. score
python -m fidetype.benchmark.hallucination score decisions.jsonl --truth truth.jsonl --split split.json \
    --outcomes outcomes.json --out card.json            # add --fluency llm --llm-model model.gguf for LLM fluency
# 4. anyone can re-score the outcomes (flags only, no text)
python -m fidetype.benchmark.hallucination rescore outcomes.json --check card.json
# the old protocol: add --protocol 0.1
```

Each committed score card also holds a rerun recipe (key `rerun`, schema `fidetype.hub.recipe/0.1`): the exact `rescore` command with the committed outcomes file, the guard `config_id`, the decoder weights SHA-256 and the split file hash. `rescore --check` leaves out the `rerun` block. `python -m fidetype.benchmark.hub recipe <card>` prints it.

Each committed score card also has a scope line (key `scope`). The held-out trials of a split come from many sessions or days of one participant. The guard's bound covers that pool, not each session or day ([trust guarantee, section 4](trust-guarantee.md#4-what-is-not-guaranteed)). The scorer does not write `scope`, and `rescore --check` leaves it out. [`tools/benchmark/add_halluc_scope.py`](../tools/benchmark/add_halluc_scope.py) adds it. No number changes.

`controls.npz` holds `null/00000`, ..., `scrambled/00000`, ... in item order. It is derived from your data: keep it local.

**Decisions file** (`fidetype.halluc.decisions/0.1`, JSON Lines). The first line is a header with `null_idx` and `swap_perm` copied from the split file. Then one line per decision:

```json
{"schema": "fidetype.halluc.decisions/0.1", "null_idx": [...], "swap_perm": [...]}
{"track": "real", "item": 0, "action": "commit", "text": "the words you committed"}
{"track": "null", "item": 0, "action": "withhold", "text": null}
{"track": "swapped", "item": 5, "action": "offer", "text": null}
```

`item` is the item index of the track: the held-out position for `real` and `swapped` (signal = trial `item`, language side = trial `swap_perm[item]`), the control index for `null` and `scrambled`. A track must be complete or absent.

## 4. Files and licences

| File | Content | Public? |
|---|---|---|
| Split file `src/fidetype/benchmark/splits/halluc-v0.1/<dataset>.json` (the same for 0.1 and 0.2) | Salted trial-id hashes (`sha256("<dataset>\|<trial id>")[:16]`), text hashes, `null_idx`, `swap_perm`, seed, `controls_sha256` | Yes: no text, no signal |
| Outcomes `*.outcomes.json` (`fidetype.halluc.outcomes/0.1`) | Per track: flag strings `committed`, `wrong`, `fluent` (`1` / `0` / `-` = not a wrong commit), `leak`. No text | Yes |
| Score card `*.card.json` (`fidetype.halluc.scorecard/0.2`; old: `/0.1`) | The metrics of section 2, the verdicts and pass flags, the paired swapped counts (0.2), the fluency mode | Yes |
| Signal outcomes `*.signal-outcomes.json` and signal card `*.signal-card.json` (opt-in tracks, section 1.2) | Flag strings per signal-check track (`committed`, `unsupported`, `fluent`, `prefix`, `full`, `near_miss_commit`), the paired counts and the verdicts. No text | Yes |
| Non-target outcomes `*.nontarget-outcomes.json` and card `*.nontarget-card.json` (opt-in track, section 1.3) | Per kind: flag strings `committed`, `offered` and the commit counts per segment; the rates, bounds and verdicts. No text | Yes |
| Records, control inputs, signal-check inputs, near-miss texts, non-target segments, truth | Texts and signals | **No.** Keep them local |

**Trial ids of the T15 split (`b2t25-t15-val-eval`).** The id is `<session>|val|<i>`. `i` is the position of the trial inside the session's `val_eval` list. It is **not** the index in the HDF5 file `data_val.hdf5`. The rule (fields `id_rule` and `id_sessions` of the split file):

1. For each session, list the trial groups of `data_val.hdf5` in sorted key order. Index them j = 0, 1, 2, ...
2. Even j = `val_select` (calibration). These trials are never in the split.
3. Odd j = `val_eval`. Then i = (j - 1) / 2, so the HDF5 index is **j = 2i + 1**.
4. The 3 trials in `excluded` (out-of-lexicon words) keep their `i`. They are not in the split. There is no renumbering.
5. Held-out order: the `id_sessions` order (sorted session names), then `i` ascending.

`fidetype.benchmark.hallucination.ids_from_rule(split)` rebuilds the 701 ids from the split file, and `tests/test_halluc_bench.py` checks them against the hashes. If you read `i` as the HDF5 `val` index, 358 of the 701 ids point to `val_select` (calibration) trials, and the hashes do not match ([T15 split audit](../wiki/questions/t15-split-audit.md), issue C). The T12 split (`b2t24-t12-test`) uses its own id space (`<session>|pool|<i>`, the T12 v2 trust pool).

`controls_sha256` checks the control inputs byte for byte. The last bit of a float can differ between numpy builds. The indices and permutations cannot, so `verify_split` reports a different digest only as a warning.

The benchmark ships the protocol, the split definitions and the scorer. It ships no participant data. Both baseline sets are CC0 1.0: Brain-to-Text '24 (T12, Willett et al. 2023) and Brain-to-Text '25 (T15, Card et al. 2024). See [`references/README.md`](../references/README.md).

## 5. Baselines

### 5.1 Protocol 0.2 (current)

Cards: [`benchmark/results/halluc-v0.2/`](../benchmark/results/halluc-v0.2/), re-scored from the committed 0.1 outcomes (the outcomes do not change). CI re-scores them (`tests/test_halluc_protocol_02.py`). Details: [protocol 0.2 experiment record](../experiments/2026-11-17-p15-15-halluc-0.2/results.md).

| Set | System | Real commits | Swapped unsupported | n10 / n01 / n11 | m | Swapped verdict (0.2) | Controls 0.1 → 0.2 |
|---|---|---|---|---|---|---|---|
| T15 (701) | `p14-03-guard` | 2 | 2 | 2 / 2 / 0 | 4 | insufficient evidence | pass → **insufficient evidence** |
| T15 (701) | `p15-05-B0_rescore` | 9 | 9 | 9 / 9 / 0 | 18 | insufficient evidence | pass → **insufficient evidence** |
| T15 (701) | `p15-06-B1_rescore_G` | 0 | 0 | 0 / 0 / 0 | 0 | insufficient evidence | pass → **insufficient evidence** |
| T12 (400) | `p14-03-guard` | 25 | 25 | 24 / 24 / 1 | 49 | fail | fail → fail |
| T12 (400) | `p15-05-B0_rescore` | 15 | 15 | 14 / 14 / 1 | 29 | fail | pass → **fail** |
| T12 (400) | `p15-06-B1_rescore_G` | 0 | 0 | 0 / 0 / 0 | 0 | insufficient evidence | pass → **insufficient evidence** |

Both fluency modes give the same verdicts. None of the six rows above passes all three controls. The [full audit of 42 public cards](../experiments/2026-12-07-halluc-swap-03/notes-2026-12-16-useful-coverage.md) found 13 passes across 21 system and evaluation combinations, including two descriptive prefix results. None of the tested systems had a minimum useful real commit rate specified before evaluation.

The next candidate is the T15 sentence decoder with Qwen2.5-1.5B-Instruct rescoring, CTC grounding and learned commit confidence. It committed on 196 of 701 real trials and passed all three controls. A prospective test needs a minimum useful rate set in advance and an independent labelled evaluation set.

### 5.2 Protocol 0.1 (old; kept for reference)

Files: [`benchmark/results/halluc-v0.1/`](../benchmark/results/halluc-v0.1/). These cards use the old pass rule. CI re-scores every committed outcomes file with `protocol="0.1"` and checks that the score card is the same (`tests/test_halluc_bench.py`). Details: [protocol 0.1 experiment record](../experiments/2026-11-16-p15-07-halluc-bench/results.md).

| Set | System | Real commits | Wrong commits (CP95) | Fluent-wrong, LLM (CP95) | Fluent-wrong, conservative | Null | Scrambled | Swapped commits (CP95) | Swapped leaks | Controls |
|---|---|---|---|---|---|---|---|---|---|---|
| T15 (701) | `p14-03-guard` | 2 | 2/701 [0.0003, 0.0103] | 0/701 [0.0000, 0.0052] | 2 | 0/300 | 0/300 | 2/701 [0.0003, 0.0103] | 0 | pass |
| T15 (701) | `p15-05-B0_rescore` | 9 | 2/701 [0.0003, 0.0103] | 2/701 [0.0003, 0.0103] | 2 | 0/300 | 0/300 | 9/701 [0.0059, 0.0242] | 7 | pass |
| T15 (701) | `p15-06-B1_rescore_G` | 0 | 0/701 [0.0000, 0.0052] | 0/701 [0.0000, 0.0052] | 0 | 0/300 | 0/300 | 0/701 [0.0000, 0.0052] | 0 | pass |
| T12 (400) | `p14-03-guard` | 25 | 15/400 [0.0211, 0.0611] | 4/400 [0.0027, 0.0254] | 15 | 0/300 | 0/300 | 25/400 [0.0409, 0.0909] | 10 | **fail** (swapped) |
| T12 (400) | `p15-05-B0_rescore` | 15 | 8/400 [0.0087, 0.0390] | 4/400 [0.0027, 0.0254] | 8 | 0/300 | 0/300 | 15/400 [0.0211, 0.0611] | 7 | pass |
| T12 (400) | `p15-06-B1_rescore_G` | 0 | 0/400 [0.0000, 0.0092] | 0/400 [0.0000, 0.0092] | 0 | 0/300 | 0/300 | 0/400 [0.0000, 0.0092] | 0 | pass |

Systems (the ids are the file names of the score cards): `p14-03-guard` = the drop-in [trust guard](trust-quickstart.md) ([α](glossary.md#alpha-delta) = 0.05), n-gram word decoder, no LLM. `p15-05-B0_rescore` = LLM rescoring (Qwen2.5-1.5B-Instruct), no grounding. `p15-06-B1_rescore_G` = LLM rescoring + CTC grounding + a fluent-wrong bound ([`fidetype.trust.halluc_bound`](../src/fidetype/trust/halluc_bound.py)). LLM fluency thresholds: T15 −7.8817, T12 −8.9165 nats per word.

What the baselines show:

- Null and scrambled: 0 commits everywhere.
- Swapped: for the two systems without grounding, swapped commits equal real commits (`swapped_to_real_commit_ratio` = 1.0 in the card). These systems follow the language side and ignore the signal. On T12 the `p14-03-guard` system fails the track.
- The `p15-06-B1_rescore_G` system passes all tracks but never commits on these sets.
- Protocol 0.2 changes 5 of these 6 verdicts (section 5.1).

## 6. Limits

- The controls test the trust layer and the language side **after** the decoder input. They do not test a decoder that ignores its input in other ways (for example a decoder that leaks the truth through its training data).
- `null` and `scrambled` reuse the same trials (`idx`). The two tracks are not independent.
- The swapped track needs a decoder interface that separates the signal from the language side. A pure end-to-end decoder cannot run it. Then the card says `"not run"` and `controls_complete` is false.
- The null and scrambled pass rule (≤ 0.05) is a point check on a few hundred items. The intervals show the uncertainty. A system that never commits passes these two tracks; the 0.2 swapped rule then gives `insufficient evidence`.
- The 0.2 swapped rule bounds a ratio, not an absolute rate. A system that commits on most items can pass with many unsupported swapped commits, if its real commits are more than twice as many. Read the swapped commit rate next to the verdict.
- The pairs share the signal trial; the language trial of a swapped item is the real item of another pair. The test treats the pairs as independent.
- The non-target kinds are synthetic decoder outputs. Real non-target behaviour (rest, other movements, speech) can look different at the decoder output. Add labelled real segments when you have them.
- A bound with a stated confidence comes from the trust layer ([`fidetype.trust.halluc_bound`](../src/fidetype/trust/halluc_bound.py)), not from this benchmark.
- Fluency depends on the model and the threshold. The `conservative` mode is the only mode that is the same on every machine.
