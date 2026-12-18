# Prospective training controls

Preparation only. The CLI reads the checked-in [configuration](../2026-11-25-f3-small-data-falcon/config.json)
and [roles](../2026-11-25-f3-small-data-falcon/results/session_roles.json).
It ignores data and output paths. From the repository root, with GPU visibility disabled and one OMP thread, print JSON Lines to stdout with either command.

```powershell
.venv\Scripts\python.exe -I -B experiments/2026-12-17-training-controls/controls.py emg
.venv\Scripts\python.exe -I -B experiments/2026-12-17-training-controls/controls.py bias
```

- [Session EMG plan §4](../2026-12-16-f3-session-emg/plan.md) has 45 normal slots and 45 mandatory first controls. The other 90 templates are conditional. Never run the list unconditionally. Use `required_slots(retained_cer)` with a dictionary populated by slot directory after each yield. Each arm triggers its own two extras, including E0.
- The [blank-bias follow-up](../../wiki/questions/roadmap-standard.md#p15-69-s1-blank-bias-ablation-at-full-schedules) has no separate registration here. This proposed grid preserves the [pilot](../2026-11-25-f3-small-data-falcon/amendment-2.md) scratch arm, five seeds, both learning rates separately, and one attempt per condition. It replaces the 400-step cutoff with 500, 800 and 1,100 steps at budgets 3, 12 and 24. Each pair uses identical validation sessions, seed and batch keys. No rate selection.

## In-memory interfaces for a future runner

1. `session_layers(index, splits)` takes P11-01 index.json and splits.json dictionaries. It independently checks the salted exclusion and returns one layer index and unnormalized sampling weight per generic recording. Keep identifiers local.
2. `prepare_trials(mode, by_date, length, tgt)` takes trial IDs in verified trial order by session, held frame counts and token arrays keyed by ID, as in [F3](../2026-11-25-f3-small-data-falcon/f3s.py). Supply metadata only. Only training IDs need lengths and labels. It returns pools by budget and fixed evaluation IDs. For each `pool, orders = pools[budget]`, use `orders[None]` for normal labels or `orders[seed, j]` for every arm and retry at that draw. Signal i takes the label at `pool[order[i]]` for positional index i.
3. `target_spec(slot, attempt)` converts a generated slot to F3 conventions, including the in-memory NaN override for bias off. Keep new outputs isolated. The historical runner ignores source annotations and defaults to old weights. A future adapter must bind and verify the new session checkpoint and record its actual digest. Never send these templates directly to the historical CLI.
4. `validate_attempts(mode, rows, source_sha256=...)` takes chronological F3 target result dictionaries including retries. For EMG, provide the independently verified new checkpoint digest and record `source_sha256` (null for R) and `copy_head` (true only for E) on each row. F3 records `blank_bias` before copying. For bias, omit the digest. The validator returns retained rows by directory, including untrained rows. It rejects missing or extra attempts, unmatched priors, schedule drift and incomplete CER. It trusts the recorded loss window and provenance fields.

These checks do not verify actual weights, gradients, interval boundaries, text recurrence, vocabulary order or the remaining admission gates. Independent review and authorization remain prerequisites for data access or training. No fits, scientific verdicts or queue actions are implemented here.

## Full-schedule bias summary

Run `controls.py bias-summary` with one JSON array on stdin. Project the 60 ordered validation records onto the exact fields in [bias_summary](controls.py). Use JSON null for unavailable final training loss. See [records("bias")](test_controls.py) for a generated example. The command checks the whole schedule before printing aggregate JSON. It accepts no paths or test fields.

Each budget and learning rate has five matched seeds. The trained rate and mean final validation CER use all five, including untrained attempts. Differences are on minus off in fraction units. The two discordant counts show how often only one arm trained. This is a descriptive summary with no selection or verdict.
