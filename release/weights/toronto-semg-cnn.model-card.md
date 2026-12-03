# Model card: `toronto-semg-cnn`

Forearm surface-EMG key-press classifier for the Toronto sEMG typing dataset (Achituve et al. 2025). A small 1-D CNN gives one of 27 classes (a-z, space) for each key press. This is the cross-session model: trained on day 1 of all 19 participants, tested on day 2.

**Descriptive only.** This is an offline replay of a public dataset. It is not a user study.

## Files

| File | Role | Licence |
|---|---|---|
| `toronto-semg-cnn.weights.npz` | CNN weights (NumPy, no pickle) | CC-BY-4.0 (attribution required) |

SHA-256 and size: `SHA256SUMS` next to this card, and the manifest `src/fidetype/pretrained/manifests/toronto-semg-cnn.json`. The loader checks the file before use. Licence and attribution line: `LICENSE-WEIGHTS.md`.

## Use

```python
import fidetype.pretrained as p

m = p.load("toronto-semg-cnn", weights="path/to/the/release/folder")
streams = m.decode_file("CleanData/P1/T2")   # one session folder: Data/*.rhd, Keylogs.txt, LAG_TIMINGS.csv
```

The readers need `scipy` (`pip install fidetype[data]`) for the filters.

## Input and output
- Input: forearm surface EMG, 16 channels, recorded at 2 kHz and decimated to 1 kHz. Filters: high-pass 20 Hz, notch 60 Hz, low-pass 450 Hz (zero phase). Each channel is divided by its median standard deviation over the session's recordings.
- One window per key press, -0.35 s to +0.35 s around the key time from the keylogger. The model reads the centre 0.5 s.
- Output: one frame of 27 class scores per key press.

## Training
- Data: Toronto sEMG typing, day 1 (T1) of all 19 participants. Validation: 10 % of the T1 files (chosen by hash). Data licence CC BY 4.0.
- Test: all day-2 (T2) key presses.
- Code: our own (Apache-2.0). The dataset's own baseline code (CC BY-SA 4.0) was read once to learn the alignment rule. Our adapter and CNN copy none of it.

## Results (day 2, 19 participants, 14,929 key presses)

| Measure | Value |
|---|---|
| Key accuracy (27 classes) | 0.168 |
| Letter accuracy | 0.249 |
| Space accuracy | 0.010 |
| Chance | majority class 0.338, uniform 0.037 |
| Control: same training with permuted labels | 0.022 |
| Rerun with the NumPy package runtime on the raw day-2 files | 0.168 (difference 0.0) |

## Trust guard
None in this release. The Toronto experiment calibrated its guards on composed sentences, not on recordings. Calibrate your own with `fidetype.trust.calibrate`.

## Limits
- Weak decoder: about one key in six is right on a new day. Use it with a language model and the trust layer, not alone.
- Oracle key timing: the key times come from the keylogger. It is not a real-time decoder.
- Isolated, metronome-paced key presses (5 spaces, then 10 presses of one letter per recording), not free typing.
- Not causal: the filters are zero phase over the whole recording, and the window ends 0.25 s after the press.
- The 19 participants of the dataset only. A new person or electrode position needs new training.

## Licence and credit
The weights are CC BY 4.0, because they are an adaptation of a CC BY 4.0 dataset. Give this line when you share them:

> Toronto sEMG typing dataset: I. Achituve, J. Beutel, A. Eby, E. Fetaya, K. Koivisto, J. Zariffa. Scientific Data 12, 440 (2025). doi:10.5683/SP3/KV65VI. CC BY 4.0.
