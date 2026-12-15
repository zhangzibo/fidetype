//! Parity of the on-device trust core with the Python reference (`TrustGuard.decide`).
//!
//! The vectors in tests/trust_core/ come from tools/trust_core/make_vectors.py (synthetic data).
//! Each file also lists n-best inputs that the Python reference refuses (key `refused`).
//! Run with `cargo test --test trust_core -- --nocapture` to see the agreement summary.
// `!(a <= b)` is deliberate: NaN must fail a check.
#![allow(clippy::neg_cmp_op_on_partial_ord)]

use std::path::PathBuf;

use fidetype::json::{parse_json, Map, Value};
use fidetype::trust_core::{quantize_conf, quantize_score, Decision, Hypothesis, QuantHypothesis, TrustCore};

const TOL: f64 = 1e-12;

#[test]
fn disabled_guard_is_refused() {
    let bundle = include_str!("disabled-guard.json");
    let error = TrustCore::from_json(bundle).unwrap_err();
    assert!(error.to_string().contains("use_guard"));
    let core = TrustCore::from_json(&bundle.replace("false", "true")).unwrap();
    let mut item = Hypothesis::new("yes", 0.0);
    item.char_confidences = Some(&[0.0; 3]);
    let decision = core.decide(&[item], None).unwrap();
    assert_eq!(decision.guard_risk, 1.0);
    assert_ne!(decision.action.name(), "commit");
}

fn dir() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("tests").join("trust_core")
}

struct Item {
    text: String,
    score: f64,
    la: Option<f64>,
    ll: Option<f64>,
    cc: Option<Vec<f64>>,
}

struct Case {
    id: String,
    items: Vec<Item>,
    expect: Map,
}

fn items(nbest: &Value) -> Vec<Item> {
    nbest.as_arr().unwrap().iter().map(|row| {
        let row = row.as_obj().unwrap();
        Item {
            text: row.get("text").as_str().unwrap().to_string(),
            score: row.get("score").as_f64().unwrap(),
            la: row.get("logp_acoustic").as_f64(),
            ll: row.get("logp_lm").as_f64(),
            cc: row.get("char_confidences").as_arr().map(|a| a.iter().map(|x| x.as_f64().unwrap()).collect()),
        }
    }).collect()
}

fn load() -> Vec<(String, TrustCore, Vec<Case>)> {
    let mut paths: Vec<_> = std::fs::read_dir(dir()).unwrap().map(|e| e.unwrap().path()).collect();
    paths.retain(|p| p.extension().is_some_and(|x| x == "json"));
    paths.sort();
    assert!(paths.len() >= 8, "expected the golden vector files in {:?}", dir());
    paths
        .iter()
        .map(|p| {
            let v = parse_json(&std::fs::read_to_string(p).unwrap()).unwrap();
            let m = v.as_obj().unwrap();
            assert_eq!(m.get("schema").as_str(), Some("fidetype.trust-core-vectors/0.1"));
            let mut core = TrustCore::from_map(m.get("core").as_obj().unwrap()).unwrap_or_else(|e| panic!("{:?}: {}", p, e));
            // the word-cap files (`<name>-cap1.json`): the Python guard decided with max_commit_words set
            if let Some(c) = m.get("max_commit_words").as_f64() {
                core = core.with_max_commit_words(Some(c as usize)).unwrap_or_else(|e| panic!("{:?}: {}", p, e));
            }
            let cases = m
                .get("cases")
                .as_arr()
                .unwrap()
                .iter()
                .map(|c| {
                    let c = c.as_obj().unwrap();
                    let items = items(c.get("nbest"));
                    Case { id: c.get("id").as_str().unwrap().to_string(), items, expect: c.get("expect").as_obj().unwrap().clone() }
                })
                .collect();
            (m.get("name").as_str().unwrap().to_string(), core, cases)
        })
        .collect()
}

