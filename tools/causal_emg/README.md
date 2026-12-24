# Generated causal sEMG replay

Run these commands from the repository root with the editable CPU environment.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'; $env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'
.venv\Scripts\python.exe -I -B tools/causal_emg/replay.py --demo
.venv\Scripts\python.exe -I -B -m pytest --noconftest -p no:cacheprovider -q tools/causal_emg
```

[Replay](replay.py) fits a separate [NumPy ConvCTC model](model.py) for
each input shape. The [KT-sEMG](../../src/fidetype/adapters/kt_semg.py)
profile has 32 channels. The [Toronto sEMG](../../src/fidetype/adapters/toronto_semg.py)
profile has 16. Both use 2,000 samples per second. The demo generates four
fit examples and four independent probes per profile. Each example has
three synthetic pulses. The active channel determines a toy symbol.
The command takes no files and saves no streams or weights.

## From samples to frames

- Supply finite real NumPy arrays in sample-by-channel order. Each example
  starts at sample zero. Each nonoverlapping block of 40 samples gives one
  RMS value per channel in the original amplitude units. No voltage unit,
  key log or cross-example normalization is assumed. Empty inputs, partial
  final blocks and mismatched profiles fail.
- `fit_source` takes a list of arrays paired with nonempty integer tuples.
  Model IDs 1–26 represent lowercase letters and 27 represents space.
  Blank 0 is reserved for CTC. Invalid targets and impossible alignments
  fail the fit. Repeats and spaces are preserved.
- `replay` takes only the fitted decoder, samples, source and rate. The
  convolution sees the current block and up to two earlier blocks of that
  example. Frame 1 covers samples 0–39 and has time 0.020 s, the right edge
  of that block. Each frame advances by 0.020 s. Logits are reordered by
  token into the SDK vocabulary and normalized for NeuralTextStream.
- Each stream must pass the SDK `trust-ready` check. The JSON summary
  counts frames, conforming streams and exact greedy CTC matches per
  profile. Character error rate (`cer`) divides total character edits by
  total reference characters across the probes.

## Packet input

For [streaming](streaming.py), create one decoder per generated example.
Pass contiguous zero-based sample offsets. A callback receives each
complete block's time in seconds and log probabilities in SDK order.
Use the same CPU masks as above.

```powershell
@'
import sys
sys.path.insert(0, ".")
from tools.causal_emg import replay
from tools.causal_emg.streaming import StreamingDecoder

profile = dict(source="kt-semg", sample_rate_hz=2000)
decoder = replay.fit_source(replay._generated(32, 32), **profile)
samples, _ = replay._generated(32, 33)[0]
stream = StreamingDecoder(decoder, **profile)
times = []
for start in range(0, len(samples), 23):
    stream.push(samples[start:start + 23], start_sample=start,
                emit=lambda t, row: times.append(t))
stream.finish()
print(len(times))
'@ | .venv\Scripts\python.exe -I -B -
```

Expect six frames. Only use the example after `finish()` succeeds.
Discard the example on any fault, including an incomplete final block.

## Limits

The demo checks software behavior on generated signals. The metadata
declares no calibration. Zero latency here means zero algorithmic lookahead.
There is no measurement of computation time or end-to-end latency.
The generated source names and channel counts establish no recording
provenance. The example provides no evidence of real typing accuracy,
safety or permission to use weights in a product.

Real training and held-out evaluation require a separate prospective plan,
review and approval. Resolve source-specific units, target coverage,
splits and licensing before that work.
