> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# P19-22: amendments to the frozen pre-registration

| ID | Date | Change | Reason | Effect on the analysis | Scores seen before? |
|---|---|---|---|---|---|
| A1 | 2026-12-18 | `run.py` `good_channels`: read `channels.tsv` with `utf-8-sig` | The file starts with a byte-order mark, so the `name` column was not found. The first run stopped at sub-01 after the high-gamma file was loaded and before any feature or score was computed | None. The channel rule of section 3 is unchanged | No. No feature, prediction or score existed |

`freeze.json` holds the new hash of `run.py`; the hash of `prereg.md` is unchanged.