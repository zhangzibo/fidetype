---
license: other
license_name: cc0-1.0-and-cc-by-2.0-fr
license_link: https://github.com/zhangzibo/fidetype/blob/main/tools/pretrained/hf_cards/willett-hw-v2/README.md#training-data-licence-and-citation
library_name: fidetype
pipeline_tag: other
language:
- en
tags:
- brain-computer-interface
- bci
- intracortical
- handwriting
- ctc
- neuroscience
- numpy
- research
---

# willett-hw-v2: implant handwriting decoder (research software)

This model decodes attempted handwriting from intracortical recordings. It gives character probabilities, one frame every 10 ms. It is part of [Fidetype](https://github.com/zhangzibo/fidetype), an open-source toolkit for brain-computer interfaces (BCI).

**Research software. Not a medical device.** It is not for diagnosis, treatment or any clinical use. All numbers below come from an offline replay of one public data set. They are not results of a user study.

## What it decodes

| Item | Value |
|---|---|
| Input | Threshold crossings of two 96-electrode Utah arrays (192 channels), 10 ms bins |
| Model | Causal temporal convolution network with a CTC output (our own code, NumPy runtime) |
| Output | CTC log-probabilities (T, 98), one frame per 10 ms. The data set texts use letters, space and `. , ' ?` |
| Sessions | Only the 10 recording sessions of the data set (`t5.2019.05.08` to `t5.2020.01.15`). The model holds fixed normalization values for each of these sessions |

## Load it with fidetype

Install `fidetype` 0.2 or later and `huggingface_hub`. Then load the model in one line:

```python
import fidetype.pretrained as p
from huggingface_hub import snapshot_download

m = p.load("willett-hw-v2", weights=snapshot_download("fidetype/willett-hw-v2"))
```

The loader checks the size and the SHA-256 of each file against the model manifest in the package. It refuses a changed file.

```python
stream = m.decode(x, session="t5.2020.01.15")   # x: (T, 192) threshold-crossing counts, 10 ms bins
text = m.text(stream)                            # greedy readout, no language model
text_lm = m.text(stream, readout="lm")           # opt-in language-model readout (a suggestion only)
g = m.guard()                                    # trust guard, offer gates on by default
decision = g.decide(stream.log_probs)            # OFFER or WITHHOLD
```

## Files

| File | Role | Licence | Size (bytes) | SHA-256 |
|---|---|---|---|---|
| `willett-hw-v2.weights.npz` | decoder weights (NumPy arrays, no pickle) | CC0-1.0 | 34369716 | `600e9fe1744b58e0e17dfdc7b3189a0177d911165443c825bcaa9f9848f43a0a` |
| `willett-hw-v2.guard.json` | trust guard for the greedy readout | CC0-1.0 | 8228 | `f694e04b7d8ba3108d00c456c6e19cc144f9ef718d7dcba279f62d494590ab0f` |
| `willett-hw-v2.lm.guard.json` | trust guard for the language-model readout | CC0-1.0 | 8579 | `fbe2550766f07df4b988a92f5321c83b3436c36fb08564036ddb499e2e26fd6f` |
| `eng_tatoeba_6gram_mkn_noWillett.npz` | character 6-gram language model (language-model readout and one offer gate) | CC-BY-2.0-FR (attribution required) | 3351214 | `849fbee0b6eda0f5e4b41b62ae654ef25fd2f448c7d572b18ed8be7a0710ace2` |

**One file has another licence.** The weights and the two guard files are CC0-1.0. The language-model file is CC BY 2.0 FR. When you share that file, give the Tatoeba attribution below.

## Training data, licence and citation

- Data: the handwriting BCI data set of Willett et al. 2021, participant T5, 10 sessions. Data licence: CC0 1.0 (Dryad, doi:10.5061/dryad.wh70rxwmv).
- Training: 781 sentences (506.0 min of writing). Validation: one block per session (106 sentences). Test: the last block of each session (80 sentences, 3,448 characters).
- Recipe: random initialisation, learning rate 5e-4, 6,000 steps. The checkpoint is the best of 10 stored checkpoints from 5 seeds, by validation character error rate. No test number was used for this choice.
- Code: our own (Apache-2.0). No third-party code was copied.
- The weights are CC0-1.0, the licence of the training data.

If you use this model, please cite the data set:

> Willett, F. R., Avansino, D. T., Hochberg, L. R., Henderson, J. M., Shenoy, K. V. High-performance brain-to-text communication via handwriting. Nature 593, 249-254 (2021). Data: Dryad, doi:10.5061/dryad.wh70rxwmv (CC0 1.0).

Language-model file attribution (required when you share the file):

> Sentences from Tatoeba (https://tatoeba.org), by the Tatoeba contributors, CC BY 2.0 FR.

The build of this language-model file removed every sentence of the Willett data set.

## Results (test blocks, 80 sentences, 3,448 characters)

| Measure | Value |
|---|---|
| Greedy character error rate (no language model) | 0.1798 |
| Version 1 of this model, same split | 0.3051 |
| Language-model readout, with its no-signal gate | 0.0821 (3 of 80 inputs stopped, counted as empty text) |
| Language-model readout, without the gate | 0.0780 |
| Validation character error rate (106 sentences) | 0.1363 |

The published real-time decoder of Willett et al. 2021 is better. It uses another recipe.

## Intended use

- Research on BCI decoders, trust layers and language-model readouts, on the public Willett data set.
- Tests and demonstrations of the Fidetype toolkit.

Do not use it to speak or write for a person. Do not use it for any medical or safety decision.

## Trust guards: choices, never decisions

The guards offer choices. They never decide for the user. Each guard either OFFERS a short list of candidate texts or WITHHOLDS. It never commits a text in this version. The user always chooses.

- The 106 validation sentences are too few to certify a commit threshold. A guard that can commit needs about 120 or more calibration sentences.
- The offer gates are on by default. Keep them on. Without them, the guards offer on shuffled input as often as on real input. With them, the guards offered on 0 of 300 frame-shuffled inputs.
- `m.guard(offer_gate=False)` switches the gates off. Then the offers do not depend on the signal. Do not show them as a suggestion of the user's intent.
- One offer gate needs the language-model file. Keep the four files together.

## Limits

- **One data set, one participant.** It was trained and tested on participant T5 of one data set only.
- **A new person needs calibration and new training.** The model knows only the 10 sessions of the data set. A new session or a new person needs new normalization values and, in practice, new training. These are not part of this model.
- **Offline replay only.** It was not tested in real time or with a live user.
- **Unstable training recipe.** With the same recipe, only 2 of 5 seeds trained well. This checkpoint is the best of the 5 by validation error.
- **The language-model readout can give text without a signal.** Its no-signal gate let text through on 77 of 80 frame-shuffled inputs. Only the guards' offer gates stop these inputs. Treat a language-model text as a suggestion, not as proof that the signal was read.
- **Other split than the Willett benchmark track of Fidetype.** Most test trials of that track are in this model's training data. Score this model only on its own test blocks.
- **Not a medical device.** Research software, with no warranty.

## More information

- Toolkit and documentation: https://github.com/zhangzibo/fidetype
- Licences of all released model files: `LICENSE-WEIGHTS.md` in the toolkit repository
