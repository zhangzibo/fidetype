//! C API for the Fidetype Rust SDK (`fidetype` crate).
//!
//! A thin layer: every function calls the Rust SDK and converts the result to plain C types.
//! The header `include/fidetype.h` is generated from this file with cbindgen (see the README).
//!
//! Rules of the API:
//! - Handles are opaque. Each `*_new` function has a matching `*_free` function.
//! - Fallible functions return an [`FtStatus`]. On an error, [`ft_last_error`] gives the message.
//! - Strings are UTF-8 and NUL-terminated. Strings inside an output struct belong to that struct:
//!   free them with the struct's free function, never with `free()`.
//! - A NUL character inside an output text becomes U+FFFD (the replacement character).
//! - A function that fills an output struct overwrites it and does not free its old contents:
//!   free an old result before you pass the struct again.
//! - No Rust panic crosses the C boundary. A panic becomes [`FtStatus::Panic`].
//! - Every pointer argument is checked for NULL.

#![deny(unsafe_op_in_unsafe_fn)]

use std::cell::RefCell;
use std::ffi::{c_char, CStr, CString};
use std::panic::{catch_unwind, AssertUnwindSafe};
use std::ptr;
use std::sync::OnceLock;

use fidetype::trust::{DecisionKind, DecisionTracker, HandledDecision};
use fidetype::trust_core::{Action, Decision, Hypothesis, RawAction, Reason, TrustCore};
use fidetype::validate::{PushResult, StreamValidator};

// ---------------------------------------------------------------------------
// status, errors, strings
// ---------------------------------------------------------------------------

/// The result of a fallible function.
#[repr(C)]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum FtStatus {
    /// The call succeeded.
    Ok = 0,
    /// A required pointer argument was NULL.
    NullPointer = 1,
    /// A string argument was not valid UTF-8.
    InvalidUtf8 = 2,
    /// The SDK refused the input (bad JSON, a bad bundle, a stream rule broken, ...).
    Invalid = 3,
    /// An internal error (a Rust panic). Please report it.
    Panic = 4,
}

struct Fail(FtStatus, String);

impl Fail {
    fn null(what: &str) -> Fail {
        Fail(FtStatus::NullPointer, format!("{} is NULL", what))
    }
    fn invalid(msg: impl Into<String>) -> Fail {
        Fail(FtStatus::Invalid, msg.into())
    }
}

thread_local! {
    static LAST_ERROR: RefCell<Option<CString>> = const { RefCell::new(None) };
}

fn set_error(msg: &str) {
    let c = CString::new(msg.replace('\0', "\u{FFFD}")).unwrap_or_default();
    // During thread exit the thread-local storage can be gone: then the message is dropped.
    let _ = LAST_ERROR.try_with(|e| {
        if let Ok(mut slot) = e.try_borrow_mut() {
            *slot = Some(c);
        }
    });
}

fn panic_text(p: &(dyn std::any::Any + Send)) -> String {
    if let Some(s) = p.downcast_ref::<&str>() {
        (*s).to_string()
    } else if let Some(s) = p.downcast_ref::<String>() {
        s.clone()
    } else {
        "unknown panic".to_string()
    }
}

/// Run `f`, catch a panic, record the error message, return the status.
fn guard<F: FnOnce() -> Result<(), Fail>>(f: F) -> FtStatus {
    match catch_unwind(AssertUnwindSafe(f)) {
        Ok(Ok(())) => FtStatus::Ok,
        Ok(Err(Fail(status, msg))) => {
            set_error(&msg);
            status
        }
        Err(p) => {
            set_error(&format!("internal error (Rust panic): {}", panic_text(&*p)));
            FtStatus::Panic
        }
    }
}

/// Run a function without a result (free functions). A panic is caught and recorded.
fn guard_void<F: FnOnce()>(f: F) {
    if let Err(p) = catch_unwind(AssertUnwindSafe(f)) {
        set_error(&format!("internal error (Rust panic): {}", panic_text(&*p)));
    }
}

