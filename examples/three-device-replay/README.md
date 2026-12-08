# Three-device replay

Replay an implant speech trial, a forearm typing burst and a MEG typing segment through one Fidetype Collector. The Collector makes a fresh trust decision for each input with the same frozen configuration. The existing typing page reads those decisions. It shows typed text, offered choices and withheld segments according to the action the Collector actually emitted.

From the repository root with the Python package installed, supply three **local decoder exports**, a frozen trust configuration and a new private directory outside the checkout.

```sh
python -I examples/three-device-replay/replay.py --implant /local/implant/trial.jsonl --wrist /local/wrist/burst.npz --meg /local/meg/segment.npz --trust /local/trust.json --out /local/replays/demo-01
```

| Input | Required export | What reaches the trust layer |
|---|---|---|
| Implant | One B2T '25 JSONL trial with the native 41-token phoneme vocabulary, frames, one final decoded **word** hypothesis and an explicit end. The published-output converter writes this format. | The decoder's word candidates and original scores. The published online sentence has one candidate and no measured sentence probability. The benchmark action does not set the Collector decision. |
| Wrist | One KT-sEMG burst saved with `kt_semg.keypress_stream(key_log_probs, key_times).to_npz(path)`. Each of the 32 columns represents a key. The adapter takes one row per detected or supplied press. Its default timing metadata describes oracle press times. | Key beam search renders key sequences into screen text and keeps repeated presses. |
| MEG | One SpanishBCBL segment saved with `spanishbcbl_meg.segment_stream(log_probs, frame_period_s, subject=..., session=...).to_npz(path)`. Use the native 28-token character vocabulary. | CTC prefix beam search merges repeated frames and handles blanks. The guard receives character confidence from aligned frame posteriors. |

The adapter names, modality, vocabulary, blank index and frame count are checked before replay. Keep each original recording boundary when you make the exports. Each file supplies exactly one utterance. The three receiver sessions are `implant/segment`, `wrist/segment` and `meg/segment`. Their clocks can start at different times. Use the session field of a decision to identify its source. The typing page plays the combined decision log in arrival order.

The output directory keeps `decisions.jsonl` with decoded text. Keep it private. To write the log without starting the page, add `--log-only`. To open it later, run `fidetype ui --decisions /local/replays/demo-01/decisions.jsonl`. Stop the page with Ctrl+C. [Typing page](../../docs/typing-ui.md) · [B2T published-output converter](../../tools/benchmark/make_b2t25_published.py)

The focused tests generate all three inputs, including ambiguous key scores and a blank MEG segment. They use the uncalibrated wiring example in `examples/collector/trust-example.json`. Real recordings need eligible private exports and a configuration whose calibration scope is documented. Sharing a configuration establishes common processing. Accuracy and wrong-commit rates require separate evidence for each use. A real three-source run and a privacy-cleared recording of the demo remain pending.

```sh
python -m pytest -q tests/test_three_device_replay.py
```
