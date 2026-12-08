//! Call the extern "C" functions the way a C program does, and compare with the Rust SDK.

use std::ffi::{c_char, CStr, CString};
use std::path::PathBuf;
use std::ptr;

use fidetype::json::{dump_json, parse_json, Map, Value};
use fidetype::trust_core::{Hypothesis, TrustCore};
use fidetype_c::*;

fn rust_dir() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("..").join("rust")
}

fn repo_dir() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("..").join("..")
}

fn c_str(p: *const c_char) -> Option<String> {
    if p.is_null() {
        None
    } else {
        Some(unsafe { CStr::from_ptr(p) }.to_str().unwrap().to_string())
    }
}

fn c_list(p: *mut *mut c_char, n: usize) -> Vec<String> {
    if p.is_null() {
        assert_eq!(n, 0);
        return Vec::new();
    }
    unsafe { std::slice::from_raw_parts(p, n) }.iter().map(|&s| c_str(s).unwrap()).collect()
}

fn last_error() -> String {
    c_str(ft_last_error()).unwrap_or_default()
}

/// A number, or the strings "nan", "inf", "-inf" of the vector files.
fn num(v: &Value) -> Option<f64> {
    match v.as_str() {
        Some("nan") => Some(f64::NAN),
        Some("inf") => Some(f64::INFINITY),
        Some("-inf") => Some(f64::NEG_INFINITY),
        _ => v.as_f64(),
    }
}

/// Owned C inputs for one n-best list.
struct Inputs {
    _texts: Vec<CString>,
    _cc: Vec<Option<Vec<f64>>>,
    hyps: Vec<FtHypothesis>,
}

fn inputs(nbest: &[Value]) -> Inputs {
    let texts: Vec<CString> = nbest.iter().map(|it| CString::new(it.as_obj().unwrap().get("text").as_str().unwrap()).unwrap()).collect();
    let cc: Vec<Option<Vec<f64>>> = nbest
        .iter()
        .map(|it| it.as_obj().unwrap().get("char_confidences").as_arr().map(|a| a.iter().map(|x| num(x).unwrap()).collect()))
        .collect();
    let hyps = nbest
        .iter()
        .enumerate()
        .map(|(i, it)| {
            let m = it.as_obj().unwrap();
            let la = num(m.get("logp_acoustic"));
            let ll = num(m.get("logp_lm"));
            FtHypothesis {
                text: texts[i].as_ptr(),
                score: num(m.get("score")).unwrap(),
                has_logp_acoustic: u8::from(la.is_some()),
                logp_acoustic: la.unwrap_or(0.0),
                has_logp_lm: u8::from(ll.is_some()),
                logp_lm: ll.unwrap_or(0.0),
                char_confidences: cc[i].as_ref().map_or(ptr::null(), |v| v.as_ptr()),
                n_char_confidences: cc[i].as_ref().map_or(0, |v| v.len()),
            }
        })
        .collect();
    Inputs { _texts: texts, _cc: cc, hyps }
}

/// The same n-best list as Rust SDK input.
fn rust_hyps(inp: &Inputs) -> Vec<Hypothesis<'_>> {
    inp.hyps
        .iter()
        .map(|h| Hypothesis {
            text: unsafe { CStr::from_ptr(h.text) }.to_str().unwrap(),
            score: h.score,
            logp_acoustic: (h.has_logp_acoustic != 0).then_some(h.logp_acoustic),
            logp_lm: (h.has_logp_lm != 0).then_some(h.logp_lm),
            char_confidences: (!h.char_confidences.is_null())
                .then(|| unsafe { std::slice::from_raw_parts(h.char_confidences, h.n_char_confidences) }),
        })
        .collect()
}

fn action_name(a: FtAction) -> &'static str {
    match a {
        FtAction::Commit => "commit",
        FtAction::Offer => "offer",
        FtAction::Withhold => "withhold",
    }
}

fn raw_name(a: FtRawAction) -> &'static str {
    match a {
        FtRawAction::Commit => "COMMIT",
        FtRawAction::Offer => "OFFER",
        FtRawAction::Ask => "ASK",
        FtRawAction::Abstain => "ABSTAIN",
        FtRawAction::OfferWords => "OFFER_WORDS",
    }
}