/// Read a NUL-terminated UTF-8 string argument.
///
/// # Safety
/// `p` must be NULL or point to a NUL-terminated string that lives for `'a`.
unsafe fn read_str<'a>(p: *const c_char, what: &str) -> Result<&'a str, Fail> {
    if p.is_null() {
        return Err(Fail::null(what));
    }
    // SAFETY: the caller guarantees a NUL-terminated string.
    let c = unsafe { CStr::from_ptr(p) };
    c.to_str().map_err(|_| Fail(FtStatus::InvalidUtf8, format!("{} is not valid UTF-8", what)))
}

/// An owned C copy of an output text. A NUL character becomes U+FFFD, so this cannot fail.
fn to_c(s: &str) -> *mut c_char {
    let c = if s.contains('\0') { CString::new(s.replace('\0', "\u{FFFD}")) } else { CString::new(s) };
    c.unwrap_or_default().into_raw()
}

fn opt_to_c(s: Option<&str>) -> *mut c_char {
    s.map_or(ptr::null_mut(), to_c)
}

/// # Safety
/// `p` must be NULL or come from [`to_c`].
unsafe fn free_c(p: *mut c_char) {
    if !p.is_null() {
        // SAFETY: `p` came from CString::into_raw.
        drop(unsafe { CString::from_raw(p) });
    }
}

/// An array of owned C strings. Empty lists give (NULL, 0).
fn to_c_list(items: &[String]) -> (*mut *mut c_char, usize) {
    if items.is_empty() {
        return (ptr::null_mut(), 0);
    }
    let out: Vec<*mut c_char> = items.iter().map(|s| to_c(s)).collect();
    let n = out.len();
    let raw = Box::into_raw(out.into_boxed_slice()) as *mut *mut c_char;
    (raw, n)
}

/// # Safety
/// `p` and `n` must come from [`to_c_list`] (or be NULL).
unsafe fn free_c_list(p: *mut *mut c_char, n: usize) {
    if p.is_null() {
        return;
    }
    // SAFETY: (p, n) came from Box::into_raw of a boxed slice of length n.
    let items = unsafe { Box::from_raw(ptr::slice_from_raw_parts_mut(p, n)) };
    for &s in items.iter() {
        // SAFETY: each item came from to_c.
        unsafe { free_c(s) };
    }
}

/// The version of the Fidetype SDK, for example "0.1.0". The string is static: do not free it.
#[no_mangle]
pub extern "C" fn ft_version() -> *const c_char {
    static VERSION: OnceLock<CString> = OnceLock::new();
    VERSION.get_or_init(|| CString::new(fidetype::SDK_VERSION).unwrap_or_default()).as_ptr()
}

/// The error message of the last failed call on this thread, or NULL if no call failed.
///
/// The string belongs to the library. It stays valid until the next failed call on the same
/// thread. Do not free it. A successful call does not clear it.
#[no_mangle]
pub extern "C" fn ft_last_error() -> *const c_char {
    LAST_ERROR
        .try_with(|e| e.try_borrow().ok().and_then(|b| b.as_ref().map(|c| c.as_ptr())).unwrap_or(ptr::null()))
        .unwrap_or(ptr::null())
}

// ---------------------------------------------------------------------------
// trust core: decide commit / offer / withhold for an n-best list
// ---------------------------------------------------------------------------

/// A loaded trust-core bundle (opaque). Make it with [`ft_trust_core_new`].
pub struct FtTrustCore {
    inner: TrustCore,
}

/// What the application does with a decision.
#[repr(C)]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum FtAction {
    /// Type `text`.
    Commit = 0,
    /// Show `choices` and let the user select one.
    Offer = 1,
    /// Type nothing.
    Withhold = 2,
}

/// The action of the policy (the `action` of an NTS `trust_decision` event).
#[repr(C)]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum FtRawAction {
    Commit = 0,
    Offer = 1,
    Ask = 2,
    Abstain = 3,
    OfferWords = 4,
}

/// The rule that made a decision.
#[repr(C)]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum FtReason {
    /// No text in the n-best list.
    NoCandidate = 0,
    /// The guard risk is at or above the abstain limit.
    GuardRisk = 1,
    /// The top-1 probability passed the commit limit.
    Confident = 2,
    /// The conformal set is small enough to offer.
    ConformalSet = 3,
    /// Last attempt: offer the top candidates.
    FinalOffer = 4,
    /// Last attempt: withhold.
    FinalWithhold = 5,
    /// Not the last attempt: ask the user to try again.
    Retry = 6,
    /// The commit gate stopped a commit.
    CommitGate = 7,
    /// The learned commit score passed its threshold.
    LearnedScore = 8,
    /// The learned score did not pass its threshold.
    LowScore = 9,
    /// The longest certified word prefix was committed.
    PrefixScore = 10,
    /// An offer gate found no evidence of signal.
    OfferGate = 11,
}

