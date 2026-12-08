# Make a trust decision from CTC frames in Rust

Use `TrustCore::decide_frames` for a logits guard whose exported decoder name is `builtin:ctc-prefix-beam-16`. The method decodes one complete utterance on the CPU and returns the same decision type as `TrustCore::decide`. It works with `no_std` and a heap. See the [bundle export instructions](on-device-trust.md#step-1-export-the-calibrated-guard).

Supply the producer's **natural-log probabilities** before frame temperature scaling. Flatten the matrix in frame order, with one value per vocabulary token in each row. Copy the vocabulary and blank column from the saved Python guard's `input.vocab` and `input.blank_id`. The core bundle carries the decoder name and temperature. The caller supplies the column mapping. A different token order can produce different text even when the row width is correct.

```rust
use fidetype::trust_core::{CoreError, Decision, TrustCore};

fn decide_utterance(
    bundle_json: &str,
    log_probs: &[f64],
    calibrated_vocab: &[&str],
    blank_id: usize,
) -> Result<Decision, CoreError> {
    let core = TrustCore::from_json(bundle_json)?;
    core.decide_frames(log_probs, calibrated_vocab, blank_id)
}
```

The decoder applies the exported frame temperature once. It keeps 16 CTC prefixes and returns up to 10 final hypotheses. It sums blank and nonblank path probabilities and prunes character extensions below a calibrated log probability of −6. An aligned character's confidence is its peak posterior along the Viterbi path. The guard normalizes whitespace, applies its policy and uses the input row count for learned score features. To inspect the raw beam hypotheses, call `decode_frames` with the same arguments.

The frame entry point supports unique, single-character labels. A blank with a multi-character label belongs in column zero. Each row must have log-sum-exp within 0.001 of zero. Negative infinity represents zero probability. The method returns an error for empty or incomplete matrices, inputs over 15,000 frames, and beams with no surviving finite path. Alignment uses one byte per frame and alignment state for the hypothesis being aligned, plus the frame matrix and beam storage. Device memory and latency depend on utterance length.

Guards with a custom decoder, lexicon or language model require the original producer to supply hypotheses to `TrustCore::decide`. Frame parity tests cover the built-in decoder using generated inputs, including adjacent repeats, repeats separated by a blank, competing paths, ties, offers and a commit.
