# Paced hypothesis replay between two hosts

[P4-23](../../wiki/questions/roadmap-standard.md#p4-23-nts-over-lsl-across-two-hosts-with-a-paced-latency-run)
extends [Part A](plan.md) in a separate [harness](paced.py). The original
`run.py` remains a one-host loopback. The only checks performed for this
extension use generated inputs. No two-host latency result exists here.

## Offline check

From the checkout root, run the [synthetic tests](test_paced.py) in the CPU
environment. They use a scripted inlet, generated scores and virtual clocks.
No LSL outlet, network, recording or historical result is required.

```powershell
$env:OMP_NUM_THREADS = '1'
$env:HIP_VISIBLE_DEVICES = '-1'
$env:CUDA_VISIBLE_DEVICES = '-1'
.venv\Scripts\python.exe -I -B -m pytest -q -p no:cacheprovider experiments/2026-11-22-p4-21-lsl-replay/test_paced.py
```

## Future two-host run

Only proceed when both machines and the transfer are authorized. Use a
private isolated lab network. LSL discovery and the run ID do not authenticate
the peer or encrypt the stream. Hypothesis markers include candidate text.
Keep all input files and native logs private. Do not use a public network.

Use two distinct machines with unique host names, the same reviewed checkout,
the same CPU environment and the [LSL dependency](../../docs/lsl.md).
Check that LSL discovery can reach the other machine. A loopback-only LSL
configuration cannot do this. Each host needs an authorized local copy of
the same M4-06 `batch-ours.json` and `streams/hyp-ours/trial-*.jsonl` under
`--root`. The receiver uses the frozen config selected by [run.py](run.py).
The harness has no input download or transfer step.

Set the three CPU variables above on both hosts. On each host set
`$Root` to its local M4-06 directory. Generate `$RunId` once with
`[guid]::NewGuid().ToString('N')` and use that same value on both machines.
Use a fresh ID for every attempt. Start the receiver first, then the sender
within the discovery window. Run each line on its indicated host only.

```powershell
# Receiver
.venv\Scripts\python.exe -I -B experiments/2026-11-22-p4-21-lsl-replay/paced.py receive --root $Root --run-id $RunId
# Sender
.venv\Scripts\python.exe -I -B experiments/2026-11-22-p4-21-lsl-replay/paced.py send --root $Root --run-id $RunId
```

The sender waits for a consumer on each day's events-only outlet. Both
roles use the original session grouping and trial order. The first header
travels in the stream description. Subsequent markers carry the trial number
in an extension field. Each trial waits its own recorded `t_end - t_start`
before the final hypothesis, followed by `end`. This reproduces the span
between first and last frame at 1x. It cannot reconstruct inter-trial idle
time or decoder compute time. Missing, nonpositive, nonfinite or over
600-second spans fail input validation. A late send cannot shorten the next
trial to catch up.

`--timeout` defaults to 30 seconds, range 5–300. It bounds discovery and
consumer waits and sets the per-day grace beyond the sum of trial spans.
The inlet open and clock correction calls have separate 2 s and 1 s limits.
The receiver polls for at most 20 ms per step, checks for trailing events
for 250 ms and stops on loss or deadline. The sender holds the outlet open
for 2 s after the last marker. These are cooperative limits. They cannot
interrupt a hung native call. Confirm both processes exited before retrying.

## Read the aggregate report

- Require both roles to succeed. The receiver rejects a missing or matching
  short host name. Verify the physical hosts independently. Host names alone
  cannot establish machine identity.
- A1 checks one final per trial, matching IDs and ordered header, hypothesis
  and end events. A2 compares the full decision and policy inputs against a
  separate in-process replay. A3 checks the original batch fields. A4 requires
  zero faults, including rejections, aborts, loss, bad markers, late releases,
  timeouts and clock failures. A5 compares the ordered n-best list per trial.
  The CLI requires 816 distinct trial numbers and a matching batch length.
- The sender timestamps each hypothesis with its actual LSL clock immediately
  before push. The receiver requests clock correction on each pull with
  samples. The adapter adds the offset once. The trust runner measures
  receiver LSL time at final emission minus the corrected trigger timestamp.
  The receiver checks the trigger, correction evidence, interval and pacing.
  It rejects negative or nonfinite latency. Clock correction remains an
  estimate and can be biased by asymmetric network delays.
- A failed check or incomplete sample set suppresses both latency quantiles.
  For valid runs, `median_ms` and linearly interpolated `p95_ms` cover all
  trials. `p95_below_budget` compares the unrounded p95 strictly against
  [50 ms](../../docs/collector.md#integration-test-and-latency-budget).
  This comparison includes transport and ends at decision emission. The
  Collector's own `added` metric starts at reception and includes exporters.
  This harness cannot certify that separate metric.
- Exit 0 means sender completion or valid receiver parity and p95 below
  budget. Exit 1 means failed receiver checks or budget comparison. Exit 2
  indicates a setup, argument, input or transport error. Keep only aggregate
  results. Do not publish trial values, texts, identities or native logs.
