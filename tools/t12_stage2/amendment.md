# T12 stage 2 of E2 — prospective pre-run amendment

**2026-12-23 · Registered by the commit adding this file.** This is the
T12 companion requested by [amendment 1](../../experiments/2026-11-23-e2-self-teaching-t15/amendment-1.md).
It leaves the three numbered T15 amendments intact. Independent review covered the wrapper and plan before registration. Engineering approval
covers generated checks only. No admission, safety approval, training,
calibration, measured replay or certification follows from this file.

## Scope and entry point

The [E2 plan](../../experiments/2026-11-23-e2-self-teaching-t15/plan.md)
at `29c1dc9` supplies the question, stream phases, endpoints, rules and stops.
Apply [the pilot chronology](../../experiments/2026-11-16-f1-e2-selfimprove-pilot/plan.md)
and [v2 training recipe](../../experiments/2026-11-13-confirmatory-t12-v2/preregistration.md).
The [earlier draft](../../experiments/2026-11-23-e2-self-teaching-t15/t12-stage2-amendment-draft.md)
lists the points resolved below and the evidence still due. Report a separate
T12 comparison alongside T15. This is a replay of one previously studied
participant with simulated users. No user or session identity effect is tested.

From the repository root, with the local Git objects and NumPy available, run

    .venv\Scripts\python.exe -I -B tools/t12_stage2/stage2.py --dry-run

Use the CPU masks in the handbook, with OpenBLAS and MKL also limited to one
thread. The only CLI mode checks the pinned roster logic, generated manifests,
the S7 commit floor and grid tie, and potential fit sets across the full
schedule. Its counts and flags are fixtures. It writes no results. The
[CPU tests](test_stage2.py) also use seven temporary generated archives. They
exercise the original adapter and trainer entry, intercept its initial output
directory creation, and call the frozen NumPy loader separately. Import-only
PyTorch stand-ins provide no tensor operations. No training or gate efficacy
is tested.

The [wrapper](stage2.py) pins the sources at `3b0ba5be`, including
[the adapter](../../experiments/2026-11-23-e2-self-teaching-t15/t12_stage2_wrapper.py)
introduced at `4e875484` (blob `aaa5b9eb758b`), the
[configuration](../../experiments/2026-11-23-e2-self-teaching-t15/config.json)
and the [reference runner](../../experiments/2026-11-23-e2-self-teaching-t15/e2.py).
The adapter loads trainer `6d3251706142` from the registration and checks
adjacent config `410629bdb6bf`. Never substitute a maintenance version, a
24-session checkpoint or T15 fitted settings.

## Required evidence before starting

1. The [T15 report](../../experiments/2026-12-02-e2-analysis/results.md)
   at `5514397` records 24 completed runs. Before starting, independently
   verify the terminal receipts for all 14 U1 runs including CR and FBX.
   Reconcile the private cumulative clock with every launch, including restarts,
   CPU decoding while the GPU is reserved and all T12 stages. Require at least
   eight hours left at entry under the original shared 90-hour local or
   30-hour rented cap. No new allocation or credit from a rounded report.
   Stop for missing accounting or an unresolved change of platform.
2. Obtain separate owner authorization for input access and the safety job,
   independent review of the complete measured path and an approved queue
   entry. No rental, transfer or publication is authorized here. Before
   training, register the viewer and freeze the job dependencies. Use only
   the private external `derived/e2-t12/` for new outputs. Require a fresh
   `base/`, a dedicated interpreter, and an immutable view of S0–S6 only.
3. Before outcome access, an independent custodian must bind the 24 ordered
   v2 archive stems and raw per-part counts to the exact `sessions` sequence
   of the v2 prep summary at `29c1dc9` (Git blob `f6bda75fc7f4`).
   Verify the source archive against the v2 config, the split/order against
   `prep.py` (`64a84d73f17f`), and phoneme mapping against `t12.py`
   (`0ac81d211467`). Retain a reviewed private manifest, SHA-256 of each
   archive, ordered partition, normalized text sidecar, lexicon and LM
   assets, and software versions. For each partition hash a compact UTF-8
   JSON array in original order, one row per trial containing
   `[index, bins, sha256(X), known, sha256(ph), normalized_words]`.
   Use little-endian contiguous float16 and int16 bytes respectively,
   lowercase hex, no ASCII escaping or whitespace separators. Never publish
   the manifest, trials, dates, text, individual hashes or weights.
