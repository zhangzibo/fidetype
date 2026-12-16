# Paired clamp diagnostic for consumer EEG

2026-12-15. Synthetic engineering check only. P4-43 remains open. The [earlier aggregate comparison](README.md) changed the scaler and kept the clamp. This check holds the robust scaler fixed and changes only its output clamp.

## Run the generated checks

From the repository root in PowerShell, use the CPU environment.

```powershell
$env:OMP_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
.venv\Scripts\python.exe -I -B experiments/2026-12-15-preset-limits/clamp_effect.py
.venv\Scripts\python.exe -I -B -m pytest -q --noconftest -p no:cacheprovider experiments/2026-12-15-preset-limits/test_clamp_effect.py
```

The [entry point](clamp_effect.py) prints aggregate JSON for two generated arrays. It has no recording reader, network connection or output file. The [tests](test_clamp_effect.py) independently replay the whole generated array, check the 5% boundary, exercise a flagged and an unflagged channel together, and inject alignment failures.

## What is paired

Each arm starts from a fresh [consumer EEG preset](../../src/fidetype/signal/presets.py) and receives a copy of each identical one-second block. Both use the same rate, mains setting, microvolt input, filters and robust normalization. The off arm sets `z_clip=None`. The on arm uses the preset default ±5 in dimensionless z-score units. The harness checks stage settings, time and channel alignment, quartiles, update counts and pending scaler inputs. Every on-arm value must equal the corresponding off-arm value restricted to [−5, 5]. A discrepancy stops the check.

The first 65 seconds update the state without contributing to any count. This matches the [validation](../2026-12-01-p4-31-preset-validation/validate.py) scale window, with 60 seconds of warm-up and a five-second margin. For this paired check, flag counts use that same window. Each channel in each complete second contributes one channel-block. Each value in that channel contributes one channel-sample.

- **Input flags** come from the actual preset before normalization. Compare clipped, flat and line-noisy flags separately by channel and second. `changed_without_input_flag` counts changed values in channel-blocks with none of these three flags.
- **Changed samples** are the exact positions where the arm outputs differ. A value already at ±5 is unchanged. A separate contact flag marks a value within 1e-9 of either limit, including exact ties. A value far beyond a limit in the off arm counts as an exceedance and becomes a contact only after clamping.
- **Output clipping** is an added diagnostic. A separate [ArtifactFlags](../../src/fidetype/signal/stages.py) observer on each output uses one-second blocks, no rail, no line check and the default 5% repeated-extreme rule. For a nonflat channel, mark each sample at a maximum or minimum that independently reaches 5% of that block. The sample mask must agree with the observer's channel-block decision. `changed_without_output_extreme` counts changed values missing from the on-arm mask. Repeated values do not establish a hardware fault.

Each paired table contains `off_only`, `on_only`, `both` and `neither`. Their sum is `channel_samples` for names ending in `_samples` and `channel_blocks` otherwise. The net change equals `on_only` minus `off_only`.

## Generated results

Each fixture has three 8 µV peak sine waves at 9, 11 and 13 Hz for 70 seconds. At 66 seconds the first channel gets a 300 µV pulse for 12 or 25 samples respectively. From 67 to 69 seconds the second channel has 40 times its baseline amplitude. The third channel keeps its baseline. Five seconds per channel enter the analysis. Local CPU run with NumPy 2.5.4 and SciPy 1.18.1.

| Sample rate / notch | Values changed and newly at ±5 | Newly flagged output extrema | Changed values missed by the output rule | New output clip flags |
|---|---:|---:|---:|---:|
| 125 Hz / 50 Hz | 273 / 1,875 | 270 / 1,875 | 3 / 273 | 3 / 15 channel-blocks |
| 250 Hz / 60 Hz | 545 / 3,750 | 540 / 3,750 | 5 / 545 | 3 / 15 channel-blocks |

Neither arm lost any output flags. For each of the three preset input flags, all 15 channel-blocks per fixture were negative in both arms. All 273 and 545 changes therefore occurred without an input flag. These examples show why a per-sample difference check can identify changes that a block threshold misses. The added observer is confined to this harness.

## Later authorized use

Call `measure(samples_uv, fs=125, line_hz=50)` with the actual sampling rate and mains frequency for each independently authorized, contiguous recording. Supply a finite, real NumPy array in microvolts, shaped time by channels. Read-only arrays are supported. Use an integer rate above twice the mains frequency (50 or 60 Hz). At least 66 complete seconds are required. The result records unused trailing time rows as `discarded_tail_frames`. No incomplete second enters the analysis. Do not concatenate separate recordings or bridge gaps.

Keep the preset unchanged. Before a real comparison, obtain the required admission, preregister the inputs, window, endpoints and decision rule, and complete independent review. Report paired counts per authorized file and decide whether to keep, change or flag the clamp. These generated results establish neither the effect on real EEG nor a change in decoder performance.
