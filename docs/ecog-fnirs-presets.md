# ECoG voltage and fNIRS haemoglobin concentration

Both signal presets apply a causal band-pass to each channel. They keep the sampling rate, channel order and physical unit. Use the same preset during decoder training and replay.

| Preset | Input | Band | Example rate |
|---|---|---|---|
| `ecog` | Referenced electrode voltage, in one common unit such as V, mV or uV. The default is uV. | 70–150 Hz | 1000 Hz |
| `fnirs` | Changes in oxyhaemoglobin or deoxyhaemoglobin concentration, in one common unit such as mol/L, mM or µM. Declare the unit. | 0.05–0.7 Hz | 7.8125 Hz |

The ECoG band follows a human auditory cortex study that processed the signals at 1000 Hz. The preset produces a signed, band-limited voltage. The study also calculated a power envelope and normalized it. [ECoG study, data analysis](https://pmc.ncbi.nlm.nih.gov/articles/PMC4854871/)

The fNIRS band follows the MNE preprocessing tutorial, which filters after optical density and modified Beer–Lambert conversion. Apply those steps upstream if your instrument supplies light intensity. Optical density, photon counts and raw intensity are unsupported preset inputs. Motion correction, short-channel regression and conversion from light intensity require separate processing. [MNE haemoglobin filtering example](https://mne.tools/1.3/auto_tutorials/preprocessing/70_fnirs_processing.html)

Fidetype uses a fourth-order causal Butterworth filter at each edge. These are implementation choices. Each channel starts from its first finite or guarded sample. By default the finite guard holds the last value after a nonfinite sample. Set `nonfinite="zero"` to substitute zero. The upper cutoff must fit within 45% of the sample rate. For example, ECoG accepts 400 Hz and refuses 250 Hz. fNIRS accepts 2 Hz and refuses 1 Hz. Specify the recorded rate.

```python
from fidetype.signal import preset

# samples shape is (time, channels); each column is HbO or HbR in mol/L.
pipe = preset("fnirs", fs=7.8125, channels=samples.shape[1], unit="mol/L")
filtered = pipe.run(samples)
```

For file replay, give the reader the recording modality. Use a model and guard prepared for the processed signal. The command reads the physical unit from the file header. If your source omits the unit, supply the known unit with `--unit`.

```sh
fidetype live --source file --path recording.edf --modality ecog --preset ecog --model decoder.model.json --guard decoder.guard.json
```

A partial channel-unit description is refused. Correct the source header before use. An explicit unit can fill missing metadata for an entire stream. It must agree with any unit already declared by the source.

Generated waveforms cover passband response and live file headers. On four seconds of public Podcast ECoG data (four voltage channels at 512 Hz), 13 consecutive chunks reproduced the full-array result exactly. [Podcast ECoG dataset, version 1.0.3, CC0](https://doi.org/10.18112/openneuro.ds005574.v1.0.3)

On one ten-second FineKyber excerpt (HbO and HbR in µM at 5 Hz), seven consecutive chunks reproduced the full-array result exactly. The source marks this motion-artifact excerpt as poor quality. Both checks test filter execution. [FineKyber release, CC BY-NC-SA 4.0](https://huggingface.co/datasets/neuroinfinite/fnirs-finekyber/tree/9405799e3b11b343cee8ad00e9d2af43fe849137), [original motion-artifact study](https://doi.org/10.1016/j.neuroimage.2013.06.054)
