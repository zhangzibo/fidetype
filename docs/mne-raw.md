# Replay an MNE Raw recording

`MNERawSource` reads a continuous MNE-Python `Raw` object in sample order. Install Fidetype with the `data` extra to use it. MNE-Python uses the BSD 3-Clause licence. Recordings have their own terms. [MNE-Python licence](https://github.com/mne-tools/mne-python/blob/main/LICENSE.txt)

```python
from fidetype.adapters.mne_raw import MNERawSource

# raw is a Raw object that you already opened in MNE.
source = MNERawSource(raw, channels=["C3", "C4"], chunk_samples=128)
source.start()
try:
    while (chunk := source.poll()) is not None:
        print(chunk.samples.shape, chunk.times[0], chunk.times[-1])
finally:
    source.close()
```

Each row is a sample. Columns follow the requested channel order, or the Raw order when you omit `channels`. Inspect `source.info["channel_labels"]`, `channel_types` and `channel_units` in that order. Samples use float32. The clock uses float64 seconds from the acquisition sample counter, including `raw.first_samp`. Polling reads one bounded slice at a time and runs without wall-clock pacing. The caller can also use a disk-backed Raw. Keep the Raw open until replay ends.

EEG, ECoG, sEEG, DBS, EMG, ECG and EOG use volts. Magnetometers use teslas and gradiometers use teslas per metre. HbO and HbR use mol/L. Optical density and continuous-wave amplitude retain distinct units. Stimulus and unspecified miscellaneous channels carry arbitrary values. The adapter reports mixed modalities as `other`. It rejects unsupported channel types and preserves the original values without filtering or resampling. [MNE internal units](https://mne.tools/stable/documentation/implementation.html#internal-representation-units)

Attached global or selected-channel annotations named `keypress` and `segment_end` become timing markers. A marker on an interior chunk boundary goes into the next chunk. The final chunk includes a marker at the exclusive end of the recording, allowing half a microsecond for MNE annotation rounding. Other annotation text, subject metadata and filenames stay out of the source metadata. Select or prepare usable channels and spans in MNE before replay. Split concatenated recordings at MNE acquisition skips and boundaries.

## Decode and read back a generated recording

From the repository root, run the [example](../examples/mne-raw/replay.py).

```sh
python examples/mne-raw/replay.py generated.nts.jsonl
```

The example creates an annotated RawArray with 16 arbitrary-unit channels at 250 Hz. The packaged synthetic key decoder and guard produce frames and final hypotheses. The example writes a normal NTS stream, checks its trust-ready conformance and reads it back through the collector file receiver. This exercises generated signal only. Replaying another recording with a decoder requires matching the decoder's channel order, physical scale, sampling rate and timing.

## Replay a continuous EEG recording

For a local EDF file, supply a live model card and its n-best guard. The weights file belongs beside the model card. Choose a new output path. Replace the example channel names with the names in your recording, in the order the model expects.

```sh
python examples/mne-raw/replay.py recording.nts.jsonl --edf recording.edf --channel C3 --channel C4 --model eeg.model.json --guard eeg.guard.json
```

MNE opens the recording on disk. The adapter reads the selected channels in volts. Omitting `--channel` selects every channel in file order. This example uses fixed one-second segments. The summary counts frames, hypotheses and the end record that the collector read back.

The real-file check used one public resting recording from the EEG Motor Movement/Imagery Dataset v1.0.0 (Schalk et al., PhysioNet, ODC-By 1.0). It compared all 9,760 samples on each of 64 channels at 160 Hz against a separate EDF reader and checked every sample timestamp. The example then decoded two channels with weights fitted on generated features and a synthetic guard. This establishes file interoperability. Typing accuracy, guard calibration on EEG and hardware acquisition remain unmeasured. [Dataset and licence](https://physionet.org/content/eegmmidb/1.0.0/)

To repeat the check, set `FIDETYPE_P4_16_DATA` to the local directory containing the registered `physionet-eegmmidb` fixture. The test verifies its checksum before reading samples. Install the `data` extra and pytest, then run `python -m pytest -q tests/test_adapter_mne_raw_edf.py`. The generated replay runs separately with `python -m pytest -q tests/test_adapter_mne_raw.py`.