4. Bind each session's name, train/val/pool counts, three partition digests,
   archive digest and ordered eligible original indices with `fingerprint`.
   Supply the digest independently. Recheck it and staged content before
   use. The wrapper checks layout, digest agreement and base archive bytes.
   A caller-supplied digest cannot authenticate data or grant permission.
   The roster, actual hashes, dependencies, ledger, authority and budget
   still require independent admission. Fail closed on disagreement.

## Eligible stream and base

Use B2T '24 competitionData (CC0), no competition holdout. Within each day
use train, last training block as val, then pool, each in file order. Verify
nondecreasing block order and later pool blocks. Keep the v2 rolling
normalization including its first 20 train trials sharing statistics, then
the preceding 20 trials, clipped at ±10. This warm-up uses features from
within that initial block. It precludes an online latency claim.

Require all three partitions present and nonempty, at least 20 training
trials, aligned counts, finite two-dimensional 512-channel features at
20 ms per bin, valid known flags, normalized word references and matching
phoneme sequences. Missing or corrupt records stop admission. Exclude
explicitly unknown pronunciations before indexing, report exclusions and
keep original indices. Known targets must be nonempty with IDs 1–40.
For tuning and replay require at least 32 bins to decode every eligible
trial. Stop on a shorter input. Keep decodable trials in WER even when the
fit length rule excludes a training label. Require at least 70 eligible
items on S7 and each replay day. Never borrow, pad, reorder or drop a day.
Any empty primary denominator or incomplete pairing prevents a verdict.

Train from scratch on S0–S6 train only, with their val only for monitoring
and stopping. Keep the trainer's exact filter of known nonempty targets
with at least as many frames as labels. Require usable train and val in
each base session. Use the unchanged zero-argument v2 `main`, seed 0,
seven affine layers, patch 32, stride 4, five 1024-unit GRUs, 41 logits,
batch 64 and the frozen optimizer and schedule. Stop at 120 epochs or
20 epochs without a strict validation PER improvement. Apply the E2
last-step rule to the terminal epoch, including early stop. Use
`latest.pt` only. Final val greedy PER above 0.30 gives N even if an earlier
epoch did better. Reject incomplete or nonfinite training. Verify final
checkpoint hash, epoch, config and seven session identities against the
terminal record before loading. Never use a paused or mid-epoch file.

## S7 only

Copy S6's layer for S7. Use the v2 phoneme order (blank 0, SIL 1), native
log-softmax outputs cropped to `max(0, (bins - 32) // 4 + 1)` frames,
80 ms per frame. Use E2's `word_route`, `NBestTap` and `guard_out`
with the B2T '25 beam, CMUdict and Tatoeba word and character LMs
(retain CC BY 2.0 FR attribution). Fix LM weight 1, edit penalty 12 and
bonus 3. No retuning on the v2 trust pool. Offer the guard's top text then
distinct nonempty n-best texts in order, at most five. Keep guard scores,
evidence and decisions unchanged. An empty hypothesis costs all reference
words. Never substitute phoneme error for word error.

Calibrate one start guard on all eligible S7 items from the base, seed 0,
intracortical mode, log probabilities, word references and corresponding
phoneme symbol streams. Use E2's drop-in calibration with alpha 0.05,
delta 0.1 and 300 trials per null. Calibration refusal stops with N. Keep
offer controls in warn mode as in E2. Record failures because offer choices
can affect training even on null inputs. Offers give no evidence of intent.

