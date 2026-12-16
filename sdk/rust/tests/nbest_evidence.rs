//! The same n-best evidence enters through file, streaming, and writer interfaces.
use fidetype::checks::Status;
use fidetype::profiles::fep0001;
use fidetype::reader::EventReader;
use fidetype::writer::{NbestItem, NtsWriter, WriterOptions};

#[test]
fn raw_writer_checks_hypothesis_revisions_and_spans_before_emission() {
    let mut lines = Vec::new();
    let mut writer = NtsWriter::new(|line| lines.push(line.to_owned()), WriterOptions::new("generated")).unwrap();
    let record = r#"{"type":"hypothesis","id":"h1","is_final":true,"score_semantics":"none","nbest":[{"text":"a","score":0},{"text":"b","score":-1,"spans":[]}],"revision_of":null}"#;
    let mut send = |line: &str| {
        let value = fidetype::parse_json(line).unwrap();
        writer.event(value.as_obj().unwrap())
    };
    for revision in ["3", "false"] {
        assert!(send(&record.replace("null", revision)).is_err());
    }
    for spans in [
        "null", "{}", "[null]", "[[]]", r#"[{},{"char_start":-1}]"#, r#"[{"char_end":false}]"#,
        r#"[{"char_start":1.5}]"#, r#"[{"char_end":1.0}]"#, r#"[{"char_start":9007199254740992}]"#,
        r#"[{"char_end":9007199254740992}]"#, r#"[{"t_start":"0"}]"#, r#"[{"t_end":null}]"#, r#"[{"score":true}]"#,
    ] {
        assert!(send(&record.replace("[]", spans)).is_err(), "{spans}");
    }
    send(record).unwrap();
    let next = record.replace("h1", "h2").replace("null", r#""h1""#).replace(
        "[]", r#"[{},{"char_start":0,"char_end":9007199254740991,"t_start":0,"t_end":0.5,"score":-1,"extra":true}]"#);
    send(&next).unwrap();
    assert_eq!(&lines[1..], &[record, next.as_str()]);
}

fn compare(bytes: &[u8], valid: bool) {
    let report = fep0001::check_file("capture.jsonl", bytes);
    let evidence = report.checks.iter().find(|check| check.id == "FEP1-EVIDENCE").unwrap();
    assert_eq!(evidence.status, if valid { Status::Pass } else { Status::Fail });

    let mut reader = EventReader::new();
    let result = bytes.chunks(7).try_for_each(|chunk| reader.push(chunk).map(drop))
        .and_then(|()| reader.finish());
    assert_eq!(result.is_ok(), valid);
    if let Err(err) = result {
        assert!(err.message.contains("logp_") || err.message.contains("char_confidences"));
    }
}

#[test]
fn published_file_and_live_vectors_agree() {
    compare(include_bytes!("../../../spec/conformance/fep-0001/f07-evidence-valid.jsonl"), true);
    compare(include_bytes!("../../../spec/conformance/fep-0001/f12-logp-positive.jsonl"), false);
    compare(include_bytes!("../../../spec/conformance/fep-0001/f13-logp-string.jsonl"), false);
}

#[test]
fn explicit_null_and_tolerance_in_a_later_candidate() {
    let source = include_str!("../../../spec/conformance/fep-0001/f12-logp-positive.jsonl");
    for (field, valid) in [
        (r#""logp_acoustic":null"#, false),
        (r#""char_confidences":null"#, false),
        (r#""logp_lm":1e-9"#, true),
        (r#""logp_lm":1.01e-9"#, false),
        (r#""logp_lm":-3"#, true),
    ] {
        let text = source.replace(r#""logp_acoustic": 0.5"#, &format!(r#""logp_acoustic":-1}},{{"text":"b","score":-2,{field}"#));
        assert_ne!(source, text);
        compare(text.as_bytes(), valid);
    }
}

#[test]
fn typed_writer_rejects_before_emission_and_allows_corrected_id() {
    let mut lines = Vec::new();
    let mut writer = NtsWriter::new(|line| lines.push(line.to_owned()), WriterOptions::new("generated")).unwrap();
    let mut item = NbestItem::new("a\u{1f642}", -1.);
    item.char_confidences = Some(vec![0., 1.]);
    for (acoustic, lm) in [(0.01, 0.), (-1., f64::INFINITY), (f64::NAN, -1.)] {
        item.logp_acoustic = Some(acoustic);
        item.logp_lm = Some(lm);
        assert!(writer.hypothesis(&[item.clone()], true, Some("retry"), "none", None).is_err());
    }
    item.logp_acoustic = Some(-1.);
    item.logp_lm = Some(0.);
    writer.hypothesis(&[item], true, Some("retry"), "none", None).unwrap();
    writer.end().unwrap();
    assert_eq!(lines.len(), 3);
    compare(lines.join("\n").as_bytes(), true);
}
