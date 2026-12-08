# Prospective physical-backspace replay

Protocol for independent review, before any new outcome. Apply the [prospective registration draft](../2026-12-05-p15-71-backspace-feedback/replay-preregistration-draft.md) in full. The [retrospective study](../2026-12-05-p15-71-backspace-feedback/results.md) used a different cohort and supplies no labels or efficacy estimates here. Its local decoder inventory yielded zero eligible new typists.

The [E2 replay](../2026-11-23-e2-self-teaching-t15/e2.py) separates feedback from oracle and self labels and tests shuffled feedback. Here a physical backspace supplies only a negative mark on the frozen first-choice word. A mark cannot supply the replacement text that E2 used for a positive training target. Freeze all network weights and compare candidate reranking with both the unchanged decoder and 100 within-prompt, count-matched sham fits. This estimates a feedback effect on word accuracy. It does not measure online acceptance by a user who saw a decoder output.

## Private inputs and independent registration

The custodian inventories eligible sessions by typist and assigns all earlier sessions to adaptation and the last one to evaluation. Use at least eight new typists. Before scoring, independently check full chronology, no prior use or model fitting on evaluation, independent displayed references, licensing, eligibility by decoder alphabet, cross-partition prompt duplicates, and the complete eligible prompt inventory. Bind synchronized physical key-down windows, the frozen decoder, its lexicon and exact ordered scored intended-text candidates to the same prompt keys. Verify each first choice against the archived ungated output, including empty outputs. The historical [intended-text producer](../2026-11-19-p11-11-emg-nonvacuous/run.py) merges and rescores the raw key beam. Use its final output or an equivalently documented frozen decoder export. Raw key beams and first-choice-only records are insufficient. Record exclusion counts and provenance in the independent private review.

The private archive contains five UTF-8 JSON files. Use unique opaque prompt and session keys. Keep keylogs, candidate strings, aliases and item-level hashes local.

- `manifest.json` contains `sessions` and the SHA-256 digests of the other four files as `adaptation_sha256`, `evaluation_sha256` `references_sha256` and `baseline_sha256`. Each session has `typist`, `session`, an integer chronology `order`, `role` (`adapt` or `eval`) and a nonempty `items` list in chronological order. Include a private random nonce before hashing the entire manifest.
- `adaptation.json` maps each adaptation item to `{"candidates":[["...",0.0]],"keys":[...]}`. Keys are the physical key-down event names in prompt order. The adapter maps them to categories before the learner sees them. Edited letters, replacement text and reference accuracy do not enter its counts.
- `evaluation.json` maps each evaluation item to an object with only `candidates`. Both files use ranked pairs in original score units. The first 20 enter the replay, with earlier ranks winning score ties.
- `baseline.json` maps every adaptation and evaluation key to the original ungated first-choice text from the independently archived prediction stream. The predictor compares exact strings, including empty outputs, before learning or sealing. The scorer verifies the same evaluation baseline before opening references.
- `references.json` maps just the evaluation item keys to independent displayed copy strings. Withhold it from the prediction worker. Deliver it to the scorer only after an independent custodian records the prediction seal digest.

After review and **before outcome access**, the parent may commit the reviewed protocol, implementation and an eligibility receipt named `registration.json` in this directory. It records `eligible: true`, `manifest_sha256` for the frozen archive, and the LF-normalized SHA-256 of `plan.md` and `replay.py` under those filenames. With the current inventory this receipt cannot be issued. The commands read it from the checkout's committed HEAD. Respect the archive licence and prior approval requirements. No GPU stage is part of this design.

## Run and score

From this directory, using the checkout's CPU Python and private paths:

```sh
python -IB replay.py predict PRIVATE_ARCHIVE PRIVATE_SEAL
python -IB replay.py score PRIVATE_ARCHIVE PRIVATE_SEAL --seal-sha256 RECORDED_DIGEST
```

The first command uses only adaptation and evaluation decoder inputs, resets all fits for each typist, and seals candidate ranks for all 102 arms simultaneously. It refuses to overwrite a seal. The second command verifies the digest and input bindings before reading references. Its output contains pooled counts and cohort-level tests. Inspect no intermediate evaluation endpoints. The generated regression drives both stages with a mock registration.

Use the registered penalty, one-word substitution constraint, eligibility rules, sham seeds 0–99, deterministic word alignment, denominators, and three simultaneous decision criteria from the linked draft. Sign tests count strict per-typist successes. The pooled benefit over frozen must exceed 1 percentage point, benefit over mean sham must be positive, and damage among **all initially correct slots** must be below 1%. Each corresponding sign test must also pass at 0.05. Keep no-mark typists and empty hypotheses in the denominators. Average the secondary sham damage-among-changes fraction across the 100 individual seed fractions. If any seed made no changes, report the fraction as undefined and give the number of seeds with changes. An undefined primary denominator gives insufficient evidence. No optional stopping or retrospective substitute.
