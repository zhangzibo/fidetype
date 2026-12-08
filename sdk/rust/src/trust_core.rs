//! On-device trust decisions: apply a calibrated trust guard to one n-best
//! list and return COMMIT, a prefix COMMIT, OFFER or WITHHOLD.
//!
//! The Python toolkit calibrates the guard (`fidetype.trust.calibrate`) and
//! exports it as a small JSON bundle (`fidetype.trust-core/0.1`, written by
//! `python -m fidetype.trust.core_export`). This module loads that bundle and
//! makes the same decision as `TrustGuard.decide` on n-best input.
//! [`TrustCore::decide_frames`] also accepts calibrated-guard inputs for the
//! built-in CTC character prefix beam (see [`ctc`]). It needs
//! only `alloc` and `libm`: no operating system, no file system.
//!
//! The steps are those of the Python reference, in the same order:
//!
//! 1. Normalise the texts (single spaces), merge equal texts (best score
//!    kept) and sort by score, best first.
//! 2. Calibrate: sentence posteriors `softmax(score / T_s)`, character
//!    confidences `sigmoid(logit(c) / T_c)`.
//! 3. Conformal sentence set (LAC or APS score).
//! 4. Hallucination-guard risk (low-evidence share, n-best word agreement).
//! 5. Threshold policy, then the commit gate.
//! 6. Optional learned commit score (whole sentence or longest word prefix).
//! 7. Optional offer gates (an OFFER becomes WITHHOLD without evidence of signal).
//!
//! Parity: the actions, texts and word counts equal the Python reference on
//! every golden vector (`tests/trust_core/`). The numbers (`p_top1`,
//! `guard_risk`, `commit_score`) agree within 1e-12 absolute: `exp` and
//! `log` come from `libm`, not from the C library that NumPy uses, and NumPy
//! sums some vectors in another order (BLAS dot products).
//!
//! ```
//! use fidetype::trust_core::{Action, Hypothesis, TrustCore};
//! let core = TrustCore::from_json(r#"{"schema":"fidetype.trust-core/0.1","config_id":"tcfg-demo",
//!   "policy":{"commit_p":0.8},
//!   "commit_gate":{"min_chars":1,"min_words":0,"max_guard_risk":1.0}}"#).unwrap();
//! let d = core.decide(&[Hypothesis::new("hello world", -1.0), Hypothesis::new("hello word", -4.0)], None).unwrap();
//! assert_eq!(d.action, Action::Commit);
//! assert_eq!(d.text.as_deref(), Some("hello world"));
//! ```

use alloc::format;
use alloc::string::{String, ToString};
use alloc::vec;
use alloc::vec::Vec;

use crate::json::{parse_json, py_space, py_split, Map, Value};

pub mod ctc;
pub mod fixed;
mod words;
use words::WordPolicy;

/// Schema tag of a trust-core bundle.
pub const CORE_SCHEMA: &str = "fidetype.trust-core/0.1";

/// A bundle that this version cannot apply, or an input that the Python reference rejects.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct CoreError(pub String);

impl core::fmt::Display for CoreError {
    fn fmt(&self, f: &mut core::fmt::Formatter<'_>) -> core::fmt::Result {
        f.write_str(&self.0)
    }
}

fn err<T>(msg: impl Into<String>) -> Result<T, CoreError> {
    Err(CoreError(msg.into()))
}

/// What the application does with the decision.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Action {
    /// Type `text` (the whole top-1 text, or its first `n_words_committed` words).
    Commit,
    /// Show `choices` and let the user select one.
    Offer,
    /// Type nothing.
    Withhold,
}

impl Action {
    pub fn name(self) -> &'static str {
        match self {
            Action::Commit => "commit",
            Action::Offer => "offer",
            Action::Withhold => "withhold",
        }
    }
}

/// The action of the policy (the `action` of an NTS `trust_decision`).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum RawAction {
    Commit,
    Offer,
    Ask,
    Abstain,
    OfferWords,
}

impl RawAction {
    pub fn name(self) -> &'static str {
        match self {
            RawAction::Commit => "COMMIT",
            RawAction::Offer => "OFFER",
            RawAction::Ask => "ASK",
            RawAction::Abstain => "ABSTAIN",
            RawAction::OfferWords => "OFFER_WORDS",
        }
    }
    fn user(self) -> Action {
        match self {
            RawAction::Commit => Action::Commit,
            RawAction::Offer | RawAction::OfferWords => Action::Offer,
            RawAction::Ask | RawAction::Abstain => Action::Withhold,
        }
    }
}

/// Which rule made the decision.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Reason {
    /// No text in the n-best list.
    NoCandidate,
    /// `guard_risk >= abstain_risk`.
    GuardRisk,
    /// `p_top1 >= commit_p` (and the guard and set limits pass).
    Confident,
    /// The conformal set is small enough to offer.
    ConformalSet,
    /// Offer the word choices or final fallback candidates.
    FinalOffer,
    /// Last attempt: withhold.
    FinalWithhold,
    /// Not the last attempt: ask the user to try again.
    Retry,
    /// The commit gate stopped a commit (empty text, too few words, guard risk too high).
    CommitGate,
    /// The learned commit score passed its threshold.
    LearnedScore,
    /// The learned score (or no prefix) did not pass its threshold.
    LowScore,
    /// The longest certified word prefix was committed.
    PrefixScore,
    /// An offer gate found no evidence of signal.
    OfferGate,
}

/// One n-best item from the decoder.
#[derive(Debug, Clone, Copy)]
pub struct Hypothesis<'a> {
    pub text: &'a str,
    /// Total decoder score, log domain, higher is better.
    pub score: f64,
    /// Log-probability of the text under the signal only (<= 0), if known.
    pub logp_acoustic: Option<f64>,
    /// Log-probability of the text under the language model only (<= 0), if known.
    pub logp_lm: Option<f64>,
    /// One acoustic posterior in [0, 1] per character (Unicode code point) of `text`, if known.
    pub char_confidences: Option<&'a [f64]>,
}

impl<'a> Hypothesis<'a> {
    pub fn new(text: &'a str, score: f64) -> Self {
        Hypothesis { text, score, logp_acoustic: None, logp_lm: None, char_confidences: None }
    }
}

/// A highlighted slot of the offered top sentence. An empty alternative deletes a word.
#[derive(Debug, Clone, PartialEq)]
pub struct WordChoice {
    pub index: usize,
    pub word: String,
    pub alternatives: Vec<String>,
    pub confidence: f64,
}

/// The decision for one utterance (the fields of the Python `TrustResult`).
#[derive(Debug, Clone, PartialEq)]
pub struct Decision {
    pub action: Action,
    pub raw_action: RawAction,
    /// The committed text (only for `Action::Commit`).
    pub text: Option<String>,
    /// The texts shown: the committed text, the offered texts, or none.
    pub choices: Vec<String>,
    /// Editable slots of `choices[0]`, present only for `RawAction::OfferWords`.
    pub word_choices: Vec<WordChoice>,
    /// Calibrated posterior of the top-1 text (0 without a candidate).
    pub p_top1: f64,
    /// Hallucination-guard risk in [0, 1].
    pub guard_risk: f64,
    /// The learned commit score (bundles with a learned score only; `None` if no prefix was scored).
    pub commit_score: Option<f64>,
    /// Words in `text` (commit only).
    pub n_words_committed: Option<usize>,
    /// Commit only: `false` if only a prefix of the top-1 text was committed.
    pub complete: Option<bool>,
    pub reason: Reason,
}

// ---------------------------------------------------------------------------
// configuration
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, Copy, PartialEq)]
enum ConfScore {
    Lac,
    Aps,
}

#[derive(Debug, Clone, Copy, PartialEq)]
enum Combine {
    Max,
    Mean,
}

#[derive(Debug, Clone)]
struct GuardCfg {
    low_conf_threshold: f64,
    consistency_k: usize,
    w_evidence: f64,
    w_consistency: f64,
    combine: Combine,
}

