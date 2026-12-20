//! Strict JSON for derived ghost state events, contract v1.
//! Both the JSON helpers and direct Serde calls validate the event.
//!
//! Pass one original line to `StateEvent::from_json` so duplicate keys are visible.
//! The writer returns a compact object without a trailing newline.
//!
//! ```
//! use fidetype_ghost::{SourceKind, StateEvent, StateName, CONTRACT_VERSION};
//!
//! let event = StateEvent {
//!     contract: CONTRACT_VERSION.into(),
//!     state: StateName::Surprise,
//!     p: 0.6,
//!     abstain: true,
//!     calibration_id: "demo".into(),
//!     sources: vec![SourceKind::Synthetic],
//!     t0: 10.0,
//!     t1: 10.8,
//!     t_emit: 10.85,
//!     model: "stub".into(),
//!     model_version: "0".into(),
//!     provenance: Default::default(),
//! };
//! let line = event.to_json()?;
//! assert_eq!(StateEvent::from_json(&line)?, event);
//! # Ok::<(), serde_json::Error>(())
//! ```

#![forbid(unsafe_code)]

use serde::de::{self, value::MapAccessDeserializer, MapAccess, Visitor};
use serde::{Deserialize, Deserializer, Serialize, Serializer};
use std::collections::BTreeMap;
use std::fmt;

pub const CONTRACT_VERSION: &str = "1";

// A normal Serde unit enum also accepts an object such as {"error": null}.
// Require a string and keep the spelling in one place for both directions.
macro_rules! string_enum {
    ($name:ident { $($variant:ident => $text:literal),+ $(,)? }) => {
        #[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
        #[serde(try_from = "String")]
        pub enum $name {
            $(#[serde(rename = $text)] $variant),+
        }

        impl TryFrom<String> for $name {
            type Error = &'static str;

            fn try_from(value: String) -> Result<Self, &'static str> {
                match value.as_str() {
                    $($text => Ok(Self::$variant),)+
                    _ => Err(concat!("unknown ", stringify!($name))),
                }
            }
        }
    };
}

string_enum!(StateName {
    Error => "error",
    Surprise => "surprise",
    Confirm => "confirm",
    Workload => "workload",
    Attention => "attention",
    Mattered => "mattered",
});

string_enum!(SourceKind {
    Eeg => "eeg",
    Emg => "emg",
    Gaze => "gaze",
    Face => "face",
    Behaviour => "behaviour",
    Ai => "ai",
    Synthetic => "synthetic",
});

/// A derived state in an LSL clock window. Times are in seconds.
#[derive(Clone, Debug, PartialEq)]
pub struct StateEvent {
    pub contract: String,
    pub state: StateName,
    pub p: f64,
    /// When true, retain the probability but do not act on it.
    pub abstain: bool,
    pub calibration_id: String,
    pub sources: Vec<SourceKind>,
    pub t0: f64,
    pub t1: f64,
    pub t_emit: f64,
    pub model: String,
    pub model_version: String,
    pub provenance: BTreeMap<String, String>,
}

impl StateEvent {
    /// Read exactly one JSON object.
    pub fn from_json(json: &str) -> serde_json::Result<Self> {
        serde_json::from_str(json)
    }

    /// Validate and write one JSON object.
    pub fn to_json(&self) -> serde_json::Result<String> {
        serde_json::to_string(self)
    }

    pub fn validate(&self) -> Result<(), &'static str> {
        if self.contract != CONTRACT_VERSION {
            return Err("expected contract version 1");
        }
        if !(0.0..=1.0).contains(&self.p) {
            return Err("p must be in [0, 1]");
        }
        if self.sources.is_empty() {
            return Err("sources must be nonempty");
        }
        if !self.t0.is_finite() || !self.t1.is_finite() || !self.t_emit.is_finite() {
            return Err("times must be finite");
        }
        if self.t1 < self.t0 {
            return Err("t1 must not precede t0");
        }
        Ok(())
    }
}

// Keep the derived field codec private so callers cannot bypass validation.
#[derive(Serialize, Deserialize)]
#[serde(remote = "StateEvent", deny_unknown_fields)]
struct Wire {
    contract: String,
    state: StateName,
    p: f64,
    abstain: bool,
    calibration_id: String,
    sources: Vec<SourceKind>,
    t0: f64,
    t1: f64,
    t_emit: f64,
    model: String,
    model_version: String,
    #[serde(deserialize_with = "read_provenance")]
    provenance: BTreeMap<String, String>,
}

impl Serialize for StateEvent {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        self.validate().map_err(serde::ser::Error::custom)?;
        Wire::serialize(self, serializer)
    }
}

impl<'de> Deserialize<'de> for StateEvent {
    fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        struct EventObject;

        impl<'de> Visitor<'de> for EventObject {
            type Value = StateEvent;

            fn expecting(&self, f: &mut fmt::Formatter) -> fmt::Result {
                f.write_str("a StateEvent object")
            }

            fn visit_map<M: MapAccess<'de>>(self, map: M) -> Result<StateEvent, M::Error> {
                let event = Wire::deserialize(MapAccessDeserializer::new(map))?;
                event.validate().map_err(de::Error::custom)?;
                Ok(event)
            }
        }

        // A derived struct alone also accepts a positional array.
        deserializer.deserialize_map(EventObject)
    }
}

fn read_provenance<'de, D: Deserializer<'de>>(
    deserializer: D,
) -> Result<BTreeMap<String, String>, D::Error> {
    struct Provenance;

    impl<'de> Visitor<'de> for Provenance {
        type Value = BTreeMap<String, String>;

        fn expecting(&self, f: &mut fmt::Formatter) -> fmt::Result {
            f.write_str("a provenance object with unique string keys and string values")
        }

        fn visit_map<M: MapAccess<'de>>(self, mut map: M) -> Result<Self::Value, M::Error> {
            let mut pairs = BTreeMap::new();
            while let Some((key, value)) = map.next_entry()? {
                if pairs.insert(key, value).is_some() {
                    return Err(de::Error::custom("duplicate provenance key"));
                }
            }
            Ok(pairs)
        }
    }

    deserializer.deserialize_map(Provenance)
}