fn new_core(m: &Map) -> *mut FtTrustCore {
    let json = CString::new(dump_json(m.get("core")).unwrap()).unwrap();
    let mut core: *mut FtTrustCore = ptr::null_mut();
    let st = unsafe { ft_trust_core_new(json.as_ptr(), &mut core) };
    assert_eq!(st, FtStatus::Ok, "{}", last_error());
    assert!(!core.is_null());
    core
}

#[test]
fn version_matches_the_sdk() {
    assert_eq!(c_str(ft_version()).unwrap(), fidetype::SDK_VERSION);
}

#[test]
fn trust_core_golden_vectors_through_c() {
    let dir = rust_dir().join("tests").join("trust_core");
    let mut paths: Vec<_> = std::fs::read_dir(&dir).unwrap().map(|e| e.unwrap().path()).collect();
    paths.retain(|p| p.extension().is_some_and(|x| x == "json"));
    paths.sort();
    assert!(paths.len() >= 8, "expected the golden vector files in {:?}", dir);
    let (mut n, mut refused) = (0usize, 0usize);
    for p in &paths {
        let v = parse_json(&std::fs::read_to_string(p).unwrap()).unwrap();
        let m = v.as_obj().unwrap();
        // the word-cap files (`*-cap1.json`) need TrustCore::with_max_commit_words; the C API has no cap yet
        if m.get("max_commit_words").as_f64().is_some() {
            continue;
        }
        let core = new_core(m);
        let rust_core = TrustCore::from_map(m.get("core").as_obj().unwrap()).unwrap();
        assert!(!unsafe { ft_trust_core_needs_n_frames(core) }, "{:?}: an n-best bundle", p);
        for c in m.get("cases").as_arr().unwrap() {
            let c = c.as_obj().unwrap();
            let id = c.get("id").as_str().unwrap();
            let e = c.get("expect").as_obj().unwrap();
            let inp = inputs(c.get("nbest").as_arr().unwrap());
            let mut d = unsafe { std::mem::zeroed::<FtDecision>() };
            let st = unsafe { ft_trust_core_decide(core, inp.hyps.as_ptr(), inp.hyps.len(), -1, &mut d) };
            assert_eq!(st, FtStatus::Ok, "{}: {}", id, last_error());
            assert_eq!(action_name(d.action), e.get("action").as_str().unwrap(), "{}", id);
            assert_eq!(raw_name(d.raw_action), e.get("raw_action").as_str().unwrap(), "{}", id);
            assert_eq!(c_str(d.text), e.get("text").as_str().map(String::from), "{}", id);
            let want: Vec<String> = e.get("choices").as_arr().unwrap().iter().map(|x| x.as_str().unwrap().to_string()).collect();
            assert_eq!(c_list(d.choices, d.n_choices), want, "{}", id);
            assert!((d.p_top1 - e.get("p_top1").as_f64().unwrap()).abs() <= 1e-12, "{}: p_top1", id);
            assert!((d.guard_risk - e.get("guard_risk").as_f64().unwrap()).abs() <= 1e-12, "{}: guard_risk", id);
            assert_eq!(d.has_commit_score, e.get("commit_score").as_f64().is_some(), "{}", id);
            if let Some(w) = e.get("commit_score").as_f64() {
                assert!((d.commit_score - w).abs() <= 1e-12, "{}: commit_score", id);
            }
            let want_nw = e.get("n_words_committed").as_f64().map(|x| x as usize);
            assert_eq!(d.has_n_words_committed.then_some(d.n_words_committed), want_nw, "{}", id);
            assert_eq!(d.has_complete.then_some(d.complete), e.get("complete").as_bool(), "{}", id);
            // The reason is not in the vectors: compare it (and every field) with the Rust SDK.
            let rd = rust_core.decide(&rust_hyps(&inp), None).unwrap();
            assert_eq!(format!("{:?}", d.reason), format!("{:?}", rd.reason), "{}: reason", id);
            assert_eq!(d.p_top1.to_bits(), rd.p_top1.to_bits(), "{}", id);
            assert_eq!(d.guard_risk.to_bits(), rd.guard_risk.to_bits(), "{}", id);
            assert_eq!(d.has_commit_score.then_some(d.commit_score.to_bits()), rd.commit_score.map(f64::to_bits), "{}", id);
            assert_eq!(d.has_n_words_committed.then_some(d.n_words_committed), rd.n_words_committed, "{}", id);
            // An n-best bundle without a learned score ignores n_frames; with one, n_frames is refused.
            let mut d2 = unsafe { std::mem::zeroed::<FtDecision>() };
            let st2 = unsafe { ft_trust_core_decide(core, inp.hyps.as_ptr(), inp.hyps.len(), 40, &mut d2) };
            if m.get("core").as_obj().unwrap().get("commit_score").as_obj().is_some() {
                assert_eq!(st2, FtStatus::Invalid, "{}: n_frames on an n-best bundle with a learned score", id);
            } else {
                assert_eq!(st2, FtStatus::Ok, "{}: {}", id, last_error());
                assert_eq!((d2.action, d2.reason), (d.action, d.reason), "{}: n_frames changed the decision", id);
                assert_eq!(c_list(d2.choices, d2.n_choices), c_list(d.choices, d.n_choices), "{}", id);
            }
            unsafe { ft_decision_free(&mut d2) };
            unsafe { ft_decision_free(&mut d) };
            assert!(d.text.is_null() && d.choices.is_null() && d.n_choices == 0);
            unsafe { ft_decision_free(&mut d) }; // twice is safe
            n += 1;
        }
        // The inputs the Python reference refuses give FT_STATUS_INVALID and a message.
        for c in m.get("refused").as_arr().map(|a| a.as_slice()).unwrap_or(&[]) {
            let c = c.as_obj().unwrap();
            let inp = inputs(c.get("nbest").as_arr().unwrap());
            let mut d = unsafe { std::mem::zeroed::<FtDecision>() };
            let st = unsafe { ft_trust_core_decide(core, inp.hyps.as_ptr(), inp.hyps.len(), -1, &mut d) };
            assert_eq!(st, FtStatus::Invalid, "{}", c.get("id").as_str().unwrap());
            assert!(!last_error().is_empty());
            assert!(d.text.is_null() && d.choices.is_null());
            refused += 1;
        }
        unsafe { ft_trust_core_free(core) };
    }
    eprintln!("C API trust core: {} cases equal to the vectors, {} refused inputs refused", n, refused);
    assert!(n >= 300, "vector count dropped to {}", n);
}