#[derive(Debug, Clone)]
struct PolicyCfg {
    words: Option<WordPolicy>,
    commit_p: f64,
    commit_max_risk: f64,
    commit_max_set: Option<usize>,
    offer_max_k: usize,
    abstain_risk: f64,
    fallback_offer: bool,
}

#[derive(Debug, Clone)]
struct Gate {
    min_chars: usize,
    min_words: usize,
    max_guard_risk: Option<f64>,
}

#[derive(Debug, Clone, Copy, PartialEq)]
enum Unit {
    Sentence,
    Prefix,
}

#[derive(Debug, Clone)]
struct Score {
    unit: Unit,
    mean: Vec<f64>,
    scale: Vec<f64>,
    coef: Vec<f64>,
    intercept: f64,
    lo: Vec<f64>,
    hi: Vec<f64>,
    threshold: f64,
}

#[derive(Debug, Clone, Copy, PartialEq)]
enum OfferFeature {
    PTop1,
    Safety,
    Margin,
    ConfMean,
}

#[derive(Debug, Clone)]
struct OfferGate {
    feature: OfferFeature,
    sign: f64,
    threshold: f64,
}

/// A loaded trust-core bundle. Make it with [`TrustCore::from_json`].
#[derive(Debug, Clone)]
pub struct TrustCore {
    /// Content id of the frozen trust configuration (`tcfg-...`): cite it in the decision log.
    pub config_id: String,
    /// `config_id`, plus `+ogate-...` if the guard has offer gates.
    pub guard_id: String,
    /// `"nbest"` or `"logits"` (a logits guard: your decoder must give the n-best list that the guard was calibrated with).
    pub input_kind: String,
    builtin_frame_temperature: Option<f64>,
    sentence_t: f64,
    char_t: f64,
    conf_q: f64,
    conf_score: ConfScore,
    conf_marginal: bool,
    guard: GuardCfg,
    use_guard: bool,
    policy: PolicyCfg,
    gate: Option<Gate>,
    score: Option<Score>,
    offer_gates: Vec<OfferGate>,
    final_attempt: bool,
    max_commit_words: Option<usize>,
}

/// Features of the sentence score, in order (Python `commit_score.FEATURES`).
const N_SENT: usize = 13;
/// Features of the prefix score (Python `commit_score.PREFIX_FEATURES`).
const N_PREFIX: usize = 16;
// sentence feature indices
const F_P: usize = 0;
const F_LOGIT: usize = 1;
const F_MARGIN: usize = 2;
const F_ENT: usize = 3;
const F_AGREE: usize = 4;
const F_CC_MEAN: usize = 5;
const F_CC_MIN: usize = 6;
const F_RISK: usize = 7;
const F_LOGW: usize = 8;
const F_AC: usize = 9;
const F_LM: usize = 10;
const F_GAP: usize = 11;
const F_FPC: usize = 12;
/// Names of the sentence features (a bundle that lists other names is refused).
const SENT_NAMES: [&str; N_SENT] = [
    "p_top1", "logit_p_top1", "margin", "nbest_entropy", "word_agreement", "char_conf_mean", "char_conf_min",
    "guard_risk", "log_n_words", "acoustic_per_char", "lm_per_word", "acoustic_gap", "frames_per_char",
];
/// Names of the prefix features.
const PREFIX_NAMES: [&str; N_PREFIX] = [
    "prefix_mass", "prefix_agree_min", "prefix_agree_mean", "prefix_char_conf_mean", "prefix_char_conf_min",
    "prefix_log_words", "prefix_share", "complete", "p_top1", "nbest_entropy", "guard_risk", "acoustic_per_char",
    "lm_per_word", "acoustic_gap", "frames_per_char", "log_n_words",
];
/// The sentence features copied into prefix columns 8..16 (Python `PREFIX_FEATURES[8:]`).
const PREFIX_COPY: [usize; 8] = [F_P, F_ENT, F_RISK, F_AC, F_LM, F_GAP, F_FPC, F_LOGW];

fn num(v: &Value, what: &str) -> Result<f64, CoreError> {
    match v {
        Value::Num(x, _) => Ok(*x),
        Value::Str(s) if s == "inf" => Ok(f64::INFINITY),
        Value::Str(s) if s == "-inf" => Ok(f64::NEG_INFINITY),
        Value::Str(s) if s == "nan" => Ok(f64::NAN),
        _ => err(format!("{}: expected a number, got {}", what, v.type_name())),
    }
}

fn num_or(m: &Map, k: &str, d: f64) -> Result<f64, CoreError> {
    match m.get_opt(k) {
        None | Some(Value::Null) => Ok(d),
        Some(v) => num(v, k),
    }
}

fn uint(v: &Value, what: &str) -> Result<usize, CoreError> {
    match v {
        Value::Num(x, _) if *x >= 0.0 && *x == libm::floor(*x) && *x < 1e15 => Ok(*x as usize),
        _ => err(format!("{}: expected a non-negative integer", what)),
    }
}

fn uint_or(m: &Map, k: &str, d: usize) -> Result<usize, CoreError> {
    match m.get_opt(k) {
        None => Ok(d),
        Some(v) => uint(v, k),
    }
}

fn vec_num(v: &Value, n: usize, what: &str, null: f64) -> Result<Vec<f64>, CoreError> {
    let a = v.as_arr().ok_or_else(|| CoreError(format!("{}: expected a list", what)))?;
    if a.len() != n {
        return err(format!("{}: expected {} values, got {}", what, n, a.len()));
    }
    a.iter().map(|x| if x.is_null() { Ok(null) } else { num(x, what) }).collect()
}

fn obj<'a>(m: &'a Map, k: &str) -> Result<Option<&'a Map>, CoreError> {
    match m.get_opt(k) {
        None | Some(Value::Null) => Ok(None),
        Some(Value::Obj(o)) => Ok(Some(o)),
        Some(v) => err(format!("{}: expected an object, got {}", k, v.type_name())),
    }
}

/// Refuse a key that this version does not know (`what`: the object, for the message).
fn known_keys(m: &Map, known: &[&str], what: &str) -> Result<(), CoreError> {
    for k in m.keys() {
        if !known.contains(&k) {
            return err(format!("unknown key {:?} in {} (a newer bundle version?)", k, what));
        }
    }
    Ok(())
}

/// A boolean field: absent gives `d`; any value that is not `true` or `false` is an error.
fn bool_or(m: &Map, k: &str, d: bool) -> Result<bool, CoreError> {
    match m.get_opt(k) {
        None => Ok(d),
        Some(Value::Bool(b)) => Ok(*b),
        Some(v) => err(format!("{}: expected true or false, got {}", k, v.type_name())),
    }
}

/// A string field: absent gives `d`; any value that is not a string is an error.
fn str_or<'a>(m: &'a Map, k: &str, d: &'a str) -> Result<&'a str, CoreError> {
    match m.get_opt(k) {
        None => Ok(d),
        Some(Value::Str(s)) => Ok(s.as_str()),
        Some(v) => err(format!("{}: expected a string, got {}", k, v.type_name())),
    }
}

impl TrustCore {
    /// Load a `fidetype.trust-core/0.1` bundle (JSON text).
    ///
    /// Missing optional fields take the defaults of the Python classes. The
    /// loader is strict: an unknown key at any level, a value of the wrong type,
    /// or a field that this version cannot apply (for example an external
    /// prefix scorer) gives an error, so a device never applies a guard in a different
    /// way than it was calibrated.
    ///
    /// The bundle must have a `commit_gate` with `min_chars >= 1` and a
    /// `max_guard_risk` in (0, 1], as every Python `TrustGuard` has: then the
    /// core never commits a blank text, and never commits at guard risk 1 while
    /// the guard is on (`use_guard`).
    pub fn from_json(text: &str) -> Result<Self, CoreError> {
        let v = parse_json(text).map_err(|e| CoreError(e.message))?;
        match v {
            Value::Obj(m) => Self::from_map(&m),
            _ => err("a trust-core bundle must be a JSON object"),
        }
    }

