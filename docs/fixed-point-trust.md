# Fixed-point sentence decisions in Rust

Prepare one integer engine for a sentence-threshold bundle. Pass it the same score codes and confidence bytes that the Rust quantized-input API accepts. A score code of 256 represents 1.0 when the fraction width is 8. A confidence byte of 255 represents 1.0.

```rust
use fidetype::trust_core::{CoreError, QuantHypothesis, TrustCore};

fn decide(bundle: &str, items: &[QuantHypothesis<'_>]) -> Result<(), CoreError> {
    let engine = TrustCore::from_json(bundle)?.fixed(8)?;
    let decision = engine.decide(items)?;
    println!("{} {:?}", decision.action.name(), decision.choices);
    Ok(())
}
```

Reuse the prepared engine across lists. Preparation uses floating point to convert thresholds, build an exponential lookup table and classify the 256 possible confidence values. Each decision then uses integer arithmetic for posterior estimates, evidence, word-edit consistency, conformal set membership and offer gates. The result gives the action, reason, displayed choices, top probability and guard risk. Divide either numeric result by 16,777,216 to read its value on the 0–1 scale.

The engine supports LAC and APS conformal sets, sentence commits, minimum word and character counts, the guard risk limit, and offers gated on probability, safety, score margin or mean confidence. Learned sentence and learned prefix scores require the float engine. The score fraction width may range from 0 through 16. Sentence temperature must lie in [1/64, 64], character temperature must be positive and finite, and guard weights must lie in [0, 1]. Each list may contain 1 through 4,096 candidates with up to 1 MiB of UTF-8 per candidate. The engine requires an allocator. Its exponential table uses about 12 KiB.

## Agreement and error

The test compares both raw action and displayed choices. It checks all 236 golden lists from the five supported bundles against their Python reference decisions. Five bundles with learned scores account for another 246 lists and return an error at preparation. The generated test applies the same 2,000 seeded lists to each supported bundle, with 1–8 candidates, repeated texts and optional confidence evidence. All results below use eight fractional score bits.

| Lists | Float comparison input | Equal decisions | Largest absolute probability error | Largest absolute risk error |
|---|---|---:|---:|---:|
| Golden | Original values | 235 / 236 | 0.000719 | 0.052632 |
| Golden | Same quantized values | 236 / 236 | 0.00000765 | 0.00000638 |
| Generated | Original values | 9,988 / 10,000 | 0.001211 | 0.503572 |
| Generated | Same quantized values | 10,000 / 10,000 | 0.00000766 | 0.00000766 |

Small changes to input scores can change which candidate leads. Confidence bytes near a guard cutoff can also change how many characters count as low confidence. Fixed arithmetic alone can change a decision on identical input codes. For two candidates with a one-code score gap at temperature 1, the float posterior is 0.50097656 and the fixed estimate is 0.50097084. At a cutoff of 0.5009737 the float engine commits and the fixed engine offers. A four-code gap at cutoff 0.50390618 reverses the two actions. Applications that rely on a calibrated cutoff need to evaluate the deployed arithmetic on their intended inputs.

## Running the benchmark

From a repository checkout on a Raspberry Pi with Rust, run the example locally. It uses eight generated candidates, 1,000 warm-up calls and 10,000 timed decisions. The clock covers the decision call and construction of its result. Configuration, input preparation and result disposal fall outside the measured interval.

```sh
cargo run --release --locked --offline --manifest-path sdk/rust/Cargo.toml --example fixed_trust_bench
```

On a Windows x86-64 desktop with an AMD Ryzen 7 9800X3D, the median was 1.0 µs and the 99th percentile was 1.9 µs. Embedded latency still needs a run on a physical board. The Cortex-M4F target can build the library with `--no-default-features --target thumbv7em-none-eabihf --lib`.
