# Language support: audit of English assumptions

Which parts of Fidetype assume English, and how to use the per-language config `fidetype.lang`.

**Status:** Alpha: `en` Alpha, `es` Development (provisional), `zh` Development (stub) ([status levels](glossary.md#status-levels))

This page is an audit (phase 1) plus the first per-language config (phase 2, section 4). Multi-language support is an open issue.

All Fidetype results so far are English: [T15, T12](glossary.md#t12-t15), [Willett handwriting](glossary.md#willett-handwriting-willett-hw), [emg2qwerty](glossary.md#emg2qwerty) and [KT-sEMG](glossary.md#kt-semg). The only non-English data is SpanishBCBL (Spanish MEG, research only), and our pipeline folds it into the English 28-symbol alphabet. This page lists each place where the code assumes English. For each place it gives the impact for four test languages, a proposed per-language config key, and the risk of a change.

## 1. Test languages

| Tag (BCP 47) | Language | Script | What is different from English |
|---|---|---|---|
| `es` | Spanish | Latin | Extra letters `ñ á é í ó ú ü`. Inverted marks `¿ ¡`. Words are separated by spaces. |
| `zh` | Mandarin | Han (simplified `zh-Hans`, traditional `zh-Hant`) | No spaces between words. Thousands of characters. Typing goes through an input method (pinyin keys, then a character choice). |
| `ar` | Arabic | Arabic | Right to left. Letters join (contextual forms). Short vowels are optional marks. Words are separated by spaces. Clitics join to words, so a "word" holds more meaning. |
| `hi` | Hindi | Devanagari | Vowel signs and conjuncts: one visible character (grapheme) is often two or more code points. Words are separated by spaces. |

## 2. How to read the table

- **Where**: file and line at commit `dd4a367` (2026-11-19).
- **Assumes**: the English assumption.
- **Impact**: what goes wrong for `es` / `zh` / `ar` / `hi`.
- **Config key**: the proposed field of the per-language config (`fidetype.lang.Language`, section 4). "manifest" = a key of the pretrained-model manifest; "guard" = a key of the saved trust guard.
- **Risk**: the risk of changing the code. **Low**: the change cannot move an English number. **Medium**: the change touches a scoring or trust path; English must be pinned by tests. **High**: the change touches adopted metric semantics, a spec rule or a committed result.
- **State**: `done` (phase 2 threads it), `proposal` (a follow-up of section 6 does it), `ok` (no English assumption; listed for completeness).

## 3. Audit table

### 3.1 Character set, vocabulary and normalisation

| # | Where | Assumes | Impact (es / zh / ar / hi) | Config key | Risk | State |
|---|---|---|---|---|---|---|
| A1 | `src/fidetype/streams/vocab.py:30-34` (`LETTERS`, `VOCAB`) | The CTC alphabet is blank + `a`-`z` + space (28 classes, `char.b2q-28`) | es: `ñ` becomes `n`, so "año" and "ano" are the same string. zh / ar / hi: every letter is outside the set, so all text maps to spaces | `Language.letters`, `Language.vocab` | High (every char decoder and committed result uses it) | done: `en` reuses `VOCAB` unchanged; `es` has its own 37-class vocabulary |
| A2 | `src/fidetype/streams/vocab.py:41-66` (`normalize_text`) | Lower case, NFKD, remove every combining mark, keep `a`-`z` | es: removes the accents that change meaning (`sí` / `si`). hi: removes the vowel signs (they are combining marks), so the words break. ar: removes the letters. zh: removes all characters | `Language.normalize` | High (split hashes, LM training text and scores use it) | done: `en.normalize` calls this function; `es.normalize` keeps the Spanish letters |
| A3 | `src/fidetype/adapters/b2t25.py:141-148` (`normalize_words`) | Keep `a`-`z` and `'` | Same as A2. The apostrophe rule is English (`that's`) | `Language.normalize` (word mode) | Medium (T15 track normaliser `words`) | proposal (language hook) |
| A4 | `src/fidetype/lm/llm.py:58-61` (`normalize_text`) | Keep `a`-`z` and `'` | Same as A3 | `Language.normalize` (word mode) | Medium (LLM rescoring results) | proposal (per-language models) |
| A5 | `src/fidetype/benchmark/registry.py:261-297` (`normalize`, `_KEY_CHARS`) | Track normalisers `char28`, `words`, `keycodes` (US key codes `KeyA`-`KeyZ`) | The SpanishBCBL track is `language="es"` but uses `char28`, so the scorer compares accent-folded text. Key codes are US QWERTY; a Spanish keyboard has a `ñ` key (`Semicolon` position) | `Language.normalize`; track field `language` already exists | High (benchmark scorer) | proposal (language hook) |
| A6 | `src/fidetype/streams/vocab.py:89-104` (`KEY_POS`) | ANSI US QWERTY geometry for the simulator | es: ISO Spanish layout (extra `ñ`, dead-key accents). zh: pinyin on QWERTY plus a candidate choice. ar / hi: other layouts | `Language.keyboard` (layout id) | Low (simulator only) | proposal (per-language models) |
| A7 | `src/fidetype/streams/simulator.py:71-103` (`LETTER_FREQ`, `chars_per_min = 152.0`) | English letter frequencies (Lewand 2000) set the error model | Wrong confusion statistics for any other language | `Language.letter_freq` | Low (synthetic data only) | proposal (per-language models) |
| A8 | `src/fidetype/streams/corpus.py:1` | English demo and test sentences | Demos stay English | `Language.demo_corpus` | Low | proposal (per-language models) |
| A9 | `src/fidetype/data/spanishbcbl.py:702`, `:765`; `src/fidetype/data/preprocess.py:116` | Spanish targets go through the English `normalize_text` | The SpanishBCBL cache and its split hash fold accents | `Language.normalize` | High (the split rule hashes this text; committed MEG results) | ok for now: keep for the v0.1 track; a Spanish-config track is a follow-up (Spanish trust result) |
| A10 | `src/fidetype/trust/dropin.py:377-381` (`_norm_text`), `src/fidetype/trust/types.py:155`, `src/fidetype/benchmark/hallucination.py:307` | `" ".join(t.split())`: join white space | ok for es / ar / hi. Python `str.split()` uses Unicode white space (spec 2, "White space"). zh: no change needed (no spaces) | — | — | ok |

### 3.2 Words, word counts and rates

| # | Where | Assumes | Impact (es / zh / ar / hi) | Config key | Risk | State |
|---|---|---|---|---|---|---|
| B1 | `src/fidetype/benchmark/safe_wpm.py:16`, `:162`, `:586-587` (`words(y)`, `prefix_outcome`, `load_trials_jsonl`) | A word is a run of characters between spaces | es / hi: ok. ar: a clitic-joined word holds more meaning, so WPM is not comparable with English. zh: `len(text.split())` gives about 1 word per sentence, a silent wrong number | `Language.word_segmentation` (`spaces` / `none`), `Language.words()` | High (adopted safe-WPM v0.1) | partly done: `load_trials_jsonl(path, language=...)` counts words with the language and raises for `zh` (default `None` = the v0.1 rule, unchanged); `prefix_outcome` and the score card: language hook |
| B2 | `src/fidetype/benchmark/safe_wpm.py:119-120` (`DEFAULT_S_PER_CHAR = 2 * 60 / 152`, `GAZE_CHARS_PER_MIN = 20`) | The correction time and the no-BCI gaze rate (`aac-gaze-v1`) in characters per minute | 152 chars/min is the Brain2Qwerty v1 typing rate (Spanish participants). 20 chars/min is one English ALS gaze user ([Cai24]). A character is not the same unit of work in zh (one Han character = several pinyin keys + a choice) or hi (one grapheme = several code points) | `Language.correction_chars_per_min`, `Language.gaze_chars_per_min`, `Language.rates_source` | High (adopted v0.1 constants) | proposal (language hook); `en` and `es` carry the current values as data |
| B3 | `src/fidetype/interact/simulated_user.py:21`, `:165`, `:268`, `:279-283`, `:294` | Same rates; reading time per word by `split()` | Same as B1, B2 | Same as B1, B2 | Medium (eWPM simulator) | proposal (language hook) |
| B4 | `src/fidetype/benchmark/registry.py:59`, `:177-190`; `src/fidetype/benchmark/scorecard.py:125`, `:141`; `src/fidetype/benchmark/scoring.py:138`, `:161` | `aac-gaze-v1 @ 152 chars/min`; WER by `split()`; gaze time `nchar * 60 / gaze_cpm` | Same as B1, B2 | Same as B1, B2 | High (benchmark scorer) | proposal (language hook) |
| B5 | `src/fidetype/eval/metrics.py:54`, `src/fidetype/eval/ewpm.py:125`, `:139`, `:207`, `src/fidetype/eval/harness.py:504` | WER and word counts by `split()` | zh: WER is not defined without a segmenter (use CER) | `Language.word_segmentation` | Medium | proposal (language hook) |
| B6 | `src/fidetype/trust/provenance.py:575-577` (`n_words`) | Audit record counts words by `split()` | zh: wrong count in the audit record (audit data only) | `Language.words()` | Low (audit only) | proposal (language hook) |
| B7 | `src/fidetype/benchmark/hallucination.py:41`, `:431`; `src/fidetype/trust/halluc_bound.py:184`, `:235`, `:471` | Fluency = `log p_LLM(text) / words`, words by `split()` | zh: one "word" per sentence makes the per-word log-prob very low, so nothing counts as fluent (the bound becomes too optimistic). Use per-character or per-token normalisation | `Language.fluency_unit` | High (hallucination protocol 0.2) | proposal (language hook) |
| B8 | `src/fidetype/trust/stream_commit.py:463`, `src/fidetype/trust/testing.py:288`, `src/fidetype/lm/beam.py:866`, `:880`, `src/fidetype/trust/dropin.py:452` (lexicon filter) | Word prefixes and lexicon checks by `split()` | zh: a prefix commit ([trust guarantee](trust-guarantee.md) section 10b) needs a segmenter | `Language.words()` | Medium | proposal (language hook) |

### 3.3 Language models, lexicons and prompts

| # | Where | Assumes | Impact | Config key | Risk | State |
|---|---|---|---|---|---|---|
| C1 | `src/fidetype/lm/ngram.py:67-83` (`_LUT` over `VOCAB`, `N_OUT = 28`) | The char n-gram LM has exactly the 28 English symbols, indexed by byte | es: `ñ` and accented letters are not bytes (UTF-8 has 2 bytes), so the LM cannot hold them. zh / ar / hi: impossible | `Language.vocab` (LM symbol table) | Medium (all MEG LM results use it) | proposal (per-language models) |
| C2 | `src/fidetype/lm/corpora.md`; `src/fidetype/benchmark/registry.py:163-171` (`tatoeba-eng`) | English Tatoeba training text | Needs a corpus per language (Tatoeba has `spa`, `cmn`, `ara`, `hin`; CC BY 2.0 FR) | `Language.lm_corpus` | Low (data choice) | proposal (per-language models) |
| C3 | `src/fidetype/lm/phoneme_words.py:200-225` (CMUdict reader) | English pronunciations (ARPAbet) | No CMUdict for other languages; needs a per-language lexicon (for es a rule-based grapheme-to-phoneme is enough) | `Language.lexicon` | Medium | proposal (per-language models) |
| C4 | `src/fidetype/adapters/b2t25.py:70`, `:85` (ARPAbet 39 + silence, `phoneme.arpabet-39-sil`) | English phoneme inventory | A T15-style decoder for another language needs another inventory (IPA subset) | manifest `output.vocab_id` | Medium | ok (a vocabulary id already names it); new inventories go with new decoders |
| C5 | `src/fidetype/lm/llm.py:33`, `:38`, `:186` | LLM prompts say "one English sentence" | The LLM rescoring is biased to English output | `Language.llm_prompt_name` (the language name in the prompt) | Medium (LLM rescoring results) | proposal (per-language models) |
| C6 | `src/fidetype/trust/grounding.py` (`GroundingCheck`, `label_fn`) | No assumption in the module: the caller gives `label_fn`. Our label functions use CMUdict (C3) | Language enters only through `label_fn` | — | — | ok |

### 3.4 Streams, manifests, trust config, spec and SDKs

| # | Where | Assumes | Impact | Config key | Risk | State |
|---|---|---|---|---|---|---|
| D1 | `src/fidetype/pretrained/__init__.py:390`, `:477` | `language="en"` written by hand in the decoder info | A model for another language would write the wrong tag | manifest `language` (BCP 47) | Low | done: the runtimes write `manifest.language` (default `en`) |
| D2 | `src/fidetype/pretrained/manifest.py:198-226` (`parse_manifest`) | No language key | A user cannot see the language of a model | manifest `language` | Low | done: optional key, checked as a BCP 47 tag; absent = `en` |
| D3 | `src/fidetype/trust/dropin.py:937-945`, `:1033-1062` (guard file) | No language key in the saved guard | A guard calibrated on English could run on Spanish text with no warning | guard `language` | Low (written only if not `en`, so English guard files stay byte-identical) | done |
| D4 | `src/fidetype/writer.py:59`, `src/fidetype/adapters/ctc_logits.py:389`, `:570` | Default `language="en"` | ok: callers can pass any tag | — | — | ok |
| D5 | `src/fidetype/adapters/b2t25.py:376` | Writes `language = "en-US"`; the pretrained runtime writes `en` | Two tags for the same data; both resolve to `en` | — | Low | ok (`fidetype.lang.get("en-US")` gives `en`) |
| D6 | `spec/nts-1.0-rc4.md:325` (meta `language`, BCP 47), `:993-996` (`TR-LANGUAGE`) | ok: the spec already asks for the language of text vocabularies | — | — | — | ok |
| D7 | `spec/nts-1.0-rc4.md:238`, `:290`; `src/fidetype/conformance/checks.py:245`; `sdk/typescript/src/checks.ts:138`; `sdk/rust/src/checks.rs:912`, `sdk/rust/src/constants.rs:62` | The only registered `vocab_id` is `char.b2q-28` | A Spanish vocabulary has no registered id, so `NTS-VOCAB-ID` cannot check it | registry entry per language (for example `char.es-37`) | High (spec registry 12.4; needs a FEP and all three SDKs) | proposal (per-language models) |
| D8 | `src/fidetype/conformance/checks.py:702-708` (`NTS-VT-CHAR`) | A `char` token is one code point | hi: a visible character (grapheme cluster, for example `क्ष`) is 3 code points. A vocabulary of graphemes fails the check. es / ar / zh: ok at code-point level | spec text (code point vs. grapheme) | High (spec rule) | proposal (per-language models) |
| D9 | `spec/nts-1.0-rc4.md:77` (white space = Python `str.isspace`) | ok: Unicode white space | — | — | — | ok |
| D10 | Text fields in the spec (`text`, `intent`, `offered`) | ok: UTF-8 strings (GEN-2). No direction mark rule | ar: a mixed right-to-left / left-to-right text has no rule for Unicode bidi marks. Display is the job of the UI | — | Low | proposal (UI) |
| D11 | `src/fidetype/demo/page.py:174`, `src/fidetype/demo/live/web/index.html:2`, `src/fidetype/benchmark/leaderboard.py:370`, `:547` | `<html lang="en">` | The page language is right (English UI). The decoded text in the page needs `lang` and `dir` attributes for ar | — | Low | proposal (UI) |

## 4. Phase 2: the per-language config (`fidetype.lang`)

### 4.1 What it is

`src/fidetype/lang.py` holds a `Language` object and a registry. A language has:

| Field | `en` (default) | `es` | `zh` (stub) |
|---|---|---|---|
| `tag` | `en` | `es` | `zh` |
| `letters` | `a`-`z` | `a`-`z` `á é í ó ú ü ñ ¿ ¡` | none (no closed set) |
| `vocab` | `streams.vocab.VOCAB` (28, same object) | blank + 35 symbols + space (37) | none |
| `vocab_id` | `char.b2q-28` | none (not registered, D7) | none |
| `normalize` | `streams.vocab.normalize_text` (same function) | lower case, keep the Spanish letters, fold other accents (`à` → `a`), other characters → space | NFKC, join white space |
| `word_segmentation` | `spaces` | `spaces` | `none` |
| `correction_chars_per_min` | 152.0 | 152.0 (provisional: copied from `en`) | none |
| `gaze_chars_per_min` | 20.0 | 20.0 (provisional: copied from `en`) | none |
| `status` | `reference` | `provisional` | `stub` |
| `lexicon` | `cmudict` | none | none |
| `g2p` | none | none | none |
| `llm_prompt_name` | English | Spanish | Mandarin Chinese |
| `letter_freq` | `lewand-en` | none | none |
| `keyboard` | `ansi-us-qwerty` | `iso-es-qwerty` (layout identifier only) | none |

`lang.get(tag).to_dict()` exposes these resource keys. The English phoneme-to-word decoder reads a caller-supplied CMUdict-format dictionary. That lookup does not supply a general grapheme-to-phoneme converter. The simulator implements the English frequencies and US key positions. Selecting Spanish in the registry supplies neither a Spanish frequency distribution nor Spanish simulator geometry. [Pronunciation reader](../src/fidetype/lm/phoneme_words.py) · [Simulator](../src/fidetype/streams/simulator.py) · [Key positions](../src/fidetype/streams/vocab.py)

For a local sentence scorer that accepts `score_prefix`, a caller can select the instruction language from the registry:

```python
from fidetype import lang
from fidetype.lm.llm import LlamaCppLLM

target = lang.get("es-419").llm_prompt_name
prefix = f"<|im_start|>user\nWrite one {target} sentence.<|im_end|>\n<|im_start|>assistant\n"
# model_path is a compatible local GGUF. This prefix configures score() only.
scorer = LlamaCppLLM(model_path, score_prefix=prefix)
```

The default score prefix and both rewrite prompts still request English. Rewriting also uses the English B2T output normalizer. A localized score instruction alone gives no evidence of Spanish rewriting or scoring accuracy. [Local scorer and rewriter](../src/fidetype/lm/llm.py)

`fidetype.lang.get(tag)` resolves a BCP 47 tag: exact match first, then the primary subtag (`en-US` → `en`, `es-419` → `es`, `zh-Hans-CN` → `zh`). An unknown tag raises `KeyError`. `fidetype.lang.register()` adds a language.

### 4.2 English stays bit-identical

The `en` entry does not copy the English rules. It calls the existing objects (`VOCAB`, `normalize_text`, `str.split`). Tests in `tests/test_lang.py` pin the current outputs:

- the 28-symbol charset and `vocab is VOCAB`;
- `normalize_text` on a committed list of hard strings (`tests/fixtures/lang/normalize_en.json`);
- safe WPM v0.1 on a committed fixture of 40 trials (`tests/fixtures/lang/safe_wpm_en.jsonl`, expected values in `safe_wpm_en.expected.json`): `value`, `ci`, `status`, `no_bci_wpm`, the minutes and the word and character counts are equal (`==`, not approximately) to the values that commit `dd4a367` gives, through both `load_trials_jsonl` and `fidetype.lang.wpm_counts`;
- the guard file of an English guard has no `language` key, and the packaged manifests load with `language == "en"`;
- the Spanish config runs end to end on synthetic CTC input: `es` normalisation and vocabulary, calibration with `language="es"`, commits with `ñ` / accents, safe WPM through `wpm_counts`, save and load of the guard file with `"language": "es"`.

### 4.3 Words per minute without spaces

`Language.words(text)` and `fidetype.lang.wpm_counts(texts, lang)` give the word and character counts that `safe_wpm()` takes as input (`n_words`, `n_chars`). For a language with `word_segmentation = "none"` (Mandarin):

- `words()` and `wpm_counts(..., on_undefined="raise")` raise `WordsNotDefinedError` with the reason;
- `wpm_counts(..., on_undefined="report")` returns `{"defined": False, "reason": ...}` and no counts.

Mandarin typically has no spaces between words. A sentence can count as one whitespace-delimited token.

#### Proposed paired character rate

`fidetype.lang.paired_character_rate` reports how many characters a user delivers in exactly completed prompts per minute. The metric ID is `paired-exact-cpm/0.1`. It is available for opt-in comparisons and awaits a decision on benchmark adoption. Published safe-WPM scores continue to use their registered word counts.

Run the BCI and the user's ordinary input method (the no-BCI reference) on the same ordered prompts in the same language. Start each timer at the first prompt and stop it when the final prompt closes. Include reading, selection, correction, waiting and time spent on skipped prompts. Record one final delivery per prompt in each condition. Use `None` for an omission. Pair by prompt identity before calling the function. If the no-BCI session is unavailable, the paired comparison is unavailable.

Both conditions use NFC Unicode text. An exact match credits one unit per Unicode scalar value in the reference, including spaces, punctuation and combining marks that remain after NFC. A wrong or missing delivery credits zero. Divide the sum of credited units by total elapsed minutes. Compare the two rates in characters per minute. For cross-language reports, divide **both rates by five** to get five-character units per minute. Use the same counting rule in every language. This conversion measures text length. It does not estimate spoken words, information content or a safety bound. Keep the metric ID, Unicode version, language tag, prompt counts, credited characters and durations in the report.

```python
from fidetype.lang import paired_character_rate

report = paired_character_rate(
    ["你好", "谢谢"], ["你好", None], ["你好", "谢谢"],
    elapsed_s=6, no_bci_elapsed_s=8, language="zh-Hans",
)
print(report["bci"]["characters_per_minute"], report["no_bci"]["characters_per_minute"])
# 20.0 30.0 on these generated prompts, or 4.0 and 6.0 five-character units/min.
```

### 4.4 Where the config is threaded now (low risk)

| Place | Change | English effect |
|---|---|---|
| `fidetype.pretrained` manifest | optional `language` key (BCP 47, must resolve in the registry); `Manifest.language` (default `en`); both runtimes write it into the stream meta | none: no packaged manifest changed, and `en` is the old hand-written value |
| `fidetype.trust` guard | `calibrate(..., language="en")`, `TrustGuard.language`, `load()` reads it; the file has the key only when it is not `en` | none: English guard files are byte-identical |
| safe-WPM inputs | `fidetype.lang.wpm_counts` computes `n_words`, `n_chars` before `safe_wpm()` | none: same `split()` and `len()` as `load_trials_jsonl` |
| `safe_wpm.load_trials_jsonl` | optional `language=`; a `zh` tag raises `WordsNotDefinedError` | none: the default `None` keeps `len(t.split())` |

## 5. Scoring units and track normalisers

A benchmark track chooses its language and its text normaliser. Use `lang:<tag>` to apply the registered language's normaliser to references, top candidates and emitted text. For example, `lang:es` keeps the distinction between `niña` and `nina`. The tag must resolve to the same profile as the track language. Existing tracks keep their registered text targets, including the SpanishBCBL `char28` target.

For profiles with word boundaries, the scorer uses the language's words for WER, eWPM, prefix credit and optional communicated information. CER and WER use the top candidate. Safe WPM and communicated information use emitted text, including explicit commit events. The track supplies the neural input rate. The language supplies the correction and fallback typing rates. The no-BCI baseline uses the language's gaze rate unless the track specifies its own.

Profiles without a word segmenter can report CER, commit counts and whole-sentence wrong commits. WER, word rates, committed-word information and the word simulator's silent-error estimate have status `not-defined` with a reason. A single complete commit can provide the emitted sentence. A word-prefix or a sequence of word chunks requires a defined word unit.

Non-English cards and tracks using `lang:<tag>` state the resolved `language`, `normalizer` and `rates_source`. A null card-level `rates_source` means the profile supplies no rate source. Historical English card formats imply the English profile. Both `fidetype benchmark safe-wpm` and `python -m fidetype.benchmark safe-wpm` accept `--language`. The benchmark `score` command takes its profile from the track.

The hallucination protocol counts fluency per word for spaced profiles and per character otherwise. [Fluency units](hallucination-benchmark.md#fluency)

## 6. Follow-ups

The internal records track these items. Details: [open issues record](../wiki/questions/open-gaps.md).

| Follow-up | What |
|---|---|
| Language hook | Language hook in safe WPM, the benchmark scorer, the eWPM simulator and the hallucination fluency unit (section 5). English bit-identical |
| WPM without spaces | Benchmark adoption of the proposed [paired character rate](#proposed-paired-character-rate) |
| Per-language models | Per-language models and registries: char LM symbol tables beyond bytes, lexicons and grapheme-to-phoneme, LLM prompts, simulator letter frequencies and layouts, registered `vocab_id`s per language and the `NTS-VT-CHAR` grapheme rule (FEP) |
| Spanish trust result | Spanish trust result on SpanishBCBL with the `es` config |

## 7. Limits

- The `es` rates (152 and 20 chars/min) are copies of the English values. No source gives a Spanish gaze-typing rate here. A Spanish no-BCI reference needs data (follow-up "Spanish trust result").
- `zh` is a stub: it exists so that a Mandarin tag fails loudly, not silently. It has no vocabulary and no normaliser beyond NFKC.
- `ar` and `hi` are not registered. Section 3 gives their impact.