fn hyps(items: &[Item]) -> Vec<Hypothesis<'_>> {
    items
        .iter()
        .map(|i| Hypothesis { text: &i.text, score: i.score, logp_acoustic: i.la, logp_lm: i.ll, char_confidences: i.cc.as_deref() })
        .collect()
}

fn opt_f(v: &Value) -> Option<f64> {
    v.as_f64()
}

/// Compare one decision with the expected values. Returns the largest absolute float difference.
fn check(id: &str, d: &Decision, e: &Map, errs: &mut Vec<String>) -> f64 {
    let mut fail = |what: &str, got: String, want: String| errs.push(format!("{}: {} = {} (Python {})", id, what, got, want));
    if d.action.name() != e.get("action").as_str().unwrap() {
        fail("action", d.action.name().into(), e.get("action").as_str().unwrap().into());
    }
    if d.raw_action.name() != e.get("raw_action").as_str().unwrap() {
        fail("raw_action", d.raw_action.name().into(), e.get("raw_action").as_str().unwrap().into());
    }
    let want_text = e.get("text").as_str().map(|s| s.to_string());
    if d.text != want_text {
        fail("text", format!("{:?}", d.text), format!("{:?}", want_text));
    }
    let want_choices: Vec<String> = e.get("choices").as_arr().unwrap().iter().map(|x| x.as_str().unwrap().to_string()).collect();
    if d.choices != want_choices {
        fail("choices", format!("{:?}", d.choices), format!("{:?}", want_choices));
    }
    let want_nw = e.get("n_words_committed").as_f64().map(|x| x as usize);
    if d.n_words_committed != want_nw {
        fail("n_words_committed", format!("{:?}", d.n_words_committed), format!("{:?}", want_nw));
    }
    let want_complete = e.get("complete").as_bool();
    if d.complete != want_complete {
        fail("complete", format!("{:?}", d.complete), format!("{:?}", want_complete));
    }
    let mut worst: f64 = 0.0;
    for (name, got, want) in [
        ("p_top1", Some(d.p_top1), opt_f(e.get("p_top1"))),
        ("guard_risk", Some(d.guard_risk), opt_f(e.get("guard_risk"))),
        ("commit_score", d.commit_score, opt_f(e.get("commit_score"))),
    ] {
        match (got, want) {
            (None, None) => {}
            (Some(g), Some(w)) => {
                let diff = (g - w).abs();
                worst = worst.max(diff);
                if !(diff <= TOL) {
                    fail(name, format!("{:e}", g), format!("{:e}", w));
                }
            }
            _ => fail(name, format!("{:?}", got), format!("{:?}", want)),
        }
    }
    worst
}

#[test]
fn golden_vectors_match_python() {
    let mut errs = Vec::new();
    let (mut n, mut equal, mut exact, mut worst) = (0usize, 0usize, 0usize, 0f64);
    for (name, core, cases) in load() {
        assert!(!core.config_id.is_empty(), "{}: config_id", name);
        for c in &cases {
            let d = core.decide(&hyps(&c.items), None).unwrap_or_else(|e| panic!("{}: {}", c.id, e));
            let before = errs.len();
            let w = check(&c.id, &d, &c.expect, &mut errs);
            worst = worst.max(w);
            exact += usize::from(w == 0.0);
            equal += usize::from(errs.len() == before); // cases with no difference (one case can give several lines)
            n += 1;
        }
    }
    eprintln!("trust core parity: {} cases, decisions equal: {}, numbers bit-identical in {} cases, largest difference {:e}",
              n, equal, exact, worst);
    assert!(errs.is_empty(), "{} differences:\n{}", errs.len(), errs.join("\n"));
    assert!(n >= 300, "vector count dropped to {}", n);
}

