//! Integer n-best inference for sentence threshold policies. Prepare a bundle once at startup.
use super::{
    calibrate_conf, cp_len, edit_distance, err, normalized_candidate, py_space, py_split, Action,
    Combine, ConfScore, CoreError, OfferFeature, QuantHypothesis, RawAction, Reason, TrustCore,
};
use alloc::{string::String, vec::Vec};

/// A probability or risk of one in the returned Q24 representation.
pub const ONE: i64 = 1 << 24;

#[derive(Debug, PartialEq)]
pub struct FixedDecision {
    pub action: Action,
    pub raw_action: RawAction,
    pub reason: Reason,
    /// The committed sentence, offered choices, or an empty list for withhold.
    pub choices: Vec<String>,
    pub p_top1_q24: i64,
    pub guard_risk_q24: i64,
}

struct Candidate {
    text: String,
    score: i32,
    conf: Vec<u8>,
}

/// Prepared integer coefficients and lookup tables. No floating-point operations in `decide`.
pub struct FixedCore {
    bits: u32,
    inverse_t_q22: i64,
    exp: Vec<i64>,
    low_conf: [bool; 256],
    k: usize,
    evidence_weight: i64,
    consistency_weight: i64,
    combine: Combine,
    conf_q: Option<i64>,
    conf_score: ConfScore,
    other: bool,
    use_guard: bool,
    commit_p: i64,
    commit_max_risk: i64,
    commit_max_set: Option<usize>,
    abstain_risk: i64,
    min_chars: usize,
    min_words: usize,
    gate_risk: i64,
    offer_k: usize,
    fallback_offer: bool,
    final_attempt: bool,
    offers: Vec<(OfferFeature, i64, i64)>,
}

fn q24(x: f64) -> i64 {
    libm::round(x * ONE as f64) as i64
}

// Directed rounding preserves the side of each threshold for exact Q24 inputs.
fn lower_bound(x: f64) -> i64 {
    libm::ceil(x * ONE as f64) as i64
}

fn upper_bound(x: f64) -> i64 {
    libm::floor(x * ONE as f64) as i64
}

impl TrustCore {
    /// Prepare opt-in fixed-point inference for already quantized hypotheses. Learned commit scores
    /// require the default float path. Both input and configuration limits are checked before use.
    pub fn fixed(&self, frac_bits: u32) -> Result<FixedCore, CoreError> {
        if self.policy.words.is_some() {
            return err("fixed inference does not compute aligned word choices (offer_words)");
        }
        if self.score.is_some() {
            return err("fixed inference requires a sentence threshold policy without a learned score");
        }
        if frac_bits > 16 || !(1.0 / 64.0..=64.0).contains(&self.sentence_t) {
            return err("fixed inference supports 0..16 fraction bits and sentence temperatures in [1/64, 64]");
        }
        if !self.char_t.is_finite() || self.char_t <= 0.0 ||
            ![self.guard.w_evidence, self.guard.w_consistency].iter().all(|v| (0.0..=1.0).contains(v)) {
            return err("fixed inference needs a finite positive character temperature and guard weights in [0, 1]");
        }
        if [self.policy.commit_p, self.policy.commit_max_risk, self.policy.abstain_risk,
            self.guard.low_conf_threshold].iter().any(|x| x.is_nan()) {
            return err("fixed inference requires ordered policy and guard thresholds");
        }
        let gate = self.gate.as_ref().ok_or_else(|| CoreError("missing commit gate".into()))?;
        let low_conf = core::array::from_fn(|i| {
            let c = i as f64 / 255.0;
            (if self.char_t == 1.0 { c } else { calibrate_conf(c, self.char_t) }) < self.guard.low_conf_threshold
        });
        // exp(-x) sampled every 1/64, with linear interpolation at inference.
        let exp = (0..=24 * 64).map(|i| q24(libm::exp(-(i as f64) / 64.0))).collect();
        Ok(FixedCore {
            bits: frac_bits, inverse_t_q22: libm::round((1u64 << 22) as f64 / self.sentence_t) as i64,
            exp, low_conf, k: self.guard.consistency_k, evidence_weight: q24(self.guard.w_evidence),
            consistency_weight: q24(self.guard.w_consistency), combine: self.guard.combine,
            conf_q: (!self.conf_q.is_nan()).then(|| upper_bound(self.conf_q + 1e-12)), conf_score: self.conf_score,
            other: self.conf_marginal && self.conf_q.is_infinite(), use_guard: self.use_guard,
            commit_p: lower_bound(self.policy.commit_p), commit_max_risk: upper_bound(self.policy.commit_max_risk),
            commit_max_set: self.policy.commit_max_set, abstain_risk: lower_bound(self.policy.abstain_risk),
            min_chars: gate.min_chars, min_words: gate.min_words, gate_risk: lower_bound(gate.max_guard_risk.unwrap_or(1.0)),
            offer_k: self.policy.offer_max_k, fallback_offer: self.policy.fallback_offer,
            final_attempt: self.final_attempt,
            offers: self.offer_gates.iter().map(|g| (g.feature, g.sign as i64, lower_bound(g.threshold))).collect(),
        })
    }
}

fn ratio(numerator: i64, denominator: i64) -> i64 {
    (numerator + denominator / 2) / denominator
}

impl FixedCore {
    fn weight(&self, gap: i64) -> i64 {
        let pos = (gap * self.inverse_t_q22) >> self.bits;
        if pos >= ((self.exp.len() - 1) as i64) << 16 {
            return 0;
        }
        let index = (pos >> 16) as usize;
        let fraction = pos & 65535;
        self.exp[index] - ratio((self.exp[index] - self.exp[index + 1]) * fraction, 65536)
    }