/// One n-best item from the decoder (input).
///
/// Set every byte of each item to zero before you fill it (for example `FtHypothesis h = {0};`
/// or `memset`). Then the optional fields are off. The `has_*` flags are bytes: 0 means false,
/// any other value means true.
#[repr(C)]
#[derive(Debug, Clone, Copy)]
pub struct FtHypothesis {
    /// The text (UTF-8, NUL-terminated). Must not be NULL.
    pub text: *const c_char,
    /// Total decoder score, log domain, higher is better.
    pub score: f64,
    /// Non-zero if `logp_acoustic` is set.
    pub has_logp_acoustic: u8,
    /// Log-probability of the text under the signal only (<= 0).
    pub logp_acoustic: f64,
    /// Non-zero if `logp_lm` is set.
    pub has_logp_lm: u8,
    /// Log-probability of the text under the language model only (<= 0).
    pub logp_lm: f64,
    /// One acoustic posterior in [0, 1] per Unicode code point of `text`, or NULL.
    pub char_confidences: *const f64,
    /// The number of values in `char_confidences`.
    pub n_char_confidences: usize,
}

/// The decision for one utterance (output). Free it with [`ft_decision_free`].
#[repr(C)]
#[derive(Debug)]
pub struct FtDecision {
    pub action: FtAction,
    pub raw_action: FtRawAction,
    pub reason: FtReason,
    /// The committed text (only for a commit), else NULL.
    pub text: *mut c_char,
    /// The texts shown: the committed text, the offered texts, or none (NULL).
    pub choices: *mut *mut c_char,
    pub n_choices: usize,
    /// Calibrated posterior of the top-1 text (0 without a candidate).
    pub p_top1: f64,
    /// Hallucination-guard risk in [0, 1].
    pub guard_risk: f64,
    pub has_commit_score: bool,
    pub commit_score: f64,
    pub has_n_words_committed: bool,
    pub n_words_committed: usize,
    /// True if `complete` is set (commit only).
    pub has_complete: bool,
    /// False if only a prefix of the top-1 text was committed.
    pub complete: bool,
}

impl FtDecision {
    fn empty() -> FtDecision {
        FtDecision {
            action: FtAction::Withhold,
            raw_action: FtRawAction::Abstain,
            reason: FtReason::NoCandidate,
            text: ptr::null_mut(),
            choices: ptr::null_mut(),
            n_choices: 0,
            p_top1: 0.0,
            guard_risk: 0.0,
            has_commit_score: false,
            commit_score: 0.0,
            has_n_words_committed: false,
            n_words_committed: 0,
            has_complete: false,
            complete: false,
        }
    }
}

fn action(a: Action) -> FtAction {
    match a {
        Action::Commit => FtAction::Commit,
        Action::Offer => FtAction::Offer,
        Action::Withhold => FtAction::Withhold,
    }
}

fn raw_action(a: RawAction) -> FtRawAction {
    match a {
        RawAction::Commit => FtRawAction::Commit,
        RawAction::Offer => FtRawAction::Offer,
        RawAction::Ask => FtRawAction::Ask,
        RawAction::Abstain => FtRawAction::Abstain,
        RawAction::OfferWords => FtRawAction::OfferWords,
    }
}

fn reason(r: Reason) -> FtReason {
    match r {
        Reason::NoCandidate => FtReason::NoCandidate,
        Reason::GuardRisk => FtReason::GuardRisk,
        Reason::Confident => FtReason::Confident,
        Reason::ConformalSet => FtReason::ConformalSet,
        Reason::FinalOffer => FtReason::FinalOffer,
        Reason::FinalWithhold => FtReason::FinalWithhold,
        Reason::Retry => FtReason::Retry,
        Reason::CommitGate => FtReason::CommitGate,
        Reason::LearnedScore => FtReason::LearnedScore,
        Reason::LowScore => FtReason::LowScore,
        Reason::PrefixScore => FtReason::PrefixScore,
        Reason::OfferGate => FtReason::OfferGate,
    }
}

