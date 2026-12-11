# P19-09 step 1: CPU sanity run (exploratory, dev only)

Data: Gaddy & Klein silent-speech EMG (Zenodo 4064409, CC BY 4.0). Attribution: Gaddy, D. & Klein, D. (2020), "Digital Voicing of Silent Speech", EMNLP 2020.
Plan: [plan.md](plan.md). Script: [baseline_sanity.py](baseline_sanity.py). Not pre-registered. **No test-set score.**

## Setup

| Item | Value |
|---|---|
| Features | `fidetype.data.gaddy_emg.emg_features`: 2 Hz high-pass + 60 Hz notches, 5 TD features + 9 STFT magnitudes per channel, 112 columns, 100 Hz. Normalised per (group, session) with training recordings only |
| Targets | CMUdict pronunciations, 41-token symbol vocabulary (blank, word boundary, 39 phonemes) |
| Items | train 6,492 (of 8,055: recordings with an out-of-dictionary word are dropped), dev 144 (of 200, same rule). Test not used |
| Model | linear 112 -> 256, conv k=5 stride 2 (50 Hz), 3-layer BiGRU 192, linear -> 41; 2,222,761 parameters; CTC; AdamW 1e-3 |
| Compute | CPU only (`HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1`), 4 torch threads (16-core machine), one epoch = **35.0 min** |
| Decode | greedy CTC |

## Result after 1 epoch (dev, 144 silent recordings)

| Condition | Dev PER |
|---|---|
| real input | **0.754** |
| time-shuffled feature frames (same values, random order) | 0.775 |
| zeroed input | 1.000 (empty output) |
| empty output (reference) | 1.000 |

Train CTC loss 3.32 after the epoch.

## What this says

- The chain works end to end on real recordings: archive -> loader -> features -> phoneme targets -> CTC training -> decoding -> PER on the published dev split.
- After one epoch the model mostly outputs a phoneme prior. The time-shuffled control is only 2.1 points worse than real input. So this run gives **no evidence yet** that the model reads phonemes from the time course of the signal. It is a pipeline check, not a decoder result.
- One epoch of this BiGRU takes 35 min on 4 CPU threads. 40-80 epochs would take about 23-47 h. That is too slow for iteration on CPU (see the plan, section 6).

## Rerun

```
set HIP_VISIBLE_DEVICES=-1 & set CUDA_VISIBLE_DEVICES=-1 & set OMP_NUM_THREADS=1
.venv\Scripts\python.exe -I experiments\2026-12-11-gaddy-emg-path\cache_features.py --root D:\bci-data\raw\gaddy-silent-speech\extracted --split references\repos\dgaddy-silent-speech-meta\testset_largedev.json --cmudict D:\bci-data\lexicon\cmudict\cmudict.dict --out D:\bci-data\derived\gaddy-emg\feat-v1 --workers 4
set OMP_NUM_THREADS=4
C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-12-11-gaddy-emg-path\baseline_sanity.py --cache D:\bci-data\derived\gaddy-emg\feat-v1 --run D:\bci-data\runs\gaddy-emg-sanity --minutes 35
C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-12-11-gaddy-emg-path\baseline_sanity.py --cache D:\bci-data\derived\gaddy-emg\feat-v1 --run D:\bci-data\runs\gaddy-emg-sanity --controls
```

The feature cache takes about 10 min with 4 worker processes (8,354 recordings). The run continues from `ckpt.pt` if restarted with a larger `--minutes`. Weights and the manifest (it holds sentence text) stay outside the repo.
