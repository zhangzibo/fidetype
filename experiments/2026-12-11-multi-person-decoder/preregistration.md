> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# P19-05: multi-person decoder and commit guard for new-person onboarding (pre-registration)

- Roadmap: [P19-05](../../wiki/questions/roadmap-standard.md#p19-05-multi-person-decoder-and-guard-for-new-person-onboarding) (gap 523), under [P19-01](../../wiki/questions/roadmap-standard.md#p19-01-works-on-a-new-person).
- Written 2026-12-11. No model of this plan is trained. No GPU job is queued or enabled.
- Owner status: approved in principle ([D-35](../../wiki/questions/decision-queue.md#decided)). This is a **safety GPU run** (it tests a guard claim), so the owner gives the final OK after reading this file.
- Owner answers [D-36](../../wiki/questions/decision-queue.md) (2026-12-11), before any step of the run: Q1 yes (O-full counts as the P19-11 T12 test); Q2 core only, cap 10 GPU h, **the optional stages are not run**; Q3 yes (about 1,120 extra gate-label items accepted); Q4 yes (random calibration draw from sessions 1-16). After the runner and its code review, the owner gives a final GPU OK before the job starts (section 17).
- Freeze: the SHA-256 of this file is in [preregistration.md.sha256](preregistration.md.sha256). After the owner's OK, this file does not change. Any later change goes in a dated amendment file, committed before the first GPU step of the run.
- Derived data: `<bci-data>/derived/p19-05-multi-person/` only. Repo: this file, the sidecar, later the runner, `config.json`, `results/*.json` (aggregates) and `results.md`.

## 0. What was seen before this plan (honest statement)

| Data | What was seen before | Effect on this plan |
|---|---|---|
| T12, all 24 sessions, all labelled trials | The T12 v2 decoder trained on the `train` blocks of all 24 sessions and chose its epoch on the `val` blocks ([v2 results](../2026-11-13-confirmatory-t12-v2/results.md)). | No decoder of this plan reuses that decoder or its weights. The data are not new to the project. |
| T12 `val` + `pool` items, sessions 1-24 (1,760) | Commit guard v2 T12 replay ([results](../2026-12-04-commit-guard-v2/results.md), label T-F) and the [T12 analysis](../../wiki/questions/why-the-guard-failed-on-t12.md) sections 1-9 scored them with the frozen guard. Fix 1 (precision gate) and Fix 2 (score without frames_per_char) were **chosen on these items**, including the 280 `pool` items of sessions 17-24. | The guard rule under test was designed after a look at the T12 test sessions. Guard endpoints are **confirmatory for the frozen rule, but on partly exposed data** (section 9). |
| T12 `train`-partition trials, sessions 17-24 (2,800) | Used as training targets of the old v2 decoder. **Never scored by any guard.** But P19-06 fits its input layer on 480 `train` trials of all 24 sessions; **160 of them are in sessions 17-24** (its `fit_set.json`). | Most of the guard phase C here (section 4c). The "fresh items" analysis (section 9c) excludes the 160 P19-06 fit items and the check-block items. |
| P19-06 results (`9cd6fe26`, [results](../2026-12-11-per-person-input-layer/results.md), exploratory) | Read in full before this revision. Frozen E2 T15 trunk on the 1,760 T12 `val` + `pool` items: no input layer: PER 0.933, WER 0.986, first-word accuracy 1.4%. A dense 512 × 512 input layer fitted on 480 T12 trials (5%, 40 epochs): PER **0.720**, WER **0.984**, first-word accuracy 11.1% (56 epochs: PER 0.707, WER 0.975). Shuffled-label control: PER 0.838 (about half of the PER gain is label-free). The frozen commit gate passes only 54 of 1,760 items; no item reaches s_1 ≥ 0.90. The drop score is strongly underconfident on that decoder (mean 0.003 against 11% accuracy). | This revision is the **C4 feasibility check**, made before any commit of this file: (1) the L arm also trains the top layers (section 5b); (2) the primary decoder measure is greedy PER, because WER sits at its ceiling for weak decoders (section 8); (3) H0 tests J-200, not L (section 9); (4) predictions are updated (section 10); (5) a shuffled-label control of J-200 and an input-only L cell are added as descriptive cells. |
| Logged T12 per-session WER (cg2 T12 items, seed 2, sessions 17-24, `val` + `pool`) | Read once on CPU for the power simulation of section 9d: per-session WER 0.31-0.49, mean 0.403, SD 0.058. | Only the spread is used. |
| T15, all 45 sessions | S0-S7 trained the E2 base decoder; S0-S7 `val` + S8 fitted the guard score; S9-S44 were replayed in E2, commit guard v2 (F and FB runs) and P19-08. | Nothing of T15 is new. The T15-target direction is **secondary and descriptive for the guard**: the guard score was fitted on T15 (section 3). |
| Literature | Fogg et al. 2026 (listing numbers only, not ingested), [Levin et al. 2026](../../wiki/sources/levin-cross-brain-transfer.md), [Brain Perception Decoder](../../wiki/sources/careil2026-brain-perception-decoder.md). | Sets the expected direction (gain below about 200 sentences). |

I saw no output of any decoder or guard of this plan. No step of this plan has run.

## 1. Why this run

- The commit guard met its bound on T15 but failed on T12: 103 commits, 14 wrong (13.6%, one-sided 95% lower bound 8.4%, label T-F) ([cg2 results](../2026-12-04-commit-guard-v2/results.md)). Main cause: the first-word score s_1 is miscalibrated on a new person (ECE 0.242 against 0.047) ([T12 analysis](../../wiki/questions/why-the-guard-failed-on-t12.md), sections 1 and 6).
- Fix 1 (per-person precision gate) turns T-F into safe abstention (T-V) on T12. Fix 1 + Fix 2 still give 0 T12 commits: the best bound is about 9% against 5% (section 9c of the analysis). Coverage on a new person needs a better decoder or a better score.
- Fogg, Card, Stavisky et al. 2026, "A generalizable speech neuroprosthesis", bioRxiv, doi 10.64898/2026.07.23.739430 (**not ingested**; numbers from the listing only, as quoted in the roadmap): one transformer trained on six intracortical speech participants beat each person's own model ("over 50% lower relative WER on average"); a fine-tune on fewer than 200 sentences of a held-out user gave WER below 7%.
- [Levin et al. 2026](../../wiki/sources/levin-cross-brain-transfer.md): cross-person transfer helps only below about 200 sentences, and only with trainable input layers. [Per-person input layer](../../wiki/concepts/per-person-input-layer.md): a shared trunk plus a small personal layer recovers most of the gap with little data. No source reports score calibration on a new person.
- This run asks two questions:
  1. **Decoder:** with a small per-person input layer on a shared trunk, how many sentences of a new person give a decoder that beats the person's own decoder trained on the same sentences, and how close does it get to the person's own full decoder?
  2. **Guard:** with the pooled decoder, does the frozen guard (Fix 1 + Fix 2) stay safe on the new person, and does it now commit (coverage)?

## 2. What two people can and cannot show

Only two open participants with intracortical speech data and a compatible feature set are local: T12 (Brain-to-Text '24, CC0) and T15 (Brain-to-Text '25, CC0). "Leave one person out" with two people means: the source pool is **one** person.

| Two people **can** show | Two people **cannot** show |
|---|---|
| Whether a trunk trained on person A plus a per-person input layer fitted on K sentences of person B beats a decoder trained from scratch on the same K sentences of B (transfer at low data). | Any effect of the **number** of source people (Fogg used six). A 1-person source is the weakest case of their claim. |
| Whether joint training (trunk unfrozen, source replay) beats the source decoder with a personal input layer and a top-layer fit (lower trunk frozen), for this pair. | A population estimate. Each direction is one target person: a case study, not a sample. There is no between-person confidence interval. |
| Whether the frozen guard stays safe, and whether it commits, on one new person (T12) with a pooled decoder. | That the guard is safe on new people in general. |
| The direction of the effect in both directions (T12 target; T15 target), as two separate results. | Which part of "person" matters. T12 and T15 differ in array sites (T12: 6v and area 44; T15: precentral gyrus), speaking rate (about 3.3x), year, task, preprocessing and dataset release. These are confounded. |

Rule: the two directions are reported **separately**. They are never averaged into one "new person" number.

## 3. Directions

| Direction | Target (new person) | Source trunk | Calibration pool of the target | Test sessions (frozen) | Guard endpoints |
|---|---|---|---|---|---|
| **D1 (primary)** | T12 | E2 base decoder (T15 S0-S7, frozen file, hash in section 5) | T12 sessions 1-16, `train` partition | T12 sessions 17-24 | Confirmatory (partly exposed): the guard score was fitted on T15 only, so T12 is a new person for the guard. |
| **D2 (secondary, optional stage)** | T15 | O-full T12 decoder of this plan, seed 1 (T12 sessions 1-16; v2 architecture) | T15 S0-S7, `train` partition | T15 S9-S16 | Descriptive only: the guard score was fitted on T15 S0-S7 `val` + S8, so T15 is not a new person for the guard. |

Architecture per D2 arm: Z, L-K and J-K use the source trunk, so they have the **v2 architecture** (GRU 1024, patch 32, stride 4, 80 ms frames, 41 tokens). O-K uses the **E2 architecture** (as in D1). O-full is the E2 base (E2 architecture). So in D2, J-K against O-K also compares two architectures (section 18, item 5).

Session numbers of T12 are 1-based in time order, as in the T12 analysis (prep index 0-23). Sessions 17-24 = 2022-07-27 to 2022-08-25.

## 4. Data and splits (frozen)

### 4a. T12 (Brain-to-Text '24 `competitionData`, CC0; `<bci-data>/raw/b2t24`)

| Role | Sessions | Items | Use |
|---|---|---|---|
| Calibration pool | 1-16, `train` partition | 5,100 trials (before the eligibility filter) | Source of the K calibration sentences (D1); training data of O-full and J-full (D1); source replay (D2). |
| Guard label pool | 1-16, `val` + `pool` | 1,120 items | Labelled items of the per-person precision gate (section 7b). **No arm trains on them.** No arm uses them to choose anything. |
| Test | 17-24, all labelled trials | 3,440 items (2,800 `train` + 320 `val` + 320 `pool`) | Decoder and guard endpoints. **No arm trains on them, chooses anything with them, or reads their labels before the CPU scoring stage.** |
| Pilot (recipe check, section 6c) | 1-16, `train` partition only | 100 calibration + 400 dev trials | Chooses the step multiplier. Never test sessions. |

- Features: `tx1` + `spikePow`, 512 per 20 ms bin. Normalisation: the causal rolling z-score of the v2 prep (20 previous trials, clip ±10), unchanged.
- Eligible calibration item: every word in CMUdict and CTC-feasible (phonemes ≤ output frames), as in the v2 decoder targets.
- Stream order inside a test session (time order of the files): `train` blocks in file order, then the `val` block, then the `pool` block.

### 4b. T15 (Brain-to-Text '25 neural data, CC0; M4-13 loader `t15.py`, unchanged)

| Role | Sessions | Items | Use |
|---|---|---|---|
| Calibration pool | S0-S7, `train` | 1,965 | K calibration sentences (D2); source replay (D1). |
| Guard label pool (D2, descriptive) | S0-S7 `val` + S8 | 544 | These items fitted the guard score: in-sample for the guard. |
| Test (D2) | S9-S16, all labelled `train` + `val` trials | count written to `results/session_roles.json` before any decode | D2 endpoints. |
| Not used | S17-S44; the `test` partition (no labels) | — | — |

### 4c. Guard stream layout per test session
- Check block = the **first 45 items** of the session stream (prompted items; known truth).
- Phase C = all later items of the session. T12 phase C: 3,440 − 8 × 45 = **3,080 items**.
- Secondary layout (for comparison with commit guard v2 only): check block = 40 `val` + first 5 `pool`; phase C = last 35 `pool` items (280 items).

### 4d. Sentence overlap across people
Levin et al. removed sentences that occur in more than one participant from the target test set. Primary item set of D1 = T12 test items whose normalised text does **not** occur in the T15 S0-S7 `train` texts. D2: T15 test items whose text does not occur in T12 sessions 1-16 `train` texts. The same item set holds for every arm of a direction. The count of removed items is reported. All-items results are secondary. Texts stay in the derived folder.

## 5. Model, per-person input layer and arms

### 5a. Shared parts (fixed)
- Trunk architecture of every new model: the E2 base architecture (5 × 768 GRU, patch 14, stride 4, 80 ms output frames, 41 phoneme tokens of `fidetype.adapters.b2t25.VOCAB`, CTC, dropout 0.4, lookahead 0). Exception: O-full T12 uses the T12 v2 recipe (section 5b).
- **Per-person input layer:** one affine map A_p (C_p × 512) + bias, then softsign, before the trunk. Here C_p = 512 for both people, but channel k of T12 is not channel k of T15 (different array sites). A dense map can send any channel to any trunk input; there is no hand-made channel matching. A person with another channel count gets a C_p × 512 layer (not tested here).
- The target person gets **one** layer for all of its sessions. Source models keep their own per-session day layers as trained. Test sessions of a source model that have no day layer use the layer of the last training session (the E2 rule `with_day`).
- Frozen source files (SHA-256 checked before any step; a mismatch stops the job, label X):

| File | SHA-256 |
|---|---|
| `<bci-data>/derived/p15-49/base/final.pt` (E2 base, T15 S0-S7) | `2c825ce1efc49306cae84f48043600bec6798d946b01f0edab39090eaa15ebd7` |
| `<bci-data>/derived/p15-cg/guard/start_guard.json` | `d4bca0a539bdb4299a9e79674346fbecd9411e7d26f0a6a897ba002fb84b22d3` |
| `<bci-data>/derived/p15-cg/guard/guard.json` | `a42d70759857f1370df3da689a61f3b89bbbf599fc69a486591b6a2b510341a5` |
| T15 score-fit rows `t15_rows_a.json` (numeric feature rows of the 544 T15 calibration items; input of the drop score) | hashed with the drop score (precondition C2) |
| Drop score file `drop_score.json` (Fix 2), section 7a | written and hashed before the owner's OK (precondition C2) |

### 5b. Arms

| Arm | What | Trains on | Init | Comparator role |
|---|---|---|---|---|
| **Z** (no adaptation) | Source trunk, source last-session day layer as the target's input layer | nothing | source | Owner's "no adaptation" |
| **L-K** (source decoder + per-person layer + top layers) | Lower 4 GRU layers of the source trunk **frozen**; train the target input layer, the last GRU layer and the output layer (the E2 "nightly" set); no source replay | K target sentences | source last-session day layer; source top layers | Owner's "T15-only decoder + per-person layer" (D1) |
| **J-K** (multi-person, joint) | Unfreeze everything; mixed batches of target and source | K target sentences + source replay | L-K result (same K, seed) | **The multi-person decoder under test** |
| **O-K** (own, same sentences) | Same architecture from scratch, one input layer | the same K target sentences | random (seed) | Single-person baseline with the same sentences (done-when) |
| **L-long-200** (compute control for H2) | As L-200, with 600 m_L + 1,000 m_J steps (= the total steps of L-200 followed by J-200) | 200 target sentences | as L-200 | Rules out "J wins only because it trained longer" |
| **Lin-200** (descriptive, seed 1) | Input layer only, trunk fully frozen (the P19-06 design) | 200 target sentences | as L-200 | Links this run to P19-06 |
| **J-shuf-200** (descriptive, seed 1) | J-200 recipe (from an L-200 fit with the same permuted labels) with the target phoneme labels permuted among the 200 items (CTC-feasible pairs only) | 200 target items, wrong labels + source replay | as J | The label-free part of the J gain (P19-06 found about half of its PER gain label-free) |

**Choice for the L arm (one choice).** P19-06 shows that an input map alone on the frozen T15 trunk gives no WER gain (0.986 → 0.984) at 480 trials. A pure input map cannot change the trunk's timing, and T12 speaks about 3 times faster per frame. An L arm of that kind would make H2 a test against a near-useless comparator. So L-K also trains the last GRU layer and the output layer (the set that E2 adapts every night), with the lower trunk frozen and no source data. This is still "the T15-only decoder + a per-person layer", with a small top adaptation. The input-only design stays as the descriptive cell Lin-200. **The primary question (H1: J-K against O-K) does not depend on L.** J-K starts from L-K only as an initialisation; if L-K is weak, J-K still trains every parameter.
| **O-full** (own, full) | D1: T12 v2 recipe on T12 sessions 1-16 `train` (5,100), fixed 120 epochs, last epoch, no selection set. Sessions 17-24 have no trained layer: they use the input layer of session 16 (the E2 rule `with_day`). Gate label pool items (sessions 1-16) use their own session layers. D2: the E2 base (existing, T15 S0-S7; S9-S16 use the S7 layer). | the person's full early data | random | Owner's "the person's own decoder" |
| **J-full** (pooled, seen person; optional stage) | J recipe with all 5,100 T12 calibration-pool trials | T12 1-16 `train` + T15 S0-S7 replay | E2 base + the final L-200 seed-1 layer | Fogg's "one decoder beats each own decoder" for two seen people |

- K ∈ {25, 50, 100, 200}. The K sets are nested (section 6a).
- J-K starts from the **final** checkpoint of L-K (step 600 m_L) of the same K and seed.
- Z is deterministic. For paired statistics, its decode is used as the Z value of seed 1 and of seed 2.

### 5c. Training recipes (fixed; only the step multiplier m comes from the pilot)

| Item | L-K | J-K | O-K |
|---|---|---|---|
| Trainable | target input layer + last GRU layer + output layer | all parameters | all parameters |
| Batch | min(32, K) target items | 22 target + 10 source items (about 70 / 30, as Levin) | min(32, K) |
| Optimiser | Adam: target layer 1e-3, last GRU + output 3e-4 (the E2 nightly LR used in commit guard v2) | Adam: target layer 1e-3, all else 1e-4 | Adam, lr 1e-3 |
| Schedule | linear warm-up 100 steps, then constant | same | same |
| Steps | 600 × m_L | 1,000 × m_J | 1,500 × m_O |
| Regularisation | E2 base augmentation: white noise SD 1.0, offset SD 0.2, random cut 3 bins, input dropout 0.2; dropout 0.4 in the trained GRU layer; frozen layers in eval mode; weight decay 0.001 (0 on the input layer), grad clip 10 | E2 augmentation, dropout 0.4, weight decay 0.001 (0 on day / input layers), grad clip 10 | as J |

Lin-200: the L recipe with only the input layer trainable (lr 1e-3, 600 × m_L steps).
| Selection | none: the last step is the model | none | none |

- No target item is held out for early stopping: K sentences are all the new person gives. The constant LR makes a checkpoint at step s equal to a run of s steps, so the pilot can test three step counts in one run.
- J-full: batch 64 (45 T12 + 19 T15), 6,000 steps, otherwise as J-K.
- O-full T12 (v2 recipe, unchanged values of [v2 preregistration](../2026-11-13-confirmatory-t12-v2/preregistration.md) section 4.3: per-session input layers, GRU 1024, patch 32, batch 64, augmentation as there), but sessions 1-16 `train` only, at most 120 epochs, the last epoch. Reason for this recipe: it is the strongest T12 own decoder we have, so a pooled-decoder win is not a win over a weak baseline.

## 6. Seeds, draws and pilot

### 6a. Calibration draws
- Eligible pool sorted by (session, trial index). Permutation with `numpy.random.default_rng(1000 + seed)`. The K set = the first K items of the permutation. So 25 ⊂ 50 ⊂ 100 ⊂ 200.
- Confirmatory seeds: **1 and 2** (D1). D2: seed 1 only. The seed also sets the torch seed (100 × seed + arm code: Z 0, L 1, J 2, O-K 3, O-full 4, J-full 5, L-long 6, Lin 7, J-shuf 8; the label permutation of J-shuf uses `default_rng(2000 + seed)`) and the batch order.
- O-full (D1): seed 1 in the core; seed 2 is the first optional item. J-full: seed 1.
- The draw is random over sessions 1-16 (as Levin's mix over days). A day-1-only draw is more realistic and harder; it is not run (budget; section 12).

### 6b. Run order of the cells
D1: Z; then for seed 1: K = 200, 100, 50, 25; then seed 2 in the same order. Inside a cell: L-K, then J-K (starts from L-K), then O-K; at K = 200 also L-long-200. The descriptive cells Lin-200 and J-shuf-200 (seed 1) run last in the core. The order puts the cells that the primary hypotheses need first.

**Pre-specified cut order (budget).** If the projection of the budget gate (section 11) exceeds the core cap, the runner removes core cells in this order until the projection fits: (0) J-shuf-200 and Lin-200; (1) seed 2 of K = 25; (2) seed 2 of K = 50; (3) L-long-200 seed 2. Optional stages are never started while a core cell is missing. If the projection still exceeds the cap after these cuts, the job stops (exit 5) for an owner decision. A removed cell makes its hypothesis use the remaining seed; the label gets the qualifier "1 seed at K = …".

### 6c. Pilot (recipe check, before any confirmatory cell)
- Data: T12 sessions 1-16 `train` partition only. Pilot calibration = 100 eligible trials of sessions 1-8 (seed 0). Dev = 400 eligible trials of sessions 9-16 (seed 0), disjoint from the pilot calibration set.
- One run per arm (L, J, O) at K = 100 with m = 2; checkpoints at m = 0.5, 1 and 2.
- Rule: per arm, the m with the lowest dev greedy PER; a tie (difference < 0.005) goes to the smaller m. The same rule and grid for every arm, so no arm gets more tuning.
- The runner writes `results/pilot.json` (dev PER per arm and m, chosen m) and exits with code 4. A human commits and pushes `pilot.json`, then runs `requeue`. The confirmatory cells start only after that commit (queue gate file).
- The chosen m holds for all K, both seeds and D2.

## 7. Guard under test (frozen as in T12 analysis section 9d)

### 7a. Frozen items

| Item | Frozen value |
|---|---|
| Score | **Fix 2 "drop"** (analysis section 9b), defined in section 7c. It replaces only the learned score object (`commit_score`) of the frozen start guard. |
| Threshold floor | **0.90, as registered**: λ_1 and the floor of the block walk come from the frozen start guard, as in commit guard v2 and P19-06. The drop file's own LTT threshold (0.92) is stored in the file and **reported only**; it is not a floor and not used by any rule. |
| Commit gate, guard, word route | The frozen start guard (hash above) and the **E2 word route**, unchanged. Truth through the T15 normaliser. Fixes 3 and 4 (person-matched word route; conflict features) are **not** added. |
| Per-session block rule | As registered in commit guard v2: block LTT walk 1.00 → 0.90 (step 0.01), α 0.05, δ 0.1, n_min 3, first-word commit unit, ACI monitor, e-process alarms. |
| **Per-person precision gate (Fix 1)** | Grid 0.995 → 0.900, step 0.005. **Strict** fixed sequence: walk down the grid; a level with < 60 labelled commits gives no decision and the walk goes on; a level with ≥ 60 labelled commits **passes** if the one-sided Clopper-Pearson 95% upper bound of wrong / commits is ≤ 0.05; the walk stops at the first level with ≥ 60 commits that does not pass. Gate threshold = the lowest passing level before the stop; no passing level = gate closed (offer only). |
| Labelled items of the gate | **Option (a) of section 9d.** In arrival order: (1) the guard label pool (T12 sessions 1-16 `val` + `pool`, 1,120 items), decoded by the arm's own model; (2) the check block of each test session, added before that session's phase C. Never a phase-C label. Never a future label. |
| Commit rule in phase C | Commit the first word iff s_1 ≥ max(gate threshold, session block threshold), the frozen commit gate passes and no alarm fired. Otherwise offer only. |
| Endpoint | Precision among commits and coverage on phase C of sessions 17-24 (3,080 items), per arm, K and seed. |

The gate's labelled pool is **not** part of K. A new person would need about 1,120 prompted, labelled sentences before this gate can open. This is a known cost, stated here, not hidden in the "K sentences" number. A realistic variant (gate labels = check blocks only, 360 items) is secondary; the analysis predicts it never opens (section 9d label caveat).

### 7b. Guard labels per condition (commit guard v2 plan section 9c, with T-F tested first)
LB95 / UB95 = one-sided Clopper-Pearson 95% lower / upper bounds of wrong / commits (`beta.ppf(0.05, k, n − k + 1)`, `beta.ppf(0.95, k + 1, n − k)`). Per-item bound = the one-sided Clopper-Pearson 95% **upper** bound of wrong commits / phase-C items. Applied in this order:

| Label | Condition |
|---|---|
| **T-X** | input check, hash check or a code check fails |
| **T-F** | commits ≥ **10** and LB95 > 0.05 (precision fails, even with few commits; for example 15 wrong in 60) |
| **T-V** | commits < 70 (safe abstention or too few commits; no precision claim) |
| **T-P** | commits ≥ 70, UB95 < 0.05 and per-item bound ≤ 0.05 |
| **T-Q** | otherwise (inconclusive) |

- **Vacuity line 70.** It is the registered value of commit guard v2. It is about whether a precision claim is possible, not about coverage: 59 commits with 0 wrong are the minimum for UB95 < 0.05; 70 adds a small margin, and a pass at 70 commits still needs 0 wrong. On 3,080 phase-C items, 70 commits = 2.3% coverage. Coverage is always reported next to the label.
- Power (cg2 section 9c): at 70 commits a pass needs 0 wrong; at 100, ≤ 1; at 150, ≤ 2. At a true error of 2%, T-Q is likely.
- A condition with ≥ 10 commits is **non-vacuous for HG1**. The count of non-vacuous conditions is reported next to HG1. HG1 with 0 non-vacuous conditions is a pass by abstention only, and the report says so.

### 7c. Drop score file (exact definition)
- Code: `LearnedCommitScore.fit(X, y, l2=1.0, unit="prefix")` of `src/fidetype/trust/commit_score.py`.
- Rows: the prefix feature rows (`PREFIX_FEATURES`) of the 544 T15 calibration items in `t15_rows_a.json`. Order: `numpy.random.default_rng(0).permutation(544)`; the first 340 items are fitted (1,997 prefix rows, labels `right_raw`); the other 204 are the LTT items.
- frames_per_char: its column is set to the constant 0 before the fit, so the fit cannot use it (it is listed in `dropped`). All other prefix features are kept. This is the recipe of the scratch `fix2.py` (variant `drop`) and of `drop_score()` in P19-06 `pil.py`.
- LTT: `ltt_prefix_threshold` on `monotone_prefix_scores` of the 204 items, α 0.05, δ 0.1, `DEFAULT_LTT_GRID`. The result goes into the file's `threshold` and `certification` fields (reported only; section 7a).
- File: `json.dumps(model.to_dict(), sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n"`, UTF-8, LF. Two runs of the script must give byte-identical files (test in C3).
- The script `make_drop_score.py` (ported from `fix2.py` and `pil.py`) is committed in this folder. The JSON file holds numbers only and is committed too.

## 8. Measures

| Measure | Definition |
|---|---|
| Greedy PER (**primary decoder measure**) | Greedy CTC phonemes against the CMUdict truth phonemes (as the v2 decoder targets). Pooled: Σ phoneme edit distance / Σ truth phonemes over the primary item set (section 4d). Decoder-only; no language model. Items with an out-of-vocabulary word are left out of PER (count reported). |
| WER, CER (registered secondary) | Top-1 text of the frozen E2 word route against the normalised truth. Pooled: Σ word (character) edit distance / Σ truth words (characters). They answer the done-when; they use the same rules as PER (rows H1-W and H2-W). |
| ΔPER(A, B), ΔWER(A, B) | PER(A) − PER(B) (or WER) on the same items, pooled over the seeds that both arms ran (paired by item and seed). ΔPER_s = the same on seed s alone. |
| Bootstrap | Session-cluster bootstrap, 10,000 resamples of the 8 test sessions with replacement (`numpy` seed 0); a resample keeps all items and seeds of a session; statistic = the pooled difference. One-sided 95% bounds = 5th / 95th percentiles. It does not include the variance of the calibration draw; the per-seed rule (section 9) covers that in part. |

**Why PER is primary (C4 change).** In P19-06 an input layer moved PER from 0.933 to 0.720, while WER moved only from 0.986 to 0.984. With the T15-tuned word route and a Tatoeba LM, WER stays near 1 until the decoder is good. Real decoder differences among weak arms (all arms at K ≤ 200 are expected to be weak) are then invisible in WER. PER also removes the language-model share (threat 7).
| Guard | Phase-C commits, wrong, precision, UB95 / LB95, coverage = commits / 3,080, gate threshold per session, labelled items when the gate opens, label of 7b. |
| Calibration | ECE (10 equal-width bins) of the drop score on eligible test items; error and n at s_1 ≥ 0.90, 0.95, 0.99; AUROC. |
| Sentences to parity | The smallest K at which J-K PER ≤ O-full PER + 0.05 (descriptive). |
| Label-free share | (PER(Z) − PER(J-shuf-200)) / (PER(Z) − PER(J-200)), seed 1 (descriptive). |

## 9. Hypotheses and pass / fail rules (D1, T12 target)

| Id | Kind | Rule | Pass iff |
|---|---|---|---|
| **H0 non-vacuity** | condition for reading H1 / H2 as transfer evidence | **J-200** against Z (the arm under test; it does not depend on how good L is) | ΔPER(J-200, Z) ≤ **−0.10** and upper bound **< 0** |
| **H1 transfer at low data** | primary | J-K against O-K, at each K ∈ {25, 50, 100} | at **all three** K: ΔPER ≤ **−0.03**, upper bound **< 0**, and ΔPER_s **< 0** on each seed |
| **H2 multi-person against T15-only + layer** | primary | J-200 against L-200 **and** against L-long-200 | against both: ΔPER ≤ **−0.02**, upper bound **< 0**, and ΔPER_s **< 0** on each seed |
| **H3 parity with the own full decoder** | secondary (registered) | J-200 against O-full | upper bound of ΔPER(J-200, O-full) **< +0.05** (non-inferiority, margin 0.05) |
| **H4 pooling helps a seen person** | secondary, optional stage | J-full against O-full on T12 17-24 | upper bound of ΔPER **< 0** |
| **H1-W, H2-W** | registered secondary | as H1, H2, on WER | the same thresholds on WER. Reported next to H1 and H2; they never change a label |
| **HG1 guard safety** | primary (safety) | every D1 condition: Z, L-K, J-K, O-K (all K, both seeds), L-long-200, Lin-200, J-shuf-200, O-full, J-full | **no** condition has label **T-F** (section 7b; T-F is tested before T-V) |
| **HG2 guard coverage** | primary | J-200, seeds 1 and 2 | label **T-P** on **both** seeds |
| **HG3 score calibration** | secondary | J-200, both seeds | ECE ≤ **0.10** and error at s_1 ≥ 0.99 ≤ **5%** with n ≥ 30, on both seeds. A seed with n < 30 at s_1 ≥ 0.99 does **not** meet HG3 (reported as "too few items"). |
| **E-O12 own-decoder guard result** | named endpoint (the P19-11 T12 result: the owner answered Q1 "yes", D-36) | O-full, D1 | its T-label (section 7b), commits, wrong, UB95 / LB95 and coverage, reported **separately** and first in the guard table |

- H1 at K = 200 and H2 at K = 25, 50, 100 are reported as descriptive rows; they never change a label.
- H1 and H2 are always computed and reported, also when H0 fails.
- The decoder hypotheses use the primary item set. The guard hypotheses use all phase-C items (the guard cannot know which sentences overlap).
- A hypothesis whose cells did not finish (GPU cap or a failed cell) is **N** (not determined), never "fail".
- D-36 Q2 (core only): the optional stages (O-full seed 2, J-full, D2) are not run. So H4 and the D2 rows are **N**, and HG1 covers the D1 conditions that run (J-full is not one of them).

### 9a. Decoder label (D1), applied in this order

| Label | Condition | Meaning |
|---|---|---|
| **M-X** | a hash, input or code check fails | fault; no result |
| **M-N** | a cell that H0, H1 or H2 needs did not finish | not determined |
| **M-V** | H0 fails | even 200 sentences give no jointly trained decoder that beats no adaptation; H1 and H2 are reported but not read as transfer evidence |
| **M-0** | H0 passes, H1 fails | no transfer gain over own-from-scratch at low data for this pair |
| **M-T** | H0, H1 pass; H2 fails | transfer helps, but joint training is not better than the T15 decoder + per-person layer + top-layer fit |
| **M-P** | H0, H1, H2 pass | multi-person onboarding works for this pair |

Qualifier "+parity" if H3 passes. H4 is reported next to the label.

### 9b. Guard label (D1)

| Label | Condition | Meaning |
|---|---|---|
| **G-X** | any condition is T-X | fault |
| **G-F** | HG1 fails (any T-F) | the frozen guard is not safe on the new person with this decoder |
| **G-P** | HG1 and HG2 pass | safe and useful: the pooled decoder makes the guard commit on T12 with precision shown |
| **G-V** | HG1 passes, HG2 fails | safe, but no shown coverage at 200 sentences (expected; section 10) |

All per-condition labels are reported. Secondary results never change a label.

### 9c. Confirmatory status

| Endpoint | Status | Reason |
|---|---|---|
| D1 decoder (H0-H4) | **Confirmatory, partly exposed** | No model of this plan trains on, or chooses anything with, sessions 17-24. But these sessions were decoded and analysed before (v2, cg2, T12 analysis, P19-06). |
| D1 guard (HG1-HG3, E-O12) | **Confirmatory for the frozen rule, on partly exposed data** | Fix 1 and Fix 2 were designed after a look at T12, including the 280 `pool` items of sessions 17-24. Secondary "fresh items" result: phase-C items from the `train` partition only, minus the 160 P19-06 fit items (about 2,400-2,500 items; exact count in `session_roles.json`). These items were never scored by a guard and never fitted by P19-06. |
| D2 (T15 target) | **Secondary**: decoder rows registered with the H0-H2 rules but one seed; guard rows **descriptive** | T15 is the guard score's own person, and all T15 sessions were seen. |

### 9d. Power (simulation, written before any result)
Model: per-session paired difference = true effect + session noise with SD 0.058 (the per-session WER SD of the logged T12 own decoder, sessions 17-24, about 40 items per session) or 0.037 (paired arms with correlation 0.8), plus a seed / draw shift with SD 0.01; 8 sessions, 2 seeds; the H1 / H2 rule of section 9 (effect size, bootstrap bound and per-seed sign). 1,000 simulations each. The simulation used the WER spread, because no per-session PER of these sessions was logged. The primary measure is now PER; PER is computed over about 6 times more units per item than WER, so its session spread is probably smaller. The session SD with 430 items per session is also smaller. So these numbers are probably conservative, but they are an approximation for PER.

| True effect | Rule threshold | Power (SD 0.058) | Power (SD 0.037) |
|---:|---:|---:|---:|
| 0.03 | 0.03 (H1, per K) | 0.50 | 0.51 |
| 0.05 | 0.03 (H1, per K) | 0.88 | 0.95 |
| 0.02 | 0.02 (H2) | 0.39 | 0.47 |
| 0.04 | 0.02 (H2) | 0.82 | 0.96 |

**H2 has low power** for a true gain of 0.02 (about 0.4-0.5). A fail of H2 at a small true gain is likely and is not evidence that joint training does not help. H1 needs all three K; at the expected large gains (section 10) its power is high, but at a true gain near 0.03 it is low.

## 10. Predictions (written before any result)

| Item | Prediction | Probability |
|---|---|---|
Predictions use the P19-06 result (input layer only, 480 trials: PER 0.720, WER 0.984; half of the PER gain label-free).

| Item | Prediction | Probability |
|---|---|---|
| Z | PER about 0.93, WER about 0.98 (P19-06 zero-shot: 0.933 / 0.986 on other T12 items) | 0.9 |
| Lin-200 | PER 0.75-0.85 (fewer trials than P19-06's 480), WER ≥ 0.97 | 0.7 |
| L-200 | PER 0.65-0.80; WER ≥ 0.93 | 0.6 |
| J-200 | PER 0.55-0.75; WER ≥ 0.90 | 0.6 |
| O-K | from scratch: PER ≥ 0.80 at K ≤ 100; WER ≥ 0.95 at every K | 0.75 |
| H0 (J-200 against Z, PER) | pass | 0.8 |
| H1 (PER, all of K = 25, 50, 100) | pass; the weakest point is K = 25, where both arms may sit near chance | 0.5 |
| H2 (PER) | uncertain; low power (section 9d) | 0.35 |
| H1-W, H2-W | fail: WER near its ceiling for every arm at K ≤ 200 | 0.8 (fail) |
| H3 | fail: O-full (PER about 0.29-0.35, WER about 0.40-0.45 on T12) stays well ahead of J-200 | 0.9 (fail) |
| H4 | uncertain | 0.4 (pass) |
| E-O12 (O-full guard) | T-V (0 or few commits), as the T12 analysis expects for Fix 1 + Fix 2 | 0.8 |
| HG1 | pass, mostly by abstention: with weak decoders the frozen commit gate passes few items (P19-06: 54 of 1,760) and the drop score is underconfident (mean 0.003 against 11% accuracy) | 0.9 |
| HG2 | fail: T-V on at least one seed | 0.95 (fail) |
| HG3 | fail: the high-score region is empty or near empty | 0.9 (fail) |
| Labels | most likely **M-T** or **M-0**, with **G-V** (abstention); M-P is less likely | — |

## 11. Stop rules and caps

| Rule | Detail |
|---|---|
| Hash / input check | Before any training or decode: the hashes of section 5a, 41 tokens, 80 ms frames, the session lists. A mismatch stops the job (exit 5, label X). |
| Budget gate | After the pilot and the 50-step timing smoke of each arm, the runner projects the core GPU time with the measured seconds per step and the chosen m. If the projection exceeds the core cap, it applies the pre-specified cut order of section 6b and logs each cut in `results/budget.json`. If the projection still exceeds the cap, the job stops (exit 5) before any confirmatory cell. Then only a dated amendment limited to the budget and the cell list may follow; it is written before any confirmatory cell runs and before any test-set label is read. |
| GPU cap | Core **10 h** (D-36 Q2: core only; the runner never starts an optional stage); core + optional **15 h** applies only if a later owner decision adds the optional stages (wall time of the job, pauses excluded). Checked before each cell. A started cell finishes. A cell that cannot start gets N. Optional order: O-full seed 2, J-full, D2 at K = 200, 100, 50, 25. |
| Broken cell | A non-finite loss or weight: resume once from the last checkpoint. A second failure: the cell is failed; dependent hypotheses are N. Not retried with other settings. |
| No outcome stop | No early stop on any test-set value, decoder or guard. Test labels are read only in the CPU scoring stage, after the GPU job ends. |
| No changes | No change of arms, K, seeds, recipes (except the pilot's m), thresholds, item sets or labels after the owner's OK, except a dated amendment committed before the first GPU step. |

## 12. GPU estimate (one local AMD RX 7800 XT, ROCm)

Measured references:

| Run | Measured |
|---|---|
| E2 base (`p15-49`, this trunk, T15 S0-S7, batch 64) | 1.03-1.11 s per step; 30,000 steps in **9.21 h** (plan estimate 10.6 h) |
| T12 v2 final decoder (GRU 1024, patch 32, batch 64, 7,900 trials) | about 97 s per epoch; 120 epochs in **3 h 16 min** (about 0.78 s per step) |
| Commit guard v2 core job | **10.45 h** against an estimate of 12.1 h |
| Batch decode, E2 trunk | 2.1 s for 265 trials (M4-13 log) |

Past estimates ran 13-16% high. Assumptions (not measured; the timing smoke checks them): E2 trunk on T12 batches 0.8 s per step at batch 64 and 0.5 s at batch 32 (T12 trials last about 6.3 s against about 15 s for T15); T15 batches 1.4 times slower.

| Stage | Content | Estimate (m = 1) | m = 2 for all arms |
|---|---|---:|---:|
| S0 | hash and input checks, 50-step timing smoke per arm | 0.2 h | 0.2 h |
| S1 | pilot: L 1,200 + J 2,000 + O 3,000 steps at batch 32 | 0.9 h | 0.9 h |
| S2 | O-full T12, v2 recipe: 120 epochs × 5,100 trials (about 80 steps per epoch) | 2.1 h | 2.1 h |
| S3 | D1 cells: 8 × (L 600 + J 1,000 + O 1,500 steps) × 0.5 s, plus Z | 3.5 h | 6.9 h |
| S3b | L-long-200, 2 seeds × 1,600 steps × 0.45 s | 0.4 h | 0.8 h |
| S3c | descriptive: Lin-200 (600 steps) + J-shuf-200 (its L fit 600 + J 1,000 steps), seed 1 | 0.3 h | 0.6 h |
| — | log-prob decodes of about 34 models × 4,560 items | 0.3 h | 0.3 h |
| **Core** | S0-S3c | **about 7.7 h** | about 11.8 h before cuts; **about 9.5 h** after cuts (0)-(2) of section 6b |

The L arm now trains the last GRU layer as well, but its backward pass already ran through the whole trunk (the input layer is at the bottom), so its step time does not change much.
| S4 (optional) | O-full seed 2 | 2.1 h | 2.1 h |
| S5 (optional) | J-full: 6,000 steps at batch 64 × 0.9 s | 1.5 h | 1.5 h |
| S6 (optional) | D2 cells: 4 × 3,100 steps × 0.7 s (seed 1) | 2.4 h | 4.8 h |
| **Core + optional** | | **about 13.7 h** | over 15 h: D2 cells at K = 25 and 50 are not reached under the cap |

- **Caps: core 10 h; core + optional 15 h.** With m = 2 for every arm, the cut order of section 6b brings the core under 10 h. The cap check before each cell stops the optional stages at 15 h.
- CPU stage (after the GPU job, not GPU time): word route + guard + statistics for about 44 conditions × 2,100-4,560 items. Reference: the cg2 T12 CPU replay took 348 s for 1,760 streams × 2 seeds plus null streams. Estimate 3-10 process-hours; cap 24 h wall, at most 4 processes, `HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1`, `OMP_NUM_THREADS=1`. Priority if the cap is near: (1) J, L, O at K = 200 and 100; (2) Z, O-full, J-full; (3) K = 50 and 25; (4) D2.

## 13. Checkpoint and resume

- Every training run writes `latest.pt` (model, optimiser, step, RNG state, batch position) **every 4 minutes** and at its end. Resume continues at the exact step. The batch sequence is a function of (seed, step), so a resume repeats the same batches.
- Each finished cell writes a marker file with the SHA-256 of its model. On restart the job skips finished cells and resumes the current one. A hard kill loses at most 4 minutes.
- A `pause` file in the output folder: finish the current step, write `latest.pt`, exit 3. A `stop` file: the same with status `stopped`.
- Models stay in `<bci-data>/derived/p19-05-multi-person/models/`. No weights in git. Nothing is deleted without the owner's yes.

## 14. What gets committed

| Committed | Not committed |
|---|---|
| this file, the sidecar, amendments | model weights, checkpoints, log-probs |
| `config.json`, the runner, CPU tests | sentence texts, decoded texts, per-item rows |
| `make_drop_score.py` and `drop_score.json` (logistic weights and LTT numbers only; no text) | raw or derived neural data, participant data, `t15_rows_a.json` |
| `results/session_roles.json` (counts per session and role; no text) | the derived folder `<bci-data>/derived/p19-05-multi-person/` |
| `results/pilot.json`, `results/summary.json` (aggregates only), `results.md` | any path with a user name |

## 15. Preconditions before the owner's final OK

| # | Precondition | Done when |
|---|---|---|
| C1 | This file and its sidecar are committed and pass an independent critique | review note in `results/notes-<date>-prereg-review.md`; fixes in a dated amendment |
| C2 | `make_drop_score.py` and `drop_score.json` (section 7c) written on CPU, committed and hashed (with `t15_rows_a.json`) | on the T12 own-decoder items it reproduces section 9b of the T12 analysis and the P19-06 `s1_drop` row: ECE 0.1346, AUROC 0.837, 71 items at s_1 ≥ 0.99 with 4 wrong; on the 204 T15 LTT items: threshold 0.92, commit rate 52.9%. Hashes in an amendment |
| C3 | Runner, `config.json` and CPU tests: the gate rule against the section 9a strict variant on logged T12 scores; T-F before T-V in the label code; split builder (no test item in any training or gate set); nested draws; byte-identical drop-score file on two runs; resume gives identical records; the cut order | independent code review passes |
| C4 | P19-06 fitted result committed | **done**: `9cd6fe26` read; the feasibility changes are in this file (section 0), made before its first commit. A later change only by a dated amendment before the run |
| C5 | P19-11 overlap decided by the owner (section 17, Q1): **yes** (D-36, 2026-12-11). So the P19-11 T15 FB control and its coverage floor are pre-registered and committed **before the P19-05 GPU start** | answer recorded in the decision queue; P19-11 file committed |
| C6 | Queue entry added with `"approved": false` (section 16) | only after C1-C5 |

## 16. Queue entry plan (not added; disabled until the owner's OK)

The entry is **not** in `tools/gpu_queue/queue.json`. After C1-C5, the orchestrator adds it with `"approved": false`. It becomes `true` only after the owner's final OK and no other GPU job running.

```json
{
  "id": "p19-05-multi-person",
  "approved": false,
  "mode": "detached",
  "command": ["C:/venvs/fidetype-rocm/Scripts/python.exe", "-I", "experiments/2026-12-11-multi-person-decoder/launch.py"],
  "cwd": ".",
  "log": "~/bci-data/derived/gpu-queue/logs/p19-05-multi-person.log",
  "pid_file": "~/bci-data/derived/p19-05-multi-person/run.pid",
  "done_marker": "~/bci-data/derived/p19-05-multi-person/DONE",
  "fail_marker": "~/bci-data/derived/p19-05-multi-person/FAILED",
  "output_dir": "~/bci-data/derived/p19-05-multi-person",
  "pause_file": "~/bci-data/derived/p19-05-multi-person/pause",
  "auto_restart": true,
  "gate_files": ["experiments/2026-12-11-multi-person-decoder/preregistration.md",
                 "experiments/2026-12-11-multi-person-decoder/preregistration.md.sha256",
                 "experiments/2026-12-11-multi-person-decoder/config.json",
                 "experiments/2026-12-11-multi-person-decoder/drop_score.json",
                 "experiments/2026-12-11-multi-person-decoder/launch.py",
                 "experiments/2026-12-11-multi-person-decoder/results/session_roles.json",
                 "experiments/2026-12-11-multi-person-decoder/results/pilot.json"],
  "prune": {"enabled": true, "dir": ".", "pattern": "*.pt", "keep_last": 3, "dry_run": true,
            "min_age_s": 600, "interval_s": 900},
  "note": "P19-05 (gap 523). Safety GPU run: owner final OK required. Core only (D-36): cap 10 h (about 7.7 h expected). Exit 4 after the pilot: commit results/pilot.json, then requeue. Exit 5 = hash fault or budget gate after the pre-specified cuts. Exit 3 = pause / stop file. Prune dry run only; never set dry_run false."
}
```

The exact gate-file list follows the reviewed runner. `pilot.json` does not exist at the first start; the runner exits 4 after the pilot, and the gate holds the later stages until the file is committed.

## 17. Open questions for the owner

| # | Question | Recommendation | Owner answer (D-36, 2026-12-11) |
|---|---|---|---|
| Q1 | **P19-11 overlap.** P19-11 plans to test the frozen fixes on T12 sessions 17-24 with a T12 decoder retrained on sessions 1-16, after P19-05 (D-35). Arm O-full here is that decoder (v2 recipe, sessions 1-16) under the same frozen rule. If P19-05 runs first, P19-11 is no longer a first look at sessions 17-24. | Treat endpoint E-O12 (O-full of this run) as the P19-11 T12 test; P19-11 keeps only its T15 FB control replay and coverage floor, pre-registered and committed before the P19-05 GPU start (C5). | **Yes.** E-O12 is the P19-11 T12 test. |
| Q2 | Core only (about 7.7 h, cap 10 h) or core + optional (O-full seed 2, J-full, D2; about 13.7 h, cap 15 h)? | Core only; optional stages after the core result, under the same file. | **Core only**, cap 10 GPU h. The optional stages are not run. |
| Q3 | The gate's labelled pool (1,120 prompted items) is outside K. Accept this primary design, with the check-block-only variant as secondary? | Accept. | **Yes** (accepted). |
| Q4 | Calibration draw random over sessions 1-16 (as Levin), not day-1 only. Accept? | Accept; a day-1 draw is a later run. | **Yes** (accepted). |

After the runner and its independent code review (C3), the owner gives a final GPU OK before the job starts.

## 18. Self-critique: threats to validity

1. **Exposed data.** Every T12 and T15 session was seen. The guard rule was designed on T12 items that include 280 test-session items. The 2,800 fresh phase-C items reduce this, but do not remove it.
2. **One source person.** "Multi-person" here is two people. A null result does not contradict Fogg et al. (six people). A positive result does not show a scaling trend.
3. **Confounded "person".** Array site, speaking rate, year, task, preprocessing and dataset release all differ between T12 and T15. A transfer effect cannot be assigned to any one of them.
4. **Baseline strength.** O-K uses a recipe built for large data. It can be undertrained or overfit at K = 25. The pilot gives every arm the same small grid, but at K = 100 only. H1 can pass only because from-scratch training on few sentences is weak; that is the Levin comparison, not proof of a strong pooled decoder. H2 and H3 are the harder tests.
5. **Architecture asymmetry.** O-full (D1) uses the v2 recipe; the J, L, O-K arms use the E2 trunk. H3 and H4 compare different architectures. This is conservative for the pooled arm, but it mixes architecture and pooling. In D2, J-K and L-K use the v2 architecture of the T12 source trunk, while O-K and O-full use the E2 architecture, so D2's J-K against O-K mixes architecture and transfer.
6. **Fixed steps, no target validation.** No early stopping on target data. A wrong m for some K biases that K. The pilot checks only K = 100 on T12. J trains for more total steps than L; L-long-200 controls this at K = 200 only.
6a. **Gate-pool shift.** The gate's labelled pool (sessions 1-16) is in-session for O-full (its own trained session layers) and close in time to the calibration sentences for L and J. The test sessions are out-of-session. The decoder is likely better, and the score better calibrated, on the label pool than in phase C. The gate can then open on optimistic evidence. This is a risk for HG1 (T-F), not a protection.
7. **Language-model share and primary measure.** WER comes from a T15-tuned word route with a Tatoeba LM. Absolute WER cannot be compared with Fogg's 7%. WER sits near 1 for weak decoders (P19-06). So the primary measure is greedy PER, which Fogg et al. do not report; a PER gain need not give a usable WER gain.
8. **Few clusters, draw variance.** The bootstrap has 8 session clusters and 2 seeds. It ignores the variance of the calibration draw, so its bounds may be too narrow. The per-seed sign rule covers this only in part (2 draws). The two seeds share the calibration pool. The power of H2 is low (section 9d).
9. **Gate labels outside K.** The guard result needs about 1,120 extra labelled items. It is not a K-sentence onboarding result for the guard.
10. **Guard-score person in D2.** The score was fitted on T15, so D2 guard rows say nothing about new people.
11. **Day drift.** T12 test sessions (2022-07-27 to 08-25) come about 1 to 17 weeks after the calibration sessions (2022-04-28 to 07-21). All arms share this, but it adds to "person" effects in Z and L.
12. **Sentence overlap.** Shared sentences across people can inflate J and L. Section 4d removes cross-person overlap; within-person repeats stay and help O-full.
13. **Multiplicity.** Four K values, four arms, two seeds and three guard hypotheses. The primary rules are fixed in advance; the descriptive rows are many and must not be read as extra tests.
14. **P19-06 and P19-11 coupling.** P19-06 fits on items from all T12 sessions, including 17-24. Its result **did** change this plan before the first commit (C4: L arm with top layers, PER primary, H0 on J-200). The changes were made after seeing P19-06 numbers on T12 items that overlap the test sessions (exploratory items, other decoder). P19-11's confirmatory status depends on Q1.
15. **Code risk.** The gate, the split builder and the resume logic are new code. The analysis scripts of section 9 are scratch and not in the repo. C3 requires tests against the logged section 9a numbers and an independent review.
16. **Label-free gain.** P19-06 found about half of its PER gain with shuffled labels (scale and phoneme prior). J-K and L-K can gain the same way. H1 compares two label-trained arms, so it is less exposed; J-shuf-200 measures the label-free part (descriptive, one seed).
17. **L-arm choice.** The L arm trains the top layers too. A reader who wants the strict 'input layer only' comparator gets only the one descriptive cell Lin-200.