#[test]
fn calibrated_logits_match_python_with_frame_count() {
    let data = include_str!("trust_core/logits/calibrated.json");
    let fixture = parse_json(data).unwrap();
    let fixture = fixture.as_obj().unwrap();
    let core = TrustCore::from_map(fixture.get("core").as_obj().unwrap()).unwrap();
    let items = items(fixture.get("nbest"));
    let hypotheses = hyps(&items);
    assert!(core.needs_n_frames());
    assert!(core.decide(&hypotheses, None).is_err());

    let mut errors = Vec::new();
    for case in fixture.get("cases").as_arr().unwrap() {
        let case = case.as_obj().unwrap();
        let frames = case.get("n_frames").as_f64().unwrap() as usize;
        let decision = core.decide(&hypotheses, Some(frames)).unwrap();
        check(&format!("{frames} frames"), &decision, case.get("expect").as_obj().unwrap(), &mut errors);
    }
    assert!(errors.is_empty(), "{}", errors.join("\n"));
}

fn same(a: &Decision, b: &Decision) -> bool {
    a.action == b.action && a.text == b.text && a.choices == b.choices
}

type QuantColumns = (Vec<String>, Vec<i32>, Vec<Option<i32>>, Vec<Option<i32>>, Vec<Option<Vec<u8>>>);

fn quant_items(items: &[Item], frac_bits: u32) -> QuantColumns {
    (
        items.iter().map(|i| i.text.clone()).collect(),
        items.iter().map(|i| quantize_score(i.score, frac_bits)).collect(),
        items.iter().map(|i| i.la.map(|x| quantize_score(x, frac_bits))).collect(),
        items.iter().map(|i| i.ll.map(|x| quantize_score(x, frac_bits))).collect(),
        items.iter().map(|i| i.cc.as_ref().map(|c| c.iter().map(|&x| quantize_conf(x)).collect())).collect(),
    )
}

fn decide_q(core: &TrustCore, items: &[Item], frac_bits: u32) -> Decision {
    let (t, s, la, ll, cc) = quant_items(items, frac_bits);
    let q: Vec<QuantHypothesis<'_>> = (0..items.len())
        .map(|i| QuantHypothesis { text: &t[i], score: s[i], logp_acoustic: la[i], logp_lm: ll[i], char_confidences: cc[i].as_deref() })
        .collect();
    core.decide_quantized(&q, frac_bits, None).unwrap()
}

/// A small deterministic generator (SplitMix64) for the random sweep.
struct Rng(u64);
impl Rng {
    fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }
    fn unif(&mut self) -> f64 {
        (self.next() >> 11) as f64 / (1u64 << 53) as f64
    }
    fn below(&mut self, n: usize) -> usize {
        (self.next() % n as u64) as usize
    }
}

const WORDS: [&str; 24] = ["the", "a", "cat", "dog", "sat", "on", "mat", "ran", "fast", "red", "blue", "big", "small", "house",
                           "tree", "car", "went", "home", "call", "me", "now", "please", "yes", "help"];

/// Random n-best lists in the style of the Python generator (not checked against Python; used for agreement rates).
fn random_items(r: &mut Rng) -> Vec<Item> {
    let truth: Vec<&str> = (0..1 + r.below(8)).map(|_| WORDS[r.below(WORDS.len())]).collect();
    let k = 1 + r.below(10);
    let scale = [0.2, 1.0, 3.0, 8.0][r.below(4)];
    let with_cc = r.unif() < 0.75;
    let with_lp = r.unif() < 0.5;
    let good = r.unif() < 0.6;
    let mut out: Vec<Item> = Vec::new();
    for j in 0..k {
        let mut w = truth.clone();
        if !(j == 0 && good) {
            for _ in 0..1 + r.below(2) {
                let p = r.below(w.len());
                w[p] = WORDS[r.below(WORDS.len())];
            }
        }
        let text = w.join(" ");
        let mu = if j == 0 && good { 0.85 } else { 0.55 };
        let cc = with_cc.then(|| (0..text.chars().count()).map(|_| (mu + 0.4 * (r.unif() - 0.5)).clamp(0.0, 1.0)).collect());
        out.push(Item {
            score: -(j as f64) * scale * (0.1 + 1.4 * r.unif()) - 2.0 * r.unif(),
            la: with_lp.then(|| -0.5 - 39.5 * r.unif()),
            ll: with_lp.then(|| -0.5 - 24.5 * r.unif()),
            text,
            cc,
        });
    }
    out
}

