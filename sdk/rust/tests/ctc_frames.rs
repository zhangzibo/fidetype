use fidetype::json::{parse_json, Value};
use fidetype::trust_core::TrustCore;

const FIXTURE: &str = include_str!("trust_core/logits/builtin-ctc-reference.json");

fn strings(value: &Value) -> Vec<&str> {
    value.as_arr().unwrap().iter().map(|s| s.as_str().unwrap()).collect()
}

fn close(actual: f64, expected: &Value, case: &str) {
    let expected = expected.as_f64().unwrap();
    assert!((actual - expected).abs() <= 1e-12, "{case}: got {actual}, expected {expected}");
}

#[test]
fn from_frames_matches_python_decoder_and_guard() {
    let fixture = parse_json(FIXTURE).unwrap();
    let core = TrustCore::from_map(fixture.get("core").as_obj().unwrap()).unwrap();
    let vocab = strings(fixture.get("vocab"));
    let blank = fixture.get("blank_id").as_f64().unwrap() as usize;
    let cases = fixture.get("cases").as_arr().unwrap();
    assert_eq!(cases.len(), 7);
    for case in cases {
        let name = case.get("name").as_str().unwrap();
        let mut frames = Vec::new();
        for key in strings(case.get("frames")) {
            let row = fixture.get("log_prob_rows").get(key).as_arr().unwrap();
            frames.extend(row.iter().map(|x| x.as_f64().unwrap()));
        }
        let decoded = core.decode_frames(&frames, &vocab, blank).unwrap();
        let nbest = case.get("nbest").as_arr().unwrap();
        assert_eq!(decoded.len(), nbest.len(), "{name}");
        for (hyp, expected) in decoded.iter().zip(nbest) {
            assert_eq!(Some(hyp.text.as_str()), expected.get("text").as_str(), "{name}");
            close(hyp.score, expected.get("score"), name);
            close(hyp.score, expected.get("logp_acoustic"), name);
            close(0.0, expected.get("logp_lm"), name);
            let confidences = expected.get("char_confidences").as_arr().unwrap();
            assert_eq!(hyp.char_confidences.len(), confidences.len(), "{name}");
            for (&c, e) in hyp.char_confidences.iter().zip(confidences) { close(c, e, name); }
        }
        let decision = core.decide_frames(&frames, &vocab, blank).unwrap();
        let expected = case.get("expect");
        assert_eq!(Some(decision.action.name()), expected.get("action").as_str(), "{name}");
        assert_eq!(Some(decision.raw_action.name()), expected.get("raw_action").as_str(), "{name}");
        assert_eq!(decision.text.as_deref(), expected.get("text").as_str(), "{name}");
        assert_eq!(decision.choices, strings(expected.get("choices")), "{name}");
        assert_eq!(decision.n_words_committed.map(|n| n as f64), expected.get("n_words_committed").as_f64());
        assert_eq!(decision.complete, expected.get("complete").as_bool());
        assert_eq!(decision.commit_score, expected.get("commit_score").as_f64());
        close(decision.guard_risk, expected.get("guard_risk"), name);
        close(decision.p_top1, expected.get("p_top1"), name);
    }
}

fn bundle(name: &str, temperature: &str) -> TrustCore {
    TrustCore::from_json(&format!(r#"{{"schema":"fidetype.trust-core/0.1","input_kind":"logits",
        "decoder":{{"name":"{name}","frame_temperature":{temperature}}},
        "commit_gate":{{"min_chars":1,"max_guard_risk":1}}}}"#)).unwrap()
}

#[test]
fn refuses_unsupported_decoder_and_malformed_frames() {
    const BUILTIN: &str = "builtin:ctc-prefix-beam-16";
    let vocab = ["<blank>", "a"];
    let frame = [f64::NEG_INFINITY, 0.0];
    for decoder in ["custom:phoneme", "builtin:ctc-prefix-beam-64+lexicon(1 words)"] {
        assert!(bundle(decoder, "1").decide_frames(&frame, &vocab, 0).is_err());
    }
    for t in ["0", "-1", "null", "\"inf\""] {
        assert!(bundle(BUILTIN, t).decide_frames(&frame, &vocab, 0).is_err());
    }
    let core = bundle(BUILTIN, "1");
    assert!(core.decode_frames(&[], &vocab, 0).is_err());
    assert!(core.decode_frames(&[0.0], &vocab, 0).is_err());
    assert!(core.decode_frames(&[0.0, 0.0], &vocab, 0).is_err());
    for x in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY] {
        assert!(core.decode_frames(&[x, x], &vocab, 0).is_err());
    }
    assert!(core.decode_frames(&frame, &vocab, 2).is_err());
    assert!(core.decode_frames(&frame, &["a", "a"], 0).is_err());
    assert!(core.decode_frames(&frame, &["<blank>", "word"], 0).is_err());
    assert!(core.decode_frames(&vec![0.0; 15_001], &["<blank>"], 0).is_err());
    let unsupported = TrustCore::from_json(
        r#"{"schema":"fidetype.trust-core/0.1","input_kind":"nbest",
            "decoder":{"name":"builtin:ctc-prefix-beam-16","frame_temperature":1},
            "commit_gate":{"min_chars":1,"max_guard_risk":1}}"#,
    ).unwrap();
    assert!(unsupported.decide_frames(&frame, &vocab, 0).is_err());
    let decoded = core.decode_frames(&frame, &vocab, 0).unwrap();
    assert_eq!(decoded[0].text, "a");
    assert_eq!(decoded[0].char_confidences, [1.0]);
    assert!(core.decide_frames(&frame, &vocab, 0).is_ok());
}