    /// Load a parsed bundle (the same rules as [`TrustCore::from_json`]).
    pub fn from_map(m: &Map) -> Result<Self, CoreError> {
        const KNOWN: [&str; 16] = [
            "schema", "config_id", "guard_id", "input_kind", "decoder", "sentence_temperature",
            "char_temperature", "conformal", "guard", "use_guard", "policy", "commit_gate", "commit_score",
            "offer_gates", "final_attempt", "note",
        ];
        if m.get("schema").as_str() != Some(CORE_SCHEMA) {
            return err(format!("not a trust-core bundle (schema {:?}, expected {:?})", m.get("schema").as_str(), CORE_SCHEMA));
        }
        known_keys(m, &KNOWN, "the bundle")?;
        let config_id = str_or(m, "config_id", "")?.to_string();
        let guard_id = match m.get_opt("guard_id") {
            None => config_id.clone(),
            Some(_) => str_or(m, "guard_id", "")?.to_string(),
        };
        let input_kind = str_or(m, "input_kind", "nbest")?.to_string();
        if input_kind != "nbest" && input_kind != "logits" {
            return err(format!("unknown input_kind {:?}", input_kind));
        }
        str_or(m, "note", "")?;
        let mut builtin_frame_temperature = None;
        if let Some(d) = obj(m, "decoder")? {
            known_keys(d, &["name", "frame_temperature"], "decoder")?;
            let name = str_or(d, "name", "")?;
            let temperature = num_or(d, "frame_temperature", 1.0)?;
            if input_kind == "logits" && name == "builtin:ctc-prefix-beam-16"
                && matches!(d.get("frame_temperature"), Value::Num(..))
                && temperature.is_finite() && temperature > 0.0 {
                builtin_frame_temperature = Some(temperature);
            }
        }
        let sentence_t = num_or(m, "sentence_temperature", 1.0)?;
        let char_t = num_or(m, "char_temperature", 1.0)?;
        if !(sentence_t > 0.0) || !(char_t > 0.0) {
            return err("temperatures must be > 0");
        }
        let (conf_q, conf_score, conf_marginal) = match obj(m, "conformal")? {
            None => (f64::NAN, ConfScore::Lac, false),
            Some(c) => {
                known_keys(c, &["q", "score", "mode"], "conformal")?;
                let score = match str_or(c, "score", "lac")? {
                    "lac" => ConfScore::Lac,
                    "aps" => ConfScore::Aps,
                    s => return err(format!("unknown conformal score {:?}", s)),
                };
                let marginal = match str_or(c, "mode", "conditional")? {
                    "conditional" => false,
                    "marginal" => true,
                    s => return err(format!("unknown conformal mode {:?}", s)),
                };
                (num_or(c, "q", f64::NAN)?, score, marginal)
            }
        };
        let empty = Map::new();
        let g = obj(m, "guard")?.unwrap_or(&empty);
        known_keys(g, &["low_conf_threshold", "consistency_k", "w_evidence", "w_consistency", "combine"], "guard")?;
        let guard = GuardCfg {
            low_conf_threshold: num_or(g, "low_conf_threshold", 0.5)?,
            consistency_k: uint_or(g, "consistency_k", 5)?,
            w_evidence: num_or(g, "w_evidence", 1.0)?,
            w_consistency: num_or(g, "w_consistency", 1.0)?,
            combine: match str_or(g, "combine", "max")? {
                "max" => Combine::Max,
                "mean" => Combine::Mean,
                s => return err(format!("unknown guard combine {:?}", s)),
            },
        };
        let use_guard = bool_or(m, "use_guard", true)?;
        let p = obj(m, "policy")?.unwrap_or(&empty);
        known_keys(
            p,
            &["commit_p", "commit_max_risk", "commit_max_set", "offer_max_k", "abstain_risk", "final_fallback",
              "offer_words", "word_conf_threshold", "offer_words_min_conf", "offer_words_k",
              "offer_words_max_slots", "word_max_alternatives"],
            "policy",
        )?;
        let words = if bool_or(p, "offer_words", false)? {
            let threshold = num_or(p, "word_conf_threshold", 0.9)?;
            let min_conf = num_or(p, "offer_words_min_conf", 0.0)?;
            if !threshold.is_finite() || !min_conf.is_finite() { return err("word confidence thresholds must be finite"); }
            Some(WordPolicy { threshold, min_conf, shown: uint_or(p, "offer_words_k", 3)?,
                retained: uint_or(p, "word_max_alternatives", 5)?,
                max_slots: match p.get_opt("offer_words_max_slots") {
                    None | Some(Value::Null) => None,
                    Some(v) => Some(uint(v, "offer_words_max_slots")?),
                },
            })
        } else {
            if ["word_conf_threshold", "offer_words_min_conf", "offer_words_k", "offer_words_max_slots", "word_max_alternatives"]
                .iter().any(|k| p.get_opt(k).is_some()) { return err("word choice settings require offer_words"); }
            None
        };
        let policy = PolicyCfg {
            words,
            commit_p: num_or(p, "commit_p", 0.8)?,
            commit_max_risk: num_or(p, "commit_max_risk", 1.0)?,
            commit_max_set: match p.get_opt("commit_max_set") {
                None | Some(Value::Null) => None,
                Some(v) => Some(uint(v, "commit_max_set")?),
            },
            offer_max_k: uint_or(p, "offer_max_k", 5)?,
            abstain_risk: num_or(p, "abstain_risk", 1.01)?,
            fallback_offer: match str_or(p, "final_fallback", "offer")? {
                "offer" => true,
                "abstain" => false,
                s => return err(format!("unknown final_fallback {:?}", s)),
            },
        };
        let gate = match obj(m, "commit_gate")? {
            None => return err("the bundle has no commit_gate (every trust guard needs one: no blank commit, \
                                no commit at guard risk 1)"),
            Some(c) => {
                known_keys(c, &["min_chars", "min_words", "max_guard_risk"], "commit_gate")?;
                let g = Gate {
                    min_chars: uint_or(c, "min_chars", 1)?,
                    min_words: uint_or(c, "min_words", 0)?,
                    max_guard_risk: match c.get_opt("max_guard_risk") {
                        None | Some(Value::Null) => None,
                        Some(v) => Some(num(v, "max_guard_risk")?),
                    },
                };
                if g.min_chars < 1 {
                    return err("commit_gate: min_chars must be >= 1 (a blank text is never committed)");
                }
                match g.max_guard_risk {
                    Some(r) if r > 0.0 && r <= 1.0 => {}
                    _ => return err("commit_gate: max_guard_risk must be a number in (0, 1] (no commit at guard risk 1)"),
                }
                g
            }
        };
        let score = match obj(m, "commit_score")? {
            None => None,
            Some(s) => {
                known_keys(s, &["unit", "features", "mean", "scale", "coef", "intercept", "lo", "hi", "threshold"],
                           "commit_score")?;
                let unit = match str_or(s, "unit", "sentence")? {
                    "sentence" => Unit::Sentence,
                    "prefix" => Unit::Prefix,
                    u => return err(format!("unknown commit-score unit {:?}", u)),
                };
                let n = if unit == Unit::Sentence { N_SENT } else { N_PREFIX };
                match s.get_opt("features") {
                    None => {}
                    Some(Value::Arr(fs)) => {
                        let names: &[&str] = if unit == Unit::Sentence { &SENT_NAMES } else { &PREFIX_NAMES };
                        if fs.len() != names.len() || fs.iter().zip(names).any(|(f, n)| f.as_str() != Some(*n)) {
                            return err("commit_score: this version knows other features (a newer bundle?)");
                        }
                    }
                    Some(v) => return err(format!("commit_score features: expected a list, got {}", v.type_name())),
                }
                let lo = match s.get_opt("lo") {
                    None | Some(Value::Null) => Vec::new(),
                    Some(v) if v.as_arr().is_some_and(|a| a.is_empty()) => Vec::new(),
                    Some(v) => vec_num(v, n, "lo", f64::NEG_INFINITY)?,
                };
                let hi = match s.get_opt("hi") {
                    None | Some(Value::Null) => Vec::new(),
                    Some(v) if v.as_arr().is_some_and(|a| a.is_empty()) => Vec::new(),
                    Some(v) => vec_num(v, n, "hi", f64::INFINITY)?,
                };
                if lo.len() != hi.len() {
                    return err("commit_score: lo and hi must both be given");
                }
                Some(Score {
                    unit,
                    mean: vec_num(s.get("mean"), n, "mean", f64::NAN)?,
                    scale: vec_num(s.get("scale"), n, "scale", f64::NAN)?,
                    coef: vec_num(s.get("coef"), n, "coef", f64::NAN)?,
                    intercept: num(s.get("intercept"), "intercept")?,
                    lo,
                    hi,
                    threshold: num_or(s, "threshold", f64::INFINITY)?,
                })
            }
        };
        let mut offer_gates = Vec::new();
        let gates: &[Value] = match m.get_opt("offer_gates") {
            None | Some(Value::Null) => &[],
            Some(Value::Arr(a)) => a,
            Some(v) => return err(format!("offer_gates: expected a list, got {}", v.type_name())),
        };
        for gv in gates {
            let go = gv.as_obj().ok_or_else(|| CoreError("offer_gates: expected objects".to_string()))?;
            known_keys(go, &["feature", "threshold"], "an offer gate")?;
            let name = match go.get_opt("feature") {
                Some(Value::Str(s)) => s.as_str(),
                _ => return err("offer gate feature: expected a string"),
            };
            let (base, sign) = match name.strip_prefix('-') {
                Some(b) => (b, -1.0),
                None => (name, 1.0),
            };
            let feature = match base {
                "p_top1" => OfferFeature::PTop1,
                "safety" => OfferFeature::Safety,
                "margin" => OfferFeature::Margin,
                "conf_mean" => OfferFeature::ConfMean,
                _ => return err(format!("offer-gate feature {:?} is not supported by the trust core", name)),
            };
            let threshold = num(go.get("threshold"), "offer gate threshold")?;
            if !threshold.is_finite() {
                return err("the offer-gate threshold must be finite");
            }
            offer_gates.push(OfferGate { feature, sign, threshold });
        }
        if score.is_some() && policy.commit_p.is_finite() {
            return err("a bundle with a learned commit score must have commit_p = inf");
        }
        let final_attempt = bool_or(m, "final_attempt", true)?;
        Ok(TrustCore {
            config_id,
            guard_id,
            input_kind,
            builtin_frame_temperature,
            sentence_t,
            char_t,
            conf_q,
            conf_score,
            conf_marginal,
            guard,
            use_guard,
            policy,
            gate: Some(gate),
            score,
            offer_gates,
            final_attempt,
            max_commit_words: None,
        })
    }

