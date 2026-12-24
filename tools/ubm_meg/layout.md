# P19-10 MEG token order

This generated check targets Universal Brain 0.1.1, NeuralTrain and NeuralSet
0.5.0, and Torch 2.16.0+cpu. The installed Universal Brain defaults select
one patch per channel on axis 1. Its MEG override sets 100 samples per time
patch on the last axis. The encoder calls the tokenizer without subsampling.

**2026-12-24. Installed CPU check passed.** The wrapper returned 4,896 tokens
of width 768 in channel-major order with time varying fastest. All marker
positions matched. Both coil means and all 15 current and successor patch
pairs matched after pooling and conversion to float32 decoder inputs of shape
15 by 1,536 by 2. This verifies the generated layout fixture only.

After checking CPU claims and the RAM floor for 1.5 GB, use the isolated CPU
environment with both GPU masks set to -1, OMP, OpenBLAS and MKL thread limits
set to 1 and `HF_HUB_OFFLINE=1`. Run `python -I -B tools/ubm_meg/test_layout.py`
with that environment's interpreter. Direct execution runs the installed SDK
check. Ordinary test collection exercises only the generated oracle and guard.

The input marks samples 0, 1 and 99 of each patch. NeuralTrain does the
patching, packing, unpacking and final flattening through Universal Brain's
`on_device` wrapper. A fixed projection preserves the markers and the transformer
is an identity. The check compares every output slot to `channel * 16 + patch`
and checks both coil means and all 15 successor pairs through the study adapter.
It cannot establish the actual checkpoint configuration, learned representations,
recording geometry or timing alignment.

Installed source SHA-256 prefixes for review

| Package | File | Prefix |
|---|---|---|
| Universal Brain | defaults.yaml | 164e0f3c7f0a04b8 |
| Universal Brain | meg.yaml | 0f0cda3de31f494d |
| Universal Brain | checkpoints.py | 93350d84fd915364 |
| NeuralTrain | patching.py | 3e3f13d35c5cd4be |
| NeuralTrain | tokenizer.py | 4774ea700e13f89f |
| NeuralTrain | named.py | e0a3595542f0cf40 |
| NeuralTrain | model.py | 7c7154f838b885e1 |
| NeuralTrain | encoder.py | 579d6d8f5a6d762d |
