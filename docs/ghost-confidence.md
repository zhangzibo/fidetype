# How to read a ghost score

A score belongs to one prediction task. If a detector assigns 0.70 many times, a calibrated detector should be right about the presence of that event about 70% of the time **among comparable cases with that score**. An overall average can hide large errors for one person or visit.

**When the detector abstains, show “No reliable estimate.”** Keep the action on hold or blocked as required by the [action gate](ghost-action-gate.md). Never turn silence, poor signal quality or a high score into permission.

## Which label to show

| Label | When to use it |
|---|---|
| Honest | Reserve this for a specific target, population, setup and score range that passed a stated calibration tolerance on independent data with adequate precision. No current signal has this label across people, visits and devices. |
| Approximate | The score has a calibration check for the named replay task. Give the task and the main limit alongside the estimate. |
| Not calibrated | The intended interpretation lacks support or the setup has changed without a new check. Avoid a percentage. |

Use the more cautious label when the person, device, task or visit differs from the tested conditions. A labelled warm-up can help, but it needs a separate check on later examples. For synthetic demos, say “Simulated score.”

## Suggested display text

| Signal | Label in the tested setting | Display text |
|---|---|---|
| Error response | Approximate | “Possible error response after feedback. High estimates can be unreliable on a later visit.” |
| Surprise | Approximate | “Possible response to a target flash. This does not indicate agreement.” |
| Confirmation | Not calibrated for approval | “Confirmation unavailable. Ask directly.” |
| Workload | Approximate for task versus rest | “Pattern resembles the task period. Eye and muscle activity can contribute.” |
| Attention | Not calibrated for attention | “Attention unavailable. The replay did not reliably predict slow or missed responses.” |
| Mattered | Not calibrated for personal importance | “Importance unknown. A later memory test cannot establish what mattered to you.” |

A prediction set can contain both possible answers, one answer or neither. Coverage counts how often the set contains the recorded answer. A method can cover every case by always returning both answers. Check how often it gives one answer and how often that answer is wrong before judging its usefulness. Coverage alone cannot validate the score as a personal probability.

See the [replay quickstart](ghost-quickstart.md) and [privacy defaults](ghost-data-flow.md).