fn decision_to_c(d: &Decision) -> FtDecision {
    let text = opt_to_c(d.text.as_deref());
    let (choices, n_choices) = to_c_list(&d.choices);
    FtDecision {
        action: action(d.action),
        raw_action: raw_action(d.raw_action),
        reason: reason(d.reason),
        text,
        choices,
        n_choices,
        p_top1: d.p_top1,
        guard_risk: d.guard_risk,
        has_commit_score: d.commit_score.is_some(),
        commit_score: d.commit_score.unwrap_or(0.0),
        has_n_words_committed: d.n_words_committed.is_some(),
        n_words_committed: d.n_words_committed.unwrap_or(0),
        has_complete: d.complete.is_some(),
        complete: d.complete.unwrap_or(false),
    }
}

/// Load a trust-core bundle from JSON text (schema `fidetype.trust-core/0.1`).
///
/// On success, `*out` is a new handle. Free it with [`ft_trust_core_free`]. The function
/// overwrites `*out`: it does not free a handle that `*out` held before.
///
/// # Safety
/// `json` must be NULL or a NUL-terminated string. `out` must be NULL or point to writable memory.
#[no_mangle]
pub unsafe extern "C" fn ft_trust_core_new(json: *const c_char, out: *mut *mut FtTrustCore) -> FtStatus {
    guard(|| {
        if out.is_null() {
            return Err(Fail::null("out"));
        }
        // SAFETY: `out` is not NULL; the caller guarantees it is writable.
        unsafe { *out = ptr::null_mut() };
        // SAFETY: the caller guarantees a NUL-terminated string.
        let text = unsafe { read_str(json, "json") }?;
        let inner = TrustCore::from_json(text).map_err(|e| Fail::invalid(e.0))?;
        // SAFETY: as above.
        unsafe { *out = Box::into_raw(Box::new(FtTrustCore { inner })) };
        Ok(())
    })
}

/// Free a trust-core handle. NULL is allowed (no effect).
///
/// # Safety
/// `core` must be NULL or a handle from [`ft_trust_core_new`] that was not freed yet.
#[no_mangle]
pub unsafe extern "C" fn ft_trust_core_free(core: *mut FtTrustCore) {
    guard_void(|| {
        if !core.is_null() {
            // SAFETY: the handle came from Box::into_raw.
            drop(unsafe { Box::from_raw(core) });
        }
    })
}

/// True if [`ft_trust_core_decide`] needs `n_frames >= 0` for this bundle (a logits guard
/// with a learned commit score). NULL gives false.
///
/// # Safety
/// `core` must be NULL or a live handle from [`ft_trust_core_new`].
#[no_mangle]
pub unsafe extern "C" fn ft_trust_core_needs_n_frames(core: *const FtTrustCore) -> bool {
    let mut needs = false;
    guard_void(|| {
        if !core.is_null() {
            // SAFETY: the caller guarantees a live handle.
            needs = unsafe { (*core).inner.needs_n_frames() };
        }
    });
    needs
}

