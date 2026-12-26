# Writing-only resource preflight · P14-12

**Admission blocker.** The [current core](fit.py) requires float32 CPU execution
for both training and inference. It uses `zero_infinity=False`, checks losses
and AdamW updates, and returns an in-memory inference callback after step 3,000.
It has no checkpoints or GPU binding. Its caller-supplied `proceed` checks
cannot interrupt a stalled step. **Full CPU fit time is unknown.** A CPU
proposal needs its own measured preflight, budget and resource admission.

For the [draft](writing_only.md) (`d277ea1d43fe`), the **11-hour ceiling**
below applies only to a prospective GPU fit plus downstream work in one
queue slot. It requires a separately implemented and reviewed GPU binding,
parity checks against the CPU core, and a supervised end-to-end runner.
Historical reports and code at `f3ad0230` supply the proxies. No new measurements.

## Work and historical rates

- The [E1 summary](../../experiments/2026-11-19-p15-08-e1-cross-body/results/summary.json)
  records scratch R, all data, seeds 0 and 1, each with 781 sentences, 506.027
  writing minutes, 3,000 updates and zero skips. Its [plan](../../experiments/2026-11-19-p15-08-e1-cross-body/plan.md#L45-L50)
  lists 33,993 training characters. The new split and preserved `#` change the
  label budget. No scratch-specific elapsed time or peak VRAM appears in that summary.
- A [later scratch run](../../docs/archive/handoff-2026-11-13-to-2026-12-07.md#L782)
  reported about 0.34 s/step at 4,500 of 6,000 steps. At that rate 3,000 steps
  take 17 min, consistent with the [RX 7800 XT E-arm estimate](../../experiments/2026-11-23-p15-45-c2-full-data/plan.md#L73).
  The [all-budget E comparison](../../experiments/2026-11-23-p15-45-c2-full-data/results.md#L48-L51)
  charged 9,058 s for eight 3,000-step runs on the same architecture, including
  other work. That gives 0.3774 s/step amortized or 18.87 min per fit. E used
  transfer initialization. Neither observation measures this draft.
- Keep the [salted whole-pool order](../../experiments/2026-11-19-p15-08-e1-cross-body/e1.py#L99-L106).
  At each zero-based [step](../../experiments/2026-11-19-p15-08-e1-cross-body/run.py#L392-L414)
  seed NumPy with `[0,999999,0,step]`, draw both Torch seeds before permuting,
  then [pack](../../experiments/2026-11-19-p15-08-e1-cross-body/e1.py#L310-L334)
  in permutation order. Stop at the first item that would make
  `batch_size × longest_length > 24,000`. The first item always enters,
  even if oversized. The 72 million padded-row ceiling (3,000 × 24,000)
  therefore holds only if every length fits. Fewer trials do not reduce
  the update count. Check label lengths plus adjacent repeats before CTC.
  The [historical loop](../../experiments/2026-11-19-p15-08-e1-cross-body/run.py#L405-L414)
  used `zero_infinity=True`. Preserve the current core's visible alignment
  failures and stop on any skipped update.
- Freeze step 3,000. One validation pass on 62, then 124 calibration and
  254 × 3 test examples give **948 inference examples**. Exclude E1's repeated
  validation and best-checkpoint testing. Budget [one calibration](word_guard.py)
  with 31/47/46 items, [cached decoding](../../src/fidetype/eval/harness.py#L240-L282)
  of 124, [46 LTT rechecks](../../src/fidetype/trust/dropin.py#L2271-L2291)
  and [300 uniform + 300 shuffled decisions](../../src/fidetype/trust/dropin.py#L3078-L3114).
  That is 770 decoder calls before [762 locked readouts](replay.py), each
  with greedy and word decoding. The 600 controls reuse frame outputs.
  Refusal still requires all test decodes. Include both 2,000-draw session bootstraps.

## Projected GPU fit and downstream wall time

The [older CPU guard](../../experiments/2026-11-20-p14-41-willett-guard/results/results.json)
used [four threads and a different beam](../../experiments/2026-11-20-p14-41-willett-guard/results.md#L23-L85).
Use its [three forward variants](../../experiments/2026-11-20-p14-41-willett-guard/run.py)
as a rough proxy. Set F = 722.4 / (3 × 186) = 1.295 s per forward and
D = 983.5 / 400 = 2.459 s per decision. Scale its 3,186.9 s calibration
by 124/106 for planning only. It included 106 extra nulls. Fixed controls
and the new [word search](word_lm.py) need separate measurement.

| Phase | Proxy minutes | Proposed allowance, min |
|---|---:|---:|
| Startup, verification, corpus and buffers | 30 assumed | 45 |
| One GPU fit, allowance includes checkpoint overhead | 18.87 | 60 |
| Validation, 62 F | 1.34 | 15 |
| Calibration, 124 F + scaled calibration | 64.81 | 285 |
| Replay, 762 × (F + D) | 47.67 | 195 |
| Scoring and evidence checks | 15 assumed | 30 |
| Shutdown reserve | — | 30 |
| Total | 2.96 h before reserve | **660 min** |

Keeping the GPU fit proxy fixed and multiplying only validation, calibration
and replay by four gives **8.65 h** before reserve. This sensitivity case cannot
bound long noisy sequences, compilation, I/O or edit costs. The older near-uniform
test alone took 852/80 = 10.65 s per decision.

## Memory and admission checks

- [Writing alone](boundaries.md) occupies 2,574,450 × 192 = 494,294,400 bytes
  (471.4 MiB) for 527 uint8 training cuts. Stream originals and test variants.
  Calibration retains 392 bytes per frame per float32 copy. At an illustrative
  5,000 frames × 124, two copies need 463.6 MiB before SDK streams, float64
  workspaces, [Python frame events](../../src/fidetype/trust/dropin.py#L653-L661) and the 50,000-word table. The old CPU peak
  of 1,194 MiB cannot certify this path.
- [XBody](../../experiments/2026-11-19-p15-08-e1-cross-body/e1.py#L219-L247)
  has 193×512 + 8×[1,054,208 per block](../../experiments/2026-11-16-p11-01-emg-decoder/emgdec.py#L211-L235)
  + 2×512 + 513×98 = 8,583,778 parameters. FP32 weights, gradients and two
  Adam moments total 131.0 MiB. At 24,000 padded rows one width-512 tensor
  costs 46.875 MiB, width 1,024 costs 93.75 MiB. Eight blocks retain multiple
  activations. Include convolution workspaces, padding, CTC state growing with
  maximum target length, optimizer temporaries and allocator reservations.
  For example, one FP32 CTC lattice at 24,000 padded rows and 100 labels
  costs 24,000 × 201 × 4 bytes (18.4 MiB). Actual target maxima are unknown.
- Before registration require independent synthetic parity and a separately
  authorized resource check. Have the upstream verifier bound lengths and target
  maxima without releasing held content. Reconstruct packing from approved training
  metadata. Exercise worst shapes on generated inputs, including longest singleton,
  flat and shuffled frames, full guard overhead and forced cancellation. Measure
  host and device high-water marks and end-to-end stage times, including
  single-thread host work. Block if unknown or outside the allowances.
  Never shrink a batch, drop a trial or retune to fit.
- Proposed limits are 12 GiB each for process-tree RAM and device use. Require
  at least 14 GiB free on the [historical 16 GB card](../../experiments/2026-11-16-p11-01-emg-decoder/plan.md#L97)
  and available host RAM ≥ 12 GiB plus the
  [queue start floor](../gpu_queue/README.md#resource-guards) before admission.
  Defaults are max(8 GiB, 25% RAM) and 150/100 GiB free on output/system disks.
  Watch defaults are max(4 GiB, 12.5%) for three consecutive 60 s checks and
  75/50 GiB disk floors. Honor stricter settings. Require separate peak monitoring
  and a fail-closed stop on missing telemetry or breached limits.
- Require verified inputs and permissions, review, registration, explicit owner
  safety approval and separate [exclusive queue admission](../gpu_queue/README.md#rules-for-a-start).
  Propose [Windows foreground supervision](../gpu_queue/gpu_queue.py#L1364-L1399)
  with `timeout_s=39600`, `auto_restart=false`, no watchdog recovery. Start
  accounting before setup. End substantive work by 37,800 s and reserve 1,800 s
  for finalization. A queue pause marker cancels a bounded job. Treat interruption,
  timeout or missing evidence as terminal. Keep private diagnostics only, with
  no resume, replacement fit or partial comparison. No such runner is supplied here.