#[test]
fn null_and_bad_arguments_are_errors_not_crashes() {
    unsafe {
        let mut core: *mut FtTrustCore = ptr::null_mut();
        assert_eq!(ft_trust_core_new(ptr::null(), &mut core), FtStatus::NullPointer);
        assert!(core.is_null());
        assert!(last_error().contains("json"));
        let bad = CString::new("{not json").unwrap();
        assert_eq!(ft_trust_core_new(bad.as_ptr(), &mut core), FtStatus::Invalid);
        assert!(core.is_null());
        let not_utf8 = [0xffu8, 0xfe, 0];
        assert_eq!(ft_trust_core_new(not_utf8.as_ptr() as *const c_char, &mut core), FtStatus::InvalidUtf8);
        assert_eq!(ft_trust_core_new(bad.as_ptr(), ptr::null_mut()), FtStatus::NullPointer);
        let mut d = std::mem::zeroed::<FtDecision>();
        assert_eq!(ft_trust_core_decide(ptr::null(), ptr::null(), 0, -1, &mut d), FtStatus::NullPointer);
        ft_decision_free(ptr::null_mut());
        ft_trust_core_free(ptr::null_mut());
        ft_tracker_free(ptr::null_mut());
        ft_validator_free(ptr::null_mut());
        ft_handled_decision_free(ptr::null_mut());
        let mut t: *mut FtTracker = ptr::null_mut();
        assert_eq!(ft_tracker_new(&mut t), FtStatus::Ok);
        let mut h = std::mem::zeroed::<FtHandledDecision>();
        assert_eq!(ft_tracker_push(t, ptr::null(), &mut h), FtStatus::NullPointer);
        assert_eq!(ft_tracker_push(ptr::null_mut(), bad.as_ptr(), &mut h), FtStatus::NullPointer);
        ft_tracker_free(t);
        let mut n = 7usize;
        assert!(ft_validator_last_row(ptr::null(), &mut n).is_null());
        assert_eq!(n, 0);
    }
}

