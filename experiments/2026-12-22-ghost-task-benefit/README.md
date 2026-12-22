# Can two review slots resolve a symbol search?

**The primary result is withheld.** The disclosure rules protect both the gaze ranking (Eye) and the gaze plus EEG ranking (Combined). We cannot report whether Combined passed the registered screen or whether adding EEG helped over gaze alone.

The strongest comparison we can report is descriptive. With two slots, the EEG ranking included the target in **290 of 600** searches, against **26 of 600** for the learned fixed ranking. The paired gain was **44.00 percentage points** (95% interval 33.83 to 50.50). Fixed also trailed presentation order and uniform sampling, both at 18 per 100. Keep those baselines alongside Fixed when judging the size of this gain.

## What counted as a success

After ten flashes, each ranking offered two distinct flashed symbols. A simulated reviewer checked both slots and recognised the target without error. A hit means the list contained the intended symbol. The recordings contain no responses to these lists. They cannot tell us how often a person would choose correctly or how much time they would save.

The target appeared in 540 of 600 inquiries. All 60 absences counted as misses, so the ceiling was 90 successes per 100. Each ranking spent 1,200 slots.

| Two-slot ranking | Hits | Misses with target present | Hits per 100 attempts (95% interval) | Hit rate when present |
|---|---:|---:|---:|---:|
| Order | 108 | 432 | 18.00 (18.00 to 18.00) | 20.00% |
| Fixed | 26 | 514 | 4.33 (2.83 to 5.50) | 4.81% |
| Position | 149 | 391 | 24.83 (23.83 to 25.83) | 27.59% |
| EEG | 290 | 250 | 48.33 (36.83 to 55.33) | 53.70% |

Order follows presentation order. Fixed ranks positions by target counts in the 80 other inquiries for that person and fold. Position fits a calibrated logistic model of flash position. EEG adds a P300-like score to position. Scalp signals can include eye activity, so the comparison cannot isolate a neural contribution.

## Budget checks and disclosure

These figures use shorter and longer prefixes of the same rankings. Only the two-slot budget defined the screen. Uniform sampling gives the expected hit rate for a random list of distinct flashed symbols.

| Slots | Order | Fixed | Position | EEG | Uniform expectation |
|---|---:|---:|---:|---:|---:|
| 1 | 9.00 | Withheld | 12.67 | 34.17 | 9.00 |
| 2 | 18.00 | 4.33 | 24.83 | 48.33 | 18.00 |
| 3 | 27.00 | 8.83 | 34.17 | 59.33 | 27.00 |

All entries are hits per 100 attempts. The [released aggregate](results/aggregate.json) includes counts, intervals and paired comparisons where permitted. A `null` means withheld. The rule protects small subsets supported by fewer than five people or ten inquiries, including counts recoverable from differences between budgets. Eye and Combined are withheld at every budget, as is one-slot Fixed. Their dependent gains and intervals are withheld too.

The [registered screen](prereg.md#scoring-controls-and-decision) required a two-slot Combined gain of at least five points over Fixed, positive paired lower bounds against both Fixed and Order, and a Combined score above the 97.5th percentile of 999 within-fold shuffles. The shuffle comparison and verdict depend on withheld results. The EEG comparison cannot substitute for this screen.

## Evidence and next test

The replay reused the six aligned recordings from the [earlier study](../../wiki/questions/ghost-deciding-results.md). Each person contributed 100 inquiries. Five interleaved folds held out 20 whole inquiries at a time, with 60 for fitting and 20 for calibration. Synchronisation used the full recording and EEG even for Eye. The 95% percentile intervals use 10,000 paired resamples of whole people. This small selected sample supports only an offline comparison within the recorded sessions.

The [synthetic rehearsal](../../tools/ghost/search_rehearsal.py) (`e8ff52c6`) uses ten distinct generated flash positions and scripted responses. Its fixed list follows presentation order, unlike the learned Fixed ranking here. The three-day schedule is an example only and uses no real data. A [future kit test](../../wiki/questions/ghost-task-benefit.md#later-own-data-test) needs separate approval, measured display timing and explicit choices on later days, including errors, cancellations and returns to the grid.

**Sources.** [OpenNeuro ds006593 v1.0.0](https://doi.org/10.18112/openneuro.ds006593.v1.0.0) (CC0), [Multimodal Sensor Fusion for EEG-Based BCI Typing Systems](https://doi.org/10.3217/978-3-99161-050-2-196) and [BciPy](../../wiki/entities/ds006593-cbci-matrix-multimodal-dataset.md) (*Brain-Computer Interfaces* 8(4), 2021).

**Revisions.** [Plan](prereg.md) and [input pins](freeze.json) at `4cb02e6d`. [Runner](run.py) and [generated tests](test_task_benefit.py) at `b1d17797`.
