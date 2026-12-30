"""Private, prospective P6-09 replay only. No file access, calibration or scoring.

A custodian must verify the native truth, checkpoint and keyed M4 matrices,
calibration separation, frozen SDK guard and exact P14-03 word decoder code
and assets. Supply immutable inputs and an isolated deterministic decode_fn.
The SDK guard JSON binds a decoder name, not executable code or its closure.
source_digest specifies what to pin independently before replay. The returned
manifests still require independent review and pins for migrate.migrate.

Proposed v0.3 abstentions follow docs/benchmark-submission.md lines 80 and
184. P6-02 and P6-02b looked for hypothesis events. The frame route emitted
none, so withheld rows used one empty string. Here they keep up to three
candidates from the same decode. The action remains abstain. CER and WER use
top-1 for every action, so both real and control errors and their differences
can change. This requires prospective review and adoption, then fresh replay
of both decoders on every arm. Do not compare retrospectively with the old
scores or revise historical reports.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
import math

import numpy as np
from fidetype.adapters import b2t25
from fidetype.adapters.ctc_logits import detect_input_kind
from fidetype.benchmark import scorecard
from fidetype.trust import dropin

from . import migrate as m
from .migrate import _require


@dataclass(frozen=True, repr=False)
class Source:
    run: str
    checkpoint_sha256: str
    guard: dropin.TrustGuard
    matrices: tuple[tuple[str, np.ndarray], ...]  # Full original L0 keys, any order.


def _guard_bytes(guard):
    # Exact UTF-8 representation used by TrustGuard.save.
    return (json.dumps(guard.to_dict(), indent=2, sort_keys=True, ensure_ascii=False,
                       allow_nan=False) + "\n").encode()


def _pin(decoder, source, truth_pin, guard_pin, matrices):
    rows = sorted((key, x.shape, x.dtype.str, sha256(x.tobytes()).hexdigest()) for key, x in matrices)
    return m._digest(["log-probs-v1", m.ORDER_SHA256, decoder, source.run,
                      source.checkpoint_sha256, truth_pin, guard_pin, rows])


def source_digest(decoder, source, truth_sha256):
    """Publisher format. Never take the expected digest from the candidate itself."""
    return _pin(decoder, source, truth_sha256, sha256(_guard_bytes(source.guard)).hexdigest(),
                source.matrices)


def _counts(*values):
    _require(all(type(n) is int and n >= 0 for n in values))


def _check_counts(sheet, config):
    parts = sheet.n_fit, sheet.n_policy, sheet.n_ltt
    _counts(*parts, sheet.n_items, sheet.n_ltt_min, sheet.ltt_commits,
            sheet.ltt_wrong_commits, sheet.ltt_gate_blocked)
    _require(min(parts) > 0 and sheet.n_ltt_min > 0 and sum(parts) == sheet.n_items)
    _require(sheet.ltt_wrong_commits <= sheet.ltt_commits <= sheet.n_ltt - sheet.ltt_gate_blocked)
    if "n" in config.risk_control:
        _counts(config.risk_control["n"])
        _require(config.risk_control["n"] == sheet.n_ltt)
    if "split" in config.recipe:
        split = config.recipe["split"]
        sizes = split["fit"], split["policy_grid"], split["ltt"]
        _counts(*sizes)
        _require(sizes == parts)
        if "n_groups" in split:
            _counts(split["n_groups"])
            _require(3 <= split["n_groups"] <= sheet.n_items)

    _require([c.name for c in sheet.controls] == ["uniform", "shuffled"])
    for c in sheet.controls:
        _counts(c.n, c.allowed, c.n_commit)
        _require(c.n == 300 and c.allowed == 15 and c.n_commit <= c.allowed)
        if c.n_offer is not None:  # Older SDK sheets did not count offers.
            _counts(c.n_offer)
            _require(c.n_offer + c.n_commit <= c.n)
    if sheet.offers is not None:
        real = sheet.offers["real"]
        _counts(real["n"], real["n_offer"])
        # A blocked commit can become an offer. Only final actions are exclusive.
        _require(real["n"] == sheet.n_ltt and real["n_offer"] + sheet.ltt_commits <= sheet.n_ltt)
        for row, c in zip(sheet.offers["controls"], sheet.controls, strict=True):
            _counts(row["n"], row["n_offer"], row["allowed_without_test"])
            _require((row["name"], row["n"], row["n_offer"], row["allowed_without_test"]) ==
                     (c.name, c.n, c.n_offer, c.allowed))


def _private_guard(raw, decoder, decode):
    # Rebuild the streaming layer and scratch state. Do not reuse a live
    # layer, mutate the supplied guard, or log utterances and hypotheses.
    saved = json.loads(raw)
    config = dropin.FrozenTrustConfig.from_dict(saved["config"])
    codec = dropin._Codec.from_dict(saved["input"])
    sheet = dropin.GuaranteeSheet.from_dict(saved["sheet"])
    name = "p6-02b-t15-" + decoder
    _require(config.name == codec.decoder["name"] == name and callable(decode))
    _require(codec.kind == sheet.input_kind == "logits" and codec.input_scale == "log_probs")
    _require(codec.frame_period == b2t25.FRAME_PERIOD_S and codec.decoder["modality"] == "intracortical")
    _require(codec.vocab.tokens == b2t25.SYMBOL_VOCAB and codec.vocab.blank_id == 0 and not codec.lexicon)
    _require(config.policy_class == "trust" and config.commit_gate == sheet.commit_gate == dropin.COMMIT_GATE)
    _require(config.config_id == sheet.config_id and sheet.decoder == saved["decode_fn"])
    _require((sheet.alpha, sheet.delta, sheet.seed) == (.05, .1, 0))
    _require(config.risk_control["method"] in ("ltt", "ltt-binomial") and sheet.null_max_commit_rate == .05)
    _require(config.policy["commit_p"] == sheet.commit_threshold and
             (0 <= sheet.commit_threshold <= 1 or sheet.commit_threshold == math.inf))
    _check_counts(sheet, config)
    guard = dropin.TrustGuard(config, codec, sheet, decode, audit_text=False)
    _require((guard.alpha, guard.delta) == (.05, .1) and guard.commit_score is None)
    _require(_guard_bytes(guard) == raw)  # No silently dropped gates or different decoder.
    return guard


def _prepare(decoder, source, truth_pin, expected, shapes):
    _require(type(source) is Source and (source.run, source.checkpoint_sha256) == m.MODELS[decoder])
    _require(type(source.guard) is dropin.TrustGuard and type(expected) is str)
    _require(type(source.matrices) is tuple and len(source.matrices) == len(shapes))
    frames = {}
    for pair in source.matrices:
        _require(type(pair) is tuple and len(pair) == 2)
        key, matrix = pair
        _require(type(key) is str and key not in frames and key in shapes)
        _require(type(matrix) is np.ndarray and matrix.dtype == np.dtype("<f4") and matrix.shape == shapes[key])
        x = matrix.copy()
        _require(np.isfinite(x).all() and detect_input_kind(x) == "log_probs")
        frames[key] = x
    raw = _guard_bytes(source.guard)
    guard_pin = sha256(raw).hexdigest()
    _require(_pin(decoder, source, truth_pin, guard_pin, frames.items()) == expected)
    return _private_guard(raw, decoder, source.guard._user_decode), guard_pin, frames


def _row(guard, h, x):
    # P6-02 guard_row with the proposed v0.3 abstention change above.
    # Take the n-best from this same SDK decode, including on withhold.
    guard._last_nb = None
    result = guard._decide_quiet(x)
    _require(guard._last_nb is not None and result.commit_unit == "sentence")
    nb = [c.text for c in guard._last_nb.candidates]
    action = result.action
    if action == "commit":
        texts = [result.text or ""]
    elif action == "offer":
        texts = list(result.choices) or nb[:1] or [""]
    else:
        _require(action == "withhold")
        action, texts = "abstain", nb[:3] or [""]
    _require(all(type(t) is str for t in texts) and 0 <= result.p_top1 <= 1)
    row = scorecard.unit_row(h, texts, [result.p_top1] + [None]*(len(texts)-1),
                             action=action, score_semantics="calibrated_prob", offer_k=3)
    m._output(row, h)  # Also reject offers too wide for the migration contract.
    return row


def replay(units, references, sources, *, expected_truth_sha256, expected_source_sha256):
    """Return both private Manifest objects. Only frames reach the guard.

    Supply sources and independently retained source pins keyed by m4-12 and
    m4-13. Replay uses each unit hash for P6-02 frame shuffling. The zeros
    control is uniform log probability at the decoder output.
    """
    try:
        units = tuple(units)
        _require(len(units) == 701 and len({u.group for u in units}) == 41)
        split = m.v._split(units)
        order = "\n".join(e["h"] for e in split["entries"])
        _require(split["digest"] == m.DRAFT and sha256(order.encode("ascii")).hexdigest() == m.ORDER_SHA256)
        _require(type(references) is tuple and len(references) == len(units))
        _require(all(type(r) is m.Reference and type(r.key) is type(r.text) is str for r in references))
        _require(type(expected_truth_sha256) is str and m.truth_digest(references) == expected_truth_sha256)
        truth, sizes = m._truth(units, references)
        roster = [(h, t["id"] + "|L0", t["payload"].split("|")[-1]) for h, t in truth.items()]
        shapes = {key: sizes[h] for h, key, _ in roster}
        _require(type(sources) is type(expected_source_sha256) is dict
                 and sources.keys() == expected_source_sha256.keys() == m.MODELS.keys())
        ready = {d: _prepare(d, sources[d], expected_truth_sha256, expected_source_sha256[d], shapes)
                 for d in m.MODELS}
        result = {}
        for decoder, (guard, pin, frames) in ready.items():
            run, checkpoint = m.MODELS[decoder]
            rows = []
            for h, key, ref in roster:
                x = frames[key]
                rng = np.random.default_rng(int(sha256(h.encode()).hexdigest()[:8], 16))
                controls = (x[rng.permutation(len(x))], np.full_like(x, math.log(1 / x.shape[1])))
                for kind, values in zip(m.KINDS, (x, *controls), strict=True):
                    rows.append(m.Record(key, ref, x.shape, run, kind, _row(guard, h, values)))
            _require(sha256(_guard_bytes(guard)).hexdigest() == pin)
            result[decoder] = m.Manifest(expected_truth_sha256, checkpoint, pin, tuple(rows))
        return result
    except Exception:
        # Decoder exceptions can carry private text, keys or paths.
        pass
    raise ValueError("invalid or incomplete T15 replay evidence") from None
