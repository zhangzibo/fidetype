# Licences of the pretrained weights release

This file gives the licence of each file in the Fidetype pretrained weights release, and the attribution lines that must go with the files. It goes next to the files in every copy of the release.

The Fidetype code is Apache-2.0 ([LICENSE](LICENSE)). The weights and the text files below are not code. Each one has its own licence. The licence check behind this file is the [licence audit](docs/weights-licence-audit.md).

## Files

| File | Model | Licence | Attribution |
|---|---|---|---|
| `willett-hw-v2.weights.npz` | `willett-hw-v2` | CC0-1.0 | Not required. Data credit: see [Willett handwriting data](#willett-handwriting-data) |
| `willett-hw-v2.guard.json` | `willett-hw-v2` | CC0-1.0 | Not required |
| `willett-hw-v2.lm.guard.json` | `willett-hw-v2` | CC0-1.0 | Not required |
| `eng_tatoeba_6gram_mkn_noWillett.npz` | `willett-hw-v2` (LM readout and offer gates) | CC-BY-2.0-FR | **Required:** see [Tatoeba](#tatoeba) |
| `toronto-semg-cnn.weights.npz` | `toronto-semg-cnn` | CC-BY-4.0 | **Required:** see [Toronto sEMG data](#toronto-semg-data) |
| `willett-hw-v2.model-card.md`, `toronto-semg-cnn.model-card.md`, `SHA256SUMS`, `LICENSE-WEIGHTS.md` | all | CC0-1.0 | Not required |

Licence texts:
- CC0-1.0: https://creativecommons.org/publicdomain/zero/1.0/
- CC-BY-4.0: https://creativecommons.org/licenses/by/4.0/
- CC-BY-2.0-FR: https://creativecommons.org/licenses/by/2.0/fr/

## Attribution lines

### Tatoeba
For `eng_tatoeba_6gram_mkn_noWillett.npz` (a character 6-gram language model built from Tatoeba English sentences):

> Sentences from Tatoeba (https://tatoeba.org), by the Tatoeba contributors, CC BY 2.0 FR.

The file holds n-gram statistics, not the sentences. The build removed every sentence that matches a text of the Willett handwriting dataset. It read no emg2qwerty file.

### Toronto sEMG data
For `toronto-semg-cnn.weights.npz` (trained on this dataset):

> Toronto sEMG typing dataset: I. Achituve, J. Beutel, A. Eby, E. Fetaya, K. Koivisto, J. Zariffa. Scientific Data 12, 440 (2025). doi:10.5683/SP3/KV65VI. CC BY 4.0.

The weights are an adaptation of this CC BY 4.0 dataset, so they keep CC BY 4.0. Give this line when you share the weights or a model made from them.

### Willett handwriting data
For `willett-hw-v2.weights.npz` and its two guard files. The data is CC0 1.0, so no attribution is required. We ask you to cite it:

> F. R. Willett, D. T. Avansino, L. R. Hochberg, J. M. Henderson, K. V. Shenoy. High-performance brain-to-text communication via handwriting. Nature 593, 249-254 (2021). Data: Dryad, doi:10.5061/dryad.wh70rxwmv, CC0 1.0.

## Not in this release
- `emg2qwerty-p11-01`: trained on CC BY-NC-SA 4.0 data (research only). It is never hosted.
- The weights of the other packaged models (`t15-m4-13`, `t12-v2`, `willett-hw`, `kt-semg-lda`) and their text files. When they join a release, their lines (CMU Pronouncing Dictionary notice, Tatoeba, KT-sEMG Nokia) go into this file first.

This file is an engineering record, not legal advice.