    fn risk(&self, items: &[Candidate], weights: &[i64]) -> i64 {
        let top = &items[0];
        let low = if top.text.is_empty() {
            ONE
        } else if top.conf.is_empty() {
            0
        } else {
            let n = top.conf.iter().filter(|q| self.low_conf[**q as usize]).count();
            ratio(n as i64 * ONE, top.conf.len() as i64)
        };
        let words = py_split(&top.text);
        let mut total = 0;
        let mut weighted = 0;
        for (c, &w) in items.iter().zip(weights).take(self.k) {
            let other = py_split(&c.text);
            let len = words.len().max(other.len());
            if w != 0 && words != other {
                weighted += w * ratio(edit_distance(&words, &other) as i64 * ONE, len as i64);
            }
            total += w;
        }
        let disagreement = if total > 0 { ratio(weighted, total) } else { 0 };
        let evidence = ratio(self.evidence_weight * low, ONE);
        let consistency = ratio(self.consistency_weight * disagreement, ONE);
        match self.combine {
            Combine::Max => evidence.max(consistency),
            Combine::Mean => (evidence + consistency).min(ONE),
        }
    }

    /// Scores use the fraction width passed to `TrustCore::fixed`. Confidence bytes use q/255.
    /// At most 4096 hypotheses per list so the integer accumulators remain in range.
    pub fn decide(&self, hyps: &[QuantHypothesis<'_>]) -> Result<FixedDecision, CoreError> {
        if hyps.is_empty() || hyps.len() > 4096 {
            return err("fixed inference needs 1..4096 hypotheses");
        }
        let mut items: Vec<Candidate> = Vec::with_capacity(hyps.len());
        for h in hyps {
            if h.text.len() > (1 << 20) {
                return err("fixed inference supports up to one MiB of UTF-8 per hypothesis");
            }
            if h.logp_acoustic.is_some_and(|v| v > 0) || h.logp_lm.is_some_and(|v| v > 0) {
                return err("log probabilities must be nonpositive");
            }
            if h.char_confidences.is_some_and(|cc| cc.len() != cp_len(h.text)) {
                return err("give one confidence byte per Unicode character");
            }
            let (text, conf) = normalized_candidate(h.text, h.char_confidences);
            let cand = Candidate { text, score: h.score, conf };
            match items.iter_mut().find(|c| c.text == cand.text) {
                Some(c) if c.score < cand.score => *c = cand,
                Some(_) => (),
                None => items.push(cand),
            }
        }
        items.sort_by_key(|c| core::cmp::Reverse(c.score));
        let top = &items[0];
        let weights: Vec<i64> = items.iter().map(|c| self.weight(i64::from(top.score) - i64::from(c.score))).collect();
        let sum = weights.iter().sum::<i64>();
        let p = ratio(weights[0] * ONE, sum);
        let risk = self.risk(&items, &weights);
        let applied_risk = if self.use_guard { risk } else { 0 };
        let mut cumulative = 0;
        let mut set_len = 0;
        for w in &weights {
            cumulative += w;
            let nonconformity = match self.conf_score {
                ConfScore::Lac => ONE - ratio(*w * ONE, sum),
                // With at most 4096 hypotheses the largest numerator is 2^60.
                ConfScore::Aps => ratio(cumulative * ONE, sum),
            };
            if self.conf_q.is_some_and(|q| nonconformity > q) { break; }
            set_len += 1;
        }
        let eligible = applied_risk < self.abstain_risk && applied_risk <= self.commit_max_risk
            && p >= self.commit_p && self.commit_max_set.map_or(true, |n| set_len <= n);
        let blocked = eligible && (top.text.chars().filter(|c| !py_space(*c)).count() < self.min_chars ||
            py_split(&top.text).len() < self.min_words || (self.use_guard && risk >= self.gate_risk));
        let (mut action, mut count, mut reason) = if applied_risk >= self.abstain_risk {
            (RawAction::Abstain, 0, Reason::GuardRisk)
        } else if eligible && !blocked {
            (RawAction::Commit, 1, Reason::Confident)
        } else if set_len > 0 && set_len <= self.offer_k && !self.other {
            (RawAction::Offer, set_len, Reason::ConformalSet)
        } else if !self.final_attempt {
            (RawAction::Ask, 0, Reason::Retry)
        } else if self.fallback_offer && self.offer_k > 0 {
            (RawAction::Offer, self.offer_k.min(items.len()), Reason::FinalOffer)
        } else {
            (RawAction::Abstain, 0, Reason::FinalWithhold)
        };
        if blocked { reason = Reason::CommitGate; }
        if action == RawAction::Offer {
            for &(feature, sign, threshold) in &self.offers {
                let value = match feature {
                    OfferFeature::PTop1 => p,
                    OfferFeature::Safety => ONE - risk,
                    OfferFeature::Margin => items.get(1).map_or(0, |second| ratio(
                        (i64::from(top.score) - i64::from(second.score)) * ONE,
                        (1 << self.bits) * cp_len(&top.text).max(1) as i64)),
                    OfferFeature::ConfMean if top.conf.is_empty() => 0,
                    OfferFeature::ConfMean => ratio(top.conf.iter().map(|&c| i64::from(c)).sum::<i64>() * ONE,
                                                    255 * top.conf.len() as i64),
                };
                if sign * value < threshold {
                    (action, count, reason) = (RawAction::Abstain, 0, Reason::OfferGate);
                    break;
                }
            }
        }
        Ok(FixedDecision { action: action.user(), raw_action: action, reason,
            choices: items[..count].iter().map(|c| c.text.clone()).collect(),
            p_top1_q24: p, guard_risk_q24: risk })
    }
}