#[test]
fn tracker_commit_offer_abstain() {
    unsafe {
        let mut t: *mut FtTracker = ptr::null_mut();
        assert_eq!(ft_tracker_new(&mut t), FtStatus::Ok);
        let lines = [
            r#"{"type":"trust_decision","seq":0,"utterance":0,"is_final":true,"action":"COMMIT","p_top1":0.9,"score_semantics":"calibrated_prob","shown":["hello"]}"#,
            r#"{"type":"trust_decision","seq":1,"utterance":1,"is_final":true,"action":"OFFER","p_top1":0.4,"score_semantics":"calibrated_prob","shown":["yes","no"]}"#,
            r#"{"type":"trust_decision","seq":2,"utterance":2,"is_final":true,"action":"ABSTAIN","p_top1":0.1,"score_semantics":"calibrated_prob","shown":[]}"#,
            r#"{"type":"trust_decision","seq":3,"utterance":3,"is_final":false,"action":"COMMIT","p_top1":0.9,"score_semantics":"calibrated_prob","shown":["maybe"]}"#,
            r#"[1, 2]"#,
        ];
        // The Rust SDK gives the reference result for each line.
        let mut reference = fidetype::DecisionTracker::new();
        let mut kinds = Vec::new();
        for line in lines {
            let want = reference.push_text(line);
            let c = CString::new(line).unwrap();
            let mut h = std::mem::zeroed::<FtHandledDecision>();
            assert_eq!(ft_tracker_push(t, c.as_ptr(), &mut h), FtStatus::Ok, "{}", last_error());
            assert_eq!(h.forward, want.forward, "{}", line);
            assert_eq!(c_str(h.committed), want.committed, "{}", line);
            assert_eq!(c_str(h.profile).unwrap(), want.profile, "{}", line);
            assert_eq!(c_list(h.offered, h.n_offered), want.offered, "{}", line);
            assert_eq!(c_list(h.errors, h.n_errors), want.errors, "{}", line);
            assert_eq!(c_list(h.warnings, h.n_warnings), want.warnings, "{}", line);
            kinds.push(h.kind);
            ft_handled_decision_free(&mut h);
            ft_handled_decision_free(&mut h);
        }
        assert_eq!(
            kinds,
            [FtDecisionKind::Commit, FtDecisionKind::Offer, FtDecisionKind::Abstain, FtDecisionKind::Preview, FtDecisionKind::Invalid]
        );
        ft_tracker_free(t);
    }
}

