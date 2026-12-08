//! Run on a Raspberry Pi with cargo run --release --example fixed_trust_bench.
use std::hint::black_box;
use std::time::Instant;
use fidetype::trust_core::{QuantHypothesis, TrustCore};

fn main() {
    let core = TrustCore::from_json(r#"{"schema":"fidetype.trust-core/0.1","commit_gate":{
        "min_chars":1,"min_words":1,"max_guard_risk":0.99},"policy":{"commit_p":0.8}}"#).unwrap();
    let fixed = core.fixed(8).unwrap();
    let words = ["call home","call me","go home","go now","please call","please go","hello","help"];
    let hyps: Vec<_> = words.iter().enumerate().map(|(i, &text)| QuantHypothesis {
        text, score: -(i as i32) * 128, logp_acoustic: None, logp_lm: None, char_confidences: None,
    }).collect();
    for _ in 0..1000 {
        black_box(fixed.decide(black_box(&hyps)).unwrap());
    }
    let mut times = Vec::with_capacity(10000);
    for _ in 0..10000 {
        let start = Instant::now();
        let out = fixed.decide(black_box(&hyps)).unwrap();
        times.push(start.elapsed().as_nanos());
        black_box(out);
    }
    times.sort_unstable();
    println!("{} {}: 8 candidates, 10000 decisions; p50={} ns p99={} ns", std::env::consts::ARCH,
             std::env::consts::OS, times[4999], times[9899]);
}
