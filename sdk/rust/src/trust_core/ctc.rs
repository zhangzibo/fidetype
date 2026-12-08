//! Final-utterance CTC decoding for the built-in character prefix beam.
use super::{canonical_nbest, err, np_sum, CoreError, Decision, Hypothesis, TrustCore};
use alloc::collections::{BTreeMap, BTreeSet};
use alloc::{string::String, vec, vec::Vec};
use core::cmp::Ordering;

const BEAM: usize = 16;
const N_BEST: usize = 10;
const PRUNE_LOGP: f64 = -6.0;
const NEG: f64 = f64::NEG_INFINITY;

/// One raw beam hypothesis, before the guard normalizes whitespace and merges duplicate texts.
#[derive(Debug)]
pub struct CtcHypothesis {
    /// Concatenated character tokens.
    pub text: String,
    /// Natural log of the summed acoustic path probabilities retained by the beam.
    pub score: f64,
    /// Peak calibrated frame probability on each character's Viterbi alignment.
    pub char_confidences: Vec<f64>,
}

impl TrustCore {
    /// Decode one row-major matrix of natural-log frame probabilities. Supply the
    /// calibration vocabulary in column order and the original CTC blank index.
    /// Supports the exported built-in beam of 16 with single-character labels.
    pub fn decode_frames(
        &self, log_probs: &[f64], vocab: &[&str], blank: usize,
    ) -> Result<Vec<CtcHypothesis>, CoreError> {
        let Some(temperature) = self.builtin_frame_temperature else {
            return err("frame decoding needs a logits bundle with the built-in beam-16 decoder and its temperature");
        };
        let mut seen = BTreeSet::new();
        if blank >= vocab.len() || vocab.iter().enumerate().any(|(i, token)|
            !seen.insert(token) || (i != blank && token.chars().count() != 1)) {
            return err("expected distinct character labels and a valid blank index");
        }
        // Python's alignment path checks vocab[1:] for single-character labels.
        if blank != 0 && vocab[blank].chars().count() != 1 {
            return err("a multi-character blank label must be in column zero");
        }
        if log_probs.is_empty() || log_probs.len() % vocab.len() != 0 {
            return err("expected complete, nonempty frames");
        }
        let frames = log_probs.len() / vocab.len();
        if frames > 15000 {
            return err("input exceeds the Python guard's 15000-frame limit");
        }
        let lp = calibrated_rows(log_probs, vocab.len(), temperature)?;
        let beams = search(&lp, vocab.len(), blank);
        let mut ranked: Vec<_> = beams.into_iter().map(|beam| {
            let text: String = beam.ids.iter().map(|&i| vocab[i]).collect();
            (beam.total(), text, beam.ids)
        }).collect();
        // Python orders final equal scores by Unicode text, including the empty prefix.
        ranked.sort_by(|a, b| descending(a.0, b.0).then_with(|| a.1.cmp(&b.1)));
        if !ranked[0].0.is_finite() {
            return err("no finite CTC path survived pruning");
        }
        ranked.into_iter().take(N_BEST).map(|(score, text, ids)| {
            let char_confidences = align(&lp, vocab.len(), blank, &ids)?;
            Ok(CtcHypothesis { text, score, char_confidences })
        }).collect()
    }

    /// Apply the bundle's frame temperature and built-in CTC decoder, then run the
    /// calibrated final decision, including frame-count features when applicable.
    pub fn decide_frames(&self, log_probs: &[f64], vocab: &[&str], blank: usize) -> Result<Decision, CoreError> {
        let decoded = self.decode_frames(log_probs, vocab, blank)?;
        let hyps: Vec<_> = decoded.iter().map(|h| Hypothesis {
            text: &h.text, score: h.score, logp_acoustic: Some(h.score), logp_lm: Some(0.0),
            char_confidences: Some(&h.char_confidences),
        }).collect();
        self.decide_nbest(&canonical_nbest(&hyps), Some(log_probs.len() / vocab.len()))
    }
}

fn descending(a: f64, b: f64) -> Ordering {
    b.partial_cmp(&a).expect("validated CTC scores")
}

fn log_sum_exp(row: &[f64], scratch: &mut Vec<f64>) -> f64 {
    let peak = row.iter().copied().fold(NEG, f64::max);
    if !peak.is_finite() { return peak; }
    scratch.clear();
    scratch.extend(row.iter().map(|x| libm::exp(x - peak)));
    peak + libm::log(np_sum(scratch))
}