    /// Cap the words of a prefix commit (Python `TrustGuard.max_commit_words`). `None` (the default):
    /// no cap. With a cap `c`, a prefix bundle commits the first `min(k, c)` words of the top-1 text,
    /// where `k` is the longest certified prefix. Whether a decision commits does not change: it commits
    /// iff the first-word score (the monotone score of the first word) passes the threshold and the
    /// commit gate passes. `commit_score` is the score of the committed prefix (with `Some(1)`: the
    /// first-word score s_1), `n_words_committed` is `min(k, c)`, and `complete` is true only if that is
    /// every word of the top-1 text. `Some(1)` commits the first word only.
    ///
    /// The cap is not part of the bundle or of `config_id`. A cap must be positive and requires a
    /// learned prefix score ([`TrustCore::commits_prefixes`]) and `policy.commit_p = +inf`.
    pub fn with_max_commit_words(mut self, cap: Option<usize>) -> Result<Self, CoreError> {
        if cap == Some(0) {
            return err("max_commit_words must be None or an integer >= 1");
        }
        if cap.is_some() && !self.commits_prefixes() {
            return err("max_commit_words is only for a bundle with a learned prefix score");
        }
        if cap.is_some() && self.policy.commit_p != f64::INFINITY {
            return err("max_commit_words requires policy.commit_p = inf");
        }
        self.max_commit_words = cap;
        Ok(self)
    }

    /// The word cap of prefix commits (`None`: no cap). See [`TrustCore::with_max_commit_words`].
    pub fn max_commit_words(&self) -> Option<usize> {
        self.max_commit_words
    }

    /// True if the bundle has a learned prefix score (it can commit the first words of the top-1 text only).
    pub fn commits_prefixes(&self) -> bool {
        self.score.as_ref().is_some_and(|s| s.unit == Unit::Prefix)
    }

    /// True if [`TrustCore::decide`] needs `n_frames`: a logits bundle with a learned commit score
    /// (the score has the feature `frames_per_char`).
    pub fn needs_n_frames(&self) -> bool {
        self.input_kind == "logits" && self.score.is_some()
    }

