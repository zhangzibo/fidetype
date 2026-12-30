"""Private P14-27 val_eval batch -> paired.Row. No file access or calibration.

Caller authenticates the ordered feature/trial/session join, references and
decoder from checkpoint.load, the original lexicon, fallback set, unigram and
sentence LM, and a dedicated frozen P14-05 sentence guard using Words as
decode_fn. Supply independently verified configuration and calibration pins.
Only paired/selection.compare checks full coverage, controls and certification.
Never publish rows or reuse the offline arm as a causal decoder.
"""
from dataclasses import dataclass
import math

import numpy as np

from fidetype.adapters import b2t25 as b
from fidetype.adapters.ctc_logits import detect_input_kind
from fidetype.eval.metrics import ctc_greedy_decode, edit_distance
from fidetype.lm import ctc_prefix_beam_search
from fidetype.lm.phoneme_words import PhonemeWordDecoder
from fidetype.streams.spec import NeuralTextStream
from fidetype.trust.dropin import COMMIT_GATE, TrustGuard
from fidetype.trust.types import from_lm_hypotheses

from . import checkpoint, paired, selection
from .comparison import require


@dataclass(frozen=True, repr=False)
class Reference:
    unit: str
    session: int
    phones: tuple[int, ...]  # M4-01 prepared IDs, including internal SIL
    words: str

    def digest(self):
        """Independent roster producer's Trial.reference convention."""
        return selection._digest(["P14-27-ref-v1", self.session, self.phones, b.normalize_words(self.words)])


class Words:
    """Original B2T '25 vector beam and word recipe shared by both readouts."""

    _recipe = dict(lm_weight=1., edit_penalty=12., word_bonus=3., unigram_weight=1.,
                   per_slot=6, per_hyp=8, n_best=10, drop_penalty=15., oov_logp=-20.)

    def __init__(self, lexicon, unigram_logp, sentence_lm):
        require(callable(sentence_lm))
        self._decoder = PhonemeWordDecoder(lexicon, unigram_logp, sentence_lm=sentence_lm, **self._recipe)

    def _words(self, stream):
        require(all(getattr(self._decoder, k) == v for k, v in self._recipe.items()))
        hyps = ctc_prefix_beam_search(stream, None, search="vector", beam=64, n_best=20,
                                     prune_topk=None, prune_logp=-8., space_rules=True)
        nb = from_lm_hypotheses(self._decoder.decode(hyps), stream.meta, confidence_variant=None)
        require(all(math.isfinite(c.score) for c in nb.candidates))
        return nb

    def __call__(self, log_probs):
        # P14-03 guard callback uses a relative 80 ms grid after frame scaling.
        lp = np.ascontiguousarray(log_probs, dtype=np.float32)
        st = NeuralTextStream(lp, np.arange(len(lp)) * b.FRAME_PERIOD_S, list(b.SYMBOL_VOCAB),
                              blank_id=0, vocab_type="phoneme")
        out = []
        for c in self._words(st).candidates:
            item = dict(text=c.text, score=float(c.score))
            for field in ("logp_acoustic", "logp_lm"):
                value = getattr(c, field)
                if math.isfinite(value) and value <= 0:
                    item[field] = float(value)
            if c.char_confidences:
                item["char_confidences"] = [min(1., max(0., v)) for v in c.char_confidences]
            out.append(item)
        return out


def _check_identity(guard, config_id):
    # The public configuration can change independently of the active layer.
    layer = guard._layer
    require(type(config_id) is str and config_id and
            config_id == guard.config_id == guard.sheet.config_id == layer.config_id == layer.config.config_id)


