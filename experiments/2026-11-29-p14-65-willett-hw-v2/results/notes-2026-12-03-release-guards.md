# Release copies of the two guards (2026-12-03)

The owner approved the weights release (D-02, 2026-12-03). A review found internal codes in the two guard files that the run wrote: the config `name`, the recipe fields `fitted_by`, `git_tag` and `name`, and an internal code in the offer-control warning. Public release files carry no internal codes.

## What we did
- `release_guards.py` loads each run guard, changes only these metadata strings to plain names, and saves a copy to `<bci-data>\derived\p14-65\release\`. The run files stay unchanged.
- The `config_id` is a hash over the whole frozen configuration. So each copy has a new `config_id` and a new SHA-256.
- The changed JSON fields are only: `config.name`, `config.recipe.fitted_by`, `config.recipe.git_tag`, `config.recipe.name`, `sheet.config_id` and the offer-control line in `sheet.warnings`.
- `fidetype.trust` now writes the offer-control warning without the internal code. The meaning is the same.

## Old-to-new id map

| Guard file | Old `config_id` (run) | New `config_id` (release) | Old SHA-256 | New SHA-256 | Size old / new (bytes) |
|---|---|---|---|---|---|
| `willett-hw-v2.guard.json` | `tcfg-f7eac22b0037598d` | `tcfg-c1064e56428da12e` | `890e8a3589cfb68c51d585a59023bae7c37ab8fe7e2c69405615d34c25020d69` | `f694e04b7d8ba3108d00c456c6e19cc144f9ef718d7dcba279f62d494590ab0f` | 8,271 / 8,228 |
| `willett-hw-v2.lm.guard.json` | `tcfg-e0818705c699b421` | `tcfg-42b527a6b5b076d5` | `a4a6af97437498e65ee2b45140298a1914c12d72b04e51412150338ce49a8ec9` | `fbe2550766f07df4b988a92f5321c83b3436c36fb08564036ddb499e2e26fd6f` | 8,621 / 8,579 |


The offer-gate lists do not change, so the gate ids stay the same: `ogate-fc6cf232b14d07de` (guard without LM) and `ogate-7ae0ed461f772fa6` (LM guard).

## Decisions are byte-equal

Inputs: the run's own test inputs (80 test sentences; `lp_test_real`, `lp_test_timeshuf`, `lp_test_zero`, read only). Each decision is written as canonical JSON. The `config_id` is replaced by a placeholder, and the wall-clock `event.latency_s` is left out.

| Input (80 each) | Guard without LM: equal | Actions | LM guard: equal | Actions |
|---|---|---|---|---|
| real, no offer gate | 80 / 80 | 77 offer, 3 withhold | 80 / 80 | 77 offer, 3 withhold |
| time-shuffled, no offer gate | 80 / 80 | 9 offer, 71 withhold | 80 / 80 | 80 withhold |
| zero, no offer gate | 80 / 80 | 80 withhold | 80 / 80 | 80 withhold |
| real, manifest offer gates | 80 / 80 | 77 offer, 3 withhold | 80 / 80 | 75 offer, 5 withhold |

The SHA-256 over all 320 decision records is the same for the old and the new guard (both guards). The real-input counts with the gates equal the run's test numbers (77 / 80 and 75 / 80 offers).

Rerun: `.venv\Scripts\python.exe -I experiments/2026-11-29-p14-65-willett-hw-v2/release_guards.py` (CPU, about 4 min).