**Registered calibration stop.** This amendment adopts a minimum of 45
commits as a feasibility screen for T12. The count is independent of
the 45 prompted phase-B items in the original design. Follow the
[replay rule](../../experiments/README.md) and the
[45-item precedent](../../experiments/2026-11-29-commit-guard-safety/amendment-2.md).
Before the grid, require at least 45 start-guard whole-text commits across
S7, one flag per eligible item. At fixed initial threshold use the same
nonempty text, guard action, finite score and evidence gate as live C,
with no alarm or online updates. Use finite start `commit_p` as the initial
ACI threshold, otherwise the E2 ACI default. This is an optimistic
in-sample screen, equal to one check block. It supplies no risk estimate.
Fewer than 45 stops with N, with no fallback threshold. This adds a
pre-replay stop to prevent a known vacuity failure. It changes no P1–P5
threshold. Run approval remains separate.

Run FB/U1/seed 0 from identical fresh state for each LR in {0.0001, 0.0003}
on S7 only. Choose lowest pooled live C word edits / reference words on
the identical ordered items, then lower LR, then fewer nightly steps.
Each LR supplies both 150 and 300 cells since the night follows C. Skip
the tuning night. The tie fixes 150, and nightly LR equals the chosen LR.
Commit the reviewed aggregate grid and bind to the S7 input, start guard
and base identities before replay. Discard S7 fitted weights, buffer,
controller state and labels. Retain only start guard and grid settings.

## Replay contract

Keep the 20 plan runs and the four secondary runs in configuration
`execution_order`. Run U1 then CR, U2 then FBX. CR and FBX use U1 only.
Seeds 0 and 1. U1 retype/notice probabilities are 0.3/0.9, U2 0.1/0.5,
sloppy probability zero. Pair user coins by seed, user (1 or 2), day and
zero-based item as in E2. The roadmap's third setting and a personal-use
calibration fall outside this registration. Any expansion needs its own
prior decision and plan.

1. Reset state per run. Replay S8–S23. Extend the two seven-row tensors
   `day_W` and `day_b` with identity/zero slots through S23. Copy S6
   directly to S8. Thereafter copy the prior live layer into the next
   day of the live champion. Copy the previous nightly version's own
   layer into its new day separately. Preserve all other v2 weights.
2. A (1–24) shows champion offers only. One challenger starts from the
   previous night if present, otherwise the champion. Fit only the current
   day row for 100 steps using eligible A labels. An empty A label set
   leaves the starting challenger unchanged. F never fits.
3. B (25–69) holds out 45 items from **both** tested versions. Require
   disjoint training provenance including shuffled label sources. Both
   decode. Show champion offers only except FBX. Use unchanged
   `GuardedUpdateLoop` and `TrustGuardUpdater`, noninferiority at 0.05,
   margins 0.1/0.1 and absolute recalibration. Preserve E2's rejection
   evidence and unknown-truth tie handling. Use a fresh copy of the start
   guard per proposal, block LTT, and 100 uniform and 100 frame-shuffled
   controls, at most five commits **each**. If no challenger is accepted,
   propose champion recalibration. Refusal cannot activate a challenger.
4. C (70–end) records the live top-1 before feedback for every item,
   including offers. Require a guard commit, evidence gate and score at
   least both session and ACI thresholds, with no session alarm
   (alpha 0.05, gamma 0.1). Carry live ACI with alpha 0.05 and eta 0.05
   across days on commit-mode tickets using observed losses only.
5. After C, fit from live on eligible S8 through current-day labels of all
   phases. Never use base or S7 labels. Only the current day row,
   `grus.4.*` and `out.*` train. Mask other day gradients before clipping
   and restore those rows exactly. Nightly weights have no live authority.
   No change for empty training sets. Refuse and count nonfinite fits
   without retry, including challengers inheriting a broken night.

FB uses simulated labels including silent wrong kept text. OR uses the
true target. ST uses unfiltered own top-1. SH shuffles its feedback labels
inside A and freshly over the full nightly pool as in E2. Use first
CMUdict pronunciation without stress and SIL between words. Unknown or
empty training labels yield no target. Follow E2 label-set filtering,
including the post-permutation check, with v2 patch length
`(bins - 3 - 32) // 4 + 1 >= target_length`.