#[test]
fn quantised_agreement() {
    let sets = load();
    let mut lines = Vec::new();
    for frac_bits in [8u32, 4] {
        let (mut n, mut agree) = (0usize, 0usize);
        let (mut rn, mut ragree) = (0usize, 0usize);
        let mut r = Rng(20261130);
        for (_, core, cases) in &sets {
            for c in cases {
                let f = core.decide(&hyps(&c.items), None).unwrap();
                agree += usize::from(same(&f, &decide_q(core, &c.items, frac_bits)));
                n += 1;
            }
            for _ in 0..2000 {
                let items = random_items(&mut r);
                let f = core.decide(&hyps(&items), None).unwrap();
                ragree += usize::from(same(&f, &decide_q(core, &items, frac_bits)));
                rn += 1;
            }
        }
        let (a, ra) = (agree as f64 / n as f64, ragree as f64 / rn as f64);
        lines.push(format!(
            "scores i32 with {} fraction bits (step {}), confidences u8: golden {}/{} = {:.4}, random {}/{} = {:.4}",
            frac_bits, 1.0 / (1u32 << frac_bits) as f64, agree, n, a, ragree, rn, ra
        ));
        if frac_bits == 8 {
            assert!(a >= 0.97 && ra >= 0.97, "8-bit agreement dropped: {:.4} / {:.4}", a, ra);
        }
    }
    eprintln!("quantised agreement (same action, text and choices as the float path):\n  {}", lines.join("\n  "));
}

/// A JSON number, or the strings "nan", "inf", "-inf" (the form of the refused inputs).
fn num_or_str(v: &Value) -> Option<f64> {
    match v.as_str() {
        Some("nan") => Some(f64::NAN),
        Some("inf") => Some(f64::INFINITY),
        Some("-inf") => Some(f64::NEG_INFINITY),
        _ => v.as_f64(),
    }
}

#[test]
fn inputs_that_python_refuses_are_refused() {
    let mut n = 0usize;
    for p in std::fs::read_dir(dir()).unwrap().map(|e| e.unwrap().path()).filter(|p| p.extension().is_some_and(|x| x == "json")) {
        let v = parse_json(&std::fs::read_to_string(&p).unwrap()).unwrap();
        let m = v.as_obj().unwrap();
        let core = TrustCore::from_map(m.get("core").as_obj().unwrap()).unwrap();
        let refused = m.get("refused").as_arr().unwrap_or_else(|| panic!("{:?}: no refused inputs", p));
        assert!(refused.len() >= 10, "{:?}: {} refused inputs", p, refused.len());
        for r in refused {
            let r = r.as_obj().unwrap();
            assert!(r.get("python_error").as_str().is_some_and(|s| !s.is_empty()));
            let items: Vec<Item> = r
                .get("nbest")
                .as_arr()
                .unwrap()
                .iter()
                .map(|it| {
                    let it = it.as_obj().unwrap();
                    Item {
                        text: it.get("text").as_str().unwrap().to_string(),
                        score: num_or_str(it.get("score")).unwrap(),
                        la: num_or_str(it.get("logp_acoustic")),
                        ll: num_or_str(it.get("logp_lm")),
                        cc: it.get("char_confidences").as_arr().map(|a| a.iter().map(|x| num_or_str(x).unwrap()).collect()),
                    }
                })
                .collect();
            let id = r.get("id").as_str().unwrap();
            assert!(core.decide(&hyps(&items), None).is_err(), "{}: Python refuses it ({}), Rust accepted it", id,
                    r.get("python_error").as_str().unwrap());
            n += 1;
        }
    }
    assert!(n >= 80, "refused inputs: {}", n);
}

