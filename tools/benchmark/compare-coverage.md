# Compare the coverage of two benchmark scorecards

Use this offline check to ask whether two entries cover the same scored
units. It makes no ranking or eligibility decision. It does not compare
scores, controls, calibration, training overlap or statistical uncertainty.

From the repository root, use Python 3.12 or later. The tool needs only
the standard library. Replace the example paths with local files.

```powershell
.venv\Scripts\python.exe -I tools/benchmark/compare_coverage.py left.json right.json --json
```

The [v0.2 scorer](../../src/fidetype/benchmark/scorecard.py) writes
`n_trials`, `coverage.n_covered`, `coverage.n_scored_units` and
`coverage.partial`. A scorecard does not list the scored unit keys.
Two cards that each cover 10 of 18 units give `partial_unknown`, even
when they give the same reason for missing units.

The tool supports the seven v0.2 tracks in the scorer. They are
`b2t25-t15`, `b2t24-t12`, `willett-hw`, `toronto-semg`, `kt-semg`,
`spanishbcbl-meg` and `emg2qwerty`. Two cards for the same unrecognized
track return `unknown` before the tool opens either submission.

Older cards may omit rerun metadata. Where present, the recipe must agree
with the card on the benchmark and scorer versions, track, split version,
entries digest and scoring target. The tool checks the normalizer against
the track and target. Conflicting declarations are invalid evidence.

## Compare the keys locally

Supply both original [submission folders](../../docs/benchmark-submission.md)
in the same order as the cards. Use only trusted local copies. Keep these
folders private.

```powershell
.venv\Scripts\python.exe -I tools/benchmark/compare_coverage.py left.json right.json --left-submission left-folder --right-submission right-folder --json
```

The tool checks the submission manifest against its card, including the
track, entry, decoder and policy names, declared target and subset reason.
It reads the `unit` field from each real-output row in `units.jsonl`
or uses the file stems in `streams/` for JSONL and NPZ streams. It does
not open stream contents. It compares complete keys, including the prompt
index on emg2qwerty. Units with offers and withholds count too. Row order
does not matter.

Parent counts must be positive integers when present. On the six
single-unit tracks each scored row represents one parent. On emg2qwerty
several prompts may share a session. The tool counts distinct sessions
in each folder and checks that their union fits the declared parent count.

Only aggregate counts and fixed labels go to stdout. No unit keys,
submission text, file names, digests or card identifiers are printed.
The tool does not read a truth file, fetch a split, follow paths from
the card, or write any files. It checks consistency with the supplied
card metadata. The card has no cryptographic binding to the output rows.
A substituted folder with matching metadata and counts can pass these
checks. Use the original scoring inputs or leave the comparison unknown.

## Read the result

| Status | Meaning |
|---|---|
| `full_full` | Both cards report full coverage of the same declared split and total. With folders, both key sets must agree. |
| `identical_subset` | Both folders contain exactly the same verified set of partial unit keys. |
| `partial_different` | At least one card is partial and counts differ, or the sets intersect but differ. |
| `partial_unknown` | Partial counts agree and the keys were unavailable. |
| `disjoint` | The supplied key sets have no common units. |
| `mismatched_track`, `mismatched_version` | Track, result schema, benchmark version or scorer version differs. |
| `mismatched_split`, `mismatched_target`, `mismatched_universe` | The split digest, scoring target including its version, or total scored-unit count differs. |
| `unknown` | Insufficient supported evidence, for example two legacy v0.1 cards or a missing split digest. |

The comparison checks context before it opens submission folders. An
omitted emg2qwerty target means `raw_keys`. For comparable contexts,
`left_covered` and `right_covered` share the denominator `total`.
`common` is the size of the intersection. It stays null whenever
`keys_compared` is false, including for two declared full entries.

Omit `--json` for a one-line summary. Exit 0 means a report was produced,
including mismatch and unknown results. Exit 2 means invalid arguments,
unreadable files, unsupported input format or contradictory evidence.
Examples include duplicate keys, an inconsistent partial flag, and a
union larger than the declared total.

Run the generated checks with
`.venv\Scripts\python.exe -I -B -m pytest -q -p no:cacheprovider tools/benchmark/test_compare_coverage.py`.
