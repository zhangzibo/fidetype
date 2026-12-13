//! Per-word alternatives from the calibrated final n-best list.
use super::{err, py_split, py_sum, CoreError, WordChoice};
use alloc::{collections::BTreeMap, string::{String, ToString}, vec, vec::Vec};

#[derive(Debug, Clone)]
pub(super) struct WordPolicy {
    pub threshold: f64,
    pub min_conf: f64,
    pub max_slots: Option<usize>,
    pub shown: usize,
    pub retained: usize,
}

// Find where the Python edit-distance traceback crosses the middle reference row.
// Carry that column along the chosen path (diagonal, deletion, insertion on ties).
// Keeping two rows bounds scratch space even for a long device transcript.
fn crossing(a: &[&str], b: &[&str], middle: usize) -> usize {
    let mut cost: Vec<usize> = (0..=b.len()).collect();
    let mut origin: Vec<usize> = (0..=b.len()).collect();
    for (i, &word) in a.iter().enumerate() {
        let mut diagonal = cost[0];
        let mut diagonal_origin = origin[0];
        cost[0] = i + 1;
        for (j, &alt) in b.iter().enumerate() {
            let col = j + 1;
            let sub = diagonal + usize::from(word != alt);
            let del = cost[col] + 1;
            let ins = cost[j] + 1;
            diagonal = cost[col];
            let previous_origin = origin[col];
            cost[col] = sub.min(del).min(ins);
            origin[col] = if i + 1 == middle { col }
                else if cost[col] == sub { diagonal_origin }
                else if cost[col] == del { previous_origin }
                else { origin[j] };
            diagonal_origin = previous_origin;
        }
    }
    origin[b.len()]
}

// Insertions go to the previous slot, leading insertions to slot zero.
fn align<'a>(a: &[&str], b: &[&'a str], offset: usize, chunks: &mut [Vec<&'a str>]) {
    if b.is_empty() { return; }
    if a.is_empty() {
        chunks[offset.saturating_sub(1)].extend_from_slice(b);
    } else if a.len() == 1 {
        let diag = b.iter().rposition(|&word| word == a[0]).unwrap_or(b.len() - 1);
        chunks[offset.saturating_sub(1)].extend_from_slice(&b[..diag]);
        chunks[offset].extend_from_slice(&b[diag..]);
    } else {
        let mid = a.len() / 2;
        let col = crossing(a, b, mid);
        align(&a[..mid], &b[..col], offset, chunks);
        align(&a[mid..], &b[col..], offset + mid, chunks);
    }
}

impl WordPolicy {
    pub(super) fn choices(&self, texts: &[&str], post: &[f64], scores: &[f64], temperature: f64)
                          -> Result<Option<Vec<WordChoice>>, CoreError> {
        let reference = py_split(texts[0]);
        let n = reference.len();
        if n == 0 { return Ok(None); }
        if post.iter().any(|p| !p.is_finite()) {
            return err("nonfinite word posterior");
        }
        // NumPy and portable libm can round exp/log differently. Bound the
        // supported comparison domain in terms of score scale and additions.
        // Never round a threshold or pick either action inside the exclusion band.
        let scale = scores.iter().map(|s| libm::fabs(s / temperature)).fold(0.0, f64::max);
        let band = 64.0 * f64::EPSILON * (1.0 + scale + post.len() as f64 + n as f64);
        let near = |value: f64, cutoff: f64| {
            post.len() > 1 && cutoff > 0.0 && libm::fabs(value - cutoff) <= band
        };
        let mut masses = vec![BTreeMap::<String, (f64, Vec<f64>)>::new(); n];
        for ((text, &p), &score) in texts.iter().zip(post).zip(scores) {
            let words = py_split(text);
            let prefix = reference.iter().zip(&words).take_while(|(a,b)| a == b).count();
            let suffix = reference[prefix..].iter().rev().zip(words[prefix..].iter().rev())
                .take_while(|(a,b)| a == b).count();
            let mut chunks = vec![Vec::new(); n];
            for i in 0..prefix { chunks[i].push(words[i]); }
            align(&reference[prefix..n-suffix], &words[prefix..words.len()-suffix], prefix, &mut chunks);
            for i in 0..suffix { chunks[n-suffix+i].push(words[words.len()-suffix+i]); }
            for (mass, chunk) in masses.iter_mut().zip(chunks) {
                let (total, contributors) = mass.entry(chunk.join(" ")).or_default();
                *total += p;
                contributors.push(score);
            }
        }
        let mut choices = Vec::new();
        let mut confidence = Vec::with_capacity(n);
        for (index, (&word, mass)) in reference.iter().zip(masses).enumerate() {
            let mut alts: Vec<_> = mass.into_iter().collect();
            // BTreeMap supplies the alphabetical tiebreaker; sort_by is stable.
            alts.sort_by(|a, b| b.1.0.total_cmp(&a.1.0));
            for pair in alts.windows(2).take(self.retained) {
                let ((left, l_scores), (right, r_scores)) = (&pair[0].1, &pair[1].1);
                if libm::fabs(left - right) <= band && l_scores != r_scores {
                    return err("word alternative ranking at numerical boundary");
                }
            }
            alts.truncate(self.retained);
            let conf = alts.iter().find(|(s, _)| s == word).map_or(0.0, |(_, v)| v.0);
            confidence.push(conf);
            if near(conf, self.threshold) {
                return err("word_conf_threshold at numerical boundary");
            }
            if conf < self.threshold {
                choices.push(WordChoice { index, word: word.to_string(), confidence: conf,
                    alternatives: alts.into_iter().take(self.shown).map(|(s,_)| s).collect() });
            }
        }
        let mean = py_sum(&confidence) / n as f64;
        if near(mean, self.min_conf) {
            return err("offer_words_min_conf at numerical boundary");
        }
        if mean < self.min_conf || self.max_slots.is_some_and(|max| choices.len() > max) {
            Ok(None)
        } else {
            Ok(Some(choices))
        }
    }
}
