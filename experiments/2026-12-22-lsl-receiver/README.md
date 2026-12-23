# Cold-start LSL receiver diagnostic

2026-12-22, P4-24, base `8bb91409`. Generated streams only. The [registered run failed](../2026-12-15-lsl-frame-parity/results.md) with four incomplete transports. The original aggregate cannot identify which inlet was incomplete. This diagnostic neither reads nor retries those attempts. Keep that result and its private evidence intact.

## Native check

One Windows process ran [diagnose.py](diagnose.py) in 101.578 seconds. Both arms completed 40/40 generated comparisons with zero faults. **The native check did not reproduce the failure.** It gives no evidence of an improvement in reliability.

| Payload check | Cold | Ready |
|---|---:|---:|
| Frames sent / received | 14,424 / 14,424 | 14,424 / 14,424 |
| End markers sent / received | 40 / 40 | 40 / 40 |
| Heartbeats sent / received | 0 / 0 | 0 / 0 |
| Numeric / marker tail samples | 0 / 0 | 0 / 0 |
| Numeric / marker tail timestamps | 0 / 0 | 0 / 0 |
| Polls executed / budget | 1,288 / 1,288 | 1,288 / 1,288 |
| Setup probes received, numeric / marker | 0 / 0 | 40 / 40 |

Timings are median [min, max] in ms. The first and last observations are poll returns relative to the start of reception, after synchronous sending. The local monotonic clock was coarse. A zero means the observations shared a clock tick.

| Timing | Cold | Ready |
|---|---:|---:|
| Setup through send | 531 [531, 547] | 593 [578, 594] |
| First frame | 0 [0, 16] | 0 [0, 15] |
| Last frame | 15 [0, 47] | 15 [0, 47] |
| End marker | 0 [0, 16] | 0 [0, 15] |
| Through last poll | 437 [328, 485] | 438 [93, 500] |
| Pair setup through close | 1015 [906, 1063] | 1078.5 [719, 1125] |

## Method

Each arm used eight examples each of 2, 64, 200, 512 and 1,025 frames with 41 generated columns. Each matched pair used the same rotating peak pattern. The first arm alternated. Every attempt opened new outlets and inlets. There was no retry. This tests stream startup in a shared process.

Both arms use the [original paired caller](../2026-12-15-lsl-frame-parity/caller.py), the [original receiver](../2026-12-15-lsl-frame-parity/parity.py) and the [same isolation checks](../2026-12-15-lsl-frame-parity/loopback.py). The cold arm sends immediately after consumer admission. The ready arm sleeps 50 ms, sends one distinct setup sample on each channel and checks both values and timestamps within a shared 250 ms deadline. The numeric probe is outside the log probability domain. The probes precede payload handling and have separate counts. An invalid probe stops setup. The caller checks isolation and both TCP peers again before sending the payload.

For both arms, each poll requests 10 ms. The budget is 32 polls plus one per full 1,024 frames. A poll can return early. All three decisions must match. Each JSON line contains only generated counts, timings and fixed labels. A null tail means the original check short-circuited before that read. On incomplete transport, the diagnostic samples each queue once more without waiting, up to one chunk. These `*_after` counts are separate from the original tail reads. They cannot repair the verdict or distinguish permanent loss from a later arrival. The final line records completion and faults. An incomplete run cannot pass.

## Mechanism and next registration

[Injected faults](test_diagnose.py) demonstrate two ways to exhaust the same budget.

* A simulated marker path that drops sends for its first 25 ms loses the cold end marker. The ready arm succeeds in this model. A missing setup probe stops the ready arm before payload transmission.
* With one row per numeric pull for 32 polls, both arms stop at 32 of 64 frames. The end marker arrived. The diagnostic finds the other 32 frames queued after the verdict. All samples were present. The poll budget bounds calls, so small partial chunks can cause incomplete transport even without loss. The setup probe alone cannot fix this case.

Neither mechanism can be attributed to the earlier four failures. Before a separate real registration, test a receiver that collects partial rows within each existing timed pull under generated fragmentation and delay. Require a bounded wait, unchanged poll count and strict tails. Freeze the chosen caller, input pins, admission checks, setup deadline, failure accounting and zero-fault criterion in a new plan. Count failed setup attempts and keep all failures. Use a separate output root and new full manifest run only after authorization, independent review and commit.

## Reproduce with generated data

From the repository root in PowerShell, the tests use in-memory transport. Reserve the native slot before the final command. It needs read access to effective Windows firewall policy. No network settings change. The runner stops starting new pairs after 140 seconds. Setup, native cleanup and policy checks can extend elapsed time.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$exp='experiments/2026-12-22-lsl-receiver'
.venv\Scripts\python.exe -I -B -m pytest -q -p no:cacheprovider $exp
.venv\Scripts\python.exe -I -B "$exp/diagnose.py" --native
```
