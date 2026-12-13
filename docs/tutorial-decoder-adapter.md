# Write a decoder adapter

Turn timestamped decoder scores into a NeuralTextStream (NTS) file that another application can read and check.

**Status:** Alpha ([status levels](glossary.md#status-levels))

## Run the example

Start at the repository root with Python 3.12 or later and the base package installed. The example generates three CTC frames on the CPU. Choose a new output filename. [Install Fidetype](getting-started.md#1-install) · [Example source](../examples/tutorial_decoder_adapter.py)

```sh
python examples/tutorial_decoder_adapter.py generated-decoder.jsonl
python -m fidetype validate generated-decoder.jsonl --level trust-ready
```

The script prints `3 frames written; conformance: trust-ready`. The checker reports `requested level trust-ready: OK`. It also lists two unmet provenance checks. This generated decoder has no trained weights and the example does not assign a stream ID. The level describes the file format and metadata. Decoder accuracy requires a separate evaluation.

## Map one decoder frame

The example decoder emits an end time in milliseconds and three raw scores. Its columns are CTC blank, `a` and `b`, in that order. The first row is `(40, [0, 3, 0])`. The adapter writes time `0.04` seconds, and the highest probability belongs to `a`.

```python
for time_ms, logits in frames:
    writer.frame(time_ms / 1000, logits=logits)
```

To connect your decoder, replace the generated `frames` with its ordered output. Set the writer's `vocab` to the decoder's column order and `blank_id` to its CTC blank index. Pass raw scores as `logits=`, probabilities as `probs=`, or normalized natural log probabilities as `log_probs=`. The writer converts logits to normalized log probabilities.

Use the decoder's frame times in seconds. They must increase strictly. Set `frame_period` to the actual period for a regular decoder and supply the decoder name, version, modality and causal setting through `stream_meta`. At the utterance boundary, call `writer.segment_end` with the end time. Closing the writer emits the final `end` event. [Batch and streaming examples](../examples/emit_ctc_stream.py)

## Inspect what the consumer receives

```python
import fidetype

for event in fidetype.open_stream("generated-decoder.jsonl"):
    print(event["type"], event.get("t", ""))
```

Expect a header, three frames at 0.04, 0.08 and 0.12 seconds, a segment end at 0.12 seconds, and an end event. The highest-scoring columns are `a`, blank and `b`. If those columns or times differ in your own stream, check the vocabulary mapping and clock conversion before passing the stream to the trust layer. [Add a trust guard](tutorials-02-trust.md)
