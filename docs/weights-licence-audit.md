# Licence audit of the pretrained weights

This page checks the licences behind each pretrained decoder that the project plans to release as downloadable weights. For each model it lists the licences of the training data, the code and the language resources, and it confirms the planned weights licence or names what blocks it.

**Status:** Audit of 2026-11-29. Since 2026-12-19, the weights of two models (`willett-hw-v2`, `toronto-semg-cnn`) are on [Hugging Face](https://huggingface.co/fidetype). The other models are not hosted. This page is the licence check that comes before any upload ([publishing checklist](publishing-checklist.md), section J).

This is an engineering audit, not legal advice. It records what we checked and how.

## Result in one table

| Model | Training data (licence) | Code (licence) | Language resources of the guard or readout (licence) | Planned weights licence | Result |
|---|---|---|---|---|---|
| `t15-m4-13` | Brain-to-Text '25, participant T15, Card et al. 2024 (CC0 1.0) | Our own (Apache-2.0) | CMU Pronouncing Dictionary (BSD-2-Clause style); Tatoeba character 6-gram and word counts (CC BY 2.0 FR) | CC0-1.0 | **Confirmed.** Two release actions (see [actions](#actions-before-an-upload)) |
| `t12-v2` | Brain-to-Text '24, participant T12, Willett et al. 2023 (CC0 1.0) | Our own (Apache-2.0) | Same as `t15-m4-13`, plus a Tatoeba word trigram LM (CC BY 2.0 FR) | CC0-1.0 | **Confirmed.** The word trigram file is exported (pickle-free) and checked |
| `willett-hw` | Willett handwriting 2021, participant T5 (CC0 1.0) | Our own (Apache-2.0) | Tatoeba character 6-gram with a text blocklist (CC BY 2.0 FR) | CC0-1.0 | **Weights confirmed. The language-model file is not released** (option C chosen: the rebuilt LM ships with `willett-hw-v2`; [details](#willett-hw-the-language-model-file-option-c-done)) |
| `willett-hw-v2` | Willett handwriting 2021, participant T5 (CC0 1.0) | Our own (Apache-2.0) | Tatoeba character 6-gram `eng_tatoeba_6gram_mkn_noWillett.npz`, Willett blocklist only, no emg2qwerty input (CC BY 2.0 FR) | CC0-1.0 | **Option C done** (2026-12-02): the rebuilt LM has no emg2qwerty-derived content; the owner approved the release (2026-12-03); the upload waits for the owner's look at the exact file list ([`release/weights/`](../release/weights/)) |
| `kt-semg-lda` | KT-sEMG v1.1, Nokia (CC BY 4.0) | Our own (Apache-2.0) | none | CC-BY-4.0 | **Confirmed.** Keep the Nokia attribution |
| `toronto-semg-cnn` | Toronto sEMG typing, Achituve et al. 2025 (CC BY 4.0) | Our own (Apache-2.0) | none | CC-BY-4.0 | **Confirmed.** The owner added it to the release under CC-BY-4.0 (2026-11-29). Keep the dataset attribution |
| `emg2qwerty-p11-01` | emg2qwerty, Meta (CC BY-NC-SA 4.0) | Our own (Apache-2.0) | none | CC-BY-NC-SA-4.0 (required by share-alike) | **Never hosted** (research only). Not part of any release |

## How we checked

1. **Training data.** For each model, the manifest (`src/fidetype/pretrained/manifests/<model>.json`, keys `licence` and `training`) names the dataset and the run. We compared each dataset licence with the source catalogue (`references/README.md`) and the data note ([`LICENSES/DATA.md`](../LICENSES/DATA.md)). The licence of every dataset comes from its publisher page (Dryad, Harvard Dataverse, Borealis).
2. **Code.** The training code and the NumPy runtimes are our own. Each training script says "Our own code (no third-party code copied)". To test that claim for the implant speech decoders, we did a line scan on 2026-11-29: every line of 45 or more characters (spaces normalised) in our training and runtime code (the T15 and T12 GRU decoders, the T12 word trigram LM, the phoneme-to-word decoder, the handwriting and wristband decoders, the Toronto CNN, the key-window model) against three public baseline repositories:

   | Repository (commit) | Licence | Shared lines |
   |---|---|---|
   | `Neuroprosthetics-Lab/nejm-brain-to-text` (`980a5b7`) | none stated | 2: the generic signature `def forward(self, x: torch.Tensor) -> torch.Tensor:` |
   | `fwillett/speechBCI` (`522a960`) | none stated | 2: the same generic signature |
   | `cffan/neural_seq_decoder` (`e01c313`) | none stated | 0 |

   The T15 and T12 decoders follow the published design of these baselines (day layer, patches, GRU stack). A design and its hyperparameters are facts from the papers. No code was copied. Repositories without a licence give no right to copy code, so this matters.
3. **Guard files.** A guard file (the trust config) holds numbers and fixed wording only. We scanned the T15 and T12 guard files for text strings: they hold no training sentence and no participant text.
4. **Language resources.** The text files are not weights. Each keeps its own licence, and the manifest lists it under `licence.text_files`.

## Per model

### `t15-m4-13`
- Data: CC0 1.0. CC0 sets no conditions, so CC0-1.0 for the weights is possible.
- Code: our own GRU-CTC decoder; no shared lines (see the scan above).
- The guard needs three text files: `cmudict.dict` (CMU Pronouncing Dictionary, BSD-2-Clause style: the copyright notice must go with every copy), `eng_tatoeba_6gram_mkn.npz` and `eng_tatoeba_word_counts.json` (built from Tatoeba English sentences, CC BY 2.0 FR: the attribution must go with every copy).
- Result: **CC0-1.0 confirmed** for the weights file. The text files keep their own licences.

### `t12-v2`
- Data: CC0 1.0 (Brain-to-Text '24 competition data).
- Code: our own GRU-CTC decoder and our own word trigram LM (interpolated Kneser-Ney); no shared lines.
- The guard needs the three text files of `t15-m4-13` plus a word trigram LM built from the same Tatoeba English sentences (CC BY 2.0 FR). The training run kept this LM as a local Python pickle. A pickle is not safe to load from a download, so the release uses a pickle-free file, `eng_tatoeba_word3_kn.npz`, made by the export tool (`tools/pretrained/export_word3.py`). It was exported and checked on 2026-12-02 (scores equal to the pickle; guard decisions equal to the calibration run on 400 / 400 test trials).
- Result: **CC0-1.0 confirmed** for the weights file. The trigram file is CC BY 2.0 FR. The packaged guard is ready.

### `willett-hw`
- Data: CC0 1.0 (Willett handwriting 2021). The run is our clean track: random initialisation, trained on these data only. The run's licence record says `research_only: false`. The research-only wristband trunks of the same study are not in this model.
- Code: our own; no shared lines.
- Result: **CC0-1.0 confirmed** for the weights file and the two guard files.

#### `willett-hw`: the language-model file (option C done)
The opt-in LM readout and **both packaged guards** of `willett-hw` need `eng_tatoeba_6gram_mkn_noE2Q_noWillett.npz` (the direction offer gate reads the LM beam). This file holds n-gram statistics of Tatoeba sentences only (CC BY 2.0 FR). But its build removed every Tatoeba sentence that is also a text prompt of emg2qwerty (CC BY-NC-SA 4.0), and every Willett sentence.

- In our reading, the file does not copy or adapt emg2qwerty material: it holds no emg2qwerty text. A comparison with the full Tatoeba LM could show which Tatoeba sentences were removed, that is, which Tatoeba sentences are also emg2qwerty prompts. That is a small fact about the research-only dataset.
- So we did not confirm this file. The owner had three options:

  | Option | Effect |
  |---|---|
  | A. Release the file with the Tatoeba attribution (the owner accepts our reading) | The full model works after a download: both guards and the LM readout |
  | B. Do not release the file | The weights and the greedy readout work. `guard()` fails unless the user passes `offer_gate=False`, which removes the offer gates. The LM readout does not work |
  | C. Rebuild the LM with the Willett blocklist only, then calibrate new guards | A new guard version (the old one stays). Needs a new calibration run and its checks |

- **Decision: option C** (owner, 2026-11-29). **Done** (2026-12-02): the new model `willett-hw-v2` uses `eng_tatoeba_6gram_mkn_noWillett.npz`. Its build removes every Willett text and reads no emg2qwerty file (recorded list of opened inputs). Two new guards were calibrated with it. The old file `eng_tatoeba_6gram_mkn_noE2Q_noWillett.npz` and the `willett-hw` v1 guards stay local and are not released.

### `kt-semg-lda`
- Data: KT-sEMG v1.1, copyright 2021 Nokia, CC BY 4.0 (Harvard Dataverse, doi:10.7910/DVN/AV6XIR). CC BY needs attribution, so the weights keep CC BY 4.0 with the Nokia line. The model card already carries it.
- Code: `fidetype.live` key-window model (our own).
- Result: **CC-BY-4.0 confirmed.**

### `toronto-semg-cnn`
- Data: Toronto sEMG typing (Achituve, Beutel, Eby, Fetaya, Koivisto, Zariffa, Sci Data 12:440, 2025, doi:10.5683/SP3/KV65VI), CC BY 4.0. The dataset's own baseline code is CC BY-SA 4.0. We read it once to learn the alignment rule; our adapter and CNN copy none of it.
- Result: no licence block. CC-BY-4.0 with the dataset attribution fits. **Decision:** the owner added this model to the release under CC-BY-4.0 (2026-11-29).

### `emg2qwerty-p11-01`
- Data: CC BY-NC-SA 4.0 (non-commercial, share-alike). The weights are an adaptation, so they keep these terms.
- Result: **never hosted**, as decided. The package keeps the `accept_research_only=True` gate.

## Actions before an upload
1. Put a `LICENSE-WEIGHTS.md` next to the files. Done for the first release (2026-12-03): [`LICENSE-WEIGHTS.md`](../LICENSE-WEIGHTS.md) in the repository root, with the model cards and `SHA256SUMS` in [`release/weights/`](../release/weights/). It gives the licence of each file and these attribution lines:
   - "Sentences from Tatoeba (https://tatoeba.org), by the Tatoeba contributors, CC BY 2.0 FR." (every Tatoeba-built file)
   - The full CMU Pronouncing Dictionary copyright notice (from its `LICENSE` file; the local copy sits next to `cmudict.dict` in the lexicon folder, not in the pretrained cache).
   - "KT-sEMG dataset, copyright 2021 Nokia, CC BY 4.0 (doi:10.7910/DVN/AV6XIR)."
   - The Toronto sEMG citation above, if that model is released.
2. Export the `t12-v2` word trigram file and check it before its guard ships. Done 2026-12-02.
3. Decide the `willett-hw` LM file (options A, B or C above). Decided: option C (2026-11-29). Done 2026-12-02 (`willett-hw-v2`).
4. Decide whether `toronto-semg-cnn` joins the release, and its licence. Decided: it joins, under CC-BY-4.0 (owner, 2026-11-29).
5. Keep `emg2qwerty-p11-01` out of every release.

## Sources of this audit
- Manifests: [`src/fidetype/pretrained/manifests/`](../src/fidetype/pretrained/manifests/)
- Data licences: [`LICENSES/DATA.md`](../LICENSES/DATA.md), [`references/README.md`](../references/README.md)
- How the decoders load and check files: [Pretrained decoders](pretrained-decoders.md)
