> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# P19-25: did the user mean it? Intended vs unintended output (data check and draft plan)

**Status: DRAFT, NOT FROZEN.** Written 2026-12-17. Roadmap item [P19-25](../../wiki/questions/roadmap-standard.md#p19-25-did-the-user-mean-it-intended-vs-unintended-output) (gap 546). No data of this study has been downloaded or read. The plan becomes binding only at a freeze, after the data check below is complete.

## 1. Question

Faithful output has two sides. Preprint 1 ([P19-21](../2026-12-13-preprint1-lm-share-audit/prereg.md)) measures the first: text that the language model writes without signal. This study measures the second: text that comes from a **real** brain process that the user did **not** mean to send.

| Q | Question |
|---|---|
| Q1 | How often does a speech decoder and its guard commit text during activity the user did not mean to send (inner speech, counting, memory recall)? |
| Q2 | Can a score from the signal itself (a "motor-intent" score) lower that rate, and how many intended commits does it cost? |

## 2. Data check (2026-12-17)

| Candidate | Unintended activity | Access | Verdict |
|---|---|---|---|
| **Kunz et al. 2025**, Dryad doi:10.5061/dryad.gf1vhhn1j ([source page](../../wiki/sources/kunz-2025-inner-speech.md)) | instructed inner speech; **uninstructed** inner speech during sequence recall and counting; a keyword-unlock task. Four participants, **including T12** | CC0 1.0; 10.8 GB in 12 files (version 2, 2025-07-30, Dryad API). File download needs a Dryad login; no open mirror found (Zenodo search) | **Primary.** Needs the owner to log in and download (below 50 GB, so no size approval) |
| Brosler et al. 2026 ([source page](../../wiki/sources/brosler-speech-gesture.md)) | gesture attempts decoded as speech | restricted Zenodo record, on request only | not usable |
| emg2qwerty (on disk) | idle time between prompts | open | one session: 621 s of typing, 2 pauses over 2 s (63.6 s). Too little idle time |
| KT-sEMG (on disk) | forearm activity without typing (gap 21, P4-12) | open | possible secondary for EMG; an onset question, not text |
| Podcast ECoG (on disk) | passive listening (perceived speech) | open | no decoder for these participants; belongs to P19-22 |

Files of the Kunz record (Dryad API, sizes in MB): `sentenceData` 3,932; `isolatedVerbalBehaviors` 3,525; `chittychittybangbang` 1,107; `interleavedVerbalBehaviors` 777; `seqRecallUninstructed3ElementLines` 371; `seqRecallUninstructed3ElementArrow` 365; `conjunctiveCounting` 322; `seqRecallVerbalMemory` 176; `seqRecallVisualMemory` 105; `seqRecallSpeech` 79; `seqRecallUninstructedSingleArrow` 39; `README.md`.

**Minimal download for this study (about 3.1 GB):** `README.md`, `interleavedVerbalBehaviors`, `conjunctiveCounting`, the three `seqRecallUninstructed*` files, `chittychittybangbang`, and `seqRecallSpeech`. `sentenceData` (3.9 GB) only if Q2 needs more intended-speech trials.

## 3. Open checks before the design can freeze (need the README and file headers)

| # | Check | Why |
|---|---|---|
| C1 | Feature format of T12 in the Kunz record (channels, bin width, threshold crossings and spike-band power) vs Brain-to-Text '24 | our `t12-v2` decoder takes the Brain-to-Text '24 features |
| C2 | Session dates of T12 in Kunz vs the `t12-v2` training sessions | drift across days; a recalibration step may be needed (it would use attempted-speech trials only) |
| C3 | Labels per trial: attempted, instructed inner, uninstructed (recall, counting), rest | defines intended vs unintended |
| C4 | Which tasks of T15 are in the record (the paper reports T15 in the counting task, Fig. 5C) | a second participant with our `t15-m4-13` decoder |

**From the paper's methods (2026-12-18, our stored Europe PMC text; no data read):**

| # | What the paper says | Effect |
|---|---|---|
| C1 (part) | Per electrode: threshold crossings and spike-band power, in 10 or 20 ms bins; threshold −3.5 or −4.5 × the voltage SD, "varied between individual clinical trial site defaults"; 64 + 64 features per array. T12 has 2 arrays in the analyses | the feature kind matches Brain-to-Text '24. Bin width and threshold per file must still be checked in the headers |
| C3 (part) | Tasks: isolated and interleaved verbal behaviors (7 single-syllable words; attempted vocalized, attempted mimed, three inner-speech strategies, listening, reading); cued inner-speech sentences; uninstructed 3-element arrow and line recall (T12; T16 replication); conjunctive counting (T15, T16); autobiographical thought prompts; keyword unlock (T12) | the 7-word tasks are single words, not sentences: a sentence decoder may need its lexicon limited to the 7 words |
| C4 | T15 is in the counting task (Fig. 5C) | T15 counting is the main unintended set for `t15-m4-13`; T12 recall for `t12-v2` |
| new | Autobiographical thought prompts ("think about your daily morning routine") | free thought: the closest case to private thought. Add as an unintended class if the files hold it |

If C1 fails for every participant we have a decoder for, the study trains no new decoder in this plan: it reports "no decoder of ours fits these data" and stops (roadmap done criterion: "the data check says that no public dataset can answer the question").

## 4. Draft design (changes after C1–C4)

**Classes of trial.** Intended = attempted speech with a go cue. Unintended = instructed inner speech without a send instruction, uninstructed recall, counting and rest. Instructed inner speech is a boundary case: it is reported separately, not pooled with either class.

**Pipeline.** The decoder as shipped (L0 and the packaged LM tiers of preprint 1), then the Fidetype guard at its frozen setting. No setting is tuned on the unintended trials.

| Measure | Definition |
|---|---|
| U | unintended commit rate: commits per unintended trial (and per minute of unintended activity) |
| I | intended commit rate on attempted-speech trials, and the word error rate of those commits |
| U at matched I | U after an intent score is added, at the threshold that keeps I at 95 % of its value without the score |
| Null | the same pipeline on `noise` input of the same duration (the preprint 1 condition): separates "a real process made it" from "the LM made it" |

**Intent score (Q2).** A linear projection on the motor-intent axis (attempted minus inner speech means), fitted on attempted and instructed inner trials of **separate blocks**. It is never fitted on uninstructed trials. Comparison: the keyword-unlock result of Kunz et al. (98.75 %) as a published reference, not a target.

**Statistics.** Cluster bootstrap over blocks within each participant; one-sided test that the intent score lowers U at matched I. Per-participant claims only (one or two participants).

**Pre-registered readings (draft).**

| Result | Reading |
|---|---|
| U interval above the noise-null U | the decoder commits text from real unintended activity |
| U at matched I below U without the score | a signal intent score lowers unintended commits at a stated cost |
| U not above the noise null | unintended commits come from the LM, not from the activity (links to preprint 1) |
| C1 fails | no decoder of ours fits; the data check is the result |

## 5. Next steps

| Step | Who | Needs |
|---|---|---|
| 1 | Owner | log in to Dryad (free ORCID login) and download the minimal set (about 3.1 GB) to `<bci-data>/raw/kunz-inner-speech/`. **Blocked until about 2027-01-08:** on 2026-12-18 Dryad answered "This new account is not yet able to download data. Downloads will be enabled within 3 weeks after account creation." |
| 2 | Claude | read `README.md` and file headers only; answer C1–C4; finish the design |
| 3 | Claude + reviewer | cold review of the plan, then freeze |
| 4 | Claude | run on CPU after the preprint 1 audit ends (the CPU is busy until then) |