#[test]
fn validator_reads_a_conformance_stream() {
    let path = repo_dir().join("spec").join("conformance").join("v0.1").join("v02-char-valid.jsonl");
    let text = std::fs::read_to_string(&path).unwrap();
    unsafe {
        let mut v: *mut FtValidator = ptr::null_mut();
        assert_eq!(ft_validator_new(&mut v), FtStatus::Ok);
        let mut reference = fidetype::StreamValidator::new();
        let (mut frames, mut vocab) = (0usize, 0usize);
        for line in text.lines().filter(|l| !l.trim().is_empty()) {
            let want = reference.push_text(line).unwrap();
            let c = CString::new(line).unwrap();
            let mut ev = std::mem::zeroed::<FtStreamEvent>();
            assert_eq!(ft_validator_push(v, c.as_ptr(), &mut ev), FtStatus::Ok, "{}", last_error());
            match want {
                fidetype::PushResult::Header { vocab_size } => {
                    assert_eq!(ev.kind, FtEventKind::Header);
                    assert_eq!(ev.vocab_size, vocab_size);
                    vocab = vocab_size;
                }
                fidetype::PushResult::Frame { t, row } => {
                    assert_eq!(ev.kind, FtEventKind::Frame);
                    assert_eq!(ev.t, t);
                    assert_eq!(ev.n_row, vocab);
                    let mut n = 0usize;
                    let p = ft_validator_last_row(v, &mut n);
                    assert_eq!(std::slice::from_raw_parts(p, n), row.as_slice());
                    frames += 1;
                }
                other => assert_eq!(format!("{:?}", ev.kind).to_lowercase().replace('_', ""), other.kind().replace('_', "")),
            }
        }
        assert!(frames > 0 && vocab > 0);
        // A frame before the header breaks a stream rule.
        let back = CString::new(r#"{"type":"frame","t":0.0,"log_probs":[]}"#).unwrap();
        let fresh = {
            let mut w: *mut FtValidator = ptr::null_mut();
            assert_eq!(ft_validator_new(&mut w), FtStatus::Ok);
            w
        };
        assert_eq!(ft_validator_push(fresh, back.as_ptr(), ptr::null_mut()), FtStatus::Invalid);
        assert!(last_error().contains("before the header"), "{}", last_error());
        ft_validator_free(fresh);
        ft_validator_free(v);
    }
}

#[test]
fn caller_owned_frame_rows_match_rust_and_outlive_the_validator() {
    let header = r#"{"type":"header","spec_version":"0.1","vocab":["a","b","c"],"vocab_type":"char","blank_id":null,"source":"test","frame_period":0.04,"latency":0,"clock_domain":"trial"}"#;
    let dense = r#"{"type":"frame","t":0,"log_probs":[null,0,null]}"#;
    let sparse = r#"{"type":"frame","t":0.04,"top_ids":[2],"top_log_probs":[-0.6931471805599453],"rest_log_prob":-0.6931471805599453}"#;
    let mut first = [42.0; 4];
    let mut second = [42.0; 3];
    let mut reference = fidetype::StreamValidator::new();
    unsafe {
        let mut v = ptr::null_mut();
        assert_eq!(ft_validator_new(&mut v), FtStatus::Ok);
        let push = |s: &str| ft_validator_push(v, CString::new(s).unwrap().as_ptr(), ptr::null_mut());
        assert_eq!(ft_validator_copy_last_row(ptr::null(), first.as_mut_ptr(), 4), FtStatus::NullPointer);
        assert_eq!(push(header), FtStatus::Ok);
        reference.push_text(header).unwrap();
        assert_eq!(ft_validator_copy_last_row(v, first.as_mut_ptr(), 4), FtStatus::Invalid);
        assert_eq!(push(dense), FtStatus::Ok);
        assert_eq!(ft_validator_copy_last_row(v, ptr::null_mut(), 3), FtStatus::NullPointer);
        assert_eq!(ft_validator_copy_last_row(v, first.as_mut_ptr(), 2), FtStatus::Invalid);
        assert_eq!(first, [42.0; 4]);
        assert_eq!(ft_validator_copy_last_row(v, first.as_mut_ptr(), 4), FtStatus::Ok);
        let fidetype::PushResult::Frame { row, .. } = reference.push_text(dense).unwrap() else { panic!("expected frame") };
        assert_eq!(&first[..3], row.as_slice());
        assert_eq!(first[3], 42.0);
        assert_eq!(push(sparse), FtStatus::Ok);
        assert_eq!(push("{"), FtStatus::Invalid);
        assert_eq!(push(r#"{"type":"end"}"#), FtStatus::Ok);
        assert_eq!(ft_validator_copy_last_row(v, second.as_mut_ptr(), 3), FtStatus::Ok);
        ft_validator_free(v);
    }
    let fidetype::PushResult::Frame { row, .. } = reference.push_text(sparse).unwrap() else { panic!("expected frame") };
    assert_eq!(&second, row.as_slice());
    assert_eq!(first, [f64::NEG_INFINITY, 0.0, f64::NEG_INFINITY, 42.0]);
}

/// The bundle in examples/minimal.c loads and gives the actions the example expects
/// (a check of the example where no C compiler is available).
#[test]
fn example_bundle_is_valid() {
    let src = std::fs::read_to_string(PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("examples").join("minimal.c")).unwrap();
    let start = src.find("static const char *BUNDLE =").unwrap();
    let end = start + src[start..].find("\";").unwrap() + 1;
    // Read the concatenated C string literals (the only escapes are \" and \\).
    let mut json = String::new();
    let (mut inside, mut esc) = (false, false);
    for ch in src[start..end].chars() {
        if inside && esc {
            json.push(ch);
            esc = false;
        } else if inside && ch == '\\' {
            esc = true;
        } else if ch == '"' {
            inside = !inside;
        } else if inside {
            json.push(ch);
        }
    }
    let core = TrustCoreRef::new(&json);
    let one = [ref_hyp("hello world")];
    assert_eq!(core.decide(&one), FtAction::Commit);
    let three = [ref_hyp("yes"), ref_hyp("no"), ref_hyp("help")];
    assert_eq!(core.decide(&three), FtAction::Offer);
}

struct TrustCoreRef(*mut FtTrustCore);

impl TrustCoreRef {
    fn new(json: &str) -> Self {
        let c = CString::new(json).unwrap();
        let mut p: *mut FtTrustCore = ptr::null_mut();
        assert_eq!(unsafe { ft_trust_core_new(c.as_ptr(), &mut p) }, FtStatus::Ok, "{}: {}", last_error(), json);
        TrustCoreRef(p)
    }
    fn decide(&self, texts: &[CString]) -> FtAction {
        let hyps: Vec<FtHypothesis> = texts
            .iter()
            .map(|t| FtHypothesis {
                text: t.as_ptr(),
                score: 0.0,
                has_logp_acoustic: 0,
                logp_acoustic: 0.0,
                has_logp_lm: 0,
                logp_lm: 0.0,
                char_confidences: ptr::null(),
                n_char_confidences: 0,
            })
            .collect();
        let mut d = unsafe { std::mem::zeroed::<FtDecision>() };
        assert_eq!(unsafe { ft_trust_core_decide(self.0, hyps.as_ptr(), hyps.len(), -1, &mut d) }, FtStatus::Ok);
        let a = d.action;
        unsafe { ft_decision_free(&mut d) };
        a
    }
}

impl Drop for TrustCoreRef {
    fn drop(&mut self) {
        unsafe { ft_trust_core_free(self.0) };
    }
}

fn ref_hyp(s: &str) -> CString {
    CString::new(s).unwrap()
}

#[test]
fn n_frames_rules_and_needs_n_frames() {
    // A logits guard with a learned commit score needs n_frames: the learned-sentence bundle as a logits bundle.
    let path = rust_dir().join("tests").join("trust_core").join("learned-sentence.json");
    let v = parse_json(&std::fs::read_to_string(path).unwrap()).unwrap();
    let mut core_map = v.as_obj().unwrap().get("core").as_obj().unwrap().clone();
    core_map.insert("input_kind".to_string(), Value::Str("logits".to_string()));
    let json = CString::new(dump_json(&Value::Obj(core_map)).unwrap()).unwrap();
    let text = CString::new("hello world").unwrap();
    let hyps = [hyp(&text)];
    unsafe {
        let mut core: *mut FtTrustCore = ptr::null_mut();
        assert_eq!(ft_trust_core_new(json.as_ptr(), &mut core), FtStatus::Ok, "{}", last_error());
        assert!(ft_trust_core_needs_n_frames(core));
        assert!(!ft_trust_core_needs_n_frames(ptr::null()));
        let mut d = std::mem::zeroed::<FtDecision>();
        assert_eq!(ft_trust_core_decide(core, hyps.as_ptr(), 1, -1, &mut d), FtStatus::Invalid);
        assert!(last_error().contains("n_frames"), "{}", last_error());
        assert_eq!(ft_trust_core_decide(core, hyps.as_ptr(), 1, 0, &mut d), FtStatus::Ok, "{}", last_error());
        ft_decision_free(&mut d);
        assert_eq!(ft_trust_core_decide(core, hyps.as_ptr(), 1, 40, &mut d), FtStatus::Ok, "{}", last_error());
        ft_decision_free(&mut d);
        ft_trust_core_free(core);
    }
}

#[test]
fn nul_in_an_output_text_becomes_replacement_character() {
    let line = r#"{"type":"trust_decision","seq":0,"utterance":0,"is_final":true,"action":"COMMIT","p_top1":0.9,"score_semantics":"calibrated_prob","shown":["hi\u0000there"]}"#;
    unsafe {
        let mut t: *mut FtTracker = ptr::null_mut();
        assert_eq!(ft_tracker_new(&mut t), FtStatus::Ok);
        let c = CString::new(line).unwrap();
        let mut h = std::mem::zeroed::<FtHandledDecision>();
        assert_eq!(ft_tracker_push(t, c.as_ptr(), &mut h), FtStatus::Ok, "{}", last_error());
        assert_eq!(h.kind, FtDecisionKind::Commit);
        assert_eq!(c_str(h.committed).as_deref(), Some("hi\u{FFFD}there"));
        assert_eq!(c_list(h.offered, h.n_offered).len(), h.n_offered);
        ft_handled_decision_free(&mut h);
        ft_tracker_free(t);
    }
}

fn hyp(text: &CString) -> FtHypothesis {
    FtHypothesis {
        text: text.as_ptr(),
        score: -1.0,
        has_logp_acoustic: 0,
        logp_acoustic: 0.0,
        has_logp_lm: 0,
        logp_lm: 0.0,
        char_confidences: ptr::null(),
        n_char_confidences: 0,
    }
}
