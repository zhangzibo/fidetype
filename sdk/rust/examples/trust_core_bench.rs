//! Latency of one trust-core decision (float and quantised input), on this machine.
//!
//! cargo run --release --example trust_core_bench [-- VECTOR_DIR [REPEATS]]
//!
//! It loads the golden vectors (default: tests/trust_core), then times each
//! decision on its own (one thread) and prints p50, p99 and the maximum.

use std::path::PathBuf;
use std::time::Instant;

use fidetype::json::{dump_json, parse_json};
use fidetype::trust_core::{quantize_conf, quantize_score, Hypothesis, QuantHypothesis, TrustCore};

struct Item {
    text: String,
    score: f64,
    la: Option<f64>,
    ll: Option<f64>,
    cc: Option<Vec<f64>>,
}

fn pct(sorted: &[f64], p: f64) -> f64 {
    let i = ((sorted.len() as f64 - 1.0) * p).round() as usize;
    sorted[i]
}

fn report(name: &str, mut t: Vec<f64>) {
    t.sort_by(|a, b| a.partial_cmp(b).unwrap());
    println!(
        "{:<10} n={:<7} p50 {:>8.2} us   p99 {:>8.2} us   max {:>8.2} us   (target < 20000 us)",
        name,
        t.len(),
        pct(&t, 0.5),
        pct(&t, 0.99),
        t[t.len() - 1]
    );
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let dir = args.get(1).map(PathBuf::from).unwrap_or_else(|| PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("tests/trust_core"));
    let reps: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(200);
    let mut sets: Vec<(TrustCore, Vec<Vec<Item>>)> = Vec::new();
    let mut paths: Vec<_> = std::fs::read_dir(&dir).expect("vector dir").map(|e| e.unwrap().path()).collect();
    paths.retain(|p| p.extension().is_some_and(|x| x == "json"));
    paths.sort();
    for p in paths {
        let v = parse_json(&std::fs::read_to_string(&p).unwrap()).unwrap();
        let m = v.as_obj().unwrap();
        let core = TrustCore::from_map(m.get("core").as_obj().unwrap()).unwrap();
        let cases = m
            .get("cases")
            .as_arr()
            .unwrap()
            .iter()
            .map(|c| {
                c.get("nbest")
                    .as_arr()
                    .unwrap()
                    .iter()
                    .map(|it| Item {
                        text: it.get("text").as_str().unwrap().to_string(),
                        score: it.get("score").as_f64().unwrap(),
                        la: it.get("logp_acoustic").as_f64(),
                        ll: it.get("logp_lm").as_f64(),
                        cc: it.get("char_confidences").as_arr().map(|a| a.iter().map(|x| x.as_f64().unwrap()).collect()),
                    })
                    .collect()
            })
            .collect();
        sets.push((core, cases));
    }
    let t0 = Instant::now();
    let mut sink = 0usize;
    let mut load = Vec::new();
    for p in std::fs::read_dir(&dir).unwrap() {
        let p = p.unwrap().path();
        if p.extension().is_some_and(|x| x == "json") {
            let v = parse_json(&std::fs::read_to_string(&p).unwrap()).unwrap();
            let bundle = dump_json(v.as_obj().unwrap().get("core")).unwrap();
            for _ in 0..reps {
                let s = Instant::now();
                let core = TrustCore::from_json(&bundle).unwrap();
                load.push(s.elapsed().as_secs_f64() * 1e6);
                sink += core.config_id.len();
            }
        }
    }
    let (mut tf, mut tq) = (Vec::new(), Vec::new());
    for _ in 0..reps {
        for (core, cases) in &sets {
            for items in cases {
                let s = Instant::now();
                let h: Vec<Hypothesis<'_>> = items
                    .iter()
                    .map(|i| Hypothesis { text: &i.text, score: i.score, logp_acoustic: i.la, logp_lm: i.ll, char_confidences: i.cc.as_deref() })
                    .collect();
                let d = core.decide(&h, None).unwrap();
                tf.push(s.elapsed().as_secs_f64() * 1e6);
                sink += d.choices.len();
                let qs: Vec<(i32, Option<Vec<u8>>)> =
                    items.iter().map(|i| (quantize_score(i.score, 8), i.cc.as_ref().map(|c| c.iter().map(|&x| quantize_conf(x)).collect()))).collect();
                let s = Instant::now();
                let q: Vec<QuantHypothesis<'_>> = items
                    .iter()
                    .zip(qs.iter())
                    .map(|(i, (sc, cc))| QuantHypothesis {
                        text: &i.text,
                        score: *sc,
                        logp_acoustic: i.la.map(|x| quantize_score(x, 8)),
                        logp_lm: i.ll.map(|x| quantize_score(x, 8)),
                        char_confidences: cc.as_deref(),
                    })
                    .collect();
                let d = core.decide_quantized(&q, 8, None).unwrap();
                tq.push(s.elapsed().as_secs_f64() * 1e6);
                sink += d.choices.len();
            }
        }
    }
    println!("trust-core decision latency, one thread, {} repeats of {} golden inputs ({} guards):", reps,
             sets.iter().map(|s| s.1.len()).sum::<usize>(), sets.len());
    report("float", tf);
    report("quantised", tq);
    report("load", load);
    println!("(load = parse one bundle and build the core)");
    println!("(total {:.1} s; checksum {})", t0.elapsed().as_secs_f64(), sink);
}