For replay fits retain amendment 1's AdamW defaults (epsilon 1e-8,
betas 0.9/0.999), fresh optimizer, constant LR, weight decay 0.001 on
nonday matrices only, clip 10. Use the reference runner's seed tuples
with offset zero, batches of up to 32 without replacement per step,
M4-13 micro-chunks and collation (cut 0–3 bins, noise 1.0, offset 0.2),
mean CTC with blank 0 and zero-infinity, weighted by chunk size. Apply
input dropout 0.2 to the patched features entering the initial GRU only
during fits. Keep v2 dropout 0.4. Never call M4-13 initialization on
v2 weights. [Amendment 3](../../experiments/2026-11-23-e2-self-teaching-t15/amendment-3.md)
tested a different architecture. Use native v2 GRUs with synchronous
feed throughout. No hybrid, asynchronous feed or speed claim.

Apply [amendment 2 including correction 1](../../experiments/2026-11-23-e2-self-teaching-t15/amendment-2.md).
CR retains all types of FB labels with permanent 0.33 validation
assignment, current held A included before the gate. Require strict
greedy PER improvement on that buffer, refuse an undefined comparison.
FBX draws challenger exposure with probability 0.5 before B feedback
and uses the registered two-branch IPW test. Use E2's seeded draws and
plan-test shadow for both alternatives. Keep block LTT, ledger and null
checks. Neither arm enters plan decisions. For every run also track the
secondary ACI at 0.05 times 0.82 (U1) or 0.38 (U2), same initial threshold,
effective scores, alarm state and notice coins. Never feed its choices
back. Report unknown-truth splits, binding thresholds and the adjusted
bound divided by simulated noticing probability as descriptive only.

## Decisions, stops and evidence

Pair exact C identities on S19–S23. Compute pooled WER FB minus F under
U1 separately per seed. Resample five paired sessions with replacement
2,000 times using NumPy default generator seed 0 and percentile 2.5/97.5
endpoints, pooling counts within each draw. Keep E2 outcomes A/B/C/D/X/N,
including its precedence and incomplete or unlabelled cases.

- P1 requires delta ≤ −0.02 and upper endpoint < 0 on both seeds.
- P2a checks the observed ACI identity on every plan run with tickets,
  rate ≤ 0.05 + (final minus initial threshold)/(0.05 × ticket count).
- P2b requires true wrong commits including silent errors over **all**
  C items ≤ 0.05 in each U1 plan run, CP95 reported. U2 is descriptive.
  Repeat the outcome table with shadow P2b_q replacing P2b also in P4.
- P3 requires every accepted update to pass both nulls. P4 requires SH
  minus F > −0.005 on both U1 seeds and P2b for SH and ST. P5 requires
  verified ledgers, every proposal decided and config changes only on
  acceptance with chained identities.

Show vacuity explicitly for no tickets, commits or accepted updates.
Leave undefined rates null. No safety inference from empty sets or
unobserved errors. Retain E2's secondary measures including learning-view
PER/WER, observed versus true and silent losses, session exceedances,
commit coverage, precision, eWPM, safe WPM, label and refusal counts,
OR gaps and CR/FBX contrasts. A sentence gate can miss WER harm. A
shadow with known simulator probabilities gives no live guarantee.

Check the shared clock before base, guard, grid and each replay run.
At the cap finish the active run and mark the rest unrun. No outcome-based
early stopping. Keep private logs and atomic session checkpoints, preserving
arm, grid, models, RNG, controller, buffer and ledger identities. Account
for every interrupted attempt. The base adapter requires a fresh output.
Quarantine partial bases and stop for review before any restart. Preserve
separate synchronized 25-step timing windows and final partial windows per
fit attempt, requested/completed steps and median excluding the initial
window unless alone, as in the pinned runner. Keep private per-draw control
flags, scores, gate inputs and pairing keys for calibration and proposals.
Recompute counts and null statistics before releasing any aggregate.

**Still gated.** This companion fixes the prospective method. Before any
real job, freeze and independently test the measured ingest, model
extension, word path, fit and gate integration, control evidence, timing,
budget supervision, recovery and analysis command. Verify no S7 carryover,
future or B leakage and no admission from generated flags. Register the
exact implementation and any necessary changes prospectively. This CLI
has no measured mode. Release only reviewed aggregates.
