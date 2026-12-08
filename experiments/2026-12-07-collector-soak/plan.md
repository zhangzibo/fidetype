# Collector endurance protocol for independent review

Use one Windows or Linux machine, local CPU, generated input and an otherwise idle timing slot. Commit the reviewed plan and harness before the endurance run. The short engineering check below found a repeated final-utterance identity after LSL source replacement. The processor fix and its generated recheck are recorded below. [Collector contract](../../docs/collector.md) · [Earlier live-path soak](../2026-11-13-m6-13-soak/results.md)

## Workload and gates

Use one production collector process for the full 24 hours. Every ten seconds, send one generated key window plus an explicit segment boundary over a real WebSocket producer, then one over a native LSL frame and marker outlet. Alternate the known letter across cycles. Wait for each exported decision before sending the next boundary. The two receivers share the validate and packaged synthetic-key trust guard processors. The JSONL and WebSocket exporters receive the same decision. The producer and subscriber run in the controller, outside the collector RSS measurement. Machine-only LSL discovery uses a fresh source name. WebSocket binds a dynamically allocated loopback port. A process lock serializes local soak harnesses. Reserve at least 256 MiB free disk throughout and coordinate with other native timing jobs.

* Complete 8,640 scheduled pairs on one uninterrupted collector. Count every one of the 17,280 expected final decisions on both exports. Require exact file/WS payload equality after removing the WS transport sequence, expected session, letter, commit action, sequence and utterance number. A repeated final for the same session and utterance fails, including after reconnect. Check guard, file, WS and timed decision-step totals at shutdown, including trailing file records.
* At every 90th cycle after startup, break the WS input connection before sending the next event. Resume the same producer. Disconnect the subscriber, let the file exporter record the next decision while it is offline, and recover exactly one pending WS decision from its next sequence. At every 180th cycle destroy both LSL outlets after a complete boundary. Require two observed losses before recreating outlets with the same source IDs, both native inlet consumers and two observed reconnects. Record a failure for missing or repeated decisions. This protocol tests losses at boundaries; a cut mid-utterance requires a separate workload.
* Enable the collector's own latency recorder. Require one received-trigger sample and one added-latency sample per decision. The endpoint runs from WS receiver arrival or LSL inlet pull of the trigger through the last exporter return. Compute the production p95 over all decision steps, including startup and reconnects. The full vector fits its 100,000-sample capacity. Require p95 strictly below 50 ms. This scope excludes time before native inlet pull and time from exporter return to subscriber display.
* Measure current collector working set on Windows or resident pages on Linux every six cycles. At shutdown read the OS lifetime peak working set (Windows) or peak RSS (Linux) to catch spikes between samples. Require that peak at most 768 MiB, and maximum after ten minutes at most 128 MiB above the first post-warmup sample. Record RSS and monotonic elapsed time privately. Require every scheduled sample and successful shutdown. These gates cover one fixture and workload.

## Operations

Each epoch records its own process lifetime peak, including an orderly pause. The RSS time stamp comes from the collector's monotonic clock at measurement. A missing OS counter or a crash before the final reading leaves that epoch's peak unavailable. The run cannot pass the peak gate with missing evidence. A measured exceedance in any epoch still fails the gate.

Use the repo CPU interpreter with NumPy, pylsl/liblsl and websockets installed. Set both GPU masks to `-1` and OMP, OpenBLAS and MKL thread counts to `1`. Run from this directory. Create each run in a new private directory outside the checkout.

```text
python -IB soak.py smoke <new-private-smoke-directory>
python -IB soak.py status <run-directory>
python -IB soak.py pause <run-directory>
python -IB soak.py resume <run-directory>
```

Only after review and registration, start the full run with `python -IB soak.py registered <new-private-directory> --reviewed-revision <full-committed-revision>`. The operator verifies the independent receipt and the clean reviewed production dependencies before launch. The command checks HEAD and both protocol files. Use the same revision on resume. Save the terminal output privately. The command neither schedules a service nor registers a GPU job.

The controller checkpoints after each verified pair by atomic replacement. A pause waits for the current pair, closes transports and the collector, and leaves the prior evidence in its epoch directory. Resume starts a new collector and continues with the first uncheckpointed pair in a new epoch. An abrupt controller exit may leave an uncheckpointed partial pair; retain its old epoch files. A resumed day-long run is diagnostic and cannot earn an uninterrupted pass. A failed run is terminal. A fresh uninterrupted attempt needs a new directory and retains the previous failure. A summary gives p95, sample counts, RSS and identity failures for that epoch. Multiple epochs must never be combined to assert continuous uptime.

## Generated engineering observation

The short mode schedules six pairs, with two WS source/subscriber interruptions and one full native LSL outlet replacement. In a local Windows run, all 12 expected letters arrived with continuous decision sequence numbers and equal payloads on both exporters. After LSL replacement the next three final decisions reused utterance numbers in the same session. The complete smoke p95 was 296.072 ms, including startup. Six RSS samples ranged up to 54.41 MiB, with 2.84 MiB growth from the first reading. Both the identity and latency gates failed on this short workload. A separate pause after three pairs resumed the remaining three in a second collector process. Short runs exercise the instruments and recovery. The 24-hour duration, long-run RSS behavior and registered latency distribution remain unmeasured.

The production guard fix retains the next utterance number alongside each existing session sequence counter across loss, close and replacement. A second normal-entry smoke produced 12 matching decisions, zero reused or misnumbered finals, two WS resumptions and one LSL replacement. The measured whole-process peak was 55.62 MiB. All 12 decisions had receiver-arrival and exporter-completion samples. Combined p95 was 294.728 ms; the six WS decisions had p95 481.235 ms and the six LSL decisions 0.795 ms. The startup-inclusive short workload still exceeded the latency budget. The 24-hour test remains pending.
