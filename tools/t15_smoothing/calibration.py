"""Private P14-05 calibration per selected decoder, then deferred val_eval.

Caller authenticates checkpoint.load, immutable features, session/role joins,
word assets and ordered manifests. Validation.references_sha256 here is
selection._digest(trials) over the 722 ordered val_select paired.Trial records
with Reference.digest() pins. Only opaque val_eval roster metadata is needed
before fitting. Supply batches of (x, sess, lengths, tuple[scoring.Reference]).
Keep the returned arm private and use selection.compare for the historical
baseline and comparison gates. No registration or authorization here.
"""
from dataclasses import replace

import numpy as np
from fidetype import trust
from fidetype.adapters import b2t25 as b
from fidetype.adapters.ctc_logits import detect_input_kind
from fidetype.benchmark.safe_wpm import controls_from_sheet, guarantee_from_sheet, safe_wpm

from . import checkpoint, paired, scoring, selection
from .comparison import TIMING, require


def _ordered(batches, trials):
    start = 0
    for x, sess, lengths, refs in batches:
        require(type(refs) is tuple and 0 < len(refs) == len(x))
        part = trials[start:start + len(refs)]
        for t, r, session, bins in zip(part, refs, sess.tolist(), lengths.tolist(), strict=True):
            require(type(r) is scoring.Reference and r.unit == t.unit and r.digest() == t.reference
                    and type(r.session) is int and 0 <= r.session == session < 45
                    and type(t.bins) is int and t.bins == bins >= b.PATCH_SIZE)
        yield part, x, sess, lengths, refs
        start += len(refs)
    require(start == len(trials))


def _fit(decoder, batches, trials, words, name, pin):
    inputs, texts, symbols = [], [], []
    for part, x, sess, lengths, refs in _ordered(batches, trials):
        matrices = decoder.log_probs(x, sess, lengths)
        require(type(matrices) is tuple and len(matrices) == len(part))
        for t, r, lp in zip(part, refs, matrices, strict=True):
            require(type(r.phones) is tuple and type(r.words) is str
                    and all(type(i) is int and 0 < i < len(b.VOCAB) for i in r.phones))
            text = b.normalize_words(r.words)
            ph = b.phonemes_to_symbols(b.VOCAB[i] for i in r.phones)
            require(all(type(n) is int and n > 0 for n in (t.phones, t.words, t.chars))
                    and len(ph) == len(r.phones) == t.phones and len(text) == t.chars
                    and len(text.split()) == t.words)
            frames = 1 + (t.bins - b.PATCH_SIZE) // b.PATCH_STRIDE
            require(type(lp) is np.ndarray and lp.dtype == np.float32 and lp.shape == (frames, len(b.VOCAB))
                    and np.isfinite(lp).all() and detect_input_kind(lp) == "log_probs")
            inputs.append(lp)
            texts.append(text)
            symbols.append(ph)
    # Pass the original order. The SDK itself makes the seed-0 permutation.
    # Version identifies this checkpoint in the recipe without changing the fit.
    return trust.calibrate(inputs, texts, alpha=.05, delta=.1, vocab=list(b.SYMBOL_VOCAB), blank=0,
                           input_scale="log_probs", frame_period=.08, decode_fn=words, stream_texts=symbols,
                           decoder_name=name, decoder_version=pin, modality="intracortical", name=name,
                           seed=0, null_trials=300, commit_unit="sentence", audit_text=False)


def _readout(decoder, guard, base, roster):
    cid, sheet = base.result["config_id"], base.sheet

    def evaluate(batches):
        try:
            rows = tuple(row for part, x, sess, lengths, refs in _ordered(batches, roster)
                         for row in scoring.score(decoder, x, sess, lengths, trials=part, references=refs,
                                                  guard=guard, config_id=cid,
                                                  calibrated_checkpoint_sha256=base.checkpoint_sha256))
            require(tuple(r.trial for r in rows) == roster)
            block = safe_wpm([r.commit != "none" for r in rows], [r.commit == "correct" for r in rows],
                             [t.words for t in roster], [t.chars for t in roster],
                             [t.bins * b.BIN_S for t in roster], guarantee=guarantee_from_sheet(sheet),
                             controls=controls_from_sheet(sheet), timing=TIMING, metric_version="0.1")
            return replace(base, rows=rows, result=dict(block, config_id=cid))
        except Exception:
            pass
        raise ValueError("invalid smoothing evaluation evidence")
    return evaluate


def calibrate(decoder, *, checkpoint_sha256, validation, trials, batches, words, roster):
    """Fit once on val_select. Call the returned function on val_eval batches for paired.Arm."""
    try:
        require(type(decoder) is checkpoint.Decoder and type(words) is scoring.Words)
        p = decoder.winner
        require(type(p) is selection.Point and p.smoothing in ("causal", "centered")
                and paired._is_digest(checkpoint_sha256) and p.checkpoint_sha256 == checkpoint_sha256
                and paired._integer(p.lookahead_bins) and p.lookahead_bins == 0)
        require(type(validation) is selection.Validation and type(validation.units) is tuple
                and type(trials) is tuple and len(trials) == p.trials == 722
                and all(type(t) is paired.Trial and paired._is_digest(t.unit) for t in trials)
                and tuple(t.unit for t in trials) == validation.units
                and validation.references_sha256 == selection._digest(trials)
                and validation.phones == p.phones == sum(t.phones for t in trials)
                and p.val_select_sha256 == validation.digest())
        order = tuple(validation.units[i] for i in np.random.default_rng(0).permutation(722))
        split = order[:180], order[180:451], order[451:]
        paired._roster(roster, split)  # also rejects duplicates and any val_eval overlap
        name = "p14-05-t15-m4-13" + ("-centered" if p.smoothing == "centered" else "")
        guard = _fit(decoder, batches, trials, words, name, checkpoint_sha256)
        cid = guard.config_id
        scoring._check_identity(guard, cid)
        require(type(guard) is scoring.TrustGuard and guard._user_decode is words
                and guard.commit_unit == "sentence" and guard.commit_score is guard.halluc_gate is None
                and guard.config.recipe["decoder_id"] == f"{name}@{checkpoint_sha256}"
                and guard.config.recipe["split"] == dict(fit=180, policy_grid=271, ltt=271, seed=0))
        sheet = guard.sheet.to_dict()
        require(guard.config.policy["commit_p"] == sheet["commit_threshold"]
                and guard.config.risk_control["threshold"] == sheet["lambda_hat"]
                and guard.config.commit_gate == sheet["commit_gate"])
        base = paired.Arm(p.smoothing, 0, (1., 1., 12., 3.), p.checkpoint_sha256, checkpoint_sha256,
                          split, sheet, dict(config_id=cid), ())
        paired._guard(base)
        return _readout(decoder, guard, base, roster)
    except trust.NullControlError:
        message = "null controls refused calibration"
    except Exception:
        message = "invalid smoothing calibration evidence"
    raise ValueError(message)