    /// Decide on one n-best list.
    ///
    /// `n_frames` is the number of input frames of the utterance. Give it for a bundle with
    /// [`TrustCore::needs_n_frames`] (a logits guard with a learned commit score): without it the
    /// score would differ from the Python guard, so `decide` returns an error. Give `None` for an
    /// n-best bundle with a learned score (the Python guard has no frame count there either); a
    /// count there is an error too. Other bundles do not read `n_frames`.
    ///
    /// The list must not be empty. Scores must be finite; `logp_*` finite and <= 0;
    /// character confidences in [0, 1], one per character. These are the checks of the Python reference.
    pub fn decide(&self, hyps: &[Hypothesis<'_>], n_frames: Option<usize>) -> Result<Decision, CoreError> {
        if self.score.is_some() {
            if self.input_kind == "logits" && n_frames.is_none() {
                return err("this bundle (a logits guard with a learned commit score) needs n_frames");
            }
            if self.input_kind == "nbest" && n_frames.is_some() {
                return err("an n-best bundle with a learned commit score takes no n_frames (give None)");
            }
        }
        let nb = nbest(hyps)?;
        self.decide_nbest(&nb, n_frames)
    }

    fn decide_nbest(&self, raw: &[Cand], n_frames: Option<usize>) -> Result<Decision, CoreError> {
        // 2. calibration
        let scores: Vec<f64> = raw.iter().map(|c| c.score).collect();
        let post = posteriors(&scores, self.sentence_t);
        let cal: Vec<Cand> = if self.char_t == 1.0 {
            raw.to_vec()
        } else {
            raw.iter()
                .map(|c| Cand { cc: c.cc.iter().map(|&x| calibrate_conf(x, self.char_t)).collect(), ..c.clone() })
                .collect()
        };
        // 3. conformal set
        let (set, includes_other) = self.predict_set(&post);
        // 4. guard
        let risk = guard_risk(&self.guard, &cal, &post);
        let p_top1 = if post.is_empty() { 0.0 } else { post[0] };
        let texts: Vec<&str> = cal.iter().map(|c| c.text.as_str()).collect();
        // 5. policy + gate
        let mut d = self.policy_decide(&texts, p_top1, &set, includes_other, risk, self.policy.commit_p);
        let mut gate_blocked = false;
        if d.0 == RawAction::Commit {
            if let Some(g) = &self.gate {
                let t = d.1.first().map(|s| s.as_str()).unwrap_or("");
                if g.violation(t, if self.use_guard { Some(risk) } else { None }) {
                    d = self.policy_decide(&texts, p_top1, &set, includes_other, risk, f64::INFINITY);
                    gate_blocked = true;
                }
            }
        }
        let (mut raw_action, mut shown, mut reason) = d;
        let mut word_choices = Vec::new();
        if matches!(reason, Reason::FinalOffer | Reason::FinalWithhold | Reason::Retry) {
            if let Some(choices) = self.policy.words.as_ref()
                .map(|w| w.choices(&texts, &post, &scores, self.sentence_t)).transpose()?.flatten() {
                raw_action = RawAction::OfferWords;
                shown = vec![texts[0].to_string()];
                word_choices = choices;
                reason = Reason::FinalOffer;
            }
        }
        if gate_blocked { reason = Reason::CommitGate; }
        // 6. learned commit score
        let mut commit_score = None;
        let mut prefix: Option<(usize, usize)> = None;
        if let Some(sc) = &self.score {
            let sf = commit_features(p_top1, risk, &post, &cal, n_frames);
            let gate_ok = |t: &str| match &self.gate {
                Some(g) => !g.violation(t, if self.use_guard { Some(risk) } else { None }),
                None => true,
            };
            match sc.unit {
                Unit::Sentence => {
                    let s = sc.score(&sf);
                    commit_score = Some(s);
                    if s >= sc.threshold && !texts.is_empty() {
                        if gate_ok(texts[0]) {
                            raw_action = RawAction::Commit;
                            shown = vec![texts[0].to_string()];
                            reason = Reason::LearnedScore;
                        } else {
                            reason = Reason::CommitGate;
                        }
                    } else if raw_action != RawAction::Commit {
                        reason = Reason::LowScore;
                    }
                }
                Unit::Prefix => {
                    let rows = prefix_features(&sf, &post, &cal);
                    if !rows.is_empty() && !texts.is_empty() {
                        let mut mono = Vec::with_capacity(rows.len());
                        let mut run = f64::INFINITY;
                        for (i, r) in rows.iter().enumerate() {
                            let s = sc.score(r);
                            // np.minimum.accumulate: NaN propagates
                            run = if i == 0 { s } else if run.is_nan() || s.is_nan() { f64::NAN } else if s < run { s } else { run };
                            mono.push(run);
                        }
                        let mut k = mono.iter().filter(|&&s| s >= sc.threshold).count();
                        // the cap shortens the committed prefix only (k > 0 iff the first-word score passes)
                        if let Some(c) = self.max_commit_words {
                            k = k.min(c);
                        }
                        let words = py_split(texts[0]);
                        if k == 0 {
                            commit_score = Some(mono[0]);
                            if raw_action != RawAction::Commit {
                                reason = Reason::LowScore;
                            }
                        } else {
                            commit_score = Some(mono[k - 1]);
                            if gate_ok(texts[0]) {
                                raw_action = RawAction::Commit;
                                shown = vec![words[..k].join(" ")];
                                reason = Reason::PrefixScore;
                                prefix = Some((k, words.len()));
                            } else {
                                reason = Reason::CommitGate;
                            }
                        }
                    } else if raw_action != RawAction::Commit {
                        reason = Reason::LowScore;
                    }
                }
            }
        }
        // 7. offer gates
        if matches!(raw_action, RawAction::Offer | RawAction::OfferWords) && !self.offer_gates.is_empty() {
            for g in &self.offer_gates {
                let f = match g.feature {
                    OfferFeature::PTop1 => p_top1,
                    OfferFeature::Safety => 1.0 - risk,
                    OfferFeature::Margin => {
                        if raw.len() > 1 {
                            (raw[0].score - raw[1].score) / (cp_len(&raw[0].text).max(1) as f64)
                        } else {
                            0.0
                        }
                    }
                    OfferFeature::ConfMean => {
                        if raw.is_empty() || raw[0].cc.is_empty() {
                            0.0
                        } else {
                            np_mean(&raw[0].cc)
                        }
                    }
                };
                if !(g.sign * f >= g.threshold) {
                    raw_action = RawAction::Abstain;
                    shown = Vec::new();
                    reason = Reason::OfferGate;
                    break;
                }
            }
        }
        let action = raw_action.user();
        let text = if action == Action::Commit { shown.first().cloned() } else { None };
        let n_words = text.as_ref().map(|t| py_split(t).len());
        let complete = match (&text, prefix) {
            (None, _) => None,
            (Some(_), Some((k, m))) => Some(k == m),
            (Some(_), None) => Some(true),
        };
        Ok(Decision {
            action,
            raw_action,
            text,
            choices: shown,
            word_choices: if raw_action == RawAction::OfferWords { word_choices } else { Vec::new() },
            p_top1,
            guard_risk: risk,
            commit_score,
            n_words_committed: n_words,
            complete,
            reason,
        })
    }

    fn predict_set(&self, post: &[f64]) -> (Vec<usize>, bool) {
        let q = self.conf_q;
        if q.is_nan() {
            return ((0..post.len()).collect(), false);
        }
        let other = self.conf_marginal && q.is_infinite();
        if post.is_empty() {
            return (Vec::new(), other);
        }
        let order = argsort_desc(post);
        let s: Vec<f64> = match self.conf_score {
            ConfScore::Lac => post.iter().map(|p| 1.0 - p).collect(),
            ConfScore::Aps => {
                let mut out = vec![0.0; post.len()];
                let mut cum = 0.0;
                for &i in &order {
                    cum += post[i];
                    out[i] = cum;
                }
                out
            }
        };
        let lim = q + 1e-12;
        (order.into_iter().filter(|&i| s[i] <= lim).collect(), other)
    }

    /// `DecisionPolicy.decide` (offer_words off) with `commit_p` given.
    fn policy_decide(&self, texts: &[&str], p_top1: f64, set: &[usize], includes_other: bool, guard_risk: f64,
                     commit_p: f64) -> (RawAction, Vec<String>, Reason) {
        let c = &self.policy;
        let risk = if self.use_guard { guard_risk } else { 0.0 };
        if texts.is_empty() {
            let a = if self.final_attempt { RawAction::Abstain } else { RawAction::Ask };
            return (a, Vec::new(), Reason::NoCandidate);
        }
        if risk >= c.abstain_risk {
            return (RawAction::Abstain, Vec::new(), Reason::GuardRisk);
        }
        let set_ok = c.commit_max_set.map_or(true, |m| set.len() <= m);
        if p_top1 >= commit_p && risk <= c.commit_max_risk && set_ok {
            return (RawAction::Commit, vec![texts[0].to_string()], Reason::Confident);
        }
        if !set.is_empty() && set.len() <= c.offer_max_k && !includes_other {
            return (RawAction::Offer, set.iter().map(|&i| texts[i].to_string()).collect(), Reason::ConformalSet);
        }
        if self.final_attempt {
            if c.fallback_offer && c.offer_max_k >= 1 {
                let k = c.offer_max_k.min(texts.len());
                return (RawAction::Offer, texts[..k].iter().map(|s| s.to_string()).collect(), Reason::FinalOffer);
            }
            return (RawAction::Abstain, Vec::new(), Reason::FinalWithhold);
        }
        (RawAction::Ask, Vec::new(), Reason::Retry)
    }
}

impl Gate {
    /// True if a COMMIT of `text` is not allowed (Python `CommitGate.violation(...) is not None`).
    fn violation(&self, text: &str, guard_risk: Option<f64>) -> bool {
        let n_chars = text.chars().filter(|&c| !py_space(c)).count();
        if n_chars < self.min_chars {
            return true;
        }
        if py_split(text).len() < self.min_words {
            return true;
        }
        matches!((self.max_guard_risk, guard_risk), (Some(m), Some(r)) if !(r < m))
    }
}

impl Score {
    /// `LearnedCommitScore.score`: sigmoid(intercept + coef . (clip(x, lo, hi) - mean) / scale).
    fn score(&self, x: &[f64]) -> f64 {
        let mut t = 0.0;
        for j in 0..x.len() {
            let mut v = x[j];
            if !self.lo.is_empty() && !v.is_nan() {
                // np.minimum(np.maximum(v, lo), hi): NaN stays NaN
                if v < self.lo[j] || self.lo[j].is_nan() {
                    v = self.lo[j];
                }
                if v > self.hi[j] || self.hi[j].is_nan() {
                    v = self.hi[j];
                }
            }
            let mut z = (v - self.mean[j]) / self.scale[j];
            if z.is_nan() {
                z = 0.0;
            }
            t += self.coef[j] * z;
        }
        let t = (self.intercept + t).clamp(-35.0, 35.0);
        1.0 / (1.0 + libm::exp(-t))
    }
}

// ---------------------------------------------------------------------------
// n-best normalisation
// ---------------------------------------------------------------------------

#[derive(Debug, Clone)]
struct Cand {
    text: String,
    score: f64,
    logp_acoustic: f64,
    logp_lm: f64,
    cc: Vec<f64>,
}

fn cp_len(s: &str) -> usize {
    s.chars().count()
}

/// `nbest_from_hypothesis` + `from_lm_hypotheses(normalize=True)`: check, normalise, merge, sort.
fn nbest(hyps: &[Hypothesis<'_>]) -> Result<Vec<Cand>, CoreError> {
    if hyps.is_empty() {
        return err("an n-best list needs at least one item");
    }
    for h in hyps {
        if !h.score.is_finite() {
            return err("each n-best item needs a finite numeric score");
        }
        for (name, v) in [("logp_acoustic", h.logp_acoustic), ("logp_lm", h.logp_lm)] {
            if let Some(x) = v {
                if !x.is_finite() {
                    return err(format!("{} must be finite", name));
                }
                if x > 0.0 {
                    return err(format!("{} must be <= 0 (EVD-4)", name));
                }
            }
        }
        if let Some(cc) = h.char_confidences {
            if cc.len() != cp_len(h.text) || cc.iter().any(|c| !c.is_finite() || !(0.0..=1.0).contains(c)) {
                return err("char_confidences needs one value in [0, 1] per character (EVD-1)");
            }
        }
    }
    Ok(canonical_nbest(hyps))
}

fn normalized_candidate<T: Copy>(text: &str, confidence: Option<&[T]>) -> (String, Vec<T>) {
    let norm = py_split(text).join(" ");
    let mut conf = confidence.unwrap_or_default().to_vec();
    if norm != text && conf.len() != cp_len(text) {
        conf.clear();
    } else if norm != text && !conf.is_empty() {
        let mut prev_space = true;
        conf = text.chars().zip(&conf).filter_map(|(ch, &c)| {
            let keep = ch != ' ' || !prev_space;
            prev_space = ch == ' ';
            keep.then_some(c)
        }).take(cp_len(&norm)).collect();
    }
    if conf.len() != cp_len(&norm) {
        conf.clear();
    }
    (norm, conf)
}

fn canonical_nbest(hyps: &[Hypothesis<'_>]) -> Vec<Cand> {
    let mut best: Vec<Cand> = Vec::with_capacity(hyps.len());
    for h in hyps {
        let (norm, conf) = normalized_candidate(h.text, h.char_confidences);
        let cand = Cand {
            text: norm,
            score: h.score,
            logp_acoustic: h.logp_acoustic.unwrap_or(f64::NAN),
            logp_lm: h.logp_lm.unwrap_or(f64::NAN),
            cc: conf,
        };
        match best.iter_mut().find(|c| c.text == cand.text) {
            Some(slot) => {
                if cand.score > slot.score {
                    *slot = cand;
                }
            }
            None => best.push(cand),
        }
    }
    // sorted(key=-score): stable, best first
    best.sort_by(|a, b| b.score.partial_cmp(&a.score).unwrap_or(core::cmp::Ordering::Equal));
    best
}

// ---------------------------------------------------------------------------
// numerics (NumPy semantics)
// ---------------------------------------------------------------------------

/// `np.sum` of a contiguous float64 vector: the pairwise sum with 8 accumulators.
pub(crate) fn np_sum(a: &[f64]) -> f64 {
    let n = a.len();
    if n < 8 {
        let mut r = 0.0;
        for &x in a {
            r += x;
        }
        r
    } else if n <= 128 {
        let mut r = [a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7]];
        let mut i = 8;
        while i < n - (n % 8) {
            for j in 0..8 {
                r[j] += a[i + j];
            }
            i += 8;
        }
        let mut res = ((r[0] + r[1]) + (r[2] + r[3])) + ((r[4] + r[5]) + (r[6] + r[7]));
        while i < n {
            res += a[i];
            i += 1;
        }
        res
    } else {
        let mut n2 = n / 2;
        n2 -= n2 % 8;
        np_sum(&a[..n2]) + np_sum(&a[n2..])
    }
}

fn np_mean(a: &[f64]) -> f64 {
    np_sum(a) / a.len() as f64
}

/// Python 3.12 built-in `sum()` of floats (Neumaier compensation), start 0.
fn py_sum(a: &[f64]) -> f64 {
    if a.is_empty() {
        return 0.0;
    }
    let mut f = a[0];
    let mut c = 0.0;
    for &x in &a[1..] {
        let t = f + x;
        if libm::fabs(f) >= libm::fabs(x) {
            c += (f - t) + x;
        } else {
            c += (x - t) + f;
        }
        f = t;
    }
    if c != 0.0 && c.is_finite() {
        f += c;
    }
    f
}

/// `softmax(scores / t)` as `exp(log_softmax(...))` of the Python reference.
fn posteriors(scores: &[f64], t: f64) -> Vec<f64> {
    if scores.is_empty() {
        return Vec::new();
    }
    let x: Vec<f64> = scores.iter().map(|s| s / t).collect();
    let mut m = f64::NEG_INFINITY;
    for &v in &x {
        if v > m || m.is_nan() {
            m = v;
        }
    }
    if !m.is_finite() {
        m = 0.0;
    }
    let e: Vec<f64> = x.iter().map(|v| libm::exp(v - m)).collect();
    let lse = libm::log(np_sum(&e)) + m;
    x.iter().map(|v| libm::exp(v - lse)).collect()
}

/// `sigmoid(logit(clip(c)) / t)` (Python `TemperatureScaler.transform_confidences`).
fn calibrate_conf(c: f64, t: f64) -> f64 {
    let p = c.clamp(1e-9, 1.0 - 1e-9);
    let lg = libm::log(p) - libm::log1p(-p);
    1.0 / (1.0 + libm::exp(-lg / t))
}

/// `np.argsort(-p, kind="stable")`.
fn argsort_desc(p: &[f64]) -> Vec<usize> {
    let mut idx: Vec<usize> = (0..p.len()).collect();
    idx.sort_by(|&a, &b| (-p[a]).partial_cmp(&-p[b]).unwrap_or(core::cmp::Ordering::Equal));
    idx
}

fn edit_distance(a: &[&str], b: &[&str]) -> usize {
    let (a, b) = if a.len() < b.len() { (b, a) } else { (a, b) };
    let mut prev: Vec<usize> = (0..=b.len()).collect();
    let mut cur = vec![0usize; b.len() + 1];
    for (i, x) in a.iter().enumerate() {
        cur[0] = i + 1;
        for (j, y) in b.iter().enumerate() {
            cur[j + 1] = (prev[j + 1] + 1).min(cur[j] + 1).min(prev[j] + usize::from(x != y));
        }
        core::mem::swap(&mut prev, &mut cur);
    }
    prev[b.len()]
}

fn word_similarity(a: &[&str], b: &[&str]) -> f64 {
    let n = a.len().max(b.len());
    if n == 0 {
        return 1.0;
    }
    1.0 - edit_distance(a, b) as f64 / n as f64
}

/// `HallucinationGuard.score(...).risk`.
fn guard_risk(cfg: &GuardCfg, cands: &[Cand], post: &[f64]) -> f64 {
    if cands.is_empty() {
        return 1.0;
    }
    let top = &cands[0];
    let low = if !top.cc.is_empty() {
        let n_low = top.cc.iter().filter(|&&c| c < cfg.low_conf_threshold).count();
        n_low as f64 / top.cc.len() as f64
    } else if top.text.is_empty() {
        0.0
    } else {
        f64::NAN
    };
    // nbest_consistency
    let k = cfg.consistency_k.min(cands.len());
    let cons = {
        let p = &post[..k.min(post.len())];
        if np_sum(p) <= 0.0 {
            1.0
        } else {
            let w0 = py_split(&top.text);
            let prod: Vec<f64> =
                p.iter().zip(cands.iter()).map(|(pk, c)| pk * word_similarity(&w0, &py_split(&c.text))).collect();
            np_sum(&prod) / np_sum(p)
        }
    };
    let mut low_term = if low.is_finite() { low } else { 0.0 };
    if top.text.is_empty() {
        low_term = 1.0;
    }
    let e = cfg.w_evidence * low_term;
    let c = cfg.w_consistency * (1.0 - cons);
    let risk = match cfg.combine {
        Combine::Max => {
            if c > e {
                c
            } else {
                e
            }
        }
        Combine::Mean => e + c,
    };
    if risk.is_nan() {
        risk
    } else {
        risk.clamp(0.0, 1.0)
    }
}

fn finite_or_nan(x: f64) -> f64 {
    if x.is_finite() {
        x
    } else {
        f64::NAN
    }
}

/// `commit_score.commit_features` (calibrated posteriors and candidates).
fn commit_features(p_top1: f64, guard_risk: f64, post: &[f64], cands: &[Cand], n_frames: Option<usize>) -> [f64; N_SENT] {
    let mut out = [f64::NAN; N_SENT];
    out[F_P] = p_top1;
    let pc = p_top1.clamp(1e-300, 1.0);
    let lg = if pc < 1.0 { libm::log(pc) - libm::log1p(-pc) } else { 12.0 };
    out[F_LOGIT] = lg.clamp(-12.0, 12.0);
    if !post.is_empty() {
        out[F_MARGIN] = if post.len() > 1 { post[0] - post[1] } else { post[0] };
        out[F_ENT] = if post.len() > 1 {
            let terms: Vec<f64> = post.iter().filter(|&&q| q > 0.0).map(|&q| q * libm::log(q)).collect();
            -np_sum(&terms) / libm::log(post.len() as f64)
        } else {
            0.0
        };
    }
    out[F_RISK] = guard_risk;
    if let Some(top) = cands.first() {
        let words = py_split(&top.text);
        let nw = words.len();
        let nc = cp_len(&top.text).max(1) as f64;
        out[F_LOGW] = libm::log1p(nw as f64);
        if post.len() == cands.len() && nw > 0 {
            let split: Vec<Vec<&str>> = cands.iter().map(|c| py_split(&c.text)).collect();
            let mut agree = 0.0;
            for (j, w) in words.iter().enumerate() {
                let parts: Vec<f64> =
                    split.iter().zip(post.iter()).filter(|(cw, _)| j < cw.len() && cw[j] == *w).map(|(_, &p)| p).collect();
                agree += py_sum(&parts);
            }
            out[F_AGREE] = agree / nw as f64;
        }
        if !top.cc.is_empty() {
            out[F_CC_MEAN] = np_mean(&top.cc);
            out[F_CC_MIN] = top.cc.iter().cloned().fold(f64::INFINITY, f64::min);
        }
        let ac = finite_or_nan(top.logp_acoustic);
        if !ac.is_nan() {
            out[F_AC] = ac / nc;
            let mut best = f64::NAN;
            for c in cands {
                let x = finite_or_nan(c.logp_acoustic);
                if !x.is_nan() && (best.is_nan() || x > best) {
                    best = x;
                }
            }
            out[F_GAP] = (best - ac) / nc;
        }
        let lm = finite_or_nan(top.logp_lm);
        if !lm.is_nan() {
            out[F_LM] = lm / nw.max(1) as f64;
        }
        if let Some(n) = n_frames {
            out[F_FPC] = n as f64 / nc;
        }
    }
    out
}

/// `commit_score.prefix_features`: one row per word prefix of the top-1 text.
fn prefix_features(sf: &[f64; N_SENT], post: &[f64], cands: &[Cand]) -> Vec<[f64; N_PREFIX]> {
    let top = match cands.first() {
        Some(t) => t,
        None => return Vec::new(),
    };
    let words = py_split(&top.text);
    let m = words.len();
    if m == 0 {
        return Vec::new();
    }
    let split: Vec<Vec<&str>> = cands.iter().map(|c| py_split(&c.text)).collect();
    let have_post = post.len() == cands.len();
    let cc = &top.cc;
    let cc_ok = !cc.is_empty() && words.join(" ") == top.text && cc.len() == cp_len(&top.text);
    let agree: Vec<f64> = (0..m)
        .map(|j| {
            if have_post {
                let parts: Vec<f64> =
                    split.iter().zip(post.iter()).filter(|(cw, _)| j < cw.len() && cw[j] == words[j]).map(|(_, &p)| p).collect();
                py_sum(&parts)
            } else {
                f64::NAN
            }
        })
        .collect();
    let mut rows = Vec::with_capacity(m);
    for k in 1..=m {
        let mut r = [f64::NAN; N_PREFIX];
        if have_post {
            let parts: Vec<f64> =
                split.iter().zip(post.iter()).filter(|(cw, _)| cw.len() >= k && cw[..k] == words[..k]).map(|(_, &p)| p).collect();
            r[0] = py_sum(&parts);
            r[1] = agree[..k].iter().cloned().fold(f64::INFINITY, |a, b| if b < a || b.is_nan() { b } else { a });
            r[2] = np_mean(&agree[..k]);
        }
        if cc_ok {
            let n_ch = cp_len(&words[..k].join(" "));
            r[3] = np_mean(&cc[..n_ch]);
            r[4] = cc[..n_ch].iter().cloned().fold(f64::INFINITY, f64::min);
        }
        r[5] = libm::log1p(k as f64);
        r[6] = k as f64 / m as f64;
        r[7] = if k == m { 1.0 } else { 0.0 };
        for (i, &f) in PREFIX_COPY.iter().enumerate() {
            r[8 + i] = sf[f];
        }
        rows.push(r);
    }
    rows
}

// ---------------------------------------------------------------------------
// quantised input
// ---------------------------------------------------------------------------

/// One n-best item in fixed point: scores as `i32` with `frac_bits` fraction bits,
/// character confidences as `u8` (`c = q / 255`).
#[derive(Debug, Clone, Copy)]
pub struct QuantHypothesis<'a> {
    pub text: &'a str,
    pub score: i32,
    pub logp_acoustic: Option<i32>,
    pub logp_lm: Option<i32>,
    pub char_confidences: Option<&'a [u8]>,
}

/// A float score in fixed point (round to nearest, saturating).
pub fn quantize_score(x: f64, frac_bits: u32) -> i32 {
    let v = libm::round(x * (1u64 << frac_bits) as f64);
    v.clamp(i32::MIN as f64, i32::MAX as f64) as i32
}

/// A confidence in [0, 1] as a `u8` (round to nearest).
pub fn quantize_conf(c: f64) -> u8 {
    libm::round(c.clamp(0.0, 1.0) * 255.0) as u8
}

impl TrustCore {
    /// Decide on a fixed-point n-best list (see [`QuantHypothesis`]). The values are
    /// converted back to `f64` and decided as by [`TrustCore::decide`], so the only
    /// difference to the float path is the input rounding.
    pub fn decide_quantized(&self, hyps: &[QuantHypothesis<'_>], frac_bits: u32, n_frames: Option<usize>)
                            -> Result<Decision, CoreError> {
        let step = 1.0 / (1u64 << frac_bits) as f64;
        let confs: Vec<Option<Vec<f64>>> =
            hyps.iter().map(|h| h.char_confidences.map(|q| q.iter().map(|&b| b as f64 / 255.0).collect())).collect();
        let fh: Vec<Hypothesis<'_>> = hyps
            .iter()
            .zip(confs.iter())
            .map(|(h, c)| Hypothesis {
                text: h.text,
                score: h.score as f64 * step,
                logp_acoustic: h.logp_acoustic.map(|v| v as f64 * step),
                logp_lm: h.logp_lm.map(|v| v as f64 * step),
                char_confidences: c.as_deref(),
            })
            .collect();
        self.decide(&fh, n_frames)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn np_sum_matches_sequential_for_short_vectors() {
        assert_eq!(np_sum(&[1e16, 1.0, -1e16, 1.0]), 1.0);
        assert_eq!(np_sum(&[]), 0.0);
    }

    #[test]
    fn py_sum_is_compensated() {
        assert_eq!(py_sum(&[0.1; 10]), 1.0);
    }

    #[test]
    fn edit_distance_words() {
        assert_eq!(edit_distance(&["a", "b", "c"], &["a", "c"]), 1);
        assert_eq!(edit_distance(&[], &["x"]), 1);
    }

    const GATE: &str = r#""commit_gate":{"min_chars":1,"min_words":0,"max_guard_risk":1.0}"#;

    /// A bundle with the standard commit gate and the extra top-level fields `extra` (JSON, with a leading comma).
    fn bundle(extra: &str) -> String {
        format!(r#"{{"schema":"fidetype.trust-core/0.1",{}{}}}"#, GATE, extra)
    }

    #[test]
    fn empty_list_is_an_error() {
        let core = TrustCore::from_json(&bundle("")).unwrap();
        assert!(core.decide(&[], None).is_err());
    }

    #[test]
    fn a_bundle_without_a_safe_commit_gate_is_refused() {
        // no gate: before the fix this loaded, and a blank text was committed at guard risk 1
        let e = TrustCore::from_json(r#"{"schema":"fidetype.trust-core/0.1","policy":{"commit_p":0.0}}"#).unwrap_err();
        assert!(e.0.contains("commit_gate"), "{}", e);
        assert!(TrustCore::from_json(r#"{"schema":"fidetype.trust-core/0.1","commit_gate":null}"#).is_err());
        for g in [
            r#"{"min_chars":0,"min_words":0,"max_guard_risk":1.0}"#,
            r#"{"min_chars":1,"min_words":0,"max_guard_risk":null}"#,
            r#"{"min_chars":1,"min_words":0}"#,
            r#"{"min_chars":1,"min_words":0,"max_guard_risk":1.5}"#,
            r#"{"min_chars":1,"min_words":0,"max_guard_risk":0}"#,
        ] {
            let b = format!(r#"{{"schema":"fidetype.trust-core/0.1","commit_gate":{}}}"#, g);
            assert!(TrustCore::from_json(&b).is_err(), "{}", g);
        }
        // with the gate: a blank or empty text is never committed, even at commit_p 0
        let core = TrustCore::from_json(&bundle(r#","policy":{"commit_p":0.0}"#)).unwrap();
        for t in ["", "   "] {
            let d = core.decide(&[Hypothesis::new(t, 0.0)], None).unwrap();
            assert_ne!(d.action, Action::Commit, "{:?}", t);
            assert!(d.text.is_none());
        }
    }

    #[test]
    fn unknown_nested_keys_and_wrong_types_are_refused() {
        for extra in [
            r#","policy":{"commit_p":0.8,"comit_max_risk":0.5}"#,
            r#","conformal":{"q":0.5,"scor":"aps"}"#,
            r#","guard":{"low_conf_threshold":0.5,"combin":"mean"}"#,
            r#","offer_gates":[{"feature":"p_top1","threshold":0.1,"lm":"x"}]"#,
            r#","decoder":{"name":"x","frame_temperature":1.0,"beam":4}"#,
            r#","use_guard":"false""#,
            r#","use_guard":0"#,
            r#","final_attempt":"yes""#,
            r#","policy":{"offer_words":"true"}"#,
            r#","policy":{"final_fallback":1}"#,
            r#","conformal":{"score":true}"#,
            r#","guard":{"combine":null}"#,
            r#","input_kind":1"#,
            r#","config_id":7"#,
            r#","guard_id":null"#,
            r#","offer_gates":{"feature":"p_top1"}"#,
            r#","offer_gates":[{"feature":1,"threshold":0}]"#,
            r#","conformal":[0.5]"#,
            r#","policy":{"commit_p":"0.8"}"#,
            r#","note":3"#,
        ] {
            assert!(TrustCore::from_json(&bundle(extra)).is_err(), "accepted {}", extra);
        }
        // a nested unknown key in the gate and in the learned score
        let b = r#"{"schema":"fidetype.trust-core/0.1","commit_gate":{"min_chars":1,"min_words":0,"max_guard_risk":1.0,"x":1}}"#;
        assert!(TrustCore::from_json(b).is_err());
        let n = N_SENT;
        let v = format!("[{}]", vec!["0.5"; n].join(","));
        let score = |extra: &str| {
            bundle(&format!(r#","policy":{{"commit_p":"inf"}},"commit_score":{{"unit":"sentence","mean":{v},"scale":{v},"coef":{v},"intercept":0.0,"threshold":0.5{extra}}}"#))
        };
        assert!(TrustCore::from_json(&score("")).is_ok());
        assert!(TrustCore::from_json(&score(r#","l2":1.0"#)).is_err());
        assert!(TrustCore::from_json(&score(r#","features":"p_top1""#)).is_err());
        // the right types still load
        assert!(TrustCore::from_json(&bundle(r#","use_guard":false,"final_attempt":true,"note":"x""#)).is_ok());
    }

    #[test]
    fn n_frames_is_required_where_the_score_reads_it() {
        let v = format!("[{}]", vec!["0.5"; N_SENT].join(","));
        let make = |kind: &str| {
            TrustCore::from_json(&bundle(&format!(
                r#","input_kind":"{kind}","policy":{{"commit_p":"inf"}},"commit_score":{{"unit":"sentence","mean":{v},"scale":{v},"coef":{v},"intercept":0.0,"threshold":0.5}}"#
            )))
            .unwrap()
        };
        let h = [Hypothesis::new("hello world", -1.0)];
        let logits = make("logits");
        assert!(logits.needs_n_frames());
        assert!(logits.decide(&h, None).is_err());
        assert!(logits.decide(&h, Some(40)).is_ok());
        let nb = make("nbest");
        assert!(!nb.needs_n_frames());
        assert!(nb.decide(&h, Some(40)).is_err());
        assert!(nb.decide(&h, None).is_ok());
        // without a learned score n_frames is not read
        let plain = TrustCore::from_json(&bundle(r#","input_kind":"logits""#)).unwrap();
        assert!(!plain.needs_n_frames() && plain.decide(&h, None).is_ok() && plain.decide(&h, Some(3)).is_ok());
    }

    #[test]
    fn unsupported_bundles_are_refused() {
        assert!(TrustCore::from_json(&bundle(r#","policy":{"offer_words":true}"#)).is_ok());
        assert!(TrustCore::from_json(&bundle(r#","offer_gates":[{"feature":"char_lm","threshold":0}]"#)).is_err());
        assert!(TrustCore::from_json(&bundle("").replace("0.1", "0.2")).is_err());
        assert!(TrustCore::from_json(&bundle(r#","extra":1"#)).is_err());
    }

    #[test]
    fn empty_text_is_gated() {
        let core = TrustCore::from_json(
            r#"{"schema":"fidetype.trust-core/0.1","policy":{"commit_p":0.5,"offer_max_k":0,"final_fallback":"abstain"},
                "commit_gate":{"min_chars":1,"min_words":0,"max_guard_risk":1.0}}"#,
        )
        .unwrap();
        let d = core.decide(&[Hypothesis::new("  ", 0.0)], None).unwrap();
        assert_eq!(d.action, Action::Withhold);
        assert_eq!(d.reason, Reason::CommitGate);
    }
}
