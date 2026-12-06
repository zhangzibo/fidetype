# Backspaces identified some word errors in the saved decoder output

On 4,339 eligible reference words, physical backspaces marked 204 of the decoder's 1,697 word errors. **Precision was 65.18% and recall was 12.02%.** A backspace often fell on a word the decoder missed, but most errors had no backspace. Requiring the typist to enter a replacement character gave similar results.

| Physical marker on a word | Marked, decoder wrong | Marked, decoder right | Unmarked, decoder wrong | Unmarked, decoder right | Precision | Recall |
|---|---:|---:|---:|---:|---:|---:|
| At least one effective backspace | 204 | 109 | 1,493 | 2,533 | 204/313 (65.18%) | 204/1,697 (12.02%) |
| Backspace followed by a retyped character | 198 | 106 | 1,499 | 2,536 | 198/304 (65.13%) | 198/1,697 (11.67%) |

The overall word error prevalence was 39.11%. Harder prompts could contain both more backspaces and more errors. Marking the same number of words uniformly within each prompt would identify 156.64 errors on average for the first marker and 151.64 for the second (50.04% and 49.88% expected precision). These expectations describe a comparison on the observed prompts. The study does not establish a population effect across typists.

## Pairing and denominators

The local recordings contained a physical keylog and the copy text presented on screen in separate HDF5 attributes. All 1,221 evaluation windows had a unique matching prompt and a saved ungated first-choice string from the sentence decoder. We checked the key sequence, prompt frame bounds and decoder window including its tail. The eight evaluation sessions matched the track test split and were disjoint from model fitting and guard calibration sessions. This personalised decoder had seen other sessions from the same typists. The check establishes session separation, not unseen vocabulary or unseen typists. [Adapter](../../src/fidetype/adapters/emg2qwerty.py), [window producer](../2026-11-19-p11-09-emg-trust/run.py), [prediction producer](../2026-11-20-p11-12-emg-nosignal-gate/run.py).

We used the displayed copy text as the independent reference. Of the 1,221 paired prompts, 1,061 met the word-mapping rules. We excluded 85 for ambiguous edits at word boundaries, 60 because the final physical copy differed from the prompt and 15 for unsupported keys or editing. The 4,339 remaining word positions had the same correct/error classification across all minimum-edit alignments. Decoder omissions counted as errors. Standalone inserted words have no reference position. The denominator includes eligible unmarked positions and predictions from windows where the guard withheld text. [Analysis rules](plan.md).

## What the pairing can establish

The physical corrections were made while typing on a keyboard. The decoder output was computed offline. The saved sentence predictions identify the final decoded word spans through alignment to the copy prompt. They do not record which decoder text, if any, was visible when a key was pressed. A typist and a decoder can both struggle with the same word. The 109 marked words the decoder got right also show the cost of treating every backspace as an error label.

An event-time or live rejection result would require the decoder hypothesis visible immediately before each edit and a synchronized edit target. This study measured word-level association only. The feedback replay remains open and would need its own pre-registration.

## Independent check

Run [study.py](study.py) with the local study data root as its sole argument. It reads the existing split, cached windows, completed decisions, keylog and prompt metadata. It prints pooled counts only. The synthetic tests cover retyping, boundary exclusions, omitted and inserted words, alignment ties and empty denominators. [Focused tests](test_study.py).

Author verification passed all eight focused tests. A separate enumeration of optimal paths agreed on all 961 synthetic sequence pairs checked.

**Independent review, 2026-12-05. Pass for the retrospective word-level association.** A local CPU rerun reproduced all 1,221 paired windows across eight test sessions, the three exclusion counts and all 1,061 eligible prompts. The prediction producer saved the ungated first choice for each real window. The split checks found no evaluation session in decoder fitting or guard calibration. The decoder lexicon came from track-training sessions.

A separate calculation replayed the edit buffer and tracked which reference positions could match or fail to match along minimum-cost word alignments. It agreed on every scored marker. All 4,339 eligible positions had an unambiguous error classification. It reproduced both rows of the table and the within-prompt expectations of 156.64 and 151.64 marked errors. All eight focused tests passed.

The first marker missed 1,493 of the 1,697 scored errors. Its 65.18% precision applies to eligible words whose final physical copy matched the prompt. The recordings do not establish that a decoder error was visible when the backspace occurred. The proposed feedback replay remains open.

Research use only under the emg2qwerty data licence (CC BY-NC-SA 4.0). This report contains pooled aggregates.
