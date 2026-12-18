//! Writer, readers, checks and the decision tracker.

use fidetype::checks::{load_stream, Level};
use fidetype::json::{parse_json, Map, Value};
use fidetype::npz::{write_npz, NpyData};
use fidetype::reader::{parse_nts_text, EventReader, LineSplitter};
use fidetype::trust::{blank_candidate_warning, empty_commit_warning, handle_decisions, DecisionKind, DecisionTracker};
use fidetype::validate::{PushResult, StreamValidator};
use fidetype::writer::{to_jsonl, NbestItem, NtsWriter, WriterOptions};
use fidetype::{check_stream, ErrorKind};

fn opts() -> WriterOptions {
    let mut o = WriterOptions::new("acme-decoder");
    o.frame_period = Some(0.04);
    o.meta = Map::from_pairs([
        ("device.modality", Value::str("emg")),
        ("decoder.causal", Value::Bool(true)),
        ("data.derived", Value::Bool(true)),
        ("language", Value::str("en")),
    ]);
    o
}

fn row(hot: usize) -> Vec<f64> {
    let mut p = vec![0.1 / 27.0; 28];
    p[hot] = 0.9;
    p.into_iter().map(f64::ln).collect()
}

fn sample_stream() -> String {
    to_jsonl(opts(), |w| {
        for (k, hot) in [8usize, 0, 9, 0].iter().enumerate() {
            w.frame_log_probs(k as f64 * 0.04, &row(*hot))?;
        }
        let mut it = NbestItem::new("hi", -1.2);
        it.char_confidences = Some(vec![0.9, 0.7]);
        w.hypothesis(&[it], true, None, "none", Some((0.0, 0.16)))?;
        w.segment_end(Some(0.16), Some("utterance"))?;
        Ok(())
    })
    .unwrap()
}

#[test]
fn writer_output_is_accepted_and_trust_ready() {
    let text = sample_stream();
    let s = load_stream("w.jsonl", text.as_bytes()).unwrap();
    assert_eq!(s.summary.get("n_frames").as_f64(), Some(4.0));
    assert_eq!(s.summary.get("events").as_f64(), Some(1.0)); // the hypothesis
    let rep = check_stream("w.jsonl", text.as_bytes(), Level::TrustReady).unwrap();
    assert!(rep.ok, "{:?}", rep.failures);
    assert_eq!(rep.level, Some(Level::TrustReady));
    // FEP-0001 consumer too (segment_end, evidence fields)
    let v = fidetype::profiles::fep0001::consume("w.jsonl", text.as_bytes()).unwrap();
    assert_eq!(v.get("segments").as_f64(), Some(1.0));
    assert_eq!(v.get("evidence_items").as_f64(), Some(1.0));
}

