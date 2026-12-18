> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# P19-17: amendments to the frozen pre-registration

| ID | Date | Change | Reason | Effect | Results seen before? |
|---|---|---|---|---|---|
| A1 | 2026-12-18 | `word_conf_char`: a top hypothesis without `char_confidences` gets confidence 0 for every word (no commit). `word_conf`: a missing `score` counts as minus infinity | The first run stopped in the test decode: some decoder outputs (fallback hypotheses) carry no `char_confidences`. Nothing was saved | Conservative: such words are never committed but still count in the coverage denominator | No. The run stopped before any tally; no output was written |

`freeze.json` holds the new hash of `run.py`; `prereg.md` is unchanged.
