use fidetype::json::parse_json;
use fidetype::trust_core::{fixed::{FixedCore, ONE}, quantize_conf, quantize_score, Hypothesis, QuantHypothesis, TrustCore};

#[derive(Default)]
struct Stats {
    n: usize,
    equal: usize,
    same_quant: usize,
    p_error: f64,
    risk_error: f64,
    same_quant_p_error: f64,
    same_quant_risk_error: f64,
}

impl Stats {
    fn observe(&mut self, core: &TrustCore, fixed: &FixedCore, hyps: &[Hypothesis<'_>]) {
        let bytes: Vec<Option<Vec<u8>>> = hyps.iter().map(|h| {
            h.char_confidences.map(|v| v.iter().copied().map(quantize_conf).collect())
        }).collect();
        let quant: Vec<_> = hyps.iter().zip(&bytes).map(|(h, cc)| QuantHypothesis {
            text: h.text,
            score: quantize_score(h.score, 8),
            logp_acoustic: h.logp_acoustic.map(|v| quantize_score(v, 8)),
            logp_lm: h.logp_lm.map(|v| quantize_score(v, 8)),
            char_confidences: cc.as_deref(),
        }).collect();
        let d = fixed.decide(&quant).unwrap();
        let raw = core.decide(hyps, None).unwrap();
        let rounded = core.decide_quantized(&quant, 8, None).unwrap();

        self.n += 1;
        self.equal += usize::from((d.raw_action, &d.choices) == (raw.raw_action, &raw.choices));
        self.same_quant += usize::from((d.raw_action, &d.choices) == (rounded.raw_action, &rounded.choices));
        let p = d.p_top1_q24 as f64 / ONE as f64;
        let risk = d.guard_risk_q24 as f64 / ONE as f64;
        self.p_error = self.p_error.max((raw.p_top1 - p).abs());
        self.risk_error = self.risk_error.max((raw.guard_risk - risk).abs());
        self.same_quant_p_error = self.same_quant_p_error.max((rounded.p_top1 - p).abs());
        self.same_quant_risk_error = self.same_quant_risk_error.max((rounded.guard_risk - risk).abs());
    }

    fn report(&self, label: &str) {
        eprintln!("{label}: n={} float-equal={} quantized-equal={} max-dP={:.9} max-dRisk={:.9} max-quant-dP={:.9} max-quant-dRisk={:.9}",
            self.n, self.equal, self.same_quant, self.p_error, self.risk_error,
            self.same_quant_p_error, self.same_quant_risk_error);
        assert!(self.equal * 100 >= self.n * 98);
        assert_eq!(self.same_quant, self.n);
        assert!(self.same_quant_risk_error < 0.00004);
        assert!(self.same_quant_p_error < 0.00004);
    }
}

fn check_random_lists(core: &TrustCore, fixed: &FixedCore, stats: &mut Stats) {
    let mut state = 0x74156cb7019d290du64;
    let mut next = || {
        state = state.wrapping_mul(6364136223846793005).wrapping_add(1);
        state >> 32
    };
    let words = ["a", "a b", "b", "a c", "c", "c a", "ö  β", "  ö β"];
    for _ in 0..2000 {
        let mut rows = Vec::new();
        for _ in 0..(1 + next() % 8) {
            let text = words[(next() % 8) as usize];
            let conf = if next() % 3 != 0 {
                Some((0..text.chars().count()).map(|_| next() as f64 / u32::MAX as f64).collect::<Vec<_>>())
            } else {
                None
            };
            rows.push((text, -(next() as f64 / u32::MAX as f64) * 6.0, conf));
        }
        let hyps: Vec<_> = rows.iter().map(|(text, score, conf)| Hypothesis {
            text, score: *score, logp_lm: None, logp_acoustic: None, char_confidences: conf.as_deref(),
        }).collect();
        stats.observe(core, fixed, &hyps);
    }
}

#[test]
fn golden_and_seeded_lists() {
    let mut golden = Stats::default();
    let mut random = Stats::default();
    let mut unsupported = 0;
    let dir = concat!(env!("CARGO_MANIFEST_DIR"), "/tests/trust_core");
    let mut paths: Vec<_> = std::fs::read_dir(dir).unwrap().map(|f| f.unwrap().path())
        .filter(|p| p.extension().is_some_and(|e| e == "json")).collect();
    paths.sort();
    for path in paths {
        let fixture = parse_json(&std::fs::read_to_string(path).unwrap()).unwrap();
        let map = fixture.as_obj().unwrap();
        let config = map.get("core").as_obj().unwrap();
        let core = TrustCore::from_map(config).unwrap();
        let cases = map.get("cases").as_arr().unwrap();
        if config.get("commit_score").as_obj().is_some() {
            assert!(core.fixed(8).is_err());
            unsupported += cases.len();
            continue;
        }
        let fixed = core.fixed(8).unwrap();
        for case in cases {
            let case = case.as_obj().unwrap();
            let items = case.get("nbest").as_arr().unwrap();
            let cc: Vec<Option<Vec<f64>>> = items.iter().map(|h| {
                h.as_obj().unwrap().get("char_confidences").as_arr()
                    .map(|v| v.iter().map(|x| x.as_f64().unwrap()).collect())
            }).collect();
            let hyps: Vec<_> = items.iter().zip(&cc).map(|(h, conf)| {
                let row = h.as_obj().unwrap();
                Hypothesis {
                    text: row.get("text").as_str().unwrap(),
                    score: row.get("score").as_f64().unwrap(),
                    logp_acoustic: row.get("logp_acoustic").as_f64(),
                    logp_lm: row.get("logp_lm").as_f64(),
                    char_confidences: conf.as_deref(),
                }
            }).collect();
            let expected = case.get("expect").as_obj().unwrap();
            let float = core.decide(&hyps, None).unwrap();
            assert_eq!(float.raw_action.name(), expected.get("raw_action").as_str().unwrap());
            let choices: Vec<_> = expected.get("choices").as_arr().unwrap().iter()
                .map(|v| v.as_str().unwrap()).collect();
            assert_eq!(float.choices, choices);
            golden.observe(&core, &fixed, &hyps);
        }
        check_random_lists(&core, &fixed, &mut random);
    }
    assert_eq!((golden.n, random.n, unsupported), (236, 10_000, 246));
    golden.report("golden");
    random.report("seeded");
}

#[test]
fn cutoff_ties_and_extreme_scores() {
    let core=TrustCore::from_json(r#"{"schema":"fidetype.trust-core/0.1","policy":{"commit_p":0.5},
        "commit_gate":{"min_chars":1,"min_words":0,"max_guard_risk":1.0},"use_guard":false}"#).unwrap();
    let fixed=core.fixed(8).unwrap();
    let h=|text,score|QuantHypothesis{text,score,logp_acoustic:None,logp_lm:None,char_confidences:None};
    let d=fixed.decide(&[h("one",1),h("two",1)]).unwrap();
    assert_eq!(d.p_top1_q24,ONE/2); assert_eq!(d.action.name(),"commit");
    let d=fixed.decide(&[h("one",i32::MIN),h("two",i32::MAX)]).unwrap();
    assert_eq!(d.choices,["two"]);assert_eq!(d.p_top1_q24,ONE);
    assert!(fixed.decide(&[]).is_err());assert!(core.fixed(32).is_err());
}

#[test]
fn input_rounding_and_threshold_direction() {
    let bundle = |cutoff: &str| TrustCore::from_json(&format!(
        r#"{{"schema":"fidetype.trust-core/0.1","policy":{{"commit_p":{cutoff}}},
            "commit_gate":{{"min_chars":1,"min_words":0,"max_guard_risk":1.0}}}}"#
    )).unwrap();
    let h = |text, score| QuantHypothesis {
        text, score, logp_acoustic: None, logp_lm: None, char_confidences: None,
    };
    let floats = |text, score| Hypothesis {
        text, score, logp_acoustic: None, logp_lm: None, char_confidences: None,
    };
    let core = bundle("0.5002");
    let quant = [h("one", quantize_score(0.001, 8)), h("two", 0)];
    let original = core.decide(&[floats("one", 0.001), floats("two", 0.)], None).unwrap();
    assert_eq!(original.action.name(), "commit");
    assert_eq!(core.decide_quantized(&quant, 8, None).unwrap().action.name(), "offer");
    assert_eq!(core.fixed(8).unwrap().decide(&quant).unwrap().action.name(), "offer");

    // Fixed arithmetic alone can cross a cutoff in either direction on identical score codes.
    for (gap, cutoff, float_action, fixed_action) in [
        (1, "0.5009737", "commit", "offer"),
        (4, "0.50390618", "offer", "commit"),
    ] {
        let core = bundle(cutoff);
        let inputs = [h("one", gap), h("two", 0)];
        let float = core.decide_quantized(&inputs, 8, None).unwrap();
        let fixed = core.fixed(8).unwrap().decide(&inputs).unwrap();
        assert_eq!(float.action.name(), float_action);
        assert_eq!(fixed.action.name(), fixed_action);
    }

    // Neither a tiny positive offset from one nor an unordered threshold enables commits.
    assert_eq!(bundle("1.000000001").fixed(8).unwrap().decide(&quant[..1]).unwrap().action.name(), "offer");
    assert!(bundle(r#""nan""#).fixed(8).is_err());
    let evidence = [QuantHypothesis { char_confidences: Some(&[0,0,0]), ..h("one", 0) }];
    let blocked = bundle("0.0").fixed(8).unwrap().decide(&evidence).unwrap();
    assert_eq!(blocked.guard_risk_q24, ONE);
    assert_eq!(blocked.reason, fidetype::trust_core::Reason::CommitGate);
    assert_eq!(blocked.action.name(), "offer");
}