#[test]
fn writer_preserves_dense_normalization_at_precision_limits() {
    let mut o = WriterOptions::new("generated");
    o.vocab = Some(vec!["_".into(), "a".into()]);
    let near = -std::f64::consts::LN_2 + 0.0009999;
    let text = to_jsonl(o, |w| {
        assert!(w.frame_log_probs(0.0, &[0.0010001, f64::NEG_INFINITY]).is_err());
        w.frame_log_probs(0.0, &[near, near])?;
        w.frame_log_probs(1.0, &[0.001, f64::NEG_INFINITY])?;
        w.frame_log_probs(2.0, &[-0.001, f64::NEG_INFINITY])?;
        w.frame_probs(3.0, &[0.5, 0.5])
    }).unwrap();
    let report = check_stream("frames.jsonl", text.as_bytes(), Level::Core).unwrap();
    assert!(report.ok, "{:?}", report.failures);
    let lines: Vec<_> = text.lines().collect();
    assert_eq!(lines.len(), 6);
    let first = parse_json(lines[1]).unwrap();
    let pair = first.get("log_probs").as_arr().unwrap();
    assert_eq!([pair[0].as_f64(), pair[1].as_f64()], [Some(near); 2]);
    for (line, limit) in [(lines[2], 0.001), (lines[3], -0.001)] {
        let frame = parse_json(line).unwrap();
        let values = frame.get("log_probs").as_arr().unwrap();
        let score = values[0].as_f64().unwrap();
        assert_eq!(score, limit - 5e-7_f64.copysign(limit));
        let decoded = score as f32 as f64;
        assert!((decoded - limit).abs() <= 5e-7);
        assert!(decoded.abs() <= 0.001);
        assert!(matches!(values[1], Value::Null));
    }
    assert_eq!(lines[4], r#"{"type":"frame","t":3.0,"log_probs":[-0.693147,-0.693147]}"#);
}

#[test]
fn writer_preserves_finite_scores_when_rounding_overflows() {
    let mut o = WriterOptions::new("generated");
    o.vocab = Some(vec!["_".into(), "a".into(), "b".into(), "c".into()]);
    let text = to_jsonl(o, |w| {
        w.frame_log_probs(0.0, &[0.0, -1e303, -f64::MAX, f64::NEG_INFINITY])
    }).unwrap();
    let frame = parse_json(text.lines().nth(1).unwrap()).unwrap();
    let values = frame.get("log_probs").as_arr().unwrap();
    assert_eq!(values[1].as_f64(), Some(-1e303));
    assert_eq!(values[2].as_f64(), Some(-f64::MAX));
    assert!(matches!(values[3], Value::Null));
}

#[test]
fn writer_signal_quality_accepts_only_spec_units() {
    let text = to_jsonl(opts(), |w| {
        w.frame_log_probs(0.0, &row(0))?;
        for unit in ["", "db", "INDEX", "snr_db "] {
            assert_eq!(w.signal_quality(0.0, 0.5, unit).unwrap_err().kind, ErrorKind::Usage);
        }
        assert!(w.signal_quality(0.0, 1.1, "index").is_err());
        w.signal_quality(0.0, 0.5, "index")?;
        w.signal_quality(1.0, -3.0, "snr_db")?;
        w.signal_quality(2.0, 500.0, "impedance_ohm")?;
        w.signal_quality(3.0, 2.0, "other")
    }).unwrap();
    assert_eq!(text.lines().count(), 7);
    let report = check_stream("quality.jsonl", text.as_bytes(), Level::Core).unwrap();
    assert!(report.ok, "{:?}", report.failures);
}

#[test]
fn writer_hypothesis_ids_skip_used_defaults() {
    let text = to_jsonl(opts(), |w| {
        let items = [NbestItem::new("a", -1.0)];
        assert!(w.hypothesis(&items, true, None, "none", Some((0.0, f64::NAN))).is_err());
        let mut emit = |id: Option<&str>| w.hypothesis(&items, true, id, "none", None);
        assert_eq!(emit(Some("h2"))?, "h2");
        assert_eq!(emit(None)?, "h3");
        for used in ["h2", "h3"] {
            assert_eq!(emit(Some(used)).unwrap_err().kind, ErrorKind::Usage);
        }
        assert_eq!(emit(None)?, "h4");
        Ok(())
    }).unwrap();
    let events: Vec<_> = text.lines().map(|line| parse_json(line).unwrap()).collect();
    let ids: Vec<_> = events.iter().filter_map(|e| e.get("id").as_str()).collect();
    assert_eq!(ids, ["h2", "h3", "h4"]);

    to_jsonl(opts(), |w| {
        for (id, expected) in [
            (None, "h1"), (None, "h2"), (Some("custom"), "custom"), (None, "h4"),
            (Some("h8"), "h8"), (Some("h7"), "h7"), (None, "h9"),
        ] {
            assert_eq!(w.hypothesis(&[NbestItem::new("a", -1.0)], true, id, "none", None)?, expected);
        }
        Ok(())
    }).unwrap();
}

#[test]
fn writer_raw_and_typed_hypotheses_share_ids() {
    let text = to_jsonl(opts(), |w| {
        let mut raw = Map::from_pairs([
            ("type", Value::str("hypothesis")), ("id", Value::str("h2")),
            ("is_final", Value::Bool(true)), ("score_semantics", Value::str("none")),
            ("nbest", parse_json(r#"[{"text":"a","score":-1.0}]"#).unwrap()),
        ]);
        let items = [NbestItem::new("a", -1.0)];
        let mut invalid = raw.clone();
        invalid.insert("revision_of", Value::Bool(false));
        assert!(w.event(&invalid).is_err());
        let mut unserializable = raw.clone();
        unserializable.insert("extra", Value::float(f64::NAN));
        assert!(w.event(&unserializable).is_err());
        w.event(&raw)?;
        assert_eq!(w.hypothesis(&items, true, None, "none", None)?, "h3");
        assert_eq!(w.hypothesis(&items, true, Some("h2"), "none", None).unwrap_err().kind, ErrorKind::Usage);
        assert_eq!(w.event(&raw).unwrap_err().kind, ErrorKind::Usage);
        raw.insert("id", Value::str("h3"));
        assert_eq!(w.event(&raw).unwrap_err().kind, ErrorKind::Usage);
        w.hypothesis(&items, true, Some("custom"), "none", None)?;
        raw.insert("id", Value::str("custom"));
        assert_eq!(w.event(&raw).unwrap_err().kind, ErrorKind::Usage);
        Ok(())
    }).unwrap();
    assert_eq!(text.lines().count(), 5);
}

#[test]
fn writer_raw_end_is_terminal_after_success() {
    let text = to_jsonl(opts(), |w| {
        let end = Map::from_pairs([("type", Value::str("end"))]);
        let mut invalid = end.clone();
        invalid.insert("extra", Value::float(f64::NAN));
        assert!(w.event(&invalid).is_err());
        w.frame_log_probs(0.0, &row(0))?;
        w.event(&end)?;
        assert!(w.event(&end).is_err());
        assert!(w.frame_log_probs(1.0, &row(1)).is_err());
        w.end()
    }).unwrap();
    assert_eq!(text.lines().count(), 3);
    assert_eq!(text.lines().last(), Some(r#"{"type":"end"}"#));
}

#[test]
fn writer_checks_serialized_frame_times() {
    let mut lines = Vec::new();
    let mut o = WriterOptions::new("s");
    o.vocab = Some(vec!["_".into(), "a".into()]);
    let mut w = NtsWriter::new(|l: &str| lines.push(l.to_string()), o).unwrap();
    let row = &[1.0, 0.0];
    w.frame_probs(1.0000000001, row).unwrap();
    assert!(w.frame_probs(1.0000000004, row).unwrap_err().message.contains("increase strictly"));
    assert!(w.frame_probs(f64::MAX, row).unwrap_err().message.contains("finite"));
    w.frame_probs(1.0000000006, row).unwrap();
    assert_eq!(w.n_frames, 2);
    drop(w);
    assert_eq!(&lines[1..], &[
        r#"{"type":"frame","t":1.0,"log_probs":[0.0,null]}"#,
        r#"{"type":"frame","t":1.000000001,"log_probs":[0.0,null]}"#,
    ]);
}

#[test]
fn writer_refuses_bad_input() {
    let mut lines = Vec::new();
    let mut w = NtsWriter::new(|l: &str| lines.push(l.to_string()), opts()).unwrap();
    assert_eq!(w.frame_log_probs(0.0, &[0.0; 3]).unwrap_err().kind, ErrorKind::Usage); // wrong width
    assert!(w.frame_probs(0.0, &[0.5; 28]).is_err()); // not normalised
    w.frame_logits(0.0, &[1.0; 28]).unwrap(); // log-softmax applied
    assert!(w.frame_logits(0.0, &[1.0; 28]).is_err()); // time does not increase
    assert!(w.hypothesis(&[NbestItem::new("a", f64::NAN)], true, None, "none", None).is_err());
    w.end().unwrap();
    assert!(w.segment_end(None, None).is_err());
    drop(w);
    assert_eq!(lines.len(), 3); // header, frame, end
    let mut bad = WriterOptions::new("x");
    bad.vocab = Some(vec!["a".into(), "a".into()]);
    assert!(NtsWriter::new(|_: &str| {}, bad).is_err());
}

/// The same hypothesis-only stream in the Python, TypeScript and Rust writer tests (Python bytes; same events and key order, HDR-12).
const EMPTY_VOCAB_LINES: [&str; 4] = [
    "{\"type\": \"header\", \"spec_version\": \"0.1\", \"vocab\": [], \"vocab_type\": \"char\", \"blank_id\": null, \"source\": \"t\", \"clock_domain\": \"trial\", \"meta\": {}}",
    "{\"type\": \"hypothesis\", \"id\": \"u1\", \"is_final\": true, \"score_semantics\": \"none\", \"nbest\": [{\"text\": \"hello\", \"score\": -1.5}], \"t_start\": 0.5, \"t_end\": 1.25}",
    "{\"type\": \"segment_end\", \"t\": 1.25, \"unit\": \"utterance\"}",
    "{\"type\": \"end\"}",
];

fn empty_vocab_opts() -> WriterOptions {
    let mut o = WriterOptions::new("t");
    o.vocab = Some(vec![]);
    o.blank_id = None;
    o.extra_header = Map::from_pairs([("clock_domain", Value::str("trial"))]);
    o
}

#[test]
fn writer_empty_vocab_hypothesis_only() {
    let mut lines: Vec<String> = Vec::new();
    let mut w = NtsWriter::new(|l: &str| lines.push(l.to_string()), empty_vocab_opts()).unwrap();
    w.hypothesis(&[NbestItem::new("hello", -1.5)], true, Some("u1"), "none", Some((0.5, 1.25))).unwrap();
    w.segment_end(Some(1.25), Some("utterance")).unwrap();
    for e in [w.frame_log_probs(0.0, &[]), w.frame_probs(0.0, &[]), w.frame_logits(0.0, &[])] {
        assert!(e.unwrap_err().message.contains("HDR-12"));
    }
    let dense = Map::from_pairs([("type", Value::str("frame")), ("t", Value::float(0.0)), ("log_probs", Value::Arr(vec![]))]);
    assert!(w.event(&dense).unwrap_err().message.contains("HDR-12"));
    assert!(w.segment_end(None, Some("sentence")).is_err());
    w.end().unwrap();
    drop(w);
    // Same events, values and key order as Python (compare after a parse / dump round trip).
    let norm = |l: &str| fidetype::json::dump_json(&parse_json(l).unwrap()).unwrap();
    let want: Vec<String> = EMPTY_VOCAB_LINES.iter().map(|l| norm(l)).collect();
    let got: Vec<String> = lines.iter().map(|l| norm(l)).collect();
    assert_eq!(got, want);
    let text = lines.join("\n") + "\n";
    let rep = check_stream("x.jsonl", text.as_bytes(), Level::Core).unwrap();
    assert!(rep.ok, "{:?}", rep.failures);
}

#[test]
fn writer_empty_vocab_refusals() {
    let mut o = empty_vocab_opts();
    o.blank_id = Some(0);
    assert!(NtsWriter::new(|_: &str| {}, o).err().unwrap().message.contains("blank_id must be null"));
    let mut o = empty_vocab_opts();
    o.extra_header = Map::from_pairs([("vocab", Value::Arr(vec![Value::str("a")]))]);
    assert!(NtsWriter::new(|_: &str| {}, o).err().unwrap().message.contains("extra_header must not set 'vocab'"));
}

#[test]
fn writer_floats_stay_floats() {
    let text = sample_stream();
    let first = parse_nts_text(&text).unwrap();
    // frame t = 0.0 is written as a float literal, as Python json.dumps writes it
    assert!(text.lines().nth(1).unwrap().contains("\"t\":0.0"));
    assert_eq!(first[0].get("type").as_str(), Some("header"));
}

#[test]
fn streaming_validator_rules() {
    let text = sample_stream();
    let mut v = StreamValidator::new();
    let mut kinds = Vec::new();
    for line in text.lines() {
        kinds.push(v.push_text(line).unwrap().kind());
    }
    assert_eq!(kinds, ["header", "frame", "frame", "frame", "frame", "hypothesis", "segment_end", "end"]);
    assert!(matches!(v.push_text(r#"{"type":"frame","t":9}"#).unwrap(), PushResult::Ignored { .. }));

    let mut v = StreamValidator::new();
    assert!(v.push_text(r#"{"type":"frame","t":0}"#).is_err()); // before the header
    let head = text.lines().next().unwrap();
    v.push_text(head).unwrap();
    let frame = |t: &str| format!(r#"{{"type":"frame","t":{},"top_ids":[1],"top_log_probs":[0.0],"rest_log_prob":null}}"#, t);
    v.push_text(&frame("0.5")).unwrap();
    assert!(v.push_text(&frame("0.5")).is_err()); // t does not increase
    assert!(v.push_text(r#"{"type":"hypothesis","id":"h","is_final":true,"nbest":[{"text":"ab","score":0,"char_confidences":[1]}]}"#).is_err());
    assert!(v.push_text(r#"{"type":"hypothesis","id":"h","is_final":1.0,"nbest":[]}"#).is_err());
}

#[test]
fn streaming_validator_refuses_trust_decision_in_input() {
    // P14-20 (TD-4, TD-14): the same cases as the Python and TypeScript tests.
    let path = std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../spec/conformance/streaming/td-input.json");
    let doc = parse_json(&std::fs::read_to_string(path).unwrap()).unwrap();
    let cases = doc.get("cases").as_arr().unwrap();
    assert!(cases.len() >= 6);
    for c in cases {
        let id = c.get("id").as_str().unwrap();
        let mut v = StreamValidator::new();
        let mut got: Vec<&str> = Vec::new();
        for ev in c.get("events").as_arr().unwrap() {
            let ev = match ev {
                Value::Obj(m) => m.clone(),
                _ => panic!("{}: an event must be an object", id),
            };
            match v.push(&ev) {
                Ok(PushResult::Ignored { .. }) => got.push("ignore"),
                Ok(_) => got.push("accept"),
                Err(e) => got.push(if e.to_string().contains("TD-4") { "refuse" } else { "refuse-header" }),
            }
        }
        let want: Vec<&str> = c.get("expected").as_arr().unwrap().iter().map(|x| x.as_str().unwrap()).collect();
        assert_eq!(got, want, "{}", id);
    }
    assert!(fidetype::TD_INPUT_MESSAGE.contains("TD-4"));
}

#[test]
fn gen7_file_tail() {
    let text = sample_stream();
    let header = text.lines().next().unwrap();
    let clean = parse_nts_text(&text).unwrap();
    let tail = format!("{text}\n{header}\r\n   \n{{bad");
    let raw = fidetype::raw::read_jsonl_raw(tail.as_bytes());
    assert!(raw.parsed && raw.has_end);
    assert_eq!(raw.lines_after_end, 2);
    assert!(load_stream("x.jsonl", tail.as_bytes()).is_ok());
    assert_eq!(parse_nts_text(&tail).unwrap().len(), clean.len());
    assert!(parse_nts_text(&format!("{header}\n{{bad\n{text}")).is_err());
    assert!(load_stream("x.jsonl", format!("{header}\n{{bad\n{text}").as_bytes()).is_err());
}

#[test]
fn gen7_invalid_utf8_only_ignored_after_end() {
    let text = sample_stream();
    let mut bytes = format!("{text}\r\n").into_bytes();
    bytes.extend_from_slice(b"\xff\n");
    assert!(load_stream("x.jsonl", &bytes).is_ok());
    assert_eq!(fidetype::reader::parse_nts_bytes(&bytes).unwrap().len(), 8);
    assert_eq!(EventReader::new().push(&bytes).unwrap().len(), 8);
    let bad = [b"\xff\n".as_slice(), &bytes].concat();
    assert!(load_stream("x.jsonl", &bad).is_err());
    assert!(fidetype::reader::parse_nts_bytes(&bad).is_err());
    assert!(EventReader::new().push(&bad).is_err());
}

#[test]
fn gen7_only_physical_line_breaks_end_records() {
    let label = "a\u{2028}b\u{2029}c\u{85}d";
    let text = sample_stream().replacen("acme-decoder", label, 1);
    assert!(text.contains(label));
    for sep in ["\r", "\n", "\r\n"] {
        let input = text.trim_end().replace('\n', sep) + sep + "{bad";
        assert!(load_stream("x.jsonl", input.as_bytes()).is_ok());
        assert_eq!(parse_nts_text(&input).unwrap().len(), 8);
        let mut reader = EventReader::new();
        assert_eq!(reader.push(input.as_bytes()).unwrap().len(), 8);
    }
    for sep in ["\u{2028}", "\u{2029}", "\u{85}", "\x0b"] {
        let prefix = format!("{}{sep}", sample_stream().trim_end());
        let malformed = format!("{prefix}{{bad");
        assert!(parse_nts_text(&malformed).is_err());
        for bad in [malformed.into_bytes(), [prefix.as_bytes(), b"\xff"].concat()] {
            assert!(fidetype::reader::parse_nts_bytes(&bad).is_err());
            assert!(load_stream("x.jsonl", &bad).is_err());
        }
    }
}

#[test]
fn gen7_event_boundary() {
    let text = sample_stream();
    let first = text.lines().take(2).collect::<Vec<_>>().join("\n");
    let input = format!("{first}\n{text}\n{first}\n{{bad\n");
    let mut reader = EventReader::new();
    let events = reader.push(input.as_bytes()).unwrap();
    assert_eq!(events.len(), 10);
    assert_eq!(events.last().unwrap().1.kind(), "end");
    assert!(reader.push(text.as_bytes()).unwrap().is_empty());
    assert!(reader.finish().unwrap().is_empty());
    assert_eq!(parse_nts_text(&input).unwrap().len(), 10);
    // The single-stream API must not combine the two clocks.
    assert!(load_stream("x.jsonl", format!("{first}\n{text}").as_bytes()).is_err());
    assert!(EventReader::new().push(format!("{first}\n{{bad\n{text}").as_bytes()).is_err());
}

#[test]
fn event_reader_across_chunks() {
    let text = sample_stream().replace('\n', "\r\n");
    let bytes = text.as_bytes();
    let mut r = EventReader::new();
    let mut n = 0;
    for chunk in bytes.chunks(7) {
        n += r.push(chunk).unwrap().len();
    }
    n += r.finish().unwrap().len();
    assert_eq!(n, 8);
    // UTF-8 split across chunks
    let mut s = LineSplitter::new();
    let e = "é\n".as_bytes();
    assert!(s.push(&e[..1]).unwrap().is_empty());
    assert_eq!(s.push(&e[1..]).unwrap(), ["é"]);
    assert!(LineSplitter::new().push(&[0xff, b'\n']).is_err());
}

#[test]
fn npz_writer_roundtrip_through_the_consumer() {
    let lp: Vec<f32> = [row(1), row(2)].concat().into_iter().map(|x| x as f32).collect();
    let vocab: Vec<String> = fidetype::constants::VOCAB.iter().map(|s| s.to_string()).collect();
    let z = write_npz(&[
        ("version", NpyData::Str { shape: vec![], data: vec!["0.1".into()] }),
        ("log_probs", NpyData::F32 { shape: vec![2, 28], data: lp }),
        ("frame_times", NpyData::F64 { shape: vec![2], data: vec![0.0, 0.04] }),
        ("vocab", NpyData::Str { shape: vec![28], data: vocab }),
        ("vocab_type", NpyData::Str { shape: vec![], data: vec!["char".into()] }),
        ("blank_id", NpyData::I64 { shape: vec![], data: vec![0] }),
        ("source", NpyData::Str { shape: vec![], data: vec!["acme".into()] }),
        ("meta_json", NpyData::Str { shape: vec![], data: vec![r#"{"data.derived": true}"#.into()] }),
    ]);
    let s = load_stream("s.npz", &z).unwrap();
    assert_eq!(s.summary.get("n_frames").as_f64(), Some(2.0));
    assert_eq!(s.summary.get("vocab_size").as_f64(), Some(28.0));
    assert_eq!(s.header.get("blank_id").as_f64(), Some(0.0));
}

#[test]
fn rejections_carry_the_clause() {
    let bad = sample_stream().replacen("\"spec_version\":\"0.1\"", "\"spec_version\":\"9.9\"", 1);
    let e = load_stream("x.jsonl", bad.as_bytes()).unwrap_err();
    assert_eq!(e.kind, ErrorKind::Rejected);
    assert_eq!(e.check_id, "NTS-VERSION");
    assert_eq!(e.clause, "5.1.4");
    assert!(load_stream("x.txt", b"").is_err());
}

#[test]
fn spec_versions_of_1x_are_accepted() {
    use fidetype::constants::is_supported_spec_version;
    for v in ["0.1", "1.0", "1.3", "1.10"] {
        assert!(is_supported_spec_version(v), "{}", v);
    }
    for v in ["2.0", "1.0.0", "01.0", "1.01", "0.2", "1.", "1", ""] {
        assert!(!is_supported_spec_version(v), "{}", v);
    }
    let ok = sample_stream().replacen("\"spec_version\":\"0.1\"", "\"spec_version\":\"1.0\"", 1);
    assert!(load_stream("x.jsonl", ok.as_bytes()).is_ok());
}

fn td(extra: &str) -> Map {
    let base = r#"{"type":"trust_decision","session":"s","p_top1":0.9,"score_semantics":"calibrated_prob""#;
    match parse_json(&format!("{},{}}}", base, extra)).unwrap() {
        Value::Obj(m) => m,
        _ => unreachable!(),
    }
}

#[test]
fn decision_profile_versions() {
    use fidetype::profiles::{fep0001, fep0003, fep0005};

    for version in [None, Some("0.1"), Some("1.0"), Some("1.1")] {
        // NTS 1.0 RC5 TD-16: the consumer types the text only with a word count.
        let mut event = td(r#""seq":0,"utterance":0,"is_final":true,"action":"COMMIT","shown":["ab"],"n_words_committed":1"#);
        if let Some(v) = version {
            event.insert("spec_version", Value::str(v));
        }
        let wire = |e: &Map| fidetype::json::dump_json(&Value::Obj(e.clone())).unwrap();
        let name = "decisions.jsonl";
        for value in [None, Some("text")] {
            if let Some(p) = value {
                event.insert("profile", Value::str(p));
            }
            let summary = fep0001::consume(name, wire(&event).as_bytes()).unwrap();
            assert_eq!(summary.get("acted").as_arr().unwrap()[0].as_str(), Some("ab"));
        }
        for bad in ["null", "false", "1", "[]", "{}"] {
            event.insert("profile", parse_json(bad).unwrap());
            let err = fep0001::consume(name, wire(&event).as_bytes()).unwrap_err();
            assert_eq!(err.check_id, "FEP1-TD-FORMAT");
            assert!(err.message.contains("line 1: profile must be a string"));
        }
        event.insert("profile", Value::str("gesture"));
        let log = wire(&event);
        let newer = version == Some("1.1");
        assert_eq!(fep0003::consume(name, log.as_bytes()).is_ok(), newer);
        assert_eq!(fep0005::consume(name, log.as_bytes()).is_ok(), newer);
        let decision = DecisionTracker::new().push(&event);
        assert_eq!(decision.kind, if newer { DecisionKind::Unknown } else { DecisionKind::Invalid });
        assert!(!decision.forward && decision.committed.is_none());
        if newer {
            assert_eq!(decision.profile, "gesture");
            let summary = fep0001::consume(name, log.as_bytes()).unwrap();
            assert!(summary.get("acted").as_arr().unwrap().is_empty());
        }
    }
}

#[test]
fn decision_tracker_rules() {
    let evs = vec![
        td(r#""seq":0,"utterance":0,"is_final":false,"action":"COMMIT","shown":["he"]"#),
        td(r#""seq":1,"utterance":0,"is_final":true,"action":"COMMIT","shown":["hello"]"#),
        td(r#""seq":2,"utterance":0,"is_final":true,"action":"COMMIT","shown":["again"]"#), // after the final one
        td(r#""seq":2,"utterance":1,"is_final":true,"action":"OFFER","shown":["a","b"]"#), // seq does not increase
        td(r#""seq":4,"utterance":2,"is_final":true,"action":"COMMIT","shown":["  "]"#), // rule 9
        td(r#""seq":5.0,"utterance":3,"is_final":true,"action":"ABSTAIN""#), // 5.0 is not an integer
    ];
    let d = handle_decisions(&evs);
    assert_eq!(d[0].kind, DecisionKind::Preview);
    assert!(!d[0].forward);
    assert_eq!(d[1].kind, DecisionKind::Commit);
    assert!(d[1].forward);
    assert_eq!(d[1].committed.as_deref(), Some("hello"));
    assert_eq!(d[2].kind, DecisionKind::Invalid);
    assert!(d[2].errors[0].contains("after its final one"));
    assert!(d[3].errors.iter().any(|e| e.contains("does not increase")));
    assert_eq!(d[4].kind, DecisionKind::Commit);
    assert!(!d[4].forward);
    assert!(d[4].warnings[0].contains("rule 9"));
    assert!(empty_commit_warning(&evs[4]).is_some());
    assert!(d[5].errors.iter().any(|e| e.contains("seq must be an integer")));

    let mut t = DecisionTracker::new();
    let x = t.push_text("not json");
    assert_eq!(x.kind, DecisionKind::Invalid);
    let i = t.push(&td(r#""profile":"intent","seq":0,"unit":0,"is_final":true,"action":"COMMIT","intent":"open","risk_class":"safe""#));
    assert_eq!(i.kind, DecisionKind::Commit);
    assert_eq!(i.committed.as_deref(), Some("open"));
    assert!(i.forward);
}

#[test]
fn decision_tracker_blank_candidates_td12() {
    let evs = vec![
        td(r#""seq":0,"utterance":0,"is_final":true,"action":"OFFER","shown":["","ab"," \u00a0"],"spec_version":"1.0""#),
        td(r#""seq":1,"utterance":1,"is_final":true,"action":"ASK","shown":["\t"],"spec_version":"1.0""#),
        td(r#""seq":2,"utterance":2,"is_final":true,"action":"OFFER","shown":["","cd"]"#), // 0.1 rules: no warning, still dropped
        td(r#""seq":3,"utterance":3,"is_final":true,"action":"OFFER_WORDS","shown":["ef"],"spec_version":"1.0""#),
    ];
    let d = handle_decisions(&evs);
    let offered: Vec<Vec<String>> = d.iter().map(|x| x.offered.clone()).collect();
    assert_eq!(offered, vec![vec!["ab".to_string()], vec![], vec!["cd".to_string()], vec!["ef".to_string()]]);
    assert_eq!(d.iter().map(|x| x.warnings.len()).collect::<Vec<_>>(), vec![1, 1, 0, 0]);
    assert!(d[0].warnings[0].contains("TD-12") && d[0].warnings[0].contains("2 blank candidate"));
    assert!(d.iter().all(|x| x.errors.is_empty() && !x.forward));
    assert!(blank_candidate_warning(&evs[2]).is_none());
    assert!(blank_candidate_warning(&evs[3]).is_none());
    // the fep-0001 consumer accepts with a warning (advisory FEP1-TD-SHOWN) and drops the blank texts
    let log = r#"{"type":"trust_decision","seq":0,"utterance":0,"is_final":true,"action":"OFFER","shown":["ab",""],"p_top1":0.9,"score_semantics":"calibrated_prob","spec_version":"1.0"}"#;
    let rep = fidetype::profiles::fep0001::check_file("x.jsonl", log.as_bytes());
    let c = rep.checks.iter().find(|c| c.id == "FEP1-TD-SHOWN").unwrap();
    assert_eq!(c.level, Level::Advisory);
    let v = fidetype::profiles::fep0001::consume("x.jsonl", log.as_bytes()).unwrap();
    assert_eq!(v.get("advisories").as_f64(), Some(1.0));
    match v.get("offered") {
        Value::Arr(a) => match a.as_slice() {
            [Value::Arr(b)] => assert!(b.len() == 1 && b[0].as_str() == Some("ab")),
            _ => panic!("offered: one list expected"),
        },
        _ => panic!("offered: a list expected"),
    }
}

#[test]
fn json_python_semantics() {
    let v = parse_json(r#"{"seq": 1.0, "n": 1}"#).unwrap();
    assert!(!v.get("seq").is_int());
    assert!(v.get("n").is_int());
    assert!(parse_json("[NaN]").is_err());
    assert!(fidetype::json::py_eq(&parse_json("[1, true]").unwrap(), &parse_json("[1.0, 1]").unwrap()));
}

#[test]
fn ws_ingest_core_order_gap_resume() {
    use fidetype::ws::{IngestCore, IngestSettings, WsData, WS_SUBPROTOCOL};
    let mut core = IngestCore::new(IngestSettings::default(), None);
    let txt = |s: &str| WsData::Text(s.to_string());
    assert!(core.open(1.0, &[WS_SUBPROTOCOL], None).closes.is_empty());
    let hdr = r#"{"type":"header","spec_version":"0.1","source":"x","vocab":["_","a"],"blank_id":0,"ws":{"stream_id":"s1"}}"#;
    let eff = core.message(1.0, txt(hdr), 0.0);
    assert_eq!(eff.sends[0].1.get("type").as_str(), Some("ws_welcome"));
    // ws_seq 2 arrives before 1: held, then released in order.
    core.message(1.0, txt(r#"{"type":"frame","t":0.04,"log_probs":[0,-9],"ws_seq":2}"#), 0.01);
    let eff = core.message(1.0, txt(r#"{"type":"frame","t":0.0,"log_probs":[0,-9],"ws_seq":1}"#), 0.02);
    assert_eq!(eff.items.len(), 2);
    assert_eq!(core.stats.reordered, 1);
    // A duplicate is dropped; a hole times out after reorder_timeout_s (0.25 s) and becomes a gap.
    core.message(1.0, txt(r#"{"type":"frame","t":0.0,"log_probs":[0,-9],"ws_seq":1}"#), 0.03);
    assert_eq!(core.stats.duplicates, 1);
    core.message(1.0, txt(r#"{"type":"frame","t":0.2,"log_probs":[0,-9],"ws_seq":5}"#), 0.04);
    assert!(core.tick(0.2).items.is_empty());
    let eff = core.tick(0.3);
    assert_eq!(eff.items[0].1.get("status").as_str(), Some("gap"));
    assert_eq!(core.stats.missing_events, 2.0);
    // Break, resume on a new connection with the same header.
    core.disconnect(1.0, 0.4);
    core.open(2.0, &[WS_SUBPROTOCOL], None);
    let resume = hdr.replace(r#""stream_id":"s1""#, r#""stream_id":"s1","resume":true"#);
    let eff = core.message(2.0, txt(&resume), 0.5);
    assert_eq!(eff.sends[0].1.get("resumed").as_bool(), Some(true));
    assert_eq!(eff.sends[0].1.get("seq").as_f64(), Some(5.0));
    // A binary message is refused with 1003.
    assert_eq!(core.message(2.0, WsData::Binary, 0.6).closes[0].1, 1003);
}

fn obj(s: &str) -> Map {
    match parse_json(s).unwrap() {
        Value::Obj(m) => m,
        _ => unreachable!(),
    }
}

/// A control decision: a COMMIT (attenuate) on `tick` with `extra` fields replacing the defaults.
fn cd(seq: u32, tick: u32, extra: &str) -> Map {
    let mut m = obj(&format!(
        r#"{{"type":"trust_decision","profile":"control","session":"c","seq":{},"tick":{},"is_final":true,"action":"COMMIT","state":"attenuate","velocity":[30,-9],"raw":[40,-12],"gain":0.75,"units":"mm/s","reasons":["shrunk"],"p_top1":null,"score_semantics":"none","engagement":1,"v_max":400,"ttl_s":0.06}}"#,
        seq, tick
    ));
    if !extra.is_empty() {
        for (k, v) in obj(&format!("{{{}}}", extra)).iter() {
            m.insert(k, v.clone());
        }
    }
    m
}

fn hold(seq: u32, tick: u32, extra: &str) -> Map {
    let base = r#""action":"ABSTAIN","state":"hold","velocity":[0,0],"gain":0,"reasons":["uncertain"]"#;
    let mut m = cd(seq, tick, base);
    if !extra.is_empty() {
        for (k, v) in obj(&format!("{{{}}}", extra)).iter() {
            m.insert(k, v.clone());
        }
    }
    m
}

fn click(seq: u32, session: &str) -> Map {
    obj(&format!(
        r#"{{"type":"trust_decision","profile":"intent","session":"{}","seq":{},"unit":0,"is_final":true,"action":"COMMIT","intent":"intent.click","risk_class":"undoable","p_top1":0.97,"score_semantics":"calibrated_prob"}}"#,
        session, seq
    ))
}

const STOP: &str = r#""state":"stop","reasons":["disengaged"]"#;
const NOT_ENGAGED: &str = r#""reasons":["not_engaged"],"engagement":0"#;

#[test]
fn decision_tracker_control_decisions() {
    let d = handle_decisions(&[
        hold(0, 0, NOT_ENGAGED),
        cd(1, 1, ""),
        hold(2, 1, r#""reasons":["stale_input"]"#), // a HOLD may repeat the last tick
        cd(3, 2, r#""state":"act","gain":1,"velocity":[40,-12],"reasons":["ok"]"#),
        hold(4, 2, STOP),
    ]);
    assert!(d.iter().all(|x| x.errors.is_empty()), "{:?}", d.iter().map(|x| &x.errors).collect::<Vec<_>>());
    let kinds: Vec<_> = d.iter().map(|x| x.kind).collect();
    use DecisionKind::*;
    assert_eq!(kinds, [Abstain, Commit, Abstain, Commit, Abstain]);
    assert!(d.iter().all(|x| x.profile == "control" && x.committed.is_none() && x.offered.is_empty()));
    let moving: Vec<f64> = d.iter().filter(|x| x.forward).map(|x| x.tick.unwrap()).collect();
    assert_eq!(moving, [1.0, 2.0]);
}

#[test]
fn decision_tracker_control_order() {
    let mut t = DecisionTracker::new();
    assert!(t.push(&cd(0, 4, "")).errors.is_empty());
    let twice = t.push(&cd(1, 4, ""));
    assert_eq!(twice.kind, DecisionKind::Invalid);
    assert!(!twice.forward);
    assert!(twice.errors.iter().any(|e| e.contains("second moving decision for tick 4")));
    assert!(t.push(&hold(2, 3, "")).errors.iter().any(|e| e.contains("tick 3 goes back")));
    // seq is shared with the intent profile
    assert!(t.push(&click(2, "c")).errors.iter().any(|e| e.contains("seq 2 does not increase")));
    let p = handle_decisions(&[cd(0, 0, r#""is_final":false"#)]);
    assert_eq!(p[0].kind, DecisionKind::Invalid);
    assert!(p[0].errors.iter().any(|e| e.contains("MUST be final")));
}

#[test]
fn decision_tracker_control_safety() {
    let d = handle_decisions(&[
        hold(0, 0, r#""velocity":[3,0]"#),
        cd(1, 1, r#""velocity":[400,300],"raw":[400,300],"gain":1,"state":"act""#),
        hold(2, 1, STOP),
        cd(3, 2, ""),
        cd(4, 3, r#""engagement":2"#),
    ]);
    assert!(d[0].errors.iter().any(|e| e.contains("non-zero velocity")));
    assert!(d[1].errors.iter().any(|e| e.contains("above v_max")));
    assert!(d[3].errors.iter().any(|e| e.contains("motion after a stop without a new engagement")));
    assert!(d[4].errors.is_empty());
    assert!(d[4].forward);
}

#[test]
fn decision_tracker_ctl_s7_intent_commit_needs_an_engaged_control() {
    let before = handle_decisions(&[hold(0, 0, NOT_ENGAGED), click(1, "c")]);
    assert_eq!(before[1].kind, DecisionKind::Invalid);
    assert!(!before[1].forward);
    assert!(before[1].errors.iter().any(|e| e.contains("not engaged (rule 7)")));
    let stopped = handle_decisions(&[cd(0, 0, ""), hold(1, 0, STOP), click(2, "c")]);
    assert!(stopped[2].errors.iter().any(|e| e.contains("not engaged")));
    let engaged = handle_decisions(&[cd(0, 0, ""), click(1, "c")]);
    assert!(engaged[1].errors.is_empty());
    assert_eq!(engaged[1].committed.as_deref(), Some("intent.click"));
    let reengaged = handle_decisions(&[hold(0, 0, STOP), hold(1, 1, r#""engagement":2"#), click(2, "c")]);
    assert!(reengaged[2].errors.is_empty(), "{:?}", reengaged[2].errors);
    // Only past decisions count: no control decision yet in the session, no CTL-S7 check.
    assert!(handle_decisions(&[click(0, "c"), hold(1, 0, NOT_ENGAGED)])[0].errors.is_empty());
    // Another session is not affected.
    assert!(handle_decisions(&[hold(0, 0, NOT_ENGAGED), click(1, "other")])[1].errors.is_empty());
}

#[test]
fn fep0005_safety_ctl_s7_and_engaged_after() {
    use fidetype::profiles::fep0005::{engaged_after, safety_errors};
    assert!(safety_errors(&[hold(0, 0, NOT_ENGAGED), click(1, "c")]).iter().any(|e| e.contains("not engaged (rule 7)")));
    assert!(safety_errors(&[cd(0, 0, ""), click(1, "c")]).is_empty());
    assert_eq!(engaged_after(&hold(0, 0, r#""state":"stop","engagement":3"#), None), (false, Some(3.0)));
    assert_eq!(engaged_after(&hold(0, 0, r#""engagement":3"#), Some(3.0)), (false, Some(3.0)));
    assert_eq!(engaged_after(&hold(0, 0, r#""engagement":4"#), Some(3.0)), (true, None));
    assert_eq!(engaged_after(&hold(0, 0, r#""engagement":1,"reasons":["disengaged"]"#), None), (false, None));
}

#[test]
fn frame_row_sparse_info_remains_constructible() {
    use fidetype::raw::SparseFrameInfo;
    let info = SparseFrameInfo { line: 2, rest: None, vals: None };
    let SparseFrameInfo { line, rest, vals } = info;
    assert_eq!((line, rest, vals), (2, None, None));
}

#[test]
fn frame_row_permutations_cannot_rescue_dense_mass_at_tolerance() {
    use fidetype::checks::{consume_raw, run_checks, Status};
    use fidetype::raw::read_jsonl_raw;

    let header = r#"{"type":"header","spec_version":"1.0","vocab":["_","a","b","c","d","e","f","g","h","i","j","k"],"vocab_type":"char","blank_id":0}"#;
    // Both rows have the same multiset, but summation in token order puts
    // the dense row just outside the tolerance. Only the sparse row has rest.
    let x = "-0.6941471805599462";
    let ys = ["-37.294147180559946"; 10].join(",");
    let dense = |t| format!(r#"{{"type":"frame","t":{t},"log_probs":[{x},{x},{ys}]}}"#);
    let sparse = |t| format!(
        r#"{{"type":"frame","t":{t},"top_ids":[0,1,2,3,4,5,6,7,8,9,10,11],"top_log_probs":[{x},{ys},{x}],"rest_log_prob":-6.907755278982137}}"#
    );
    for (frames, invalid_row) in [
        (sparse(0), None),
        (dense(0), Some(0)),
        (format!("{}\n{}", dense(0), sparse(1)), Some(0)),
        (format!("{}\n{}", sparse(0), dense(1)), Some(1)),
    ] {
        let text = format!("{header}\n{frames}\n{{\"type\":\"end\"}}\n");
        let bytes = text.as_bytes();
        let raw = read_jsonl_raw(bytes);
        let results = run_checks(&raw);
        let norm = results.iter().find(|r| r.id == "NTS-NORM").unwrap();
        let report = check_stream("test.jsonl", bytes, Level::Core).unwrap();
        let file = load_stream("test.jsonl", bytes);
        let parsed = consume_raw(raw);
        if let Some(index) = invalid_row {
            assert_eq!(norm.status, Status::Fail);
            assert!(report.failures.iter().any(|r| r.id == "NTS-NORM"));
            for error in [file.unwrap_err(), parsed.unwrap_err()] {
                assert_eq!(error.check_id, "NTS-NORM");
                assert!(error.message.contains(&format!("frame {index} gives")), "{error:?}");
            }
        } else {
            assert!(report.ok, "{:?}", report.failures);
            assert_eq!(file.unwrap().log_probs.data, parsed.unwrap().log_probs.data);
        }
    }
}

#[test]
fn frame_row_rest_is_independent_of_header_and_cannot_cover_an_extra_dense_row() {
    use fidetype::checks::consume_raw;
    use fidetype::raw::read_jsonl_raw;

    let header = r#"{"type":"header","spec_version":"1.0","vocab":["_","a"],"vocab_type":"char","blank_id":0}"#;
    let dense = r#"{"type":"frame","t":0,"log_probs":[0,null]}"#;
    let rest = r#"{"type":"frame","t":1,"top_ids":[1,0],"top_log_probs":[null,null],"rest_log_prob":0}"#;
    let input = |second: &str| format!("{header}\n{second}\n{rest}\n{{\"type\":\"end\"}}\n");
    let mut a = read_jsonl_raw(input(dense).as_bytes());
    let mut b = read_jsonl_raw(input("").as_bytes());
    assert_eq!(a.sparse_frames[0].line, 3);
    assert_eq!(b.sparse_frames[0].line, 3);
    assert!(fidetype::json::py_eq(&Value::Obj(a.header.clone()), &Value::Obj(b.header.clone())));
    assert_eq!(format!("{:?}", a.header), format!("{:?}", b.header));
    core::mem::swap(&mut a.header, &mut b.header);
    let neg = f64::NEG_INFINITY;
    let stream = consume_raw(a.clone()).unwrap();
    assert_eq!(stream.log_probs.data, [0., neg, neg, neg]);
    assert!(!format!("{:?}", stream.header).contains("sparse_rows"));
    assert_eq!(consume_raw(b.clone()).unwrap().log_probs.data, [neg, neg]);

    // The extra dense row has the very same values as the sparse expansion.
    let invalid = input(r#"{"type":"frame","t":0,"log_probs":[null,null]}"#);
    assert_eq!(load_stream("frames.jsonl", invalid.as_bytes()).unwrap_err().check_id, "NTS-NORM");
    let mut bad = read_jsonl_raw(invalid.as_bytes());
    bad.header = b.header;
    assert_eq!(consume_raw(bad).unwrap_err().check_id, "NTS-NORM");

    // Two genuine sparse occurrences each contribute their own rest mass.
    let twice = input(&rest.replace("\"t\":1", "\"t\":0"));
    assert_eq!(load_stream("frames.jsonl", twice.as_bytes()).unwrap().log_probs.data, [neg; 4]);
}

#[test]
fn frame_row_sparse_rest_counts_once_without_changing_full_width_decoder_values() {
    let header = r#"{"type":"header","spec_version":"1.0","vocab":["_","a"],"vocab_type":"char","blank_id":0}"#;
    let dense = r#"{"type":"frame","t":0,"log_probs":[0,null],"top_ids":[1,0],"top_log_probs":[0,null],"rest_log_prob":0}"#;
    let sparse = r#"{"type":"frame","t":1,"top_ids":[1,0],"top_log_probs":[-0.6931471805599453,null],"rest_log_prob":-0.6931471805599453}"#;
    let all_rest = r#"{"type":"frame","t":2,"top_ids":[1,0],"top_log_probs":[null,null],"rest_log_prob":0}"#;
    let partial = r#"{"type":"frame","t":3,"top_ids":[],"top_log_probs":[],"rest_log_prob":0}"#;
    let load = |frames: &[&str]| {
        let text = format!("{header}\n{dense}\n\n{{\"type\":\"segment_end\"}}\n{}\n{{\"type\":\"end\"}}\n", frames.join("\n\n"));
        let raw = fidetype::raw::read_jsonl_raw(text.as_bytes());
        let cloned = fidetype::checks::consume_raw(raw.clone());
        assert_eq!(cloned.is_ok(), load_stream("frames.jsonl", text.as_bytes()).is_ok());
        cloned
    };
    let mut validator = StreamValidator::new();
    validator.push_text(header).unwrap();
    let mut push = |line: &str| validator.push_text(line).map(|result| match result {
        PushResult::Frame { row, .. } => row,
        _ => panic!("expected a frame"),
    });
    let neg = f64::NEG_INFINITY;
    let half = -core::f64::consts::LN_2;
    assert_eq!(push(dense).unwrap(), [0., neg]);
    for bad in [sparse.replace("[-0.6931471805599453,", "[0,"), sparse.replace(":-0.6931471805599453", ":null")] {
        assert!(push(&bad).is_err());
        assert!(load(&[&bad]).is_err());
    }
    assert_eq!(push(sparse).unwrap(), [neg, half]);
    assert_eq!(push(all_rest).unwrap(), [neg, neg]);
    assert_eq!(push(partial).unwrap(), [half, half]);
    let stored = load(&[sparse, all_rest, partial]).unwrap();
    let rounded = half as f32 as f64;
    assert_eq!(stored.log_probs.data, [0., neg, neg, rounded, neg, neg, rounded, rounded]);
    assert!(fidetype::validate::frame_row(parse_json(partial).unwrap().as_obj().unwrap(), 0).is_err());
}

#[test]
fn frame_row_dense_frame_with_sparse_keys() {
    // NTS 1.0 RC4 amendment (gap G-13 a, option A2): the dense form wins; the sparse keys keep their types.
    let base = r#""type": "frame", "t": 0.0, "log_probs": [-0.6931471805599453, -0.6931471805599453]"#;
    let obj = |extra: &str| -> Map {
        match parse_json(&format!("{{{}, {}}}", base, extra)).unwrap() {
            Value::Obj(m) => m,
            _ => panic!("not an object"),
        }
    };
    let ok = fidetype::validate::frame_row(&obj(r#""top_ids": [0], "top_log_probs": [null], "rest_log_prob": -3.0"#), 2);
    assert_eq!(ok.unwrap().len(), 2);
    for bad in [r#""top_ids": "0""#, r#""top_ids": [1, 1]"#, r#""top_ids": [-1]"#, r#""top_log_probs": ["x"]"#,
                r#""rest_log_prob": "-inf""#] {
        let e = fidetype::validate::frame_row(&obj(bad), 2).unwrap_err();
        assert!(format!("{:?}", e).contains("dense frame"), "{}", bad);
    }
}
