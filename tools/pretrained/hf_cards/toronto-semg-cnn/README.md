---
license: cc-by-4.0
library_name: fidetype
pipeline_tag: other
tags:
- brain-computer-interface
- emg
- semg
- typing
- keystroke-decoding
- neuroscience
- numpy
- research
---

# toronto-semg-cnn: forearm surface-EMG key-press classifier (research software)

This model classifies key presses from forearm surface EMG (electromyography). For each key press it gives one of 27 classes: the letters a to z and space. It is part of [Fidetype](https://github.com/zhangzibo/fidetype), an open-source toolkit for brain-computer and body-computer interfaces.

**Research software. Not a medical device.** It is not for diagnosis, treatment or any clinical use. All numbers below come from an offline replay of one public data set. They are not results of a user study.

## What it decodes

| Item | Value |
|---|---|
| Input | Forearm surface EMG, 16 channels, recorded at 2 kHz and decimated to 1 kHz |
| Preprocessing (done by the fidetype reader) | High-pass 20 Hz, notch 60 Hz, low-pass 450 Hz (zero phase). Each channel is divided by its median standard deviation over the session's recordings |
| Window | One window per key press, -0.35 s to +0.35 s around the key time from the keylogger. The model reads the centre 0.5 s |
| Model | Small 1-D convolution network (our own code, NumPy runtime) |
| Output | One frame of 27 class scores per key press |

## Load it with fidetype

Install `fidetype` 0.2 or later and `huggingface_hub`. Then load the model in one line:

```python
import fidetype.pretrained as p
from huggingface_hub import snapshot_download

m = p.load("toronto-semg-cnn", weights=snapshot_download("fidetype/toronto-semg-cnn"))
```

The loader checks the size and the SHA-256 of the file against the model manifest in the package. It refuses a changed file.

```python
streams = m.decode_file("CleanData/P1/T2")   # one session folder of the data set: Data/*.rhd, Keylogs.txt, LAG_TIMINGS.csv
print(m.text(streams[0]))                     # greedy key readout
```

The file readers need `scipy` (`pip install "fidetype[data]"`).

## Files

| File | Role | Licence | Size (bytes) | SHA-256 |
|---|---|---|---|---|
| `toronto-semg-cnn.weights.npz` | CNN weights (NumPy arrays, no pickle) | CC-BY-4.0 (attribution required) | 634098 | `3d50dfb78bb7f4f8aa22855d00357ab0f6cef67451e1554f8ee3fe9eaed98bb0` |

## Training data, licence and citation

- Data: the Toronto sEMG typing data set (Achituve et al. 2025), 19 participants. Data licence: CC BY 4.0 (Borealis, doi:10.5683/SP3/KV65VI).
- Training: day 1 of all 19 participants. Validation: 10 % of the day-1 files. Test: all day-2 key presses (14,929).
- Code: our own (Apache-2.0). The data set's own baseline code (CC BY-SA 4.0) was read once to learn the alignment rule. Our reader and network copy none of it.
- The weights are an adaptation of a CC BY 4.0 data set, so they are CC BY 4.0 too.

**Attribution is required.** When you share or use these weights, give this line:

> Toronto sEMG typing dataset: I. Achituve, J. Beutel, A. Eby, E. Fetaya, K. Koivisto, J. Zariffa. Scientific Data 12, 440 (2025). doi:10.5683/SP3/KV65VI. CC BY 4.0.

Please also cite the data set paper in your work (Achituve et al., Scientific Data 12, 440, 2025).

## Results (day 2, 19 participants, 14,929 key presses)

| Measure | Value |
|---|---|
| Key accuracy (27 classes) | 0.168 |
| Letter accuracy | 0.249 |
| Space accuracy | 0.010 |
| Chance | majority class 0.338, uniform 0.037 |
| Control: same training with shuffled labels | 0.022 |

## Intended use

- Research on EMG typing decoders, language-model readouts and trust layers, on the public Toronto data set.
- Tests and demonstrations of the Fidetype toolkit.

Do not use it to type for a person without a check by that person. Do not use it for any medical or safety decision.

## Trust: choices, never decisions

No trust guard ships with this model. If you add one with `fidetype.trust.calibrate`, the Fidetype guards offer choices and never decide for the user: the user always chooses what is typed.

## Limits

- **Weak decoder.** About one key in six is right on a new day. Use it with a language model and a trust layer, not alone.
- **One data set, its 19 participants only.** A new person or a new electrode position needs calibration data and new training.
- **Key times come from the keylogger.** It is not a real-time decoder.
- **Isolated, paced key presses.** The data are 5 spaces, then 10 presses of one letter per recording, not free typing.
- **Not causal.** The filters are zero phase over the whole recording, and the window ends 0.25 s after the press.
- **Offline replay only.** It was not tested with a live user.
- **Not a medical device.** Research software, with no warranty.

## More information

- Toolkit and documentation: https://github.com/zhangzibo/fidetype
- Licences of all released model files: `LICENSE-WEIGHTS.md` in the toolkit repository
