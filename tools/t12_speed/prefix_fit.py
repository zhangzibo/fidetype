"""Generated T12 v2 prefix adapter for full_track.replay. No certificate.

The caller owns source and vocabulary verification, independent training
provenance, session mapping and isolation of all callbacks. No historical
test-fitted settings, caches or test-informed selection. The SDK fits its
prefix score on fit + policy grid and tests thresholds on the LTT group.
Under docs/trust-guarantee.md A4, all calibration rows must be independent
of upstream tuning, including the 200 fit rows. The fit_route prototype is
an uncertified diagnostic only. Even a frozen route needs independent
provenance, exchangeability and separate approval for real use.
"""
import hashlib

import numpy as np

from fidetype.adapters import b2t25
from fidetype.adapters.ctc_logits import detect_input_kind
from fidetype.adapters.text_nbest import normalise_item
from fidetype.benchmark import scorecard, tracks
from fidetype.trust import dropin

from . import full_track


# The SDK split digest sorts entries. First appearance controls group assignment.
_CAL_ORDER = "5137b3eba507ee5285be95b0b676634a359019a0642e1c900243f25a35e01834"


def _frames(acoustic, group, x):
    # T12 v2 uses a 32-bin patch (pad a short trial once) and stride four.
    if (type(x) is not np.ndarray or x.dtype != np.float32 or x.ndim != 2
            or not len(x) or x.shape[1] != 512 or not np.isfinite(x).all()):
        raise ValueError("invalid T12 bins")
    n = max(1, 1 + (len(x) - 32) // 4)
    lp = acoustic(group, x)
    if (type(lp) is not np.ndarray or lp.dtype != np.float32
            or lp.shape != (n, len(b2t25.SYMBOL_VOCAB)) or not np.isfinite(lp).all()
            or detect_input_kind(lp) != "log_probs"):
        raise ValueError("expected T12 v2 phoneme log probabilities")
    return lp.copy()


def _candidates(output):
    # Validate before SDK whitespace folding, merging or ranking can hide drift.
    if type(output) is str:
        output = [output]
    if type(output) not in (list, tuple):
        raise ValueError("expected a T12 n-best list")
    items = []
    for candidate in output:
        if type(candidate) not in (str, tuple, dict):
            raise ValueError("unsupported T12 candidate")
        item = normalise_item(candidate)
        text = item["text"]
        if type(text) is not str or not text or text != b2t25.normalize_words(text):
            raise ValueError("expected canonical T12 decoder text")
        items.append(item)
    return items


def _row(key, guard, lp):
    # As in P15-26, keep the full decoder top choice from this same decision.
    previous = guard._last_nb
    result = guard.decide(lp)
    nb = guard._last_nb
    if nb is None or nb is previous or result.commit_unit != "prefix":
        raise ValueError("missing fresh prefix readout")
    texts = [c.text for c in nb.candidates]
    if result.action == "commit":
        words = texts[0].split() if texts else []
        prefix = result.text.split() if result.text else []
        if (not prefix or words[:len(prefix)] != prefix
                or result.complete is not (prefix == words)):
            raise ValueError("inconsistent prefix commit")
        return scorecard.unit_row(key, texts, commit_events=[result.text], complete=result.complete)
    if result.action == "offer" and result.choices and texts and result.choices[0] == texts[0]:
        return scorecard.unit_row(key, result.choices, action="offer", offer_k=len(result.choices))
    if result.action == "withhold":
        return scorecard.unit_row(key, texts, action="abstain")
    raise ValueError("unexpected guard decision")


def make_fit(*, acoustic, phonemes, fit_route=None, frozen_route=None):
    """Return a fit callback. Frozen acoustic(group, bins) gives float32
    80 ms log probabilities. phonemes(cal_id) returns (cal_id, SDK symbol
    string). Supply exactly one route. The frozen_route callback sees
    only individual temperature-scaled float32 frames as a matrix. For
    uncertified diagnostics, fit_route takes a tuple of (id, group, raw_lp,
    words, symbols) in SDK fit order and returns a decoder with the same API.

    Return a plain string or a plain list/tuple of strings, (text, score)
    tuples or SDK item dicts. Use nonempty canonical T12 text or an empty
    list for no candidates. NullControlError and decoder failures propagate.
    """
    if (fit_route is None) == (frozen_route is None) or not callable(
            frozen_route if fit_route is None else fit_route):
        raise ValueError("supply exactly one callable route")
    split = tracks.load_split(full_track.TRACK)
    if split["digest"] != full_track._DIGEST or tracks.check_split(split):
        raise ValueError("unexpected SDK split")
    cal = [(e["h"], e["g"]) for e in split["entries"] if e["s"] == "cal"]
    if hashlib.sha256("".join(h for h, _ in cal).encode("ascii")).hexdigest() != _CAL_ORDER:
        raise ValueError("changed calibration order")
    test = {h: e["g"] for h, e in scorecard.scored_entries(split).items()}
    groups = [g for _, g in cal]
    order, n_fit, n_grid, n_ltt = dropin._group_split(
        np.random.default_rng(0).permutation(len(cal)), groups, 0)

    def fit(rows):
        frames, words, symbols = [], [], []
        for (unit, session, x, text), (key, group) in zip(rows, cal, strict=True):
            if (type(unit) is not str or type(session) is not str or (unit, session) != (key, group)
                    or type(text) is not str or not text or text != b2t25.normalize_words(text)):
                raise ValueError("wrong calibration identity, order or text")
            h, target = phonemes(key)
            if (type(h) is not str or h != key or type(target) is not str or not target
                    or b2t25.phonemes_to_symbols(b2t25.symbols_to_phonemes(target)) != target):
                raise ValueError("invalid phoneme target")
            frames.append(_frames(acoustic, group, x))
            words.append(text)
            symbols.append(target)

        route = frozen_route
        if fit_route is not None:
            route = fit_route(tuple((*cal[i], frames[i].copy(), words[i], symbols[i]) for i in order[:n_fit]))
        if not callable(route):
            raise ValueError("missing fitted route")

        def decode(lp):
            return _candidates(route(np.array(lp, dtype=np.float32, copy=True)))

        guard = dropin.calibrate(
            frames, words, groups=groups, stream_texts=symbols, alpha=.05, delta=.1,
            seed=0, null_trials=300, input_kind="logits", input_scale="log_probs",
            vocab=b2t25.SYMBOL_VOCAB, blank=0, frame_period=.08, decode_fn=decode,
            confidence="learned", commit_unit="prefix", modality="intracortical",
            decoder_name="generated-t12-prefix", audit_text=False)
        sheet = guard.sheet
        if (guard.commit_unit != "prefix" or (sheet.n_fit, sheet.n_policy, sheet.n_ltt)
                != (n_fit, n_grid, n_ltt)):
            raise ValueError("unexpected SDK calibration")

        def policy(key, group, x):
            if type(key) is not str or type(group) is not str or test.get(key) != group:
                raise ValueError("wrong replay identity")
            return _row(key, guard, _frames(acoustic, group, x))

        return policy

    return fit