def _row(trial, truth, symbols, lp, latency, guard, config_id):
    frames = 1 + (trial.bins - b.PATCH_SIZE) // b.PATCH_STRIDE
    require(type(lp) is np.ndarray and lp.dtype == np.float32 and lp.shape == (frames, len(b.VOCAB))
            and np.isfinite(lp).all() and detect_input_kind(lp) == "log_probs")
    stream = NeuralTextStream(lp, b.frame_times(frames), list(b.SYMBOL_VOCAB), blank_id=0,
                              vocab_type="phoneme", frame_period=b.FRAME_PERIOD_S, latency=latency,
                              meta={"decoder.causal": latency == 0, "decoder.lookahead_s": latency})
    greedy = ctc_greedy_decode(stream)
    raw = guard._user_decode._words(stream)
    top = raw.texts[0] if raw else ""

    # P14-05/P5-23: read this decision's calibrated, sorted n-best even
    # when no text is shown. Never sort the raw T=1 list as a substitute.
    guard._last_nb = None
    result = guard._decide_quiet(lp)
    nb = guard._last_nb
    _check_identity(guard, config_id)
    require(nb is not None and result.commit_unit == "sentence"
            and result.config_id == result.event["config_id"] == config_id)
    choice = " ".join(nb.texts[0].split()) if nb else ""
    require(result.action in ("commit", "offer", "withhold"))
    commit = result.action == "commit"
    if commit:
        require(result.complete is True and choice and " ".join(result.text.split()) == choice)
    else:
        require(result.text is None)

    exact = choice == truth
    return paired.Row(trial, edit_distance(symbols, greedy), edit_distance(truth.split(), top.split()),
                      top == truth, exact, ("correct" if exact else "wrong") if commit else "none")


def score(decoder, x, sess, lengths, *, trials, references, guard, config_id, calibrated_checkpoint_sha256):
    """Score one ordered checkpoint.Decoder batch. Only model inputs reach inference."""
    try:
        require(type(decoder) is checkpoint.Decoder and paired._is_digest(calibrated_checkpoint_sha256)
                and decoder.winner.smoothing in ("causal", "centered") and decoder.winner.lookahead_bins == 0
                and decoder.winner.checkpoint_sha256 == calibrated_checkpoint_sha256)
        require(type(guard) is TrustGuard and type(guard._user_decode) is Words
                and guard.commit_unit == "sentence"
                and guard.config.commit_gate == COMMIT_GATE and guard.config.policy_class == "trust"
                and guard.commit_score is None and guard.halluc_gate is None)
        _check_identity(guard, config_id)
        codec = guard._codec
        require(codec.kind == "logits" and codec.input_scale == "log_probs" and codec.vocab.blank_id == 0
                and codec.vocab.tokens == b.SYMBOL_VOCAB and codec.frame_period == b.FRAME_PERIOD_S)
        require(type(trials) is type(references) is tuple and 0 < len(trials) == len(references) == len(x))
        truths = []
        for t, ref, session, bins in zip(trials, references, sess.tolist(), lengths.tolist(), strict=True):
            require(type(t) is paired.Trial and type(ref) is Reference and paired._is_digest(t.unit)
                    and ref.unit == t.unit and type(ref.session) is int and ref.session == session
                    and type(t.bins) is int and t.bins == bins and bins >= b.PATCH_SIZE)
            require(type(ref.words) is str and type(ref.phones) is tuple
                    and all(type(j) is int and 0 < j < len(b.VOCAB) for j in ref.phones)
                    and all(type(n) is int and n > 0 for n in (t.phones, t.chars, t.words))
                    and len(ref.phones) == t.phones and ref.digest() == t.reference)
            truth = b.normalize_words(ref.words)
            symbols = b.phonemes_to_symbols(b.VOCAB[j] for j in ref.phones)
            require(len(symbols) == t.phones and len(truth) == t.chars and len(truth.split()) == t.words)
            truths.append((truth, symbols))
        require(len({t.unit for t in trials}) == len(trials))
        matrices = decoder.log_probs(x, sess, lengths)
        require(type(matrices) is tuple and len(matrices) == len(trials))
        return tuple(_row(t, truth, symbols, lp, decoder.future_ms / 1000, guard, config_id)
                     for t, (truth, symbols), lp in zip(trials, truths, matrices, strict=True))
    except Exception:
        pass
    raise ValueError("incompatible smoothing scoring evidence")