#[test]
fn bad_inputs_are_refused_like_python() {
    let (_, core, _) = load().into_iter().next().unwrap();
    let cc = [0.5, 0.5];
    for h in [
        Hypothesis { score: f64::NAN, ..Hypothesis::new("a", 0.0) },
        Hypothesis { logp_acoustic: Some(0.5), ..Hypothesis::new("a", 0.0) },
        Hypothesis { char_confidences: Some(&cc), ..Hypothesis::new("abc", 0.0) },
        Hypothesis { char_confidences: Some(&[1.5]), ..Hypothesis::new("a", 0.0) },
    ] {
        assert!(core.decide(&[h], None).is_err());
    }
}

/// The word cap (Python `TrustGuard.max_commit_words`): the capped files must hold real capped prefix
/// commits (a 1-word prefix of a longer sentence), and a cap never changes whether a decision commits.
#[test]
fn word_cap_first_word_commits() {
    let sets = load();
    let mut capped_files = 0usize;
    for (name, core, cases) in &sets {
        let Some(cap) = core.max_commit_words() else { continue };
        capped_files += 1;
        assert_eq!(cap, 1, "{}", name);
        let free = core.clone().with_max_commit_words(None).unwrap();
        let wide = core.clone().with_max_commit_words(Some(10_000)).unwrap();
        let mut partial = 0usize;
        for c in cases {
            let d = core.decide(&hyps(&c.items), None).unwrap();
            let f = free.decide(&hyps(&c.items), None).unwrap();
            assert_eq!(f, wide.decide(&hyps(&c.items), None).unwrap(), "{}: a large cap must equal no cap", c.id);
            assert_eq!(d.action, f.action, "{}: the cap changed whether it commits", c.id);
            assert_eq!(d.raw_action, f.raw_action, "{}", c.id);
            if let (Some(t), Some(ft)) = (&d.text, &f.text) {
                let first = ft.split(' ').next().unwrap();
                assert_eq!(t, first, "{}: the capped commit is not the first word", c.id);
                assert_eq!(d.n_words_committed, Some(1), "{}", c.id);
                assert_eq!(d.choices, vec![t.clone()], "{}", c.id);
                // complete only if the top-1 text has one word (then the uncapped commit was that whole word)
                let one_word = f.complete == Some(true) && !ft.contains(' ');
                assert_eq!(d.complete, Some(one_word), "{}: complete only for a 1-word sentence", c.id);
                if d.complete == Some(false) {
                    partial += 1; // a 1-word prefix of a longer sentence
                }
            }
        }
        assert!(partial >= 20, "{}: only {} capped prefix commits of a longer sentence", name, partial);
    }
    assert_eq!(capped_files, 2, "expected the two capped vector files");
}

#[test]
fn word_cap_refuses_bad_values() {
    let sets = load();
    let (_, prefix, _) = sets.iter().find(|(_, c, _)| c.commits_prefixes()).unwrap();
    let base = prefix.clone().with_max_commit_words(None).unwrap();
    assert!(base.clone().with_max_commit_words(Some(0)).is_err(), "a cap of 0 must be refused");
    assert_eq!(base.clone().with_max_commit_words(Some(1)).unwrap().max_commit_words(), Some(1));
    let (_, sentence, _) = sets.iter().find(|(_, c, _)| !c.commits_prefixes()).unwrap();
    assert!(sentence.clone().with_max_commit_words(Some(1)).is_err(), "a cap needs a prefix bundle");
    assert!(sentence.clone().with_max_commit_words(None).is_ok());
}

