# Prospective paired EEG preprocessing comparison

Freeze this plan and runner, obtain independent review and commit both before fitting or scoring any real recording. The smoke uses generated files only.

**Question.** Does adding the public research EEG preset to the input of the reference bigP3BCI flash decoder change held-out item accuracy when we retrain the decoder for each input? This compares the full preset as one intervention. It does not isolate individual filter effects.

**Inputs and split.** Use the pinned bigP3BCI 1.0.0 Study A row-column manifest under `src/fidetype/benchmark/hub/manifests`. Its 65 original calibration EDFs comprise five numbered runs for each of 13 people. In each person, fit on 01–03, calibrate the flash score likelihood on 04, evaluate once on 05. The original feedback Test partition is outside this experiment. This is a retrospective comparison on a previously used public release. It assesses run transfer within people. [Public data, CC BY 4.0](https://physionet.org/content/bigp3bci/1.0.0/)

**Arms.** Native receives the 32-channel, 256 Hz microvolt EEG. Preset receives the same ordered electrodes through the public `eeg-research` pipeline with microvolt input and 60 Hz mains. Use other defaults including reference and warm-up. Restart all pipeline state for each EDF. Both arms apply the decoder's own causal one-second moving-mean subtraction and the same 16 feature bins over 0–0.8 seconds after each flash. Use all flashes assigned to a trial. Fit one `FlashLda` per person per arm. Use its Ledoit–Wolf covariance and held-out Gaussian score calibration. No search, random training, selection or early stopping. Each arm has exactly 13 fits and 13 calibrations. Evaluate all flash sequences, using the public item posterior with its default no-selection prior. Ties take the first maximum in vocabulary order. A no-selection prediction counts as incorrect for a known target.

**Endpoints.** Primary is the mean across the 13 people of the paired difference (preset minus native) in held-out top-one accuracy, percentage points. Also report pooled correct/known-target counts per arm and mean across people of within-person mean negative natural log posterior of the true item (nats/item). Exclude unknown target items identically in both arms. Stop on any empty score denominator, missing/corrupt run, nonfinite score or changed channel contract. No exclusions based on performance. Report number of people improved/tied/worsened. These are descriptive endpoints without an efficacy threshold or significance test.

**Execution.** One CPU thread with HIP and CUDA masked. No GPU, resampling or validation-driven tuning. Fitting writes private per-person models and cards into a new external directory. Each card states `training.signal_preset` and resolved signal metadata. Evaluation accepts these saved models only for the same dataset, arm and sensor contract. It prints aggregate JSON. Keep the weights, cards and recordings outside Git. Separate the commands so fit never opens run 05.

```sh
python -B -I run.py fit /path/to/download /path/to/new-private-models
python -B -I run.py evaluate /path/to/download /path/to/private-models
```
