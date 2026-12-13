# Send hypotheses from a beam search

Use a hypothesis stream when your decoder already produces ranked text candidates. From the repository root with Fidetype installed, run the generated example.

```sh
python examples/hypothesis_stream.py
```

Expect one preview and two final decisions. The example sends its first list with `is_final=False`, sends the revised list with `is_final=True`, then calls `segment_end()`. A second final list and `end()` complete the stream.

Pass your decoder's ordered text and score pairs to `StreamWriter.hypothesis`. Set `score_semantics` to match the scores your decoder emits. The example uses uncalibrated probabilities. Fit a guard on your own labelled outputs before relying on its decisions. [Writer example](../examples/hypothesis_stream.py) and [guard calibration](how-to-fit-a-trust-config.md).
