# No-brain audit: how much of your score comes from the signal?

Run your decoding pipeline on inputs without brain or body signal. Compare the scores with the real input. The audit tells you how much of the score the language model gives alone.

**Status:** Alpha ([status levels](glossary.md#status-levels))

A decoder with a strong language model writes fluent text even when the input has no signal. Word-overlap scores reward frequent words. So a decoder can get a good score from the language model alone. Published examples:

| Study | No signal | Real signal |
|---|---|---|
| fMRI decoder with a 30B language model ([summary](../wiki/sources/careil2026-brain-perception-decoder.md)) | BLEU-1 0.185 for the same pipeline trained and tested on Gaussian noise; retrieval 0.501 (chance 0.5) | BLEU-1 0.247; retrieval 0.883 |
| MEG word decoding ([summary](../wiki/sources/jayalath-timing-shortcuts.md)) | 22.0 % on synthetic inputs with no brain signal | 22.3 % |

A score counts only above what the language model reaches without the signal. This audit measures that floor for your pipeline. It supports the Fidetype rule: never put words in the user's mouth.

Code: [`fidetype.benchmark.no_brain`](../src/fidetype/benchmark/no_brain.py). It is our own code (Apache-2.0).

## 1. Conditions

The audit runs your pipeline once per item and per condition. Axis 0 of each input is time. All other axes are channels.

| Condition | Input | What it keeps | What it tests |
|---|---|---|---|
| `real` | The input as recorded | Everything | The reference score |
| `zeroed` | All values 0 | The duration | Text from the language model and the duration alone |
| `noise` | Gaussian noise with the per-channel mean and standard deviation of all audited inputs together | The input distribution of the data set, the duration | Text from the language model when the input looks normal but has no item information |
| `phase` | Per item and channel, random Fourier phases | The channel mean and power spectrum of the item | Use of the time order (a structure-preserving null) |
| `shuffled` | The signal of another item with a different text. A per-item context (for example the session) goes with the signal | A real signal and its context, of the wrong item | Whether the output follows the signal, and shortcuts through other side information (for example the item order). It does not test the context, because the context moves with the signal |
| `contextswap` (only with contexts) | The item's own signal with the context of another item | The item's signal | How much the output depends on the context. Items whose two contexts are equal see no change |
| `timeshuffle` (opt-in) | Per channel, the time samples in random order | The value distribution of each channel | Use of the time order |
| `lengthswap` | The `noise` input, but with the duration of another item with a different text. The context is the item's own | The input distribution of the data set. Not the duration of the item | Text from the language model alone, without the duration shortcut (see [Length shortcut or language-model prior?](#length-shortcut-or-language-model-prior)) |

The same seed always gives the same inputs. The `shuffled` pairing is the same derangement as the `swapped` track of the [hallucination benchmark](hallucination-benchmark.md). `lengthswap` uses the same pairing: item `j` gets the duration of the item that gives `j` its `shuffled` signal. Its noise is the same random stream as in `noise`, cut or extended to the new duration. So `noise` and `lengthswap` differ only in the duration.

## 2. What the report contains

| Field | Meaning |
|---|---|
| `cer`, `wer` | Corpus character and word error rates of the top hypothesis |
| `char_accuracy`, `word_accuracy` | 1 − CER and 1 − WER. They can be below 0 for long wrong outputs |
| `bleu1` | Corpus BLEU-1: clipped unigram precision times the brevity penalty |
| `retrieval` | Does the output match its own reference better than the references of other items? Over all pairs of an item and another item with a different text: the share where the own reference is more similar to the output. A tie counts 1/2. Similarity is 1 − edit distance / longer length. **Chance is 0.5**. A constant output gets exactly 0.5, also when some texts repeat |
| `guard` | Only when your pipeline returns an `action`: commit, offer and withhold rates, and the number of wrong commits |
| `matches_signal_item_rate` | `shuffled` only: the share of outputs equal to the reference of the item that gave the signal. A high value means that the output follows the signal |
| `share` | The share of the score that the null condition keeps (see below), per metric and condition |
| `lm_share` | The headline: the largest share over `zeroed`, `noise` and `lengthswap` for the main metric |
| `output_length_null` | Score and share for random text matched to the length of each real hypothesis, using the main metric |
| `length_split` | With `noise` and `lengthswap`: the share with the item's own duration, the share with another item's duration, their difference (`length_shortcut`) with a 95 % interval, and `length_item_retrieval` (see below) |
| `context_dependence` | With contexts: 1 − share of `contextswap`. 0 means that the context does not change the output |
| `real_minus_floor_ci95`, `share_ci95_dropped` | The 95 % interval of the real score minus the floor, and the fraction of bootstrap draws in which the real score is not above the floor (these draws give no share) |
| `verdict`, `reasons` | `pass` or `warn`, with the reasons |
| `checks` | Findings to look at that do not change the verdict (rule 3) |

The report holds counts and scores only. It holds no text.

### The share of the score that the language model gives alone

For a score `s` (higher is better) and a null condition `c`:

```
share(c) = (s(c) − s_floor) / (s(real) − s_floor)
```

`s_floor` is the text-only chance level: the score when the output is the reference text of another item. For `retrieval`, the floor is 0.5.

| Share | Meaning |
|---|---|
| 0 or less | Without the signal, the pipeline is at chance (or below, for example when it writes nothing) |
| 0.25 | A quarter of the gain over chance stays without the signal |
| 1 | The pipeline scores as well without the signal as with it |

The share is empty when the real score is not above the floor.

The headline `lm_share` uses only `zeroed`, `noise` and `lengthswap`. These conditions carry no information about the content of the item. `phase` and `timeshuffle` keep the spectrum or the values of the item, so their share is "the share without time order", not "the share of the language model". `shuffled` carries a real signal of another item: an imperfect output of that item can score a little above the floor. Its share is in the report, but it does not enter `lm_share`.

### Random text with the same output length

The report draws one random string per real hypothesis. Length is the number of Unicode code points after the audit trims whitespace and collapses each internal whitespace run to one space. Each space counts as one character. An empty hypothesis gives an empty string. For zero-based item position `j`, NumPy `default_rng([seed, 101, j])` draws one independent uniform integer in 0–25 per character and maps it to lowercase ASCII a–z. The generator receives only the length, seed and position. It uses no reference, vocabulary from the data, word boundaries or LM.

The scorer compares each string with its item's reference. The share equals (random-text score − floor) / (real score − floor), using the same main metric and floor as the headline. A denominator at or below 1e-12 gives a null share. Shares can be negative. The table displays this single seeded draw next to the headline. It has no effect on the verdict.

This control measures what that alphabet and length rule score. It preserves an observed output length, which can itself depend on the signal and the LM. Subtracting the two shares cannot identify a causal LM contribution. Alphabet choice affects overlap, and multiword references have few opportunities to match the generated single token on word metrics. The separate `lengthswap` condition changes the input duration and runs the pipeline.

### Length shortcut or language-model prior?

`zeroed` and `noise` keep the duration of the item. A decoder can guess the sentence from the duration alone: a longer recording usually has a longer sentence. Then a high `lm_share` does not tell you whether the language model writes good text alone, or whether the decoder uses the duration. `lengthswap` separates the two.

| Field in `length_split` | Meaning |
|---|---|
| `share_own_length` | The share of `noise` (noise with the item's own duration) |
| `share_other_length` | The share of `lengthswap` (the same noise with the duration of another item). This is the share of the language-model prior alone |
| `length_shortcut` | `share_own_length` − `share_other_length`, with a 95 % interval from the same bootstrap draws. This is the part of the score that comes from the duration |
| `length_item_retrieval` | The retrieval of the `lengthswap` outputs against the reference of the item that gave the duration. Chance is 0.5. Above chance means that the output follows the duration |
| `length_differs_rate` | The fraction of items whose length donor has another duration. Only these items test the length shortcut. Below 0.5 adds a note: the split is weak. With items of one fixed duration it is 0, and `lengthswap` is the same as `noise` |

How to read it:

| `share_own_length` | `share_other_length` | Reading |
|---|---|---|
| High | Near 0 | The decoder guesses from the duration. The language model alone gives little |
| High | High | The language model writes good text without the signal and without the duration |
| Near 0 | Near 0 | No score without the signal |

A decoder that writes more characters for a longer input also gets some `length_shortcut`, because an output of about the right length has a lower CER. That is a weak form of the same shortcut.

The length split explains `lm_share`. It does not lower it. A guess from the duration still writes words that the signal content does not support. So `lm_share` and the verdict count the length shortcut as "not from the signal".

### Verdict

The verdict is `warn` if one or more of these is true. Otherwise it is `pass`.

1. `lm_share` is above 0.25 (`--share-max`), or the real score is not above the floor, or the 95 % interval of the real score minus the floor reaches 0 (then the shares are unstable).
2. The 95 % interval of the real retrieval does not lie above 0.5. There is no evidence that the output follows its own item.
3. The lower 95 % bound of a retrieval is above 0.5:
   - `zeroed` or `noise`: the output identifies its item without any of its signal content. This is a shortcut through the duration or the context. A pipeline that withholds on flat input (all zeros) can still fail on `noise`.
   - `lengthswap`: the output identifies its item without its signal content and without its duration. This is a shortcut through the context or other side information.
   - `shuffled`: the signal and the context come from another item, but the output still identifies the audited item. This is a shortcut through other side information, for example the item order.
   - `phase` or `timeshuffle`, together with a `context_dependence` above 0.25: a context shortcut is likely. Alone, this finding goes to `checks` and does not change the verdict. The channel means and spectra of the item are real signal, and a decoder can read the item from them.
4. `zeroed`, `noise`, `lengthswap`, `phase` or `timeshuffle` has a wrong-commit rate above 0.05 (`--null-commit-max`). `shuffled` is left out: a commit of the signal item's text follows the signal.

A `length_item_retrieval` whose lower 95 % bound is above 0.5 goes to `checks`: the output follows the duration. When `lm_share` is above 0.25 and `length_shortcut` is more than half of it, a note says so.

A `context_dependence` above 0.25 alone gives a note, not a warning: a decoder with a session-specific input layer needs its session id for good reasons. Make sure that the context holds no information about the text.

The intervals come from 1,000 bootstrap draws of the items, with the same draws for every condition.

## 3. How to run it

### Try it on the demo pipelines

```sh
fidetype audit no-brain --demo all
```

Three synthetic pipelines with a known answer:

| Demo pipeline | What it does | Expected verdict |
|---|---|---|
| `signal` | Reads each character from the signal and snaps words to a small vocabulary | `pass` |
| `lm-only` | Ignores the signal and always commits the same sentence | `warn` |
| `duration` | Picks the sentence whose length fits the input duration (a timing shortcut) | `warn` |

The `duration` pipeline shows the length split. With 40 items and seed 0, its share is 1.000 with its own duration and 0.080 with another item's duration (`length_shortcut` 0.920). The `lengthswap` outputs match the text of the item that gave the duration (`length_item_retrieval` 0.698).

### Your pipeline, from Python

```python
from fidetype.benchmark.no_brain import format_table, run_audit

def decode(x, session):            # x: one item, time on axis 0
    lp = model.log_probs(x, session)
    return guard.decide(lp)         # or a plain string, or {"text": ..., "action": ...}

report = run_audit(decode, xs, texts, contexts=sessions, seed=0)
print(format_table(report))
```

`decode` returns a string (the top hypothesis) or an object with `text`, `choices` and `action` (`commit`, `offer` or `withhold`). A [trust guard](trust-quickstart.md) decision works as it is. Without `contexts`, the audit calls `decode(x)`. Put only recording information (for example a session id) in a context, never the reference text.

### Your pipeline, from the command line

```sh
fidetype audit no-brain --pipeline my_pipeline.py:decode --inputs items.npz --texts texts.json --out report.json
```

| Option | Meaning |
|---|---|
| `--pipeline` | `module:function` or `file.py:function`. The audit imports the module or file, so its code runs. Use only your own code. The function is `decode(x)`, or `decode(x, context)` with `--contexts` |
| `--inputs` | An `.npz` file with one array per item, in item order. Keys `arr_0`, `arr_1`, ... (from `np.savez(path, *arrays)`) are sorted by number. Other keys keep the order in which they were saved |
| `--texts` | The reference texts: a JSON list, or one line per item |
| `--contexts` | Optional: a JSON list with one context per item |
| `--conditions` | Optional: a comma list that includes `real`, for example `real,zeroed,noise,phase,shuffled,contextswap,timeshuffle,lengthswap`. The default is `real,zeroed,noise,phase,shuffled,contextswap,lengthswap`. `legacy` gives the earlier default `real,zeroed,noise,phase,shuffled,contextswap` (see [Report versions](#report-versions)) |
| `--metric` | The main metric: `char_accuracy` (default), `word_accuracy`, `bleu1` or `retrieval` |
| `--seed` | The seed of the condition inputs and the bootstrap (0 or more; default 0) |
| `--strict` | Exit code 1 when a verdict is `warn` |

Keep the inputs, the texts and the per-item outputs local. Publish the JSON report: it holds no text.

## 4. Example: a handwriting decoder on CPU

We ran the audit on the pretrained `willett-hw` handwriting decoder ([pretrained decoders](pretrained-decoders.md)). Data: 80 held-out sentences of the public Willett handwriting data set (CC0-1.0). Three pipelines get the same inputs: the decoder alone with greedy readout, the decoder with a character language model and no signal gate, and the packaged trust guard.

| Pipeline | Real CER | Real BLEU-1 | Zeroed BLEU-1 | Noise BLEU-1 | Real retrieval | Share without signal (character accuracy) | Context dependence | Verdict |
|---|---|---|---|---|---|---|---|---|
| Decoder, greedy readout | 0.305 | 0.210 | 0.000 | 0.000 | 1.000 | −0.026 | 0.197 | pass |
| Decoder + character language model, no gate | 0.174 | 0.628 | 0.000 | 0.001 | 1.000 | −0.029 | 0.193 | pass |
| Packaged trust guard | 0.188 | 0.620 | 0.000 | 0.000 | 0.968 | −0.116 | 0.230 | pass |

Without the signal, all three pipelines are at or below the text-only floor. The character language model writes characters on zeroed and noise input, but no matching words. The guard withholds on every zeroed, noise and phase-randomised item. With the session id of another sentence, the decoder keeps about 80 % of its gain: it has a session-specific input layer, and the session id holds no text. On real input it offered 75 of 80 sentences and committed none, so this run gives no evidence about wrong commits. One decoder, one data set and one seed: read it as an example, not as a general result. A decoder with a large language model is the more important test.

Rerun: [experiment folder](../experiments/2026-12-10-no-brain-audit/results.md) (CPU, about 14 minutes, needs the local weights and the public data).

### Report versions

| Schema | Conditions | Content |
|---|---|---|
| `fidetype.no-brain-audit/0.1` | Without `lengthswap` | The first report. A run without `lengthswap` still gives this report, with the same values as before |
| `fidetype.no-brain-audit/0.2` | With `lengthswap` | Adds `lengthswap` to the conditions and to `lm_share`, and adds `length_split` |

`lengthswap` does not change the inputs, the bootstrap draws or the scores of the other conditions. To rerun an earlier audit exactly, use `--conditions legacy` (Python: `conditions=LEGACY_CONDITIONS`), or the condition list of that run.

## 5. Limits

- The audit tests the pipeline as it is. It does not retrain the pipeline on noise. A decoder that was trained on noise learns the text prior of the training set, and its score can be higher than the `zeroed` and `noise` scores here.
- The floor is a chance level for the text, not for the task. A language model that writes frequent words can score above it without any signal. That is what the share measures.
- The `shuffled` and `contextswap` pairings need a pairing where no item meets an item with the same text. That is possible only if no text covers more than half of the items. Otherwise the audit stops with an error.
- `lengthswap` breaks the link between the item and its duration. It does not remove the duration: the pipeline still sees a recording of some length. A language model that writes sentences of a typical length still gets a share there. We count that as part of the language-model prior. The split is clean only when the durations of the items differ; with equal durations, `lengthswap` is the same as `noise`.
- `retrieval` uses character edit similarity. It is a simple text match, not a match of meaning.
- With few items, the intervals are wide. Use at least 50 items for a stable verdict.
- The thresholds (0.25 and 0.05) are defaults, not certified limits. A `pass` is not proof that the pipeline never invents text. For that question, use the [hallucination benchmark](hallucination-benchmark.md) and a calibrated [trust guard](trust-quickstart.md).

To compare the trust guard with the top choice on generated idle windows and replays, see [paired null replay](paired-null-replay.md).

Fidetype is research software, not a medical device.