/// Decide commit / offer / withhold for an n-best list.
///
/// `n_frames` is the number of signal frames of the utterance; pass a negative value if
/// unknown. A bundle for which [`ft_trust_core_needs_n_frames`] is true refuses a negative
/// value; an n-best bundle with a learned commit score refuses a non-negative value.
/// `hyps` may be NULL only if `n_hyps` is 0.
///
/// The function overwrites `*out` and does not free its old contents: free an old decision
/// with [`ft_decision_free`] first. On success, `*out` holds the decision: free it with
/// [`ft_decision_free`]. On an error, `*out` is empty (safe to free). A NUL character in an
/// output text becomes U+FFFD.
///
/// # Safety
/// `hyps` must point to `n_hyps` valid items; each `text` and `char_confidences` must be valid
/// as documented on [`FtHypothesis`]. `out` must be NULL or point to writable memory.
#[no_mangle]
pub unsafe extern "C" fn ft_trust_core_decide(
    core: *const FtTrustCore,
    hyps: *const FtHypothesis,
    n_hyps: usize,
    n_frames: i64,
    out: *mut FtDecision,
) -> FtStatus {
    guard(|| {
        if out.is_null() {
            return Err(Fail::null("out"));
        }
        // SAFETY: `out` is not NULL; the caller guarantees it is writable.
        unsafe { out.write(FtDecision::empty()) };
        if core.is_null() {
            return Err(Fail::null("core"));
        }
        if hyps.is_null() && n_hyps > 0 {
            return Err(Fail::null("hyps"));
        }
        let items: &[FtHypothesis] = if n_hyps == 0 {
            &[]
        } else {
            // SAFETY: the caller guarantees `n_hyps` valid items at `hyps`.
            unsafe { std::slice::from_raw_parts(hyps, n_hyps) }
        };
        let mut list: Vec<Hypothesis<'_>> = Vec::with_capacity(items.len());
        for (i, h) in items.iter().enumerate() {
            // SAFETY: the caller guarantees a NUL-terminated string.
            let text = unsafe { read_str(h.text, &format!("hyps[{}].text", i)) }?;
            let cc = if h.char_confidences.is_null() {
                if h.n_char_confidences > 0 {
                    return Err(Fail::null(&format!("hyps[{}].char_confidences", i)));
                }
                None
            } else {
                // SAFETY: the caller guarantees `n_char_confidences` values.
                Some(unsafe { std::slice::from_raw_parts(h.char_confidences, h.n_char_confidences) })
            };
            list.push(Hypothesis {
                text,
                score: h.score,
                logp_acoustic: (h.has_logp_acoustic != 0).then_some(h.logp_acoustic),
                logp_lm: (h.has_logp_lm != 0).then_some(h.logp_lm),
                char_confidences: cc,
            });
        }
        // SAFETY: the handle came from ft_trust_core_new.
        let core = unsafe { &(*core).inner };
        let nf = usize::try_from(n_frames).ok();
        let d = core.decide(&list, nf).map_err(|e| Fail::invalid(e.0))?;
        let c = decision_to_c(&d);
        // SAFETY: as above.
        unsafe { out.write(c) };
        Ok(())
    })
}

/// Free the strings inside a decision and reset it to empty. NULL is allowed. Calling it twice is safe.
///
/// # Safety
/// `d` must be NULL or point to a decision filled by [`ft_trust_core_decide`] (or reset by this function).
#[no_mangle]
pub unsafe extern "C" fn ft_decision_free(d: *mut FtDecision) {
    guard_void(|| {
        if d.is_null() {
            return;
        }
        // Read only the pointer fields through raw pointers: no reference to the C-owned struct.
        // SAFETY: the caller guarantees a valid decision; the pointers came from to_c / to_c_list.
        unsafe {
            free_c(ptr::addr_of_mut!((*d).text).read());
            free_c_list(ptr::addr_of_mut!((*d).choices).read(), ptr::addr_of_mut!((*d).n_choices).read());
            d.write(FtDecision::empty());
        }
    })
}

// ---------------------------------------------------------------------------
// decision tracker: what a consumer may act on in a stream of trust_decision events
// ---------------------------------------------------------------------------

/// A decision tracker (opaque). Make it with [`ft_tracker_new`].
pub struct FtTracker {
    inner: DecisionTracker,
}

/// What a consumer does with a `trust_decision` event.
#[repr(C)]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum FtDecisionKind {
    Commit = 0,
    Offer = 1,
    Ask = 2,
    Abstain = 3,
    OfferWords = 4,
    /// Not final: show only, never act.
    Preview = 5,
    /// The event breaks a rule (see `errors`).
    Invalid = 6,
    /// A newer version with an unknown action or profile: never act.
    Unknown = 7,
}

fn decision_kind(k: DecisionKind) -> FtDecisionKind {
    match k {
        DecisionKind::Commit => FtDecisionKind::Commit,
        DecisionKind::Offer => FtDecisionKind::Offer,
        DecisionKind::Ask => FtDecisionKind::Ask,
        DecisionKind::Abstain => FtDecisionKind::Abstain,
        DecisionKind::OfferWords => FtDecisionKind::OfferWords,
        DecisionKind::Preview => FtDecisionKind::Preview,
        DecisionKind::Invalid => FtDecisionKind::Invalid,
        DecisionKind::Unknown => FtDecisionKind::Unknown,
    }
}

