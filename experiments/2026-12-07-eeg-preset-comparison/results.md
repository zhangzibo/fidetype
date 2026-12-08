# Matched EEG preprocessing comparison

The research EEG preset reduced mean within-person held-out top-one accuracy by **3.30 percentage points** relative to the reference decoder's native preprocessing. One participant improved, eight tied and four worsened. Each arm used its own retrained decoder and produced a prediction on all 91 known-target items.

| Preprocessing | Correct / known targets | Pooled top-one accuracy | Mean per-person negative log posterior (nats/item) |
|---|---:|---:|---:|
| Native | 61 / 91 | 67.03% | 1.3412 |
| Research EEG preset | 58 / 91 | 63.74% | 1.7081 |

Accuracy gives credit only when the top prediction matches the target. The negative log posterior measures how much probability the decoder assigned to the target; lower values are better. Both measures favored native preprocessing on this comparison. The primary endpoint is the mean paired difference across 13 people. The full-precision results are in the [aggregate output](aggregate.json).

The fixed split used five Study A calibration runs per person. Runs 01–03 fitted each flash decoder, run 04 calibrated its likelihood, and run 05 supplied the held-out items. Both arms used the same nominal 256 Hz feature timing, 32 EEG channels and flash protocol. The research arm added the complete preset before the decoder's usual features. The comparison measures within-person transfer to one calibration run. It supplies no component-level attribution, significance test or typing-safety estimate.

The original clock check stopped before fitting: limited precision in the EDF duration field made the computed rate differ from the published acquisition rate. The nominal-clock amendment passed independent generated review and was committed before the completed fit and evaluation. One CPU thread produced 13 saved models per arm. The private cards declare the expected preprocessing. The original feedback Test partition stayed reserved.

For reproduction, run the registered fit command into a new private directory, then run evaluate against that directory with the same dataset root. The model cards, fitted weights and recordings stay outside Git. [Original plan and commands](plan.md) · [Clock amendment](amendment-1.md) · [Licensed dataset and acquisition methods](https://physionet.org/content/bigp3bci/1.0.0/)
