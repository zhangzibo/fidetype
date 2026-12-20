use fidetype_ghost::{SourceKind, StateEvent, StateName, CONTRACT_VERSION};
use serde::Deserialize;
use serde_json::{json, value::RawValue, Value};

#[derive(Deserialize)]
struct Vectors {
    valid: Vec<Box<RawValue>>,
    invalid: Vec<Box<RawValue>>,
}

#[test]
fn shared_conformance_vectors() {
    let vectors: Vectors = serde_json::from_str(include_str!(
        "../../../../spec/conformance/ghost/state-events.json"
    ))
    .unwrap();
    assert!(!vectors.valid.is_empty() && !vectors.invalid.is_empty());
    for input in vectors.valid {
        let event = StateEvent::from_json(input.get()).unwrap();
        let encoded = event.to_json().unwrap();
        assert_eq!(StateEvent::from_json(&encoded).unwrap(), event);

        // JSON integers and floats both represent numbers in these four fields.
        let mut expected: Value = serde_json::from_str(input.get()).unwrap();
        for key in ["p", "t0", "t1", "t_emit"] {
            expected[key] = json!(expected[key].as_f64().unwrap());
        }
        assert_eq!(serde_json::from_str::<Value>(&encoded).unwrap(), expected);
    }
    for invalid in vectors.invalid {
        assert!(StateEvent::from_json(invalid.get()).is_err(), "{invalid}");
    }
}

const EVENT: &str = r#"{
    "contract":"1","state":"error","p":0.5,"abstain":true,
    "calibration_id":"","sources":["eeg","ai","eeg"],
    "t0":-1,"t1":-1,"t_emit":-2,"model":"","model_version":"",
    "provenance":{"key":"\u03bb"}
}"#;

#[test]
fn preserves_abstention_repeated_sources_and_independent_emit_time() {
    let mut event = StateEvent::from_json(EVENT).unwrap();
    assert_eq!(event.contract, CONTRACT_VERSION);
    assert_eq!(event.state, StateName::Error);
    assert!(event.abstain);
    assert_eq!(event.p, 0.5);
    assert_eq!(
        event.sources,
        [SourceKind::Eeg, SourceKind::Ai, SourceKind::Eeg]
    );
    assert_eq!(event.provenance["key"], "λ");
    assert_eq!((event.t0, event.t1, event.t_emit), (-1.0, -1.0, -2.0));
    event.t0 = -f64::MAX;
    event.t1 = f64::MAX;
    event.t_emit = f64::from_bits(1);
    event.p = 0.12345678901234567;
    let line = event.to_json().unwrap();
    assert_eq!(StateEvent::from_json(&line).unwrap(), event);
}

#[test]
fn every_field_is_required_and_non_null() {
    let event: Value = serde_json::from_str(EVENT).unwrap();
    let fields = event.as_object().unwrap();
    assert_eq!(fields.len(), 12);
    for key in fields.keys() {
        let mut input = event.clone();
        input.as_object_mut().unwrap().remove(key);
        assert!(StateEvent::from_json(&input.to_string()).is_err(), "{key}");
        input[key] = Value::Null;
        assert!(StateEvent::from_json(&input.to_string()).is_err(), "{key}");
    }
}

#[test]
fn rejects_coercions_and_alternate_serde_encodings() {
    let positional = r#"["1","error",0.5,true,"",["eeg"],-1,-1,-2,"","",{}]"#;
    assert!(StateEvent::from_json(positional).is_err());
    let event: Value = serde_json::from_str(EVENT).unwrap();
    for (key, value) in [
        ("contract", json!("2")),
        ("state", json!({"error": null})),
        ("state", json!(0)),
        ("state", json!("Error")),
        ("sources", json!([{"eeg": null}])),
        ("sources", json!(["eeg", "other"])),
        ("sources", json!("eeg")),
        ("sources", json!([0])),
        ("calibration_id", json!(1)),
        ("model_version", json!(0)),
        ("abstain", json!("true")),
        ("p", json!("0.5")),
        ("p", json!(-0.01)),
        ("t1", json!(false)),
        ("t_emit", json!("0")),
        ("provenance", json!([["key", "value"]])),
        ("provenance", json!({"key": {}})),
        ("extra", json!(null)),
    ] {
        let mut input = event.clone();
        input[key] = value;
        assert!(StateEvent::from_json(&input.to_string()).is_err(), "{input}");
        assert!(serde_json::from_value::<StateEvent>(input).is_err());
    }
}

#[test]
fn rejects_ambiguous_or_malformed_json() {
    for input in [
        EVENT.replace(r#""p":0.5"#, r#""p":0.5,"p":1"#),
        EVENT.replace(r#""key":"#, r#""key":"a","\u006bey":"#),
        format!("{EVENT} null"),
        EVENT.replace("0.5", "NaN"),
        EVENT.replace("0.5", "Infinity"),
        EVENT.replace("-2", "1e999"),
    ] {
        assert!(StateEvent::from_json(&input).is_err(), "{input}");
    }
}

#[test]
fn revalidates_before_serialization() {
    fn reject(change: impl FnOnce(&mut StateEvent)) {
        let mut bad = StateEvent::from_json(EVENT).unwrap();
        change(&mut bad);
        assert!(bad.to_json().is_err());
        assert!(serde_json::to_value(&bad).is_err());
    }

    for x in [f64::NAN, f64::NEG_INFINITY, f64::INFINITY] {
        reject(|e| e.p = x);
        reject(|e| e.t0 = x);
        reject(|e| e.t1 = x);
        reject(|e| e.t_emit = x);
    }
    reject(|e| e.p = -0.1);
    reject(|e| e.p = 1.1);
    reject(|e| e.t1 = -2.0);
    reject(|e| e.sources.clear());
    reject(|e| e.contract = "2".into());
}
