# Can a physical correction reject an offline prediction?

2026-12-16 · P15-71, gap 267 · Post hoc analysis of committed aggregates at `810b26b1`

**No historical edit can be a response to the particular offline prediction.** A physical edit can still help predict a final word error. The numerical alternative in the [criterion](../../wiki/questions/roadmap-standard.md#p15-71-backspaces-and-corrections-as-free-f1-feedback) applies to why the current archive cannot supply a confirmatory feedback result. The proposed weak-label replay remains unrun. No live rejection rate or learning gain was measured.

## What came first

The [dataset protocol](../../src/fidetype/adapters/emg2qwerty.py) records the displayed copy prompt and physical key-down and key-up times on the recording clock. The [pairing check](study.py) selected key-downs between prompt start and end inclusive. The [decoder window](../2026-11-19-p11-09-emg-trust/run.py) ends at the earlier of the session boundary and the prompt's upper frame plus 20 frames (200 ms). That is an input tail, not a measured display latency. The [offline scorer](../2026-11-20-p11-12-emg-nosignal-gate/run.py) saved a whole-window ungated first choice, including on withheld items.

For a rejection, a decoder version must be displayed before the edit and the edit must target that version. Across 1,221 paired prompts there were **zero exposures to those later offline predictions**. This follows from the order of acquisition and decoding, even with a clipped tail. It says nothing about what the typist saw in the original keyboard interface. A difficult word can cause both a physical correction and a decoding error. The correction itself can change the recorded muscle activity used in decoding.

## Two different labels

The [reviewed counts](results.md) cover 1,061 prompts after excluding 85 ambiguous boundaries, 60 incomplete matches to the copy prompt and 15 unsupported cases. Each of 4,339 eligible reference positions counts once. There were 1,697 errors and 2,642 correct positions. Multiple edits to one word produce one mark.

| Marker | Errors marked / marks (precision) | Errors marked / errors (recall) | Errors among unmarked | Expected marked errors under within-prompt random placement |
|---|---:|---:|---:|---:|
| Effective deletion | 204/313 (65.18%) | 204/1,697 (12.02%) | 1,493/4,026 (37.08%) | 156.64 |
| Deletion then replacement | 198/304 (65.13%) | 198/1,697 (11.67%) | 1,499/4,035 (37.15%) | 151.64 |

The observed overlaps exceed the reported random-placement expectations by about 47.36 and 46.36 words. Those expectations preserve prompt totals but do not adjust for word difficulty. The 109 and 106 marked correct words would be false error labels. An unmarked word cannot safely be labelled correct.

If the target is instead **an actual rejection of this offline output**, all 313 and 304 marks have zero such true positives. Precision against that target is zero and recall is undefined (zero actual rejections). If we first require a displayed output for inclusion, the eligible set is empty and both rates are undefined. For a hypothetical live display, the fraction of the 1,697 fixed errors that would elicit an edit can range from 0 to 1 without assumptions connecting exposed and unexposed behavior. Even keeping the errors fixed, zero or all could elicit edits without changing any observation here. A comparison of display versus no display needs an exposure design.

## What alignment can change

- **Reference alignment.** The [original rules](plan.md) used independent copy text and required the same error status across all minimum-edit word paths. Omissions are errors. Standalone insertions lack a reference slot. Resolving the keylog into its own target would make the reference depend on the edits. Neither rule locates a visible decoder version.
- **Retargeting.** Hold the same scored positions, binary errors and number M of distinct marked positions fixed. If at most k marks move to other positions, the possible overlap with E errors among N positions is bounded by `max(0, M + E - N, observed - k)` and `min(M, E, observed + k)`. Each move changes overlap by at most one. With 10 moves the deletion overlap is 194–214 (precision 61.98–68.37%, recall 11.43–12.61%). Ten is illustrative. With unrestricted placement the count bounds are 0–313 and 0–304. Precision can span 0–100%, but recall cannot exceed 18.44% or 17.91% respectively. These are aggregate bounds, without prompt restrictions. They do not bound a new cohort or a rule changing the denominators.
- **Timing or ordinal matching.** A time window that only discards current matches can retain at most 204 or 198 true positives. Its precision can be anywhere from zero to one for a nonempty subset of unknown size. The saved final strings lack per-word emission and display times. Reconstructing a prefix from earlier signal would simulate availability only. The [replay draft](replay-preregistration-draft.md) pairs words by ordinal for equal-length strings without using reference accuracy. A deletion and insertion can cancel in length and shift the intervening words. Different eligibility and missing joint counts prevent transferring the table to that rule.

## Why the prospective comparison stops here

The [published provenance check](replay-preregistration-draft.md) accounts for 108 typists and 1,135 sessions. All 1,036 sessions from 100 typists entered generic training. The other 99 sessions belong to the eight previously studied typists. The 1,224 calibration and 1,221 evaluation prompts already contributed to development or retrospective analysis. **Zero of the required eight new typists qualify**, a shortfall of at least 16 independent-of-development sessions (one earlier and one later per new typist). No increase in the number of resamples or sham seeds changes that count.

The [forward protocol](../2026-12-07-backspace-replay/plan.md) could test an offline proxy without ever displaying predictions. It needs a registered independent inventory, ordered scored candidates for adaptation and evaluation, and sealed evaluation predictions before scoring against withheld references. The table gives neither alternative candidate scores nor later outcomes for the frozen, penalized and 100 matched sham arms. It cannot establish even the sign of the benefit. A live study would additionally need time-stamped displays, targeted edits and independent intended text. No data were opened and no replay was run for this note.

[Aggregate arithmetic and generated alignment checks](test_feedback_identification.py)
