# Compare the trust guard with the top choice

The [benchmark comparison](https://zhangzibo.github.io/fidetype/benchmark/#guard-comparison) separates decision time from false activations. The [raw EMG replay](#raw-emg-decision-time) starts with a complete window in memory. The [no-text replay](#local-recording-derived-windows) starts with decoder candidates. Neither measures the time from sensor acquisition to OS typing.

## Recorded speech to typed text

In 400 attempted-speech trials, the guard sent 25 sentences to the local typing callback. 15 of those sentences were wrong. Sending the top choice directly produced 369 wrong sentences in 400 deliveries. Holding a sentence reduces automatic errors and also reduces coverage. The guarded result still includes frequent errors among delivered sentences.

Values in brackets are 95% intervals. All trials come from ten later sessions of one participant. The decoder used other blocks from the same days during training. The guard used earlier days for calibration.

| Measure | Top choice | With guard |
|---|---:|---:|
| End to end, p50 (ms) | 278.62 [267.65, 292.61] | 280.49 [269.69, 294.99] |
| End to end, p95 (ms) | 370.61 [354.09, 387.60] | 374.08 [357.39, 390.31] |
| Delivered text only, p50 (ms) | 278.62 [267.64, 292.61] | 277.50 [261.74, 297.77] |
| Delivered text only, p95 (ms) | 370.61 [354.09, 387.60] | 335.54 [300.60, 390.48] |
| Wrong per 100 trials | 92.25 [90.00, 94.50] | 3.75 [2.25, 5.25] |
| Wrong per 100 deliveries | 92.25 [90.00, 94.50] | 60.00 [47.62, 71.43] |
| False activations per 100 zero-input windows | 94.25 [82.75, 100.00] | 0.00 [0.00, 0.00] |
| False activations per hour of zero input | 619.10 [524.91, 688.00] | 0.00 [0.00, 0.00] |

**Guard cost.** Relative to the top-choice baseline (0 ms by definition), the paired change was 2.28 [2.12, 2.44] ms at p50 and 3.71 [3.40, 3.98] ms at p95. These are percentiles of within-trial differences. The delivered-only rows use different subsets.

The clock starts with normalized 20 ms bins in memory. Both policies share the neural decoder, frame preparation and ranked word candidates. The direct path adds only its own selection and export time. The guarded path ends after the exporter returns, including holds. For a commit, the exporter writes to an in-memory application text buffer. The measurement excludes acquisition, disk reads, normalization, model loading and keyboard injection. A wrong delivery differs from the reference after word normalization. Offers and withheld text never enter the buffer.

**Null control.** Replacing each input with zeros preserved 2192.22 seconds of exposure. The direct path delivered 377 times and the guard delivered 0 times. This tests flat input only. A constant rate can give a zero-width bootstrap interval. It cannot establish safety on natural idle recordings.

The paired bootstrap draws ten sessions with replacement 2,000 times (seed 0). Each draw keeps all trials, both policies and the zero controls together within each selected session. The intervals use the 2.5 and 97.5 percentiles. Ratios exclude draws with no denominator. These intervals describe between-session variation for this participant only.

### Reproduce the table

Use the [Brain-to-Text ’24 data](https://doi.org/10.5061/dryad.x69p8czpq) (CC0 1.0) with the train and test folders under `raw/b2t24/extracted/competitionData/`. The [model manifest](../src/fidetype/pretrained/manifests/t12-v2.json) lists the required weights, text files, hashes and licences. Place the weights in `pretrained/t12-v2/` and the text files in `pretrained/text/` under the same data root. The files require a local copy. This command does not download them. Text resources include the CMU Pronouncing Dictionary and sentences from [Tatoeba](https://tatoeba.org) by its contributors (CC BY 2.0 FR).

Run from a checkout with the Python package and SciPy installed. The measurement used Windows, an AMD Ryzen 7 9800X3D, Python 3.12.16, NumPy 2.5.4 and SciPy 1.18.1. Timing varies with machine load.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
python -I -B tools/benchmark/paired_t12.py --data-root "$HOME/bci-data" --draws 2000 --seed 0
```

The [aggregate report](../benchmark/site/paired-t12.json) contains the unrounded estimates and intervals. No recordings or sentence text are in the report.

## Generated idle windows

Run this example from the checkout with the CPU environment. Before replay, set `HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1` and `OMP_NUM_THREADS=1`.

```sh
python -I tools/benchmark/paired_guard_replay.py --generated-null
```

The fixture simulates four sessions with silence and ambiguous decoder candidates. Both policies see the same final ranked list for each of 24 windows. The unguarded policy selects the top text. The guarded policy calls the fitted guard. An activation counts when the normal local application sink accepts committed text, including an accepted prefix. Each window has one final decision opportunity. Empty lists stay in the denominator.

The generated fixture gives 14 unguarded and zero guarded activations over 48 seconds of simulated exposure. The unguarded rate is 14/24 per window (95% interval 0.417–0.750), or 1,050 per exposure hour (750–1,350). The guarded rate and its bootstrap endpoints are zero. The hourly value scales the observed count by exposure. Four short generated sessions cannot estimate a real user's hourly risk.

## Raw EMG decision time

Only use the [offline EMG replay](../tools/benchmark/paired_raw_replay.py) for authorised non-commercial research under the model licence. Check the recording licence separately. Use the CPU settings above. Supply a frozen calibration profile and an independent evaluation inventory. The script header gives the required array layout and profile fields.

```sh
python -I tools/benchmark/paired_raw_replay.py offline --accept-research-only --weights release.weights.npz --profile frozen.json --profile-sha256 PROFILE_SHA256 --inputs windows.npz --input-sha256 INPUT_SHA256
```

Replace both digest placeholders with independently recorded SHA-256 values. The guard and the top choice process the same windows. The report gives p50 and p95 for each policy and for paired differences in total time and in policy plus delivery time. It includes withheld decisions. The digests check file identity. They cannot establish recording origin. Running without the offline option uses generated noise and toy weights.

## Local recording-derived windows

Use this route with a local profile and an independently annotated, permitted evaluation set. The measurement begins at the decoder's final candidate list. It measures neither acquisition latency nor the performance of a continuously triggered detector. The earlier speech replay measures saved decoder scores through local application delivery and includes a separate uniform-score control. [Existing speech replay](../tools/benchmark/paired_guard_replay.py)

```sh
python -I tools/benchmark/paired_guard_replay.py --null-bank windows.json --null-profile profile.json --expect-input-sha256 <inventory-sha256>
```

Prepare one JSON object per inventory. Use one source and one condition per invocation. Pin the SHA-256 of the exact UTF-8 inventory file independently before scoring. The inventory must contain these fields.

| Field | Meaning |
|---|---|
| `schema` | `fidetype.paired-null-windows/1` |
| `source`, `condition` | `recorded` or `generated`, and one of `rest`, `other_movement`, `other_modality` |
| `guard_config_id`, `profile_sha256` | ID of the calibrated n-best guard and SHA-256 of the exact local profile file |
| `windows` | All eligible windows, including those with empty output, in chronological order within each session |
| `licence`, `recording_inventory_sha256`, `annotation_sha256`, `decoder_sha256` | For recorded inputs, the recording licence and SHA-256 receipts for the ordered source inventory, independent no-text annotations and the decoder artifact used to produce the lists |

Each window supplies a local `session` key, integer `start_ms` and `end_ms` on that session's clock, `no_text_intended: true`, and `nbest` (an array of text and finite score objects, in descending score order). Use nonoverlapping half-open windows and at least two sessions. Sum only the labelled exposure. Preserve native candidate evidence required by the guard. Check the recording licence, annotations, decoder identity, evaluation split and guard compatibility against the local source artifacts before assigning `source: recorded`. The command verifies the inventory and profile pins. Recording and annotation hashes identify the upstream evidence for the reviewer. Keep the inventory, candidate texts, profile and session keys local.

The JSON report gives counts, exposure in milliseconds, activations per window, activations per exposure hour, and the guarded-minus-unguarded difference. Each 95% percentile interval uses 2,000 draws with replacement of whole sessions, seed zero, with both arms kept together. Counts and exposure are summed anew in each draw. Intervals describe variation across the observed sessions. Identical session outcomes can give a zero-width interval, even with little exposure. A real-data benchmark claim needs eligible recordings and their licence, a reproducible decoder and annotation recipe, and independent verification of that evidence.

## Reading the comparison page

The page reads optional aggregate reports from `benchmark/site/paired-raw-replay.json` and `benchmark/site/paired-null-replay.json`. A missing report leaves its table off the page. The page accepts only the offline EMG format and a single no-text condition marked as recorded. Generated checks are excluded. Neither table affects the rankings.

Before sharing any report, check source permissions, provenance, annotations where applicable, and the reproduction recipe. Keep all recordings, window rows, identifiers, profiles and candidate lists local.