/// One handled `trust_decision` event (output). Free it with [`ft_handled_decision_free`].
#[repr(C)]
#[derive(Debug)]
pub struct FtHandledDecision {
    pub kind: FtDecisionKind,
    /// True if a bridge to a lossy output may forward this decision (a final commit).
    pub forward: bool,
    /// The decision profile, for example "text".
    pub profile: *mut c_char,
    /// The committed text, or NULL.
    pub committed: *mut c_char,
    pub has_tick: bool,
    pub tick: f64,
    /// The offered texts (NULL if none).
    pub offered: *mut *mut c_char,
    pub n_offered: usize,
    /// Rule violations (NULL if none). A decision with errors has kind INVALID.
    pub errors: *mut *mut c_char,
    pub n_errors: usize,
    /// Advisory warnings (NULL if none).
    pub warnings: *mut *mut c_char,
    pub n_warnings: usize,
}

impl FtHandledDecision {
    fn empty() -> FtHandledDecision {
        FtHandledDecision {
            kind: FtDecisionKind::Invalid,
            forward: false,
            profile: ptr::null_mut(),
            committed: ptr::null_mut(),
            has_tick: false,
            tick: 0.0,
            offered: ptr::null_mut(),
            n_offered: 0,
            errors: ptr::null_mut(),
            n_errors: 0,
            warnings: ptr::null_mut(),
            n_warnings: 0,
        }
    }

}

fn handled_to_c(h: &HandledDecision) -> FtHandledDecision {
    let (offered, n_offered) = to_c_list(&h.offered);
    let (errors, n_errors) = to_c_list(&h.errors);
    let (warnings, n_warnings) = to_c_list(&h.warnings);
    FtHandledDecision {
        kind: decision_kind(h.kind),
        forward: h.forward,
        profile: to_c(&h.profile),
        committed: opt_to_c(h.committed.as_deref()),
        has_tick: h.tick.is_some(),
        tick: h.tick.unwrap_or(0.0),
        offered,
        n_offered,
        errors,
        n_errors,
        warnings,
        n_warnings,
    }
}

/// Make a new decision tracker. Free it with [`ft_tracker_free`].
///
/// # Safety
/// `out` must be NULL or point to writable memory.
#[no_mangle]
pub unsafe extern "C" fn ft_tracker_new(out: *mut *mut FtTracker) -> FtStatus {
    guard(|| {
        if out.is_null() {
            return Err(Fail::null("out"));
        }
        // SAFETY: `out` is not NULL; the caller guarantees it is writable.
        unsafe { *out = Box::into_raw(Box::new(FtTracker { inner: DecisionTracker::new() })) };
        Ok(())
    })
}

/// Free a tracker. NULL is allowed (no effect).
///
/// # Safety
/// `t` must be NULL or a handle from [`ft_tracker_new`] that was not freed yet.
#[no_mangle]
pub unsafe extern "C" fn ft_tracker_free(t: *mut FtTracker) {
    guard_void(|| {
        if !t.is_null() {
            // SAFETY: the handle came from Box::into_raw.
            drop(unsafe { Box::from_raw(t) });
        }
    })
}

/// Handle one `trust_decision` event given as one line of JSON text.
///
/// A decision that breaks a rule is not a call error: the call returns FT_STATUS_OK and
/// `out->kind` is FT_DECISION_KIND_INVALID with the reasons in `out->errors`.
///
/// The function overwrites `*out` and does not free its old contents: free an old result with
/// [`ft_handled_decision_free`] first. On success, free `*out` with [`ft_handled_decision_free`].
/// On an error, `*out` is empty (safe to free). A NUL character in an output text becomes U+FFFD.
///
/// # Safety
/// `t` must be a live tracker handle, `json` a NUL-terminated string, `out` writable memory
/// (each may be NULL, which gives FT_STATUS_NULL_POINTER).
#[no_mangle]
pub unsafe extern "C" fn ft_tracker_push(t: *mut FtTracker, json: *const c_char, out: *mut FtHandledDecision) -> FtStatus {
    guard(|| {
        if out.is_null() {
            return Err(Fail::null("out"));
        }
        // SAFETY: `out` is not NULL; the caller guarantees it is writable.
        unsafe { out.write(FtHandledDecision::empty()) };
        if t.is_null() {
            return Err(Fail::null("tracker"));
        }
        // SAFETY: the caller guarantees a NUL-terminated string.
        let text = unsafe { read_str(json, "json") }?;
        // SAFETY: the handle came from ft_tracker_new.
        let tracker = unsafe { &mut (*t).inner };
        let h = tracker.push_text(text);
        let c = handled_to_c(&h);
        // SAFETY: as above.
        unsafe { out.write(c) };
        Ok(())
    })
}

