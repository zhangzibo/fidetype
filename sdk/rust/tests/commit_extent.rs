use fidetype::json::parse_json_opts;
use fidetype::trust::{commit_extent, has_invalid_word_count, CommitExtent, DecisionKind, DecisionTracker};
use fidetype::{parse_json, Value};

#[test]
fn shared_python_typescript_extent_vectors() {
    let data = parse_json_opts(include_str!("../../typescript/test/commit-extent-vectors.json"), true).unwrap();
    for row in data.as_obj().unwrap().get("vectors").as_arr().unwrap() {
        let row = row.as_obj().unwrap();
        let id = row.get("id").as_str().unwrap();
        let event = row.get("event").as_obj().unwrap();
        let expected = match row.get("expected") {
            Value::Null => None,
            Value::Str(s) if s == "full" => Some(CommitExtent::Full),
            Value::Str(s) if s == "prefix" => Some(CommitExtent::Prefix),
            _ => panic!("unexpected extent for {id}"),
        };
        assert_eq!(commit_extent(event), expected, "{id}");

        // The shared classifier fixtures can omit tracker inputs. Exercise the
        // same marks on a complete consumer event as well.
        if expected.is_some() && !event.has("schema") {
            let mut valid = parse_json(r#"{"type":"trust_decision","action":"COMMIT","is_final":true,"utterance":0,"seq":0,"p_top1":0.9,"score_semantics":"calibrated_prob"}"#).unwrap();
            let valid = valid.as_obj_mut().unwrap();
            for key in ["complete", "n_words_committed", "n_words_top1", "commit_unit"] {
                if let Some(v) = event.get_opt(key) {
                    valid.insert(key, v.clone());
                }
            }
            // NTS 1.0 RC5 (FEP-0013, TD-F2): a wrong-typed extent field makes the decision invalid.
            let rc5_invalid = !fidetype::profiles::fep0001::td_format_errors(valid).is_empty();
            let d = DecisionTracker::new().push(valid);
            if rc5_invalid {
                assert_eq!(d.kind, DecisionKind::Invalid, "{id}");
                continue;
            }
            assert_eq!(d.kind, DecisionKind::Commit, "{id}: {:?}", d.errors);
            assert_eq!(d.extent, expected, "{id}");
            assert!(!d.forward && d.committed.is_none(), "{id}: redacted text");
        }
    }
}

#[test]
fn validated_consumer_filters_extent_and_keeps_committed_text() {
    use CommitExtent::Full;
    let base = r#""type":"trust_decision","seq":0,"utterance":0,"p_top1":0.9,"score_semantics":"calibrated_prob","shown":["one"]"#;
    let line = |fields: &str| format!("{{{base},{fields}}}");
    let full = line(r#""action":"COMMIT","is_final":true"#);
    let mut tracker = DecisionTracker::new();
    let d = tracker.push_text(&full);
    assert_eq!((d.extent, d.committed.as_deref(), d.forward), (Some(Full), Some("one"), true));
    assert_eq!(tracker.push_text(&full).extent, None); // duplicate final

    // NTS 1.0 RC5 (FEP-0013, TD-F2): a count above 2^53 - 1 or in exponent notation is a format error.
    for fields in [
        r#""action":"COMMIT","is_final":true,"n_words_committed":9007199254740993,"n_words_top1":9007199254740992"#,
        r#""action":"COMMIT","is_final":true,"n_words_committed":1e20,"n_words_top1":1e20"#,
        r#""action":"COMMIT","is_final":true,"n_words_top1":"2""#,
    ] {
        let d = DecisionTracker::new().push_text(&line(fields));
        assert_eq!((d.kind, d.extent, d.forward), (DecisionKind::Invalid, None, false), "{fields}");
        assert!(!d.errors.is_empty(), "{fields}");
    }
    for (fields, expected) in [
        (r#""action":"COMMIT","is_final":false,"complete":true"#, None),
        (r#""action":"OFFER","is_final":true,"complete":true"#, None),
    ] {
        let d = DecisionTracker::new().push_text(&line(fields));
        assert!(d.errors.is_empty(), "{fields}: {:?}", d.errors);
        assert_eq!(d.extent, expected, "{fields}");
    }
    let d = DecisionTracker::new().push_text(&line(r#""action":"COMMIT","is_final":true,"n_words_top1":"2""#));
    assert!(has_invalid_word_count(&d.event));
    assert_eq!(DecisionTracker::new().push_text("[").extent, None);
    for non_text in [
        r#"{"type":"trust_decision","profile":"intent","session":"s","seq":0,"unit":0,"is_final":true,"action":"COMMIT","intent":"open","risk_class":"safe","p_top1":0.9,"score_semantics":"calibrated_prob","complete":true}"#,
        r#"{"type":"trust_decision","profile":"control","session":"s","seq":0,"tick":0,"is_final":true,"action":"COMMIT","state":"attenuate","velocity":[30,-9],"raw":[40,-12],"gain":0.75,"units":"mm/s","reasons":["shrunk"],"p_top1":null,"score_semantics":"none","engagement":1,"v_max":400,"ttl_s":0.06,"complete":true}"#,
    ] {
        let d = DecisionTracker::new().push_text(non_text);
        assert_eq!(d.kind, DecisionKind::Commit, "{:?}", d.errors);
        assert!(d.forward && d.extent.is_none());
    }
}
