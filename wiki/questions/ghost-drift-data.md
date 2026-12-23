---
title: EEG datasets for drift across three or more visits
type: question
tags: [ghost-layer, calibration, datasets, drift]
sources: []
updated: 2026-12-22
---

# EEG datasets for drift across three or more visits

Which recordings can test how confidence changes with the number of days since fitting a detector? The [science roadmap](ghost-science-roadmap.md#g14-long-term-drift) needs a repeated task and a measurable time interval. The table separates the availability of a third session from the availability of comparable outcomes.

| Release | Schedule | Licence and access | Fit for the question |
|---|---|---|---|
| [Cursor rotations](https://zenodo.org/records/6415455) | 16 people, three visits. The first gap ranges from 24 to 63 days and the next from 10 to 52 days. | CC BY 4.0. [Inventory and date format](../entities/iwane-2023-errp-multisession.md). | Selected. Individual visit dates and two later visits scored with the same initial error detector are available. Feedback and rotation distributions also changed. |
| [MATB-II workload competition](https://zenodo.org/records/5055046) | 15 people, three visits seven days apart. [Protocol](https://zenodo.org/records/5055046/files/documentation_pBCI_hackathon.pdf). | CC BY-SA 4.0. Public competition release. | Two weeks in all. The third visit is reserved for the competition test. Use only the first two for the existing [separate replay](../../experiments/2026-12-21-ghost-visit-coverage/README.md). |
| [Continuous cursor training](https://doi.org/10.6084/m9.figshare.13123148.v1) | 62 people, 7–11 visits including a baseline eight weeks before training. [Schedule](https://www.nature.com/articles/s41597-021-00883-1). | [NEMAR](https://nemar.org/dataset/nm001443) lists CC BY 4.0. The [Figshare API](https://api.figshare.com/v2/articles/13123148) returned an empty licence field at this check. Verify terms before use. | Different task with deliberate practice. No download for this analysis. |

**Our take.** A plot by elapsed time describes the available visits. Practice, feedback and a change in task difficulty can all affect the scores. These data cannot identify an effect of time alone or set a deadline for recalibration.