/// Free the strings inside a handled decision and reset it to empty. NULL is allowed. Calling it twice is safe.
///
/// # Safety
/// `h` must be NULL or point to a struct filled by [`ft_tracker_push`] (or reset by this function).
#[no_mangle]
pub unsafe extern "C" fn ft_handled_decision_free(h: *mut FtHandledDecision) {
    guard_void(|| {
        if h.is_null() {
            return;
        }
        // Read only the pointer fields through raw pointers: no reference to the C-owned struct.
        // SAFETY: the caller guarantees a valid struct; the pointers came from to_c / to_c_list.
        unsafe {
            free_c(ptr::addr_of_mut!((*h).profile).read());
            free_c(ptr::addr_of_mut!((*h).committed).read());
            free_c_list(ptr::addr_of_mut!((*h).offered).read(), ptr::addr_of_mut!((*h).n_offered).read());
            free_c_list(ptr::addr_of_mut!((*h).errors).read(), ptr::addr_of_mut!((*h).n_errors).read());
            free_c_list(ptr::addr_of_mut!((*h).warnings).read(), ptr::addr_of_mut!((*h).n_warnings).read());
            h.write(FtHandledDecision::empty());
        }
    })
}

// ---------------------------------------------------------------------------
// stream validator: check a NeuralTextStream event by event
// ---------------------------------------------------------------------------

/// A stream validator (opaque). Make it with [`ft_validator_new`].
pub struct FtValidator {
    inner: StreamValidator,
    last_row: Vec<f64>,
}

/// The type of a validated stream event.
#[repr(C)]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum FtEventKind {
    Header = 0,
    Frame = 1,
    Hypothesis = 2,
    SegmentEnd = 3,
    End = 4,
    /// The event was ignored (for example an event after `end`).
    Ignored = 5,
    /// Another event type.
    Other = 6,
}

/// What [`ft_validator_push`] found (output, no owned memory).
#[repr(C)]
#[derive(Debug, Clone, Copy)]
pub struct FtStreamEvent {
    pub kind: FtEventKind,
    /// Header: the vocabulary size.
    pub vocab_size: usize,
    /// Frame: the time stamp in seconds.
    pub t: f64,
    /// Frame: the number of values in the row (read them with [`ft_validator_last_row`]).
    pub n_row: usize,
    /// Hypothesis: the `is_final` flag.
    pub is_final: bool,
}

impl FtStreamEvent {
    fn empty() -> FtStreamEvent {
        FtStreamEvent { kind: FtEventKind::Other, vocab_size: 0, t: 0.0, n_row: 0, is_final: false }
    }
}

/// Make a new stream validator. Free it with [`ft_validator_free`].
///
/// # Safety
/// `out` must be NULL or point to writable memory.
#[no_mangle]
pub unsafe extern "C" fn ft_validator_new(out: *mut *mut FtValidator) -> FtStatus {
    guard(|| {
        if out.is_null() {
            return Err(Fail::null("out"));
        }
        let v = FtValidator { inner: StreamValidator::new(), last_row: Vec::new() };
        // SAFETY: `out` is not NULL; the caller guarantees it is writable.
        unsafe { *out = Box::into_raw(Box::new(v)) };
        Ok(())
    })
}

/// Free a validator. NULL is allowed (no effect).
///
/// # Safety
/// `v` must be NULL or a handle from [`ft_validator_new`] that was not freed yet.
#[no_mangle]
pub unsafe extern "C" fn ft_validator_free(v: *mut FtValidator) {
    guard_void(|| {
        if !v.is_null() {
            // SAFETY: the handle came from Box::into_raw.
            drop(unsafe { Box::from_raw(v) });
        }
    })
}

