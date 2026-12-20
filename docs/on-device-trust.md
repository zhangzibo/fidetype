# On-device trust decisions

Make the trust decision on the device itself: a wearable, a phone or a microcontroller. You calibrate the trust guard in Python one time. You export it as a small file. The Rust crate applies it to each n-best list from your decoder and returns **commit**, **offer** or **withhold**, with the same result as the Python guard.

**Status:** Development ([status levels](glossary.md#status-levels)). The decisions equal the Python guard on every test vector. The speed is measured on a desktop CPU only. A real embedded target is not measured yet ([limits](#limits)).

## When to use it

| You have | Use |
|---|---|
| A Python service next to the decoder | The Python guard (`guard.decide`, [trust quickstart](trust-quickstart.md)) |
| A decoder on a device without Python (firmware, a native app, an embedded Linux board) | This page: the Rust trust core |

The device needs only the guard's numbers. It does not need the calibration data, NumPy or an operating system.

## How it works

```
 Python (one time)                                        Device (each utterance)
 ----------------------------------------------            ----------------------------------------
 calibrate(inputs, texts, ...) -> guard.json   --export->  TrustCore::from_json(bundle)
                                  bundle.json                  decide(n-best) -> commit / offer / withhold
```

The core does the same steps as the Python guard, in the same order:

1. Normalise the texts (single spaces). Merge equal texts (keep the best score). Sort by score.
2. Calibrate: sentence posteriors and character confidences (temperature scaling).
3. Make the conformal set of sentences.
4. Compute the guard risk (characters with low evidence, agreement of the n-best words).
5. Apply the threshold policy, then the commit gate (no empty commit, no commit at guard risk 1).
6. If the guard has a learned commit score: score the whole sentence, or each word prefix, and commit the longest prefix that passes.
7. If the guard has offer gates: withhold an offer when the input shows no evidence of signal.

## Step 1: export the calibrated guard

Calibrate as in the [trust quickstart](trust-quickstart.md) and save the guard. Then export it:

```bash
python -m fidetype.trust.core_export my-guard.json -o my-guard.core.json
```

In Python:

```python
from fidetype.trust.core_export import export_core

export_core(guard, "my-guard.core.json")   # a TrustGuard, or the path of a saved guard
```

The bundle is a JSON object with the schema `fidetype.trust-core/0.1`. It holds no signal, no text and no personal data. It holds the guard's `config_id` and `guard_id`, so a device log can name the exact calibrated guard.

| Key | Content |
|---|---|
| `schema` | `"fidetype.trust-core/0.1"` |
| `config_id`, `guard_id` | Content ids of the calibrated configuration (cite them in your decision log) |
| `input_kind` | `"nbest"`, or `"logits"` (see [limits](#limits)) |
| `sentence_temperature`, `char_temperature` | Calibration temperatures |
| `conformal` | `q` (threshold), `score` (`lac` or `aps`), `mode` (`conditional` or `marginal`) |
| `guard` | Guard settings: `low_conf_threshold`, `consistency_k`, `w_evidence`, `w_consistency`, `combine` |
| `use_guard`, `policy` | Policy thresholds: `commit_p`, `commit_max_risk`, `commit_max_set`, `offer_max_k`, `abstain_risk`, `final_fallback` |
| `commit_gate` | `min_chars`, `min_words`, `max_guard_risk`. Required: `min_chars` at least 1 and `max_guard_risk` in (0, 1] |
| `commit_score` | The learned commit score (or `null`): `unit` (`sentence` or `prefix`), feature names, weights, clip range, certified `threshold` |
| `offer_gates` | A list of `{feature, threshold}` |

Numbers that are not finite are strings: `"inf"`, `"-inf"`, `"nan"`.

The Rust loader is strict, so a device never applies a newer or damaged bundle in a different way. It refuses:

- an unknown schema;
- an unknown key at any level (also inside `conformal`, `guard`, `policy`, `commit_gate`, `commit_score`, `decoder` and each offer gate);
- a value of the wrong type (for example `"use_guard": "false"`, a string, where only the boolean `true` is valid);
- a bundle without a `commit_gate`, or with a gate that allows a blank commit (`min_chars` 0) or has no `max_guard_risk`. Every Python guard has this gate, so the core never commits a blank text and never commits at guard risk 1 with this gate. The exporter requires the same gate.

## Step 2: decide on the device

Add the crate (`fidetype = { version = "0.2", default-features = false }` for firmware; see the [Rust SDK](../sdk/rust/README.md)):

```rust
use fidetype::trust_core::{Action, Hypothesis, TrustCore};

let core = TrustCore::from_json(BUNDLE_TEXT)?;            // load one time
let conf = [0.97, 0.91, 0.88, 0.95, 0.90, 0.30, 0.93, 0.96, 0.92, 0.89, 0.94];
let nbest = [
    Hypothesis { char_confidences: Some(&conf), ..Hypothesis::new("hello world", -1.2) },
    Hypothesis::new("hello word", -3.4),
];
let d = core.decide(&nbest, None)?;
match d.action {
    Action::Commit => type_text(d.text.as_deref().unwrap()),   // the whole text, or its first n_words_committed words
    Action::Offer => show_choices(&d.choices),
    Action::Withhold => {}
}
log(&core.guard_id, d.raw_action.name(), d.p_top1, d.guard_risk);
```

`n_frames` is the number of input frames of the utterance. Give `None` for an n-best guard. A **logits guard with a learned commit score** needs it: the score uses frames per character. Without it the score would differ from the Python guard, so `decide` returns an error (`core.needs_n_frames()` tells you if the bundle needs it). An n-best guard with a learned score refuses a frame count for the same reason.

Each `Hypothesis` has the text, the decoder score (log domain, higher is better) and, if your decoder gives them, `logp_acoustic`, `logp_lm` (both `<= 0`) and one acoustic confidence per character. The core refuses the inputs that the Python guard refuses: an empty list, a score that is not finite, a confidence outside [0, 1], or a confidence list with the wrong length.

The `Decision` holds `action`, `raw_action` (the NTS action), `text`, `choices`, `p_top1`, `guard_risk`, `commit_score`, `n_words_committed`, `complete` (false for a prefix commit) and `reason` (the rule that decided).

### Quantised input

A small device can keep the decoder output in fixed point: scores as `i32` with a number of fraction bits, character confidences as `u8` (`c = q / 255`). Use `QuantHypothesis` and `decide_quantized`. Only the input is rounded; the decision math is the same.

Agreement with the float input (the same action, text and choices), measured on the test vectors and on 20,000 random n-best lists:

| Score format | Test vectors (482) | Random lists (20,000) |
|---|---|---|
| `i32`, 8 fraction bits (step 1/256), `u8` confidences | 99.79 % (481) | 99.88 % (19,976) |
| `i32`, 4 fraction bits (step 1/16), `u8` confidences | 98.76 % (476) | 98.35 % (19,670) |

The differences come from inputs near a threshold: a rounded score or confidence moves to the other side.

## Same result as Python

The test vectors are synthetic n-best lists (random word lists, no recordings, no personal data). For each list, the file holds the decision of the Python guard. They cover 10 guards. Two use `calibrate` (one with offer gates). Eight are built by hand to reach each rule (APS and marginal conformal sets, prefix word caps, no conformal set, learned sentence score, learned prefix score with calibrated characters).

| Check | Result |
|---|---|
| Action, raw action, text, choices, word count, `complete` | Equal in 482 of 482 cases |
| `p_top1`, `guard_risk`, `commit_score` | Largest difference 2.8e-16; bit-identical in 367 of 482 cases |
| Documented tolerance | Decisions equal; numbers within 1e-12 absolute |

Five additional cases use a saved logits guard calibrated on held-out speech-decoder output. Its learned commit score uses the number of frames per character. With the same two generated hypotheses, both Python and Rust commit at 8, 32 and 80 frames and offer a choice at 120 and 200 frames. The comparison starts at the decoder's n-best output. It checks the exported guard and its decision, including the learned score.

Why the numbers can differ in the last bits: the Rust core takes `exp` and `log` from `libm` (the same on every platform), and NumPy uses the C library and, for dot products, BLAS with another summation order. Sums follow the NumPy and Python order (pairwise sums, compensated sums) to keep the differences this small.

Regenerate or check the vectors:

```bash
python tools/trust_core/make_vectors.py           # write sdk/rust/tests/trust_core/*.json
python tools/trust_core/make_vectors.py --check   # compare with the Python guard (CI does this)
cd sdk/rust && cargo test --test trust_core -- --nocapture
```

## Speed

One decision, one thread, on a desktop CPU (AMD Ryzen 7 9800X3D, Windows 11, release build), 200 repeats of the original 368 test inputs:

| Path | p50 | p99 | Maximum | Target |
|---|---|---|---|---|
| Float input | 4.2 µs | 25 µs | 0.14 ms | < 20 ms |
| Quantised input | 3.3 µs | 21 µs | 0.12 ms | < 20 ms |
| Load a bundle | 2.8 µs | 6 µs | 11 µs | |

Run it on your machine: `cd sdk/rust && cargo run --release --example trust_core_bench`.

## Limits

- **Embedded speed is not measured.** CI builds the core for a Cortex-M4F/M7 target (`thumbv7em-none-eabihf`), but no test runs it on a microcontroller. The core computes in `f64`. A Cortex-M4F has a single-precision FPU only, so `f64` runs in software there and is much slower than on a desktop. Measure on your target before you rely on the time limit.
- **N-best input only.** The core does not decode frames. A guard calibrated on logits can be exported, but your decoder on the device must give the same n-best list as the guard's decoder, with the frame temperature applied before decoding (bundle key `decoder`). If the guard has a learned commit score, also give `n_frames`.
- **Disabled guards.** Python `trust.load` checks `config.use_guard` in saved guards. For a standalone frozen configuration, `FrozenTrustConfig.from_dict`, `FrozenTrustConfig.load` and `StreamingTrustLayer.from_file` check `use_guard` at the root. The Python exporter and Rust bundle loader also require the guard to be enabled. An omitted flag defaults to `true`. Explicit `false` and non-boolean values cause an error. If an old guard disabled this check, recalibrate with the guard enabled before deployment.
- **Word offers.** A float bundle with `policy.offer_words` aligns the final hypotheses to the top sentence and pools their calibrated probability at each word. On `RawAction::OfferWords`, display `choices[0]` with its editable `word_choices`. Each highlighted slot gives its word index, word, ordered alternatives and confidence. An empty alternative deletes that word. The user must confirm the offer. Type only on `Action::Commit`. Earlier readers refuse bundles that enable word offers. The fixed-point integer engine refuses them at preparation because it has no word-alignment or slot-posterior stage.
- **Numerical limits of word offers.** NumPy and the device math library can put the same calibrated word mass on opposite sides of a cutoff. For multiple hypotheses the float engine returns a decision error when the slot confidence or sentence mean is within `64 × f64::EPSILON × (1 + max(abs(score / temperature)) + hypothesis_count + word_count)` of a positive cutoff. It also refuses competing retained alternatives within that distance if different lists of decoder scores contributed their mass. Identically scored contributions keep the alphabetical tiebreak. This is an exclusion band for portability. Neither implementation rounds the frozen threshold. On an error, type nothing and report the decision as unavailable. A single hypothesis with finite posteriors can still use exact unit-mass equality.
- **Grounding and offer gates.** The core applies the final n-best offer features `p_top1`, `safety`, `margin` and `conf_mean`, including negated gates. The exporter refuses the calibrated commit grounding gate, which needs its fitted grounding model and the frames. Frame-dependent offer gates need calibrated frame statistics, and the language-model gates need the original character model or forward/reversed beam readout. The built-in frame decoder does not supply those feature values to the decision policy.
- **Prefix scores and retries.** Learned sentence and final word-prefix scores use their exported coefficients. External prefix scores require the original scoring function and its inputs. Streaming prefix scores require partial hypotheses and their state. The exporter refuses both. Export supports one final decision per item. Repeated attempts need a session attempt counter and feedback or retry handling. The low-level ASK action alone supplies neither.
- The core needs `alloc` (a heap) for the texts and lists.

## Related pages

- [Make a trust decision from CTC frames in Rust](ctc-frame-decisions.md): `TrustCore::decide_frames` for a logits guard.
- [Fixed-point sentence decisions in Rust](fixed-point-trust.md): an integer engine for a sentence-threshold bundle.
