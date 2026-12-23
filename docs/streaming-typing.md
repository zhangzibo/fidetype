# Streaming typing in Python

Watch a simulated typing session, then feed your own decoder scores to the same Python API.

**Status** — Alpha ([status levels](glossary.md#status-levels)). The demo uses generated input. It runs in memory and sends no keystrokes.

## Try the demo

Use Python 3.12 or later in an activated virtual environment. From the repository root, install this checkout and run the demo.

```sh
python -m pip install .
python -m fidetype.demo.typing
```

Watch the **Text** line. The preview grows as chunks arrive. The demo accepts `meet at`. It then holds `moon` because `noon` has a similar score. The accepted text stays at `meet at` until the simulated user corrects the guess. The final text is `meet at noon`.

Use `--no-wait` to skip the pauses. To try corrections yourself, open the [typing page](typing-ui.md).

## Decode one utterance

Connectionist temporal classification (CTC) assigns a score to each possible alignment between frames and text. Supply log probabilities in time order, with one row per frame. The default columns are blank, the letters a to z, then space.

```python
import numpy as np
from fidetype.streams.vocab import VOCAB
from fidetype.typing_decoder import TypingDecoder

decoder = TypingDecoder()
for symbol in ("g", "o"):
    rows = np.full((2, len(VOCAB)), 0.001)
    rows[0, VOCAB.index(symbol)] = 1.0
    rows[1, 0] = 1.0  # blank
    decoder.push(np.log(rows / rows.sum(axis=1, keepdims=True)))
    print(decoder.preview())

ranked = decoder.finish(primary=["go", "to"])
print(ranked[0].text, ranked[0].share)
```

Use a new decoder for each utterance. A preview can change. At the end, the decoder combines the paths you supply in `primary` with up to 64 beam candidates. It removes duplicates and sums all CTC alignments for each retained path. The search itself can miss paths. With a custom vocabulary, supply raw key strings before applying edits.

The **share** is the fraction of the total score mass within this candidate set. It can be high even when all candidates are wrong. The demo uses 90% as an example threshold. For decisions that can affect a user, use a [calibrated trust guard](trust-quickstart.md). The decoder does not calibrate confidence or authorize actions.

## Enable local CPU acceleration

The default uses NumPy. To run the same demo with the native scorer, install a trusted local compiler and run the command below.

| System | Compiler |
|---|---|
| Windows x64 | LLVM Clang with `lld-link.exe` in the same directory |
| Linux | GCC or Clang |
| macOS | Apple Clang from the command line tools |

```sh
python -m fidetype.demo.typing --native --no-wait
```

Use `--compiler` with the path to the compiler executable if it is outside your search path. Check the **Backend** line for `native`. If the compiler is unavailable, omit both `--native` and `--compiler` to run with NumPy.

For an app, build once before input starts. Reuse the scorer across utterances inside the context. It builds in a temporary directory and cleans up when the context closes.

```python
from fidetype.fast_ctc import CTCScorer
from fidetype.typing_decoder import TypingDecoder

with CTCScorer.compile() as scorer:
    decoder = TypingDecoder(scorer=scorer)
    # Push chunks and call finish() here, as in the example above.
```

This speeds up the rescoring step for suitable batches. The pauses in the demo simulate a typing pace. They do not measure latency on a device.