fn calibrated_rows(input: &[f64], width: usize, temperature: f64) -> Result<Vec<f64>, CoreError> {
    let mut output = input.to_vec();
    let mut scratch = Vec::with_capacity(width);
    for row in output.chunks_exact_mut(width) {
        if row.iter().any(|x| x.is_nan() || *x == f64::INFINITY) {
            return err("invalid frame probability");
        }
        let norm = log_sum_exp(row, &mut scratch);
        if !norm.is_finite() || libm::fabs(norm) > 1e-3 {
            return err("frame log probabilities must log-sum-exp to zero");
        }
        // Both the adapter and TemperatureScaler store their result as float32.
        for x in row.iter_mut() { *x = (*x - norm) as f32 as f64; }
        if temperature != 1.0 {
            for x in row.iter_mut() { *x /= temperature; }
            let norm = log_sum_exp(row, &mut scratch);
            if !norm.is_finite() { return err("unrepresentable frame temperature"); }
            for x in row { *x = (*x - norm) as f32 as f64; }
        }
    }
    Ok(output)
}

fn log_add(a: f64, b: f64) -> f64 {
    if a == NEG { return b; }
    if b == NEG { return a; }
    a.max(b) + libm::log1p(libm::exp(-libm::fabs(a - b)))
}

struct Beam {
    ids: Vec<usize>,
    blank: f64,
    nonblank: f64,
}

impl Beam {
    fn total(&self) -> f64 { log_add(self.blank, self.nonblank) }
}

// Look up prefixes by label sequence. The vector retains their insertion order
// for Python's stable cutoff when more than 16 prefixes tie.
fn slot<'a>(next: &'a mut Vec<Beam>, index: &mut BTreeMap<Vec<usize>, usize>, ids: &[usize]) -> &'a mut Beam {
    let pos = match index.get(ids) {
        Some(&pos) => pos,
        None => {
            let pos = next.len();
            next.push(Beam { ids: ids.to_vec(), blank: NEG, nonblank: NEG });
            index.insert(ids.to_vec(), pos);
            pos
        }
    };
    &mut next[pos]
}

fn search(lp: &[f64], width: usize, blank: usize) -> Vec<Beam> {
    let mut beams = vec![Beam { ids: Vec::new(), blank: 0.0, nonblank: NEG }];
    for row in lp.chunks_exact(width) {
        let mut labels: Vec<_> = (0..width).filter(|&i| i != blank && row[i] >= PRUNE_LOGP).collect();
        labels.sort_by(|&i, &j| descending(row[i], row[j]));
        let mut next = Vec::new();
        let mut index = BTreeMap::new();
        for mut beam in beams {
            let total = beam.total();
            let last = beam.ids.last().copied();
            let same = slot(&mut next, &mut index, &beam.ids);
            same.blank = log_add(same.blank, total + row[blank]);
            if let Some(last) = last {
                same.nonblank = log_add(same.nonblank, beam.nonblank + row[last]);
            }
            for &label in &labels {
                let prob = if Some(label) == last { beam.blank } else { total };
                if prob == NEG { continue; }
                beam.ids.push(label);
                let longer = slot(&mut next, &mut index, &beam.ids);
                longer.nonblank = log_add(longer.nonblank, prob + row[label]);
                beam.ids.pop();
            }
        }
        if next.len() > BEAM {
            next.sort_by(|a, b| descending(a.total(), b.total()));
            next.truncate(BEAM);
        }
        beams = next;
    }
    beams
}

fn align(lp: &[f64], width: usize, blank: usize, ids: &[usize]) -> Result<Vec<f64>, CoreError> {
    if ids.is_empty() { return Ok(Vec::new()); }
    let frames = lp.len() / width;
    let states = 2 * ids.len() + 1;
    let token = |s: usize| if s % 2 == 0 { blank } else { ids[s / 2] };
    let mut previous = vec![NEG; states];
    previous[0] = lp[blank];
    previous[1] = lp[ids[0]];
    let mut current = vec![NEG; states];
    let size = frames.checked_mul(states).ok_or_else(|| CoreError("alignment size overflow".into()))?;
    let mut back = Vec::<u8>::new();
    back.try_reserve_exact(size).map_err(|_| CoreError("insufficient memory for CTC alignment".into()))?;
    back.resize(size, 0);
    for (t, row) in lp.chunks_exact(width).enumerate().skip(1) {
        for s in 0..states {
            // Strict comparisons prefer stay, advance, then skip on a tie.
            let mut from = s;
            if s > 0 && previous[s - 1] > previous[from] {
                from = s - 1;
            }
            if s >= 3 && s % 2 == 1 && token(s) != token(s - 2) && previous[s - 2] > previous[from] {
                from = s - 2;
            }
            current[s] = previous[from] + row[token(s)];
            back[t * states + s] = (s - from) as u8;
        }
        core::mem::swap(&mut current, &mut previous);
    }
    // Equal end scores choose the last label before the trailing blank.
    let mut state = if previous[states - 1] > previous[states - 2] { states - 1 } else { states - 2 };
    let mut conf = vec![0.0_f64; ids.len()];
    if previous[state] != NEG {
        for t in (0..frames).rev() {
            if state % 2 == 1 {
                let i = state / 2;
                conf[i] = conf[i].max(libm::exp(lp[t * width + ids[i]]));
            }
            state -= back[t * states + state] as usize;
        }
    }
    Ok(conf)
}