/// Validate one stream event given as one line of JSON text.
///
/// Returns FT_STATUS_INVALID if the event breaks a stream rule (the message is in
/// [`ft_last_error`]). `out` may be NULL if the caller does not need the result.
///
/// # Safety
/// `v` must be a live validator handle, `json` a NUL-terminated string, `out` NULL or writable memory.
#[no_mangle]
pub unsafe extern "C" fn ft_validator_push(v: *mut FtValidator, json: *const c_char, out: *mut FtStreamEvent) -> FtStatus {
    guard(|| {
        if !out.is_null() {
            // SAFETY: the caller guarantees `out` is writable.
            unsafe { out.write(FtStreamEvent::empty()) };
        }
        if v.is_null() {
            return Err(Fail::null("validator"));
        }
        // SAFETY: the caller guarantees a NUL-terminated string.
        let text = unsafe { read_str(json, "json") }?;
        // SAFETY: the handle came from ft_validator_new.
        let v = unsafe { &mut *v };
        let r = v.inner.push_text(text).map_err(|e| Fail::invalid(e.to_string()))?;
        let mut ev = FtStreamEvent::empty();
        match r {
            PushResult::Header { vocab_size } => {
                ev.kind = FtEventKind::Header;
                ev.vocab_size = vocab_size;
            }
            PushResult::Frame { t, row } => {
                ev.kind = FtEventKind::Frame;
                ev.t = t;
                ev.n_row = row.len();
                v.last_row = row;
            }
            PushResult::Hypothesis { is_final } => {
                ev.kind = FtEventKind::Hypothesis;
                ev.is_final = is_final;
            }
            PushResult::SegmentEnd => ev.kind = FtEventKind::SegmentEnd,
            PushResult::End => ev.kind = FtEventKind::End,
            PushResult::Ignored { .. } => ev.kind = FtEventKind::Ignored,
            PushResult::Other => ev.kind = FtEventKind::Other,
        }
        if !out.is_null() {
            // SAFETY: as above.
            unsafe { out.write(ev) };
        }
        Ok(())
    })
}

/// The row of the last valid frame event (one log probability per vocabulary entry), or NULL if none.
///
/// The memory belongs to the validator. It stays valid until the next push or until the
/// validator is freed. `n` (if not NULL) receives the number of values.
///
/// # Safety
/// `v` must be NULL or a live validator handle. `n` must be NULL or writable memory.
#[no_mangle]
pub unsafe extern "C" fn ft_validator_last_row(v: *const FtValidator, n: *mut usize) -> *const f64 {
    let mut result: *const f64 = ptr::null();
    let mut len = 0usize;
    guard_void(|| {
        if !v.is_null() {
            // SAFETY: the caller guarantees a live handle.
            let row = unsafe { &(*v).last_row };
            if !row.is_empty() {
                result = row.as_ptr();
                len = row.len();
            }
        }
    });
    if !n.is_null() {
        // SAFETY: the caller guarantees `n` is writable.
        unsafe { *n = len };
    }
    result
}

/// Copy the last valid frame's dense log probabilities into caller-owned memory.
///
/// Pass a capacity in doubles, at least the frame event's `n_row`. Only the first `n_row`
/// doubles are written. With no valid frame yet or insufficient capacity, returns FT_STATUS_INVALID
/// and leaves the destination untouched. The copy survives later pushes and freeing the validator.
///
/// # Safety
/// `v` must be NULL or a live validator handle. `dst` must be NULL or an aligned writable buffer of
/// `capacity` doubles, separate from the validator's memory. Both pointers are required for success.
#[no_mangle]
pub unsafe extern "C" fn ft_validator_copy_last_row(v: *const FtValidator, dst: *mut f64, capacity: usize) -> FtStatus {
    guard(|| {
        // SAFETY: the caller guarantees a live handle for non-NULL v.
        let v = unsafe { v.as_ref() }.ok_or_else(|| Fail::null("v"))?;
        if dst.is_null() {
            return Err(Fail::null("dst"));
        }
        if v.last_row.is_empty() {
            return Err(Fail::invalid("no frame row available"));
        }
        if capacity < v.last_row.len() {
            return Err(Fail::invalid("frame row exceeds destination capacity"));
        }
        // SAFETY: the caller supplied a disjoint buffer, and we checked its capacity.
        unsafe { ptr::copy_nonoverlapping(v.last_row.as_ptr(), dst, v.last_row.len()) };
        Ok(())
    })
}