#[test]
fn word_cap_requires_positive_infinite_base_threshold() {
    let fixture = std::fs::read_to_string(dir().join("learned-prefix.json")).unwrap();
    let vectors = parse_json(&fixture).unwrap();
    let mut bundle = vectors.get("core").as_obj().unwrap().clone();
    bundle.get_mut("commit_score").unwrap().as_obj_mut().unwrap().insert("threshold", Value::Num(1.0, true));
    let input = [Hypothesis::new("we call you now", 0.0)];

    let capped = TrustCore::from_map(&bundle).unwrap().with_max_commit_words(Some(1)).unwrap();
    let offered = capped.decide(&input, None).unwrap();
    assert_eq!(offered.action.name(), "offer");
    assert!(offered.commit_score.unwrap() < 1.0);

    for (threshold, expected_text) in [("-inf", Some("we call you now")), ("nan", None)] {
        let policy = bundle.get_mut("policy").unwrap().as_obj_mut().unwrap();
        policy.insert("commit_p", Value::Str(threshold.into()));
        let uncapped = TrustCore::from_map(&bundle).unwrap().with_max_commit_words(None).unwrap();
        let decision = uncapped.decide(&input, None).unwrap();
        assert_eq!(decision.text.as_deref(), expected_text);
        assert_eq!(decision.commit_score, offered.commit_score);
        assert!(uncapped.with_max_commit_words(Some(1)).is_err(), "commit_p={threshold}");
    }
}

#[test]
fn word_offers_match_python() {
    let vectors = parse_json(include_str!("trust_core/words/aligned.json")).unwrap();
    for case in vectors.as_arr().unwrap() {
        let name = case.get("name").as_str().unwrap();
        let core = TrustCore::from_map(case.get("core").as_obj().unwrap()).unwrap();
        assert!(core.fixed(8).is_err(), "{name}");
        let input = items(case.get("nbest"));
        let d = core.decide(&hyps(&input), None).unwrap();
        assert_eq!(Some(d.action.name()), case.get("action").as_str(), "{name}");
        assert_eq!(Some(d.raw_action.name()), case.get("raw_action").as_str(), "{name}");
        assert_eq!(d.text.as_deref(), case.get("text").as_str(), "{name}");
        let strings = |list: &Value| -> Vec<String> {
            list.as_arr().unwrap().iter().map(|s| s.as_str().unwrap().to_owned()).collect()
        };
        assert_eq!(d.choices, strings(case.get("choices")), "{name}");
        let slots = case.get("slots").as_arr().unwrap();
        assert_eq!(d.word_choices.len(), slots.len(), "{name}");
        for (got, want) in d.word_choices.iter().zip(slots) {
            assert_eq!(got.index, want.get("index").as_f64().unwrap() as usize, "{name}");
            assert_eq!(got.word, want.get("word").as_str().unwrap(), "{name}");
            assert_eq!(got.alternatives, strings(want.get("alternatives")), "{name}");
            assert!((got.confidence - want.get("confidence").as_f64().unwrap()).abs() <= TOL, "{name}");
        }
    }
}

#[test]
fn word_cutoff_boundary_refuses_and_resolves_on_either_side() {
    let fixture = parse_json(include_str!("trust_core/words/boundary.json")).unwrap();
    let input = items(fixture.get("nbest"));
    let templates = parse_json(include_str!("trust_core/words/aligned.json")).unwrap();
    let base = templates.as_arr().unwrap()[0].get("core").as_obj().unwrap();
    for case in fixture.get("cases").as_arr().unwrap() {
        let key = case.get("key").as_str().unwrap();
        let cutoff = case.get("cutoff").as_f64().unwrap();
        for shift in [-1e-8, -f64::EPSILON, 0.0, f64::EPSILON, 1e-8] {
            let mut bundle = base.clone();
            bundle.get_mut("policy").unwrap().as_obj_mut().unwrap().insert(key, Value::Num(cutoff + shift, true));
            let core = TrustCore::from_map(&bundle).unwrap();
            let decision = core.decide(&hyps(&input), None);
            if shift.abs() <= f64::EPSILON {
                assert!(decision.unwrap_err().0.contains(key));
            } else {
                let d = decision.unwrap();
                if key == "offer_words_min_conf" && shift > 0.0 {
                    assert_eq!(d.raw_action.name(), "ABSTAIN");
                } else {
                    assert_eq!(d.raw_action.name(), "OFFER_WORDS");
                    let slots = if key == "offer_words_min_conf" { 3 } else { usize::from(shift > 0.0) };
                    assert_eq!(d.word_choices.len(), slots);
                }
                assert!(d.text.is_none());
            }
        }
    }
}
