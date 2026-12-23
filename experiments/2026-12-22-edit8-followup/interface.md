# P14-24 comparator interface

The runner imports `compare.py` by path. Export these functions.

- `reference(family, rows)` raises `ValueError` on historical drift. Success permits edit 8 for this family. Include no private values in errors.
- `compare(family, before, after)` takes the same row shapes for edit 12 and edit 8. Return a strict JSON-safe aggregate report including reference config ID changes. The runner owns files and invokes reference first.

Use the committed T15 results only. Counts must agree exactly and rates to printed precision. Compare by the P14-15 rule as in [P14-21](../2026-11-17-p14-21-edit8-rows/plan.md). Report undefined ratios separately. No config ID equality requirement if outcomes agree.

| Family string | Shape of rows |
| --- | --- |
| `precision` | Original `t15` dict from 2026-11-17-p5-02-precision-m4-13/results/results.json |
| `updates` | Original `runs` dict from 2026-11-17-p15-03-f1-m4-13/results/results.json |
| `m4-12` | Dict with `p15-05`, `p15-06`, `p15-07` as below |
| `m4-13` | Dict with `p15-05`, `p15-06` as below, including all eight additional @single rows |

- `p15-05` contains `prep`, `ground_prep`, `arms`. `p15-06` contains `arms`. The arms retain the original keys and aggregate fields. No new top-level config. Compare historical `wer`, `sentence_acc` and, where present, `top1_changed_vs_base` using the historical pre-sort reporting convention. Each successful arm adds `sorted_wer`, `sorted_sentence_acc`, `wer_half_width` (P14-21 trial bootstrap on sorted WER). Use sorted metrics for effects. Use the edit-12 half-width.
- `p15-07` maps original system name to mode (`llm`, `conservative`) to the full protocol 0.1 score card, as in benchmark/results/halluc-v0.1. No outcome records.
- JSON round trips convert tuples to lists and infinite thresholds to strings (`inf`, `-inf`). Ignore timing and cache diagnostics. No individual-level data, paths, secrets or text in outputs.
