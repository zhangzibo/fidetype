# Personalizing a MEG typing decoder on CPU

Run this generated example from the repository root with the local CPU environment. It needs NumPy and the installed Fidetype SDK.

```powershell
$env:HIP_VISIBLE_DEVICES = '-1'
$env:CUDA_VISIBLE_DEVICES = '-1'
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$py = '.venv\Scripts\python.exe'
& $py -I -B tools/meg_personalization/run.py --demo --shots 3
& $py -I -B -m pytest --noconftest -p no:cacheprovider -q tools/meg_personalization/test_run.py
```

The CLI accepts only generated inputs. It invents two source people and one target, 12 channels at 100 Hz and six key presses per trial. The target has a different spatial pattern. Choose 1–8 labeled target trials with `--shots`. Changing this budget keeps the generated test set fixed. Output is aggregate JSON. No weights, signals, prompts or identifiers are saved.

## Comparison

[run.py](run.py) uses the SDK's [synchronous keystroke interface](../../src/fidetype/decoders/keystroke.py). It needs known key onsets. Each window spans 200 ms before to 300 ms after the onset. The decoder uses ten time bins per sensor, scales each key vector to unit length and predicts one of 27 classes (letters and space). The demo exercises eight letters. Each fit uses 40 full-batch steps on mean softmax cross-entropy.

| Arm | Initialization | Additional training |
|---|---|---|
| Frozen | Fit from zero on pooled source trials | None |
| Personal | Copy the frozen weights | Selected target trials |
| Target only | Zero weights | The same selected target trials |

All arms predict the same target keys. Each error rate is the number of incorrect top predictions divided by all evaluated keys. Compare the personal arm with frozen to assess adaptation and with target only to assess transfer. This measures synchronous key classification. It cannot establish onset detection, continuous text accuracy or a benefit on recordings.

## In-memory interface

`compare(pool, calibration, test, *, sources, target, shots, test_trials)` takes three iterables of SDK `KeyTrial` objects. Declare the source subject tuple, target subject, exact calibration budget and exact test count before scoring. Supply all declared sources. Use session `ses1` training sentences for the pool and calibration, then target session `ses2` test sentences. Order each person's trials by block and trial index. Exclude practice trials.

The runner merges [repeat identities](../../src/fidetype/data/spanishbcbl.py) for exclusion, recomputes the [sentence split](../../src/fidetype/data/preprocess.py) and rejects duplicate trials. All fits finish before the test iterator is read.

Within and across all three input sets, the runner checks each key vector for exact duplicates both before and after unit normalization. Both checks treat positive and negative zero as equal. This catches scaled copies that produce identical model inputs. Near matches can escape detection, including scaled copies that differ after floating-point rounding.

A future producer must establish provenance, channel order, timing, complete trial selection and preprocessing without test information. The runner cannot authenticate these from feature arrays.

This is an engineering demo. No study is registered and no recordings were used. SpanishBCBL typing data has noncommercial terms. MEG-MASC is a listening dataset and supplies no typing labels for this comparison.
