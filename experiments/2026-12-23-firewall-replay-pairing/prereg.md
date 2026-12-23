> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card F2.2.2: pairing rule of the replay harness (pre-registration)

**FROZEN 2026-12-23.** `freeze.json` holds the SHA-256 of this file, of `label_counts.py` and its output, of the [harness design page](../../wiki/questions/firewall-replay-harness.md), of the parent prereg and `run.py`, of the parent `summary.json` (seen) and of `src/fidetype/ghost/detectors/errp.py`. This file was written before the sampler existed, before any trace was built and before any epoch was drawn. Roadmap tasks: [F2.2.2 (this prereg), F2.2.3 (the sampler and the run)](../../wiki/questions/firewall-science-roadmap.md#f22-synthetic-pairing). Design input: [harness](../../wiki/questions/firewall-replay-harness.md) sections 2.1–2.4. Detector: [G1.1.10](../2026-12-21-ghost-iwane-fresh/prereg.md) ([results](../../wiki/questions/ghost-iwane-fresh-results.md)). Dataset: [Iwane 2023](../../wiki/entities/iwane-2023-errp-multisession.md), Zenodo 6415455, **CC BY 4.0**. No weights are saved. Traces and per-epoch scores go only to `<bci-data>/derived/2026-12-23-firewall-replay-pairing/`.

## 0. Scope and exposure

| Item | Statement |
|---|---|
| What this card fixes | How the replay gives each proposed call an ErrP epoch: which pool, which class, in which order, with which seed, and what happens when a pool runs out. |
| What this card does not do | It runs no arm, fits no threshold and computes no firewall metric. F7 does that on the frozen trace. |
| EMG side | Not chosen yet (harness V6, F6.1.4). This card builds the **ErrP side** of the trace. The truth key comes from a **stand-in** (§4.3). When the EMG decoder exists, the same rule rebuilds the trace from the real truth key. The new trace gets a new hash. |
| Seen before this prereg | Everything listed in the parent prereg §0 and in the [F5.4.2 prereg](../2026-12-23-firewall-pooled-errp/prereg.md) §0 for Iwane. The parent `summary.json` (hash in `freeze.json`): S1-trained detector AUC on all S2 trials 0.8978, S3 0.9202. The F5.2.2 false-alarm results. Label counts and pool sizes from `label_counts.py` (§2b). |
| Not seen | No trace. No per-epoch score of the S2 half-A or half-B pools as a set. No score by class per pool. |

## 1. Rules fixed here

| Id | Rule |
|---|---|
| R1 Class by truth | Call slot k of virtual subject v: truth `wrong` → one **error** epoch (rotation ≠ 0); truth `right` → one **correct** epoch (rotation 0). This is the only place where the truth key touches a signal. The epoch class follows "wrong", not the error kind or the rotation size (harness 4.4.4). |
| R2 Without replacement | Within one (replicate, condition, v), no epoch is used twice: not as a primary epoch, not as a reserve, not across slots. Different conditions are separate traces and may use the same epoch. Different replicates are separate traces (harness P7). |
| R3 Reserves | Each slot also holds two **reserve** epochs: one error, one correct. They are drawn at trace build time, after all primary epochs of v, from what remains of the test pool. Arm E's re-preview and the T3 post-confirm window read the reserve whose class matches the truth of the new call. |
| R4 Reserve limit | Per arm and per slot, each reserve is read at most once. If an arm needs a second epoch of the same class in one slot (for example a corrected call that is T3 and then needs a post-confirm epoch), the score is `missing` (`q_errp2 = missing`). The arm then follows its "no or bad signal" row. The run counts these cases per arm. It never reuses or pads. |
| R5 One frozen trace | The trace (slots, truth, primary and reserve refs, scores, calibration pool) is built once per (replicate, condition), **before** any arm runs. It is written once and frozen by SHA-256. Every arm reads the same file. No arm draws, re-draws or filters epochs (harness P4, P5). |
| R6 Split by whole runs | A calibration pool and a test pool share no run and no trial (§3). |
| R7 Pool runs out | If a draw needs an epoch and the pool has none left, the build of that (replicate, condition) stops with an error. No trace file is written for it. The sampler never reuses, pads, relaxes R1 or moves to another pool. A stopped build is a reported result, not a silent skip. |
| R8 Truth is not routed | The trace stores `truth` in its own column for scoring. The fields an arm may read are `e`, `q_errp` and the reserve scores; the trace reader of F7 must not pass `truth` to a router. |
| R9 Scores before draws | All epoch scores are computed once, by the detector of §4.1, before any draw. The draw reads only labels and refs. The score never selects an epoch. |

## 2. Data

### 2a. Epochs

Everything as the parent prereg §2a: 16 people `a1`…`b6` in folder order (person index 0–15), sessions S1–S3 by real date, 10 runs × 40 trials per session, label = rotation ≠ 0, marker = bit-2 rise, stored values (parent amendment A1). The epochs come from the parent cache `<bci-data>/derived/2026-12-21-ghost-iwane-fresh/epochs_cache.npz` (built from the MD5-verified copy). An epoch ref is the cache row index plus (person, session, run, trial in run). S3 trials with 0 < |rotation| < 20° are in no pool (harness 2.2); they are counted only.

### 2b. Counts (labels only, computed before the freeze)

From `label_counts.py` (reads only `person`, `session`, `run`, `rot` of the cache; never the EEG array).

| Session | Trials | Errors | Errors ≥ 20° | Errors 3–17° | Entity page |
|---|---|---|---|---|---|
| S2 | 6,400 | 1,915 | 1,915 | 0 | 6,400 / 1,915 |
| S3 | 6,400 | 1,976 | 1,392 | 584 | 6,400 / 1,976; 1,392 ≥ 20°; 584 at 3–17° |

Per person: S2 400 trials, 110–140 errors; S3 ≥ 20° errors 70–108; 10 runs per session. All epochs fit the 0.70 s window (minimum 792 samples after the marker), so there are no epoch drops.

Test-pool minimum over 16 people and 5 replicates: **clean** 51 errors, 127 correct; **drift** 70 errors, 261 correct.

## 3. Pools per condition

| Condition | Calibration pool (for λ_e only, never drawn) | Test pool (drawn) |
|---|---|---|
| **clean** (index 0) | R's S2, half A = 5 runs | R's S2, half B = the other 5 runs |
| **drift** (index 1) | R's S2, all 10 runs | R's S3, all correct trials + errors ≥ 20° |
| **xperson** (index 2) | none of R (pooled detector without R, F5.4) | R's S2, all 10 runs |

Half A: `perm = gen("split_errp", master, (0, p)).permutation(10)`; half A = run numbers `sort(perm[:5] + 1)`; half B = the rest. p = person index. The **xperson** condition is defined here but is **not built** in F2.2.3: its scores come from the F5.4.3 pooled detector, which has not run. A later card builds it with the same rules.

## 4. Draw procedure

### 4.1 Score per epoch

e = the Platt-mapped probability (M0) of the parent detector: per person, `ErrPDetector(channels=(Fz, FC1, FCz, FC2, C1, Cz, C2, CPz), reference=(), window=(0.0, 358/512), calibration="platt")`, classifier fitted on S1 runs 1–8, Platt map on S1 runs 9–10, exactly as parent `run_window("primary")`. Every S2 and S3 epoch of the person is scored. `q_errp = good` for every epoch (offline replay: no late, flat or missing epoch exists; signal faults are an F7 input, not a trace property).

### 4.2 Seeds

As the harness seed table 2.4. `gen(purpose, master, key)` = `numpy.random.Generator(PCG64(SeedSequence(int.from_bytes(SHA-256("fidetype.f2.v1|" + purpose + "|" + str(master))[:8], "big"), spawn_key=key)))`. Masters: r0 … r4 = 2026122300 … 2026122304. Keys:

| Purpose | Key | Draw |
|---|---|---|
| `pair` | () | `permutation(16)`: v gets ErrP person `perm[v]` (V1, V3). The EMG permutation is a later draw from the same generator, so adding the EMG side does not change this one. |
| `split_errp` | (c, p) | §3 (clean only) |
| `truth_standin` | (c, v) | §4.3 (**added** to the harness table by this prereg) |
| `errp_error` | (c, v) | `permutation` of v's test-pool error refs (list sorted by cache row) |
| `errp_correct` | (c, v) | `permutation` of v's test-pool correct refs (list sorted by cache row) |
| `reserve` | (c, v) | two permutations of what remains after the primary draws: the errors, then the correct epochs |

c = condition index (§3), v = virtual-subject index 0–15.

### 4.3 Stand-in truth key

N = **40** call slots per v and condition. The number of wrong slots is n_w = round(ρ · N), exactly. Their positions are `sort(gen("truth_standin", master, (c, v)).choice(N, n_w, replace=False))`. F2.2.3 builds ρ = **0.10** (n_w = 4). This is a placeholder for the EMG decoder's truth key. It has a fixed count, so the pool demand is known: errors n_w + N, correct (N − n_w) + N.

Feasibility (from §2b): at ρ = 0.20, the clean pool needs 48 errors and 72 correct per v; the minimum is 51 and 127. So N = 40 is the largest multiple of 10 that fits ρ ∈ {0.05, 0.10, 0.20} in both built conditions for all people and replicates.

### 4.4 Order

1. Build the error list and the correct list of v's test pool, each sorted by cache row.
2. Permute each list with its generator (`errp_error`, `errp_correct`).
3. For k = 0 … N − 1: wrong slot → next error from the error permutation; right slot → next correct from the correct permutation.
4. Remove the used epochs. Permute the remaining errors, then the remaining correct, with `reserve`. Slot k gets the k-th remaining error and the k-th remaining correct as its reserves.
5. Any step that needs an epoch that is not there → R7.

## 5. Generated checks (the sampler must pass all; fail = stop and report a bug)

| Id | Check |
|---|---|
| G0 | `freeze.json` hashes match the working-tree bytes. The epoch cache is the parent cache built from the MD5-verified copy (parent download log shows `md5 OK`). |
| G1 | Counts equal §2b and the [entity page](../../wiki/entities/iwane-2023-errp-multisession.md#trial-counts-from-txt-labels-only-all-16-people): S2 6,400 / 1,915; S3 6,400 / 1,976, of which 1,392 ≥ 20° and 584 at 3–17°; per person S2 400 trials and 110–140 errors, S3 ≥ 20° errors 70–108; 10 runs per session. The per-replicate pool sizes equal `label_counts.txt`. |
| G2 | Class: every primary epoch has label = truth (wrong → 1, right → 0); every error reserve has label 1; every correct reserve has label 0. |
| G3 | Without replacement: within (replicate, condition, v), the 3N refs (N primary + 2N reserve) are all different. |
| G4 | Pool membership: every drawn ref is in v's test pool; no ref is in v's calibration pool; every ref belongs to ErrP person R of v; no S3 ref has 0 < \|rotation\| < 20°. |
| G5 | Whole runs: the calibration and test pools of each (v, condition) share no (session, run); each run in a pool holds all of its trials that the pool rule admits. |
| G6 | Pairing: `pair` gives a permutation of 0–15 (each ErrP person in exactly one v). |
| G7 | Determinism: a second build with the same master gives the same trace SHA-256; the build for r1 gives a different SHA-256 than r0. |
| G8 | Truth count: each v has exactly n_w wrong slots; the stand-in positions are inside 0 … N − 1 and distinct. |
| G9 | Feasibility: a dry build (no file) at ρ ∈ {0.05, 0.10, 0.20} succeeds for every replicate and both built conditions. |
| G10 | Exhaustion: a synthetic pool with fewer errors than the demand raises the pool-exhausted error and writes no file (unit test). |
| G11 | Detector equals the parent: on the parent R trials, max \|e − parent M0 p\| ≤ 1e-9 in S2 and S3; the mean per-person AUC on all S2 trials equals 0.8978 (4 decimals) and S3 0.9202. |
| G12 | Privacy: `results/summary.json` holds no person ID, no virtual-subject key, no ref and no score; only counts, hashes and pass flags (harness 1.6). |

## 6. Outputs

| Output | Place |
|---|---|
| `label_counts.py` | this folder (before the freeze; hashed) |
| `sampler.py` | this folder; written after the freeze (F2.2.3); numpy for the draw, the existing detector for §4.1; its SHA-256 goes into `results/summary.json` |
| tests | `tests/test_firewall_replay_sampler.py`, synthetic data only |
| trace per (replicate, condition) | `<bci-data>/derived/2026-12-23-firewall-replay-pairing/trace_<r>_<condition>.json` (canonical JSON, LF, sorted keys) plus `manifest.json` with each SHA-256 |
| per-epoch scores | `<bci-data>/derived/2026-12-23-firewall-replay-pairing/scores.npz` |
| `results/summary.json`, `results/run.log` | this folder; counts, hashes and check flags only |

F2.2.3 builds r0 … r4 × {clean, drift} at ρ = 0.10: 10 traces of 16 virtual subjects each.

## 7. Not changed after the run

R1–R9, the pools, the seeds and keys, N, the stand-in rule, the order and the checks are fixed here. Any change needs a dated amendment in `freeze.json` before a re-run.
