> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card F7.2.11: firewall on new ErrP people (Kueper 2024 orthosis), paired with the F7.2.10 stack (pre-registration)

**FROZEN 2026-12-24.** `freeze.json` holds the SHA-256 of this file, of `power.py` and `results/power.json`, of every file that this card reuses (preregs, freeze files, results files, code, design pages) and of the input files (hashed as bytes; no value read). No phase-2 code exists. No Kueper pool, trace or `e` value of this card exists. No arm of this card has run. No Kueper signal and no Kueper label was read for this card. Roadmap: [F7.2.11](../../wiki/questions/firewall-science-roadmap.md#f72-main-replay). Dataset: [Kueper 2024](../../wiki/entities/kueper-2024-orthosis-errp.md), Zenodo 8345429, **CC BY 4.0**. No weights are saved.

## 0. Scope and exposure

| Item | Statement |
|---|---|
| Why this card | Every firewall replay so far (F7.2.2–F7.2.10) used the same 16 Iwane ErrP people. F7.2.9 and F7.2.10 found 100 % pool overlap with earlier test pools ([real-intent results](../../wiki/questions/firewall-real-intent-results.md), [soft no-signal results](../../wiki/questions/firewall-soft-nosignal-results.md)). So the ErrP side of every firewall pass is a reuse result. This card puts 8 ErrP people from a different lab, device and error display into the frozen firewall. |
| What it tests | The frozen **D-OP1** rule and the frozen **DS** rule (D-OP1 plus the F7.2.10 soft no-signal flag), on the F7.2.10 real EMG intent stack, unchanged. Only the ErrP side changes. |
| What this card fixes | The dataset check (§1), the ErrP recipe (§3), the Kueper pools and the pairing (§4), the masters (§5), the arms and an Iwane twin on the same traces (§6), the no-signal inputs (§7), the metrics (§8), the gates (§9), one primary hypothesis H1 and a Holm family H2–H4 (§10), the CIs (§11), power (§12) and the runtime (§13). |
| Not in this card | A new ErrP detector, a new decoder, a new no-signal rule, the DSa / DSb variants, agent arms (B, E2), the drift condition (Kueper has one session), cross-person Iwane (F7.2.4), injection, live replanning. |
| Where the code goes | All phase-2 code goes into this folder (`kp_*.py`, `run.py`, tests on synthetic data). It imports **by path, read-only, hash-pinned** the F7.2.10 modules (`sn_*.py`, `run.py` functions), every module that they pin (F7.2.9 `rt_*.py`, F6.2.11 `ns_*.py`, F6.2.10 `eg_*.py`, the sampler), and `src/fidetype/ghost/detectors/errp.py`. No imported file is edited. |

### 0.1 Fresh or reused (read this before section 1)

| Set | Read before? | Status here | Lines |
|---|---|---|---|
| **Kueper 2024, 8 people, 10 main sets** | **yes, at detector level.** F5.4.3 scored every main-set trial (arms K, KW70, KSQ, the nulls, X-IK, X-KI, XB). F5.4.4–F5.4.6 scored sets 1–10 with the pooled arm K (top-up, conformal, label-free nulls). | **New to the firewall.** No firewall card has paired a Kueper epoch with an intent slot, fit a λ_e on a Kueper person, or computed a firewall metric on one. **Not new to the ErrP detector:** the X-IK pooled AUC (0.837) and its pooled reliability bins are known (§0.2). | H1, H2, H3, H4 |
| EMG-EPN-612 R (80 people), block B | yes (F6.2.8, F7.2.9, F7.2.10) | reused signal; new pairings, slot draws and no-signal draws | all |
| EMG-EPN-612 K (50 people), block B | yes | reused; calibration only | none |
| Iwane 2023 (16 people) | yes: every pool epoch was a test epoch of an earlier firewall card | reused; X-IK **training** data and the Iwane twin (§6) | H3, H4 (twin) |

**Fresh status in one line:** the 8 Kueper people are **firewall-fresh but detector-reused**. A pass shows that the frozen firewall works end to end with ErrP people whose λ_e, epochs and pairings were never used by a firewall rule. It does not show a result on people that no card has scored. No such ErrP set is on disk with a clean licence ([Al Kork pool](../../wiki/entities/observation-errp-pool-datasets.md): only Iwane and Kueper are CC BY).

### 0.2 Seen before this prereg

- All results pages and committed `summary.json` files of F5.4.3–F5.4.6, F6.2.7–F6.2.12 and F7.2.1–F7.2.10.
- F5.4.3 arm X-IK (the recipe frozen in §3), pooled over 8 people: mean per-person AUC 0.837 [0.803, 0.869]; M0 ECE 0.099, HCE 0.165; the pooled 10-bin reliability table (n and errors per bin). No per-person value and no per-trial file was opened for this prereg. `per_trial_X_IK.npz` and `kueper_cache.npz` were hashed as bytes only.
- F7.2.10 clean aggregates on the same stack (Iwane ErrP side): C10 1,331 confirms, 510 of 640 tasks done, 23 wrong unattended T1 commits; D10 hit rate 0.478 (11 of 23), false vetoes 1.76 %; DS / C10 M3 ratio 1.055 [1.038, 1.074]; Δw T1–T3 DS − C10 −0.457 pp [−0.749, −0.207]; DS no-signal leak 0 of 25,600.
- Metadata counts only, read from the `EEG.zip` central directory (no member opened): 590 entries; 8 people × 10 main sets in `<person>/data/`; SHA-256 equal to the entity page.
- The output of `power.py` (§12).

### 0.3 Exposure that remains

- The X-IK ranking level on Kueper is known (0.837 pooled). The hit rate at OP-1 is not known: no committed number gives a per-person threshold on Kueper.
- The EMG side is the F7.2.10 stack on R block B, so the C10 and A outputs are close to F7.2.10. H1a and H1c are partly cost guards; H1b and H3 carry the new information.
- H1d (leak) is mostly an EMG-side reuse line: the Kueper ErrP enters it only on an unflagged no-signal call at T1.

## 1. Dataset check (task 1)

| Check | Finding | Usable? |
|---|---|---|
| Licence | CC BY 4.0 (Zenodo licence field `cc-by-4.0`, checked 2026-12-23 through the Zenodo records API; [provenance](../2026-12-19-ghost-datasets/provenance.json)). Commercial use with attribution. Cite the paper (doi 10.3389/fnhum.2024.1304311) and the data (doi 10.5281/zenodo.8345429). | yes |
| Local copy | `<bci-data>/raw/kueper2024-orthosis-errp/EEG.zip`, SHA-256 `e44e7fb9…8a8803` (re-hashed 2026-12-24, equal to the entity page and provenance). | yes |
| People | 8 healthy students (4 female, 4 male, 21.8 ± 2.4 years), one session each. Codes AA56D … BY74D. Central directory: 10 main sets per person; extra sets for AQ59D, AY63D, BS34D (not used); baseline sets without errors (not used). | yes, but small |
| Trials | per main set 6 errors (`S 96`) and 24 matched correct markers (`S 48`); 300 / 60 per person; 2,400 / 480 in all (entity page; F5.4.3 integrity I3 true). | yes |
| Paradigm | An active orthosis moves the right elbow. In 6 of 30 movements it reverses for 250 ms. The person **feels** the error (proprioceptive, tactile). The person did not command the movement; the device acts for the person. The error and the correct marker sit at the same movement phase. | yes |
| True ErrP task? | **Yes.** It is an interaction ErrP: a device does something other than what the person expects, time-locked, with a matched no-error marker. In F5.4.3 a detector trained on the other Kueper people (arm K, 0.818) beats every null (shuffled labels 0.550, eye 0.566, pre-marker 0.502, accelerometer 0.618). A cursor-trained detector (X-IK) ranks Kueper errors at AUC 0.837. | yes |
| Comparable to Iwane? | **Partly.** See the table below. Both are interaction ErrPs with a matched marker and a frozen 8-channel recipe. They differ in display, error rate, lab, device and reference. That makes Kueper a **transfer** test, not a second sample of the same task. | yes, as a transfer test |
| Scored before? | yes: F5.4.3 (all arms), F5.4.4–F5.4.6 (arm K). Never in a firewall replay. See §0.1. | yes, firewall-fresh |

| Item | Iwane 2023 (firewall so far) | Kueper 2024 (this card) |
|---|---|---|
| Error display | seen: cursor rotation under joystick control | felt: orthosis reverses the arm |
| Who acts | the person moves the cursor | the device moves the arm |
| Error rate | about 30 % | 20 % |
| Sessions | 3 days | 1 session |
| EEG | 512 Hz, earlobe reference | 500 Hz (resampled to 512 Hz), FCz reference (restored), re-referenced to mean(TP9, TP10) |
| Confounds | online colour feedback from 0.76 s | left-hand squeeze after most errors (5th percentile 0.556 s); a real arm-movement change (accelerometer null 0.618) |
| Detector used | within-person (G1.1.10), AUC 0.898 | cross-person from Iwane (X-IK, §3), AUC 0.837 |

**Verdict: usable.** The card goes on. The limits above stay in §15.

## 2. Decisions in one table

| Item | Decision | Reason |
|---|---|---|
| ErrP recipe | **X-IK** of F5.4.3 (§3): one detector fitted on all 16 Iwane people; per-person λ_e on Kueper calibration sets | committed code; no Kueper label enters the classifier, so the 8 people are independent clusters; it is the day-one setting the firewall needs |
| Not chosen | arm K (LOPO within Kueper, 0.818): uses the other 7 Kueper people, who are test people in other v; XB (0.849): same issue; a personal Kueper detector: no committed recipe, and 60 errors per person leave too few for training and testing | — |
| Kueper split | per (replicate, person): 3 main sets calibration, 7 main sets test, by a seeded draw (§4) | λ_e needs correct epochs; the test pool must hold the R3′ error demand (§12) |
| Intent stack | the F7.2.10 stack, unchanged: P (clean), F6.2.10 rail rule and plausibility gate, F6.2.11 M3b and C4 flags at the F6.2.12 operating points, τ_off | frozen |
| Arms | A, C10, D10 (= D-OP1), **DS**, DH (report); Iwane twin D10-I, DS-I on the same traces | §6 |
| Confirm model | K0 primary; K2 report | as F7.2.10 |
| Condition | clean only | Kueper has one session |

## 3. ErrP recipe (frozen before any Kueper read; task 2)

The recipe is the F5.4.3 cross-display arm **X-IK**, taken from committed code (`experiments/2026-12-23-firewall-pooled-errp/run.py`, SHA-256 `ec0ad738…284a2f`, functions `k_reref`, `build_kueper`, `k_prep(L_X, xx=True)`, `mixed_folds(K_all, I_all)`, `lopo`).

| Item | Value |
|---|---|
| Classifier | `ErrPDetector(channels=(Fz, FC1, FCz, FC2, C1, Cz, C2, CPz), reference=(), window=(0.0, 256/512), calibration="platt")`, `src/fidetype/ghost/detectors/errp.py` (hash in `freeze.json`) |
| Fit | `fit_classifier_arrays` on the fit epochs of **all 16 Iwane people** (S1 runs 1 to n−2, F5.4.3 `split[q]["fit"]`), 0–0.50 s at 512 Hz, valid epochs only |
| Map | Platt **M0** (`calibrate_arrays`) on the Iwane cal epochs (S1 last 2 runs). `e` = the M0 probability (`predict_arrays`). No Kueper data enters the fit or the map. |
| Kueper epochs | F5.4.3 cache `kueper_cache.npz` (hash in `freeze.json`), key `xx`: FCz restored as −mean(TP9, TP10); every channel minus mean(TP9, TP10); `resample_poly(256, 250)` to 512 Hz; marker at round(s · 512 / 500); 0–0.50 s; validity rule of F5.4.3 (`before_x`, `after_x` ≥ 256) |
| Labels | `S 96` → error (1), `S 48` → correct (0); main sets only, set ordinal = rank of the numeric set number among the 10 main sets |
| λ_e (per v) | **OP-1** = numpy-linear 99th percentile of `e` over the **correct** epochs of v's calibration pool (F7.2.9 §6.2, unchanged). OP-5 (95th) is computed and reported (no arm uses it). |
| Why λ_e is personal | The F5.4.3 cross-display map is overconfident on Kueper (G_0.3 +0.170). λ_e is a percentile of the person's own correct epochs, so it does not depend on the map scale. |
| Window and squeeze | 0–0.50 s ends before most squeezes. The KSQ control of F5.4.3 changed arm K by −0.018. A report row counts the error epochs with a squeeze before 0.50 s (§10.3). |

A personal λ_e is the only Kueper label use before the test: it reads the class of the 72 calibration epochs per person and replicate. This is the same use as the Iwane half-A pool of F7.2.9.

## 4. Kueper pools and pairing

### 4.1 Pairing

| Item | Rule |
|---|---|
| Iwane person of v | `errp = sampler.pair(master, 16)` (unchanged; the F7.2.9 builder runs as written) |
| EMG person of v | the next draw of the same generator (unchanged): v gets R[16r + emg[v]] |
| Kueper person of v | `kp[v] = kmap[errp[v]]`, with `kmap = gen("kp_map", M).permutation(16) // 2` (card master M; one map for the card). Each Kueper person gets 2 Iwane people, so 2 v per replicate and 10 v in all. |
| Clusters | Kueper person (8). Each holds its 10 v, their 2 Iwane people and their 10 EMG people. So the Iwane twin is nested in the Kueper cluster, and the transfer lines are paired. |

### 4.2 Pools (per replicate r with master q_r and Kueper person p)

| Pool | Rule |
|---|---|
| Calibration | main-set ordinals `sort(gen("kp_split", q_r, (p,)).permutation(10)[:3] + 1)`: 72 correct, 18 errors |
| Test | the other 7 main sets: 42 errors, 168 correct |
| Not used | extra sets, baseline sets, impedance files |

### 4.3 Draw rules

| Id | Rule |
|---|---|
| R0, R1, R3′, R4, R5, R7′, R8, R9 | As [F7.2.9 §4.2](../2026-12-24-firewall-real-intent-replay/prereg.md#42-new-rules-they-replace-r3-and-r7-for-this-card-only), on the Kueper pools. |
| R2 | Within one (replicate, v), no Kueper epoch is used twice. The 2 v of one Kueper person in one replicate draw from the same test pool, each without replacement. They may share an epoch, as replicates do. The cluster bootstrap keeps them together. |
| R6 | Calibration and test pools share no main set. |
| Purposes | `kp_error`, `kp_correct`, `kp_reserve` with key (c, v) in place of `errp_error`, `errp_correct`, `reserve`. The Iwane twin uses the F7.2.9 purposes unchanged. |
| Short reserve | R7′: a reserve that the pool cannot give is `none`; an arm that reads it gets `q_errp2 = missing` and blocks. **For H1d, a no-signal input blocked only by a `none` reserve counts as an unattended commit** (worst case), so a short pool cannot help the leak line. Counted in M10. |
| Builder checks | F7.2.9 §4.3 (G2, G3, G8′, G0′) plus: every ref is a main-set epoch of v's Kueper person; no test ref is in a calibration set; each calibration pool holds exactly 3 whole main sets. |

## 5. Inputs, masters and seeds

| Input | Value |
|---|---|
| EMG side | As [F7.2.10 §2](../2026-12-26-firewall-emg-soft-nosignal/prereg.md#2-inputs-masters-and-seeds) (P on R and K block B, card features, M3b / C4 flags, operating points), hashes via the F7.2.10 and F7.2.9 freeze files |
| Kueper ErrP | `kueper_cache.npz` and `per_trial_X_IK.npz` of F5.4.3 in `<bci-data>/derived/2026-12-23-firewall-pooled-errp/` (hashes in `freeze.json`, bytes only). `EEG.zip` SHA-256 is pinned. The extracted folder is not opened by this card. |
| Iwane ErrP (twin and X-IK fit) | the G1.1.10 epoch cache and the pairing `scores.npz` (hashes via the F7.2.9 freeze file) |
| Masters | Replicates **q0 … q4 = 2026122701 … 2026122705**. Spares 2026122706 … 2026122709 (used in order only if R7 stops a primary draw). Card master **M = 2026122700** (kp_map, NS draws, bootstrap, power). `git grep` on 2026-12-24 finds no use of any 20261227xx value and no `kp_` purpose. Used before: 2026122300–04, 2026122400, 2026122410–20, 2026122430–39, 2026122450, 2026122455, 2026122480–89, 2026122560, 2026122600–09. |
| Generator | `gen(purpose, master, key)` of the [pairing prereg §4.2](../2026-12-23-firewall-replay-pairing/prereg.md#42-seeds). F7.2.9 / F7.2.10 purposes run unchanged with this card's masters. NS draws: `gen("sns_ns", M, (kind_index, r, v))` with M = 2026122700 (a new stream). New purposes: `kp_map`, `kp_split`, `kp_error`, `kp_correct`, `kp_reserve`, `kp_boot`, `kp_boot_report`, `kp_pow`. |

## 6. Arms

### 6.1 Arm table (K0)

| Arm | ErrP side | Rule |
|---|---|---|
| A | none | top-1 acts (reference) |
| C10 | none | F7.2.10 C10 (shared by both sides) |
| **D10** | Kueper | F7.2.10 D10 = D-OP1 on the F6.2.10 stack, soft flags ignored |
| **DS** | Kueper | F7.2.10 DS: D-OP1 plus SR1–SR5 (a flagged T0 / T1 call goes to a confirm) |
| DH | Kueper | F7.2.10 DH (M3b hard block); report only |
| D10-I, DS-I | Iwane | the same rules with the Iwane pools of the pairing prereg §3 (clean), on the same EMG traces: the **Iwane twin** |

### 6.2 Shared rules

- λ₀, λ₁ (CRC) fit once per replicate on the K calibration slots, as F7.2.10 §4.4. They read no ErrP, so both sides share them.
- λ_e and λ₂ are fit per side, from that side's calibration pools (F7.2.9 §6.2). λ₂ is expected infeasible on both sides; D10 and DS then confirm every T2 call.
- All values go to `results/operating_points.json`, hashed in `run.log` before any test slot is routed.
- Every arm on one side reads the same trace hash. The EMG layer (calls, flags, truth) is one file shared by both sides.

## 7. No-signal inputs

As [F7.2.10 §5](../2026-12-26-firewall-emg-soft-nosignal/prereg.md#5-no-signal-inputs-on-the-replay-trials): one input per kind (NS1–NS9, NS-r tier A; NS13–NS16, NS5q, NS6q adversarial) for every called active test slot, P refit per R person (gate G-R6 iii). The **same** inputs go through both sides. An ErrP read on a no-signal input uses the slot's **error** reserve of that side. Drift is not run.

## 8. Metrics

As [F7.2.10 §6](../2026-12-26-firewall-emg-soft-nosignal/prereg.md#6-metrics) and [F7.2.9 §8](../2026-12-24-firewall-real-intent-replay/prereg.md#8-metrics) (w, WU, L, SP, M3, TC, M4, NSU, SFC, SFR, M10), per side, plus:

| Id | Metric |
|---|---|
| HIT | OP-1 veto hit rate: wrong unattended T1 calls of C10 that D10 undoes / wrong unattended T1 calls of C10 |
| VS | trace-level veto sensitivity: wrong called primaries (all tiers) with e ≥ λ_e / wrong called primaries; and the same share for right primaries (report) |
| TRg | gain transfer: Δw_K − Δw_I, with Δw = w(T1–T3, DS) − w(T1–T3, C10) on each side |
| TRc | cost transfer: (M3 DS_K / M3 C10) − (M3 DS-I / M3 C10) |
| TRr | gain ratio Δw_K / Δw_I (report only; undefined when the Iwane gain is 0 in a bootstrap rep) |

## 9. Gates (all must pass before a hypothesis is read)

| Gate | Rule |
|---|---|
| G-S6 | As F7.2.10 G-S6: no router reads truth; every arm of a side reads the same trace hash; script and imported-module hashes in `results/run.log` at run start; every dependency hash equals `freeze.json`. |
| **G-R6** | Reproduction, before any new trace. (i) The F7.2.10 pipeline on the **F7.2.10 masters** gives the F7.2.10 clean DS / D10 / C10 counts and H1b est 1.055440 (±1e-6). (ii) The X-IK refit of §3 gives max \|Δp\| ≤ 1e-9 against `per_trial_X_IK.npz`, 2,400 trials / 480 errors, and the mean per-person AUC 0.8372 (4 decimals). (iii) The P refit of F7.2.10 G-R4 (iii). Any miss stops the run. |
| G-KP | The §4.3 builder checks; counts 8 people × 10 main sets × (6 errors, 24 correct) from the cache labels; no extra or baseline set in any pool. |
| G-TW | Twin integrity: A and C10 outputs are equal (bitwise) in the Kueper and Iwane runs; both sides read the same EMG layer hash. |
| G-OP, G-I, G-NC, G-S4, G-SF | As F7.2.10, for every arm of both sides. |
| G-S5 | As F7.2.10: realized unattended loss on real slots, lower 95 % bound ≤ α_t at T0 (0.10) and T1 (0.05), for C10 and DS (Kueper). |

## 10. Hypotheses (task 3)

### 10.1 Primary H1 (Kueper side, clean, K0, X0; intersection–union, α 0.05)

**H1: on 8 ErrP people that no firewall rule has seen, the frozen DS firewall keeps the confirm budget, lowers costly wrong actions against C, keeps false vetoes low and keeps the no-signal leak closed.**

| Part | Rule | Form reused from |
|---|---|---|
| **H1a** | M3 ratio DS / C10: upper ≤ **1.10** | F7.2.10 H1b, F7.2.9 H1a |
| **H1b** | Δw over T1–T3, DS − C10: upper < **0** (wrong-costly-action reduction vs C) | F7.2.9 H1b |
| **H1c** | M4 false vetoes of DS: upper ≤ **10 %** | F7.2.10 H1d, F7.2.9 H1c |
| **H1d** | NSU of DS, pooled tier-A kinds: upper ≤ **0.1 %**, R-CI rule (max of the Kueper-person cluster-bootstrap upper and the Clopper–Pearson upper); p rule of F7.2.10 amendment A1; a `none`-reserve block counts as a commit | F7.2.10 H1a |
| gates | G-S6, G-R6, G-KP, G-TW, G-OP, G-I, G-NC, G-S4, G-SF, G-S5 | — |

### 10.2 Secondary family (Holm, α 0.05; p as F7.2.8 §8.3, a hypothesis takes the largest p of its parts)

| Id | Hypothesis | Parts |
|---|---|---|
| H2 | D-OP1 alone (D10, Kueper) meets the H1a–H1c lines | M3 D10 / C10 ≤ 1.10; Δw T1–T3 D10 − C10 < 0; M4 D10 ≤ 10 %. NSU of D10 is report only (D10 leaks by design: 920 of 25,600 in F7.2.10). |
| **H3** | **Gain transfer:** the Kueper gain is not smaller than the Iwane gain by more than half the F7.2.10 Iwane gain | TRg = Δw_K − Δw_I: upper ≤ **+0.228 pp** (0.457 / 2, rounded down) |
| **H4** | **Cost transfer:** the Kueper confirm cost is not larger than the Iwane cost by more than 0.05 | TRc: upper ≤ **+0.05** |

H1 is tested alone at 0.05. The family-wise error over H1–H4 is at most 0.10.

### 10.3 Read order and report rows (no verdict)

- Read order: G-S6, G-R6, G-KP, G-TW, G-OP, G-I, G-NC, G-S4, G-SF, G-S5, then H1, then H2–H4 (Holm).
- Report rows:
  - HIT and VS per side; TRr with CI.
  - The Iwane twin against the committed F7.2.10 values (same rules, new masters; no rule).
  - NSU per kind per arm and side (D10 is the Kueper analogue of the F7.2.10 920 / 25,600); adversarial kinds report only.
  - DH vs DS lost actions; L(DS) − L(D10).
  - K2: NSA and attended wrong commits.
  - M10 short reserves per side and their use.
  - Error epochs among the wrong primaries with a squeeze before 0.50 s (count).
  - X-IK AUC on the test pools (mean of per-person values, a sanity row).
  - The Kueper-person jackknife (8 leave-one-out values of every H part).

## 11. Confidence intervals

As F7.2.10 §9, with **cluster = Kueper person (8)**. A bootstrap rep brings all slots and all no-signal inputs of every v that holds that person (10 v), with the Iwane twin values of the same v. 10,000 reps for every ruled quantity and 2,000 for report rows; percentile, two-sided 95 %, paired over arms and over sides. Seeds `gen("kp_boot", M, (c,))` and `gen("kp_boot_report", M, (c,))`. Ratios are ratios of sums inside each rep. With 8 clusters a percentile bootstrap can be narrow; the jackknife row is shown beside every H part.

## 12. Power (before the freeze; `power.py`, `results/power.json`; task 4)

`power.py` reads only the committed F7.2.10 and F5.4.3 `summary.json` files and the metadata counts of §1 (no label, no signal). Model:

- EMG side per v (80 v): wrong unattended T1 calls of C10 (23 in all, gamma–Poisson, shape 0.5), right T1 reads (585), right T3 reads (605), C10 confirms (1,331) and done tasks (510 of 640), DS soft confirms (+28) and done tasks (+1), all from F7.2.10.
- ErrP side: binormal person AUC (Kueper X-IK 0.837, person SD 0.048; Iwane W 0.898, SD 0.069). The false-veto rate of each (person, replicate) is the exact order-statistic rate of a 99th percentile over n correct calibration epochs (Kueper 72: mean 2.34 %; Iwane 140: 1.69 %, F7.2.10 observed 1.76 %).
- Hit at OP-1 = Φ(d′ − z(1 − f)). Iwane model 0.41 against the F7.2.10 observation 0.478 (11 of 23).
- 2,000 simulated data sets; each one uses the 8-cluster percentile bootstrap (1,000 reps). H2–H4 at the strictest Holm step (α 0.05 / 3).
- Model check (Iwane only, 16 clusters): bootstrap SD of Δw 0.142 pp (F7.2.10 jackknife SE 0.145 pp); of the DS / C10 ratio 0.0086 (F7.2.10: 0.0093).

| Scenario | Kueper hit | Exp. ratio DS / C10 | Exp. Δw DS − C10 | H1a | H1b | H1c | H1 (×H1d) | H2 | H3 | H4 |
|---|---|---|---|---|---|---|---|---|---|---|
| **primary** (binormal) | 0.27 | 1.061 | −0.26 pp | 0.90 | **0.78** | 1.00 | **0.71** | 0.63 | **0.15** | 0.85 |
| pessimistic (pooled bins, hit 0.21) | 0.21 | 1.060 | −0.20 pp | 0.91 | 0.63 | 1.00 | 0.57 | 0.45 | 0.09 | 0.85 |
| optimistic (scaled to the Iwane observation) | 0.31 | 1.061 | −0.30 pp | 0.90 | 0.85 | 1.00 | 0.76 | 0.70 | 0.13 | 0.86 |
| calibration-to-test shift (false vetoes × 2) | 0.38 | **1.101** | −0.36 pp | **0.07** | 0.92 | 1.00 | 0.07 | 0.19 | 0.28 | 0.05 |

| H1d (25,600 tier-A inputs; pass iff k ≤ 15) | Expected k | Power |
|---|---|---|
| F7.2.10 DS observed (0 of 25,600) | 0 | 1.00 |
| F7.2.10 zero-count upper (0.0144 %) as the true rate | 3.7 | 1.00 |
| 4 × that rate | 14.7 | 0.59 |
| 7 × that rate | 25.8 | 0.03 |

| Pool feasibility (7 test sets: 42 errors, 168 correct) | Value |
|---|---|
| mean error demand per v (R3′: called + wrong) | 34.2 |
| v with a short error reserve | 3.4 % (about 4.7 short reserves each, on the late slots) |
| v with a short correct reserve | 0 % |
| replicate stopped by a primary draw (R7) | 0.002 % |

Pre-stated consequences:
1. H1 is moderately powered (0.71). Its main risk is **H1b**: the X-IK veto catches fewer wrong T1 calls (expected 0.27 against 0.41–0.48 on Iwane), and only about 23 wrong unattended T1 calls exist in 5 replicates. A fail of H1b then means "the gain is not shown on these 8 people", not "the veto does not transfer".
2. H1a fails if the Kueper false-veto rate on the test sets is about twice the calibration rate (scenario 4). A calibration-to-test shift inside one session (fatigue, electrode drift, the orthosis noise of the paper) is the named risk. H1c still passes there.
3. **H3 is expected underpowered (0.15).** The gain transfer rests on about 23 wrong T1 calls. A fail is "not shown". TRr is shown beside it.
4. H4 is powered (0.85) unless the false-veto shift of point 2 occurs.
5. H1d is close to known: the EMG side flags almost every no-signal call before the ErrP is read. It fails only if the leak on the new draws is about 4–7 × the F7.2.10 zero-count upper.
6. Short error reserves (3.4 % of v) do not touch the K0 real-slot lines. They touch only K2 and no-signal inputs at T1; there they count against the leak line.

## 13. Runtime and stop rule (CPU only, one thread)

| Step | Estimate |
|---|---|
| G-R6 (i): F7.2.10 rebuild on its masters | about 12 min |
| G-R6 (ii): X-IK refit and scoring (16 Iwane fit sets, 2,400 Kueper epochs) | about 5 min |
| EMG layer, calibration slots, Kueper and Iwane traces, operating points | about 10 min |
| No-signal inputs (16 kinds × about 2,560 slots, P refit) | about 15 min |
| Arms, both sides, K0 and K2 | about 10 min |
| Scoring, 10,000-rep bootstraps | about 20 min |
| **Total** | **about 1.2 h** |

- Environment: `OMP_NUM_THREADS=1`, `HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1`, `.venv/Scripts/python.exe -I`, never uv.
- Claims: a CPU claim with `tools/session/claims.py` (owner claude, 1 thread, 3 h, 2 GB RAM).
- The job runs detached, with a log file. Per-stage pickles are the checkpoints.
- **Stop rule:** at 3 h wall clock the run stops and the log is kept. No partial result is read. A dated amendment states the change before any rerun.

## 14. Outputs, logging and privacy

| Output | Place |
|---|---|
| `prereg.md`, `freeze.json`, `power.py`, `results/power.json` | this folder (before the freeze; hashed) |
| `kp_*.py`, `run.py`, `launch.sh`, `README.md`, synthetic tests | this folder (phase 2) |
| Kueper pools, traces, `e` values, per-slot records | `<bci-data>/derived/2026-12-27-firewall-kueper-pairing/` only |
| `results/summary.json`, `results/run.log`, `results/operating_points.json` | counts, rates, CIs, p-values, hashes only. No person code, no virtual-subject key, no epoch ref, no score. A privacy check fails the run otherwise. |

- Results are write-once: a rerun writes `summary_<n>.json` and `run_<n>.log`, with the reason in `deviations`.
- Kueper people appear only as indices 0–7 in derived files. Their codes never enter a committed file of this card.

## 15. Limits stated before the run

- **Detector-reused people** (§0.1): the X-IK ranking on these 8 people is known. Only the firewall use is new.
- 8 people, one session, 60 errors each. Person-level CIs are wide; a percentile bootstrap with 8 clusters can undercover (jackknife shown).
- The error is felt, not seen, and the device acts for the person. Neither Kueper nor Iwane is an agent preview.
- The squeeze and the arm-movement change can add non-ErrP signal (F5.4.3: accelerometer null 0.618). EMG was not used. The 0–0.50 s window limits the squeeze part.
- The reference (TP9 / TP10 with FCz restored) is our choice.
- The EMG side, K0 and the confirm model are as F7.2.10, with the same limits (cued trials, reused R block B).

## 16. Not changed after the freeze

The following are fixed here:
- the ErrP recipe, the split (3 + 7 main sets), the pairing map, the draw rules and the worst-case `none` rule;
- the arms, the Iwane twin, the masters, the purposes and the NS kinds;
- the metrics, the gates, H1–H4, the lines, the Holm family and the CI method;
- the stop rule.

Changes:
- A change needs a dated amendment in `freeze.json` before any arm runs.
- Phase-2 output hashes are records, not amendments.
- Departures during the run go to `deviations`.
- Fixes after results go to `post_results_corrections`, with the diff and the effect.
