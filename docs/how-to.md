# Stream decoder output and check trust decisions

Choose a task to connect a decoder, fit a guard, inspect its output or check an implementation before release.

**Status:** Alpha for the adapters and trust layer. Release Candidate for [conformance](conformance.md).

Start in the repository root with the Python package installed. Use a fresh local output folder for each run.

| Task | What you will do |
| --- | --- |
| [Stream over Lab Streaming Layer (LSL)](lsl.md#8-nts-streams-over-lsl) | Replay decoder events and receive trust decisions over LSL. |
| [Stream over WebSocket](how-to-stream-over-websocket.md) | Start a local server and send it a generated NTS file. |
| [Connect a BrainFlow board](consumer-devices.md#quick-start) | Try the synthetic board, then select a profile for your device. |
| [Send hypotheses from a beam search](how-to-hypothesis-streams.md) | Send partial and final n-best lists and inspect the decisions. |
| [Fit a trust config](how-to-fit-a-trust-config.md) | Calibrate a guard on generated scores and reload its saved configuration. |
| [Read a decision log](how-to-read-a-decision-log.md) | Count final actions without printing candidate text. |
| [Run conformance in CI](how-to-conformance-in-ci.md) | Check expected kit verdicts and validate a producer capture. |
