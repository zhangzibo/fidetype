# Train and decode with a Spanish character model

`CharNgramLM(order=4, language="es")` uses the Spanish normalization rules and the ordered character vocabulary from `fidetype.lang.get("es")`. It preserves accents, ñ, ü and inverted punctuation. The model saves the language tag and ordered vocabulary in its NumPy archive. Loading checks that both still match the registry. English remains the default and uses the original file format.

For a numeric matrix, supply natural-log CTC probabilities with columns in the model's exact token order. The decoder can check only the width of an unnamed matrix. Pass a `NeuralTextStream` to check the actual token names and order as well. Blank is column zero. In the LM's next-character distribution, zero gives the end-of-sentence probability.

## Reproduce a bounded private training run

Use the checkout's Python environment with NumPy. Obtain the `spa_sentences.tsv.bz2` and `spa_sentences_detailed.tsv.bz2` text exports in private storage. Tatoeba distributes the text under CC BY 2.0 FR and also offers some sentences under CC0. Keep the contributor credits with the model. [Spanish exports](https://downloads.tatoeba.org/exports/per_language/spa/) · [Download notices](https://tatoeba.org/en/downloads) · [Terms of use](https://tatoeba.org/en/terms_of_use)

```text
python -IB docs/examples/train_spanish_lm.py <spa_sentences.tsv.bz2> <spa_sentences_detailed.tsv.bz2> <new-private-directory>
```

The example considers the first 8,192 rows of the sentence export and uses up to 4,096 distinct normalized sentences. Each must match the detailed file by sentence ID, Spanish tag and original text, and have a credited contributor. The output contains the compressed four-gram model and a private credit list with a sentence link and contributor for each training row. The command prints aggregate counts, input and model hashes, and a check that the restored model decodes a generated accented word. Weekly exports change. Reproducing the same bytes requires the same inputs and software.

The example tests local training and inference. A recognition benchmark needs an independently selected evaluation set, an overlap audit and an acoustic decoder that emits the Spanish vocabulary. English beam weights, word rates and language resources need separate validation for Spanish. The language registry exposes lexicon, grapheme-to-phoneme, prompt language, letter-frequency and keyboard metadata. A missing resource is reported as `None`. The keyboard name identifies the intended layout. The existing simulator still implements its English layout and frequency table.

## Draft vocabulary and grapheme proposal

The formal draft gives the proposed table, producer and reader rules, compatibility behavior and decision options. Its generated review cases record current and proposed results separately. [Spanish character vocabulary proposal](../spec/feps/0012-spanish-character-vocabulary.md) · [Candidate cases](../tests/fixtures/lang/spanish-vocab-proposal.json)

**Status: proposal for review.** Keep the existing English `char.b2q-28` entry. Propose `char.es-37` with blank at zero, ASCII lowercase a–z at 1–26, then `á é í ó ú ü ñ ¿ ¡` at 27–35 and space at 36. The Spanish wire ID remains unassigned pending specification review. Until adoption, send the explicit vocabulary.

The proposal requires one Unicode scalar value per nonblank token, including scalars written as a valid UTF-16 surrogate pair. The current Python, Rust and TypeScript checks also admit an escaped unpaired surrogate. The draft would reject it. Keep emitted token strings exact. A future extended-grapheme token type would require a versioned segmentation algorithm, normalization policy, Unicode version, collision handling and an explicitly negotiated format. Hindi clusters and emoji sequences need that work before a grapheme vocabulary can interoperate.

Proposed shared cases for the Python, Rust and TypeScript batch and stream validators follow. Each SDK should agree on admission, token index, decoded text and the rule that rejected a header.

| Input | Proposed result |
|---|---|
| Existing English ID and exact table | Accept existing files with the same indices |
| Spanish explicit table and a frame peaking at 33 | Decode ñ |
| Proposed Spanish ID and exact table, after adoption | Accept, including leading inverted punctuation |
| Spanish ID with reordered vowels or different blank | Reject ID/table mismatch |
| Single supplementary-plane scalar as an explicit char token | Count one scalar |
| Decomposed n plus combining tilde as one token | Reject the two-scalar char token; normalize Spanish training text to ñ |
| A multi-scalar Hindi conjunct or emoji ZWJ sequence as one char | Reject under the current char rule |

Adopting an identifier, adding the normative vectors, changing SDK validators and releasing a model each require their own review. This example supplies a Python character model and generated decoding check.
