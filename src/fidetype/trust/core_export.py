"""Export a calibrated trust guard as a small bundle for on-device decisions.

Calibration stays in Python (:func:`fidetype.trust.calibrate`). A device
only needs to *apply* the calibrated guard. This module writes the numbers
and settings that the decision needs as one JSON object, the trust-core
bundle (schema ``fidetype.trust-core/0.1``). The Rust crate reads it
(``fidetype::trust_core::TrustCore``) and gives the same decisions as
``TrustGuard.decide`` on n-best input.

Usage::

    python -m fidetype.trust.core_export my-guard.json -o my-guard.core.json

or, in Python, :func:`core_bundle` (a dict) and :func:`export_core` (a file).

The bundle holds no signal, no text and no participant data. It carries
the guard's ``config_id`` and ``guard_id``, so a device log can cite the
calibrated configuration.

What the trust core does not apply (the export raises ``ValueError``):

- the commit grounding gate (needs the calibrated grounding model and frame evidence);
- a frozen external prefix score (needs the original callable and its inputs);
- a streaming prefix score or repeated attempts (need partial decisions and per-item state);
- offer gates on frame or language-model features (only ``p_top1``,
  ``safety``, ``margin`` and ``conf_mean``);
- a policy other than the threshold policy;
- a commit gate that allows a blank commit (``min_chars < 1``) or has no
  ``max_guard_risk`` (the Rust loader refuses such a bundle: no blank
  commit, no commit at guard risk 1).

A float bundle can offer aligned word choices. The final policy uses the
calibrated n-best posteriors and the frozen slot settings. The Rust integer
engine refuses word-offer bundles at preparation time.
The float engine returns a decision error for multi-hypothesis word comparisons
inside its numerical exclusion band. A device must type nothing on this error.
It leaves the fitted thresholds and the Python policy unchanged.

A guard calibrated on logits can be exported: then the device's own
decoder must give the n-best list, with the frame temperature applied
before decoding, as the guard's decoder did (bundle key ``decoder``). If
such a guard has a learned commit score, the device must also give the
number of input frames (``n_frames``): the score reads frames per
character, and the Rust core returns an error without the count.

Licence: our own code, Apache-2.0.
"""

from __future__ import annotations

import argparse
import json
import math
from os import PathLike
from pathlib import Path
from typing import Any, Mapping, Sequence

__all__ = ["CORE_SCHEMA", "OFFER_FEATURES", "core_bundle", "export_core", "main"]

#: Schema tag of the bundle.
CORE_SCHEMA = "fidetype.trust-core/0.1"
#: Offer-gate features that the trust core can compute from an n-best list.
OFFER_FEATURES = ("p_top1", "safety", "margin", "conf_mean")

_POLICY_KEYS = ("commit_p", "commit_max_risk", "commit_max_set", "offer_max_k", "abstain_risk", "final_fallback")
_GUARD_KEYS = ("low_conf_threshold", "consistency_k", "w_evidence", "w_consistency", "combine")


def _num(x: Any) -> Any:
    """JSON-safe number: non-finite floats as the strings ``"inf"``, ``"-inf"``, ``"nan"``."""
    if x is None or isinstance(x, bool):
        return x
    if isinstance(x, int):
        return x
    v = float(x)
    if math.isnan(v):
        return "nan"
    if math.isinf(v):
        return "inf" if v > 0 else "-inf"
    return v


def _bound(xs: Sequence[float]) -> list[Any]:
    return [None if not math.isfinite(float(v)) else float(v) for v in xs]


def core_bundle(guard: Any) -> dict[str, Any]:
    """The trust-core bundle of a :class:`~fidetype.trust.dropin.TrustGuard` (a JSON-safe dict)."""
    from fidetype.trust.commit_score import LearnedCommitScore
    from fidetype.trust.guard import GuardConfig
    from fidetype.trust.policy import PolicyConfig

    streaming = getattr(guard, "streaming", None) or getattr(getattr(guard, "_layer", None), "streaming", None)
    if streaming is not None and (streaming.max_attempts != 1 or streaming.provisional):
        raise ValueError("the trust core needs one final attempt; streaming prefixes and retries need per-item state")
    cfg = guard.config
    if cfg.use_guard is not True:
        raise ValueError("portable guards require use_guard to be true")
    if getattr(guard, "halluc_gate", None) is not None:
        raise ValueError("the trust core cannot apply a commit grounding gate (it reads the frames)")
    if cfg.policy_class != "trust":
        raise ValueError(f"the trust core applies the threshold policy only (policy_class {cfg.policy_class!r})")
    pol = PolicyConfig(**cfg.policy)
    gcfg = GuardConfig(**cfg.guard)
    score: dict[str, Any] | None = None
    cs = guard.commit_score
    if cs is not None:
        if not isinstance(cs, LearnedCommitScore) or cs.unit not in ("sentence", "prefix"):
            raise ValueError("the trust core applies a learned sentence or prefix score only "
                             "(external functions and streaming state are unavailable); "
                             f"(got {type(cs).__name__}, unit {getattr(cs, 'unit', '?')!r})")
        score = {"unit": cs.unit, "features": list(cs.features), "mean": [float(v) for v in cs.mean],
                 "scale": [float(v) for v in cs.scale], "coef": [float(v) for v in cs.coef],
                 "intercept": float(cs.intercept), "lo": _bound(cs.lo), "hi": _bound(cs.hi),
                 "threshold": _num(cs.threshold)}
    gates = []
    for g in guard.offer_gates:
        if g.base not in OFFER_FEATURES:
            raise ValueError(f"the trust core cannot compute the offer-gate feature {g.feature!r} "
                             "from its final hypotheses (frame statistics or a language model required); "
                             f"(supported: {', '.join(OFFER_FEATURES)})")
        gates.append({"feature": g.feature, "threshold": float(g.threshold)})
    gate = cfg.gate
    if gate is None:
        raise ValueError("the trust core needs a commit gate (no blank commit, no commit at guard risk 1)")
    if int(gate.min_chars) < 1:
        raise ValueError(f"the trust core needs a commit gate with min_chars >= 1 (got {gate.min_chars})")
    if gate.max_guard_risk is None:
        raise ValueError("the trust core needs a commit gate with max_guard_risk (no commit at guard risk 1)")
    out: dict[str, Any] = {
        "schema": CORE_SCHEMA,
        "config_id": guard.config_id,
        "guard_id": guard.guard_id,
        "input_kind": guard.input_kind,
        "sentence_temperature": _num(cfg.sentence_temperature),
        "char_temperature": _num(cfg.char_temperature),
        "conformal": {"q": _num(cfg.conformal_q), "score": cfg.conformal_score, "mode": cfg.conformal_mode},
        "guard": {k: _num(getattr(gcfg, k)) if k != "combine" else gcfg.combine for k in _GUARD_KEYS},
        "use_guard": True,
        "policy": {k: (_num(getattr(pol, k)) if k != "final_fallback" else pol.final_fallback) for k in _POLICY_KEYS},
        "commit_gate": {"min_chars": int(gate.min_chars), "min_words": int(gate.min_words),
                        "max_guard_risk": _num(gate.max_guard_risk)},
        "commit_score": score,
        "offer_gates": gates,
        "final_attempt": True,
    }
    if pol.offer_words:
        sizes = {"offer_words_k": pol.offer_words_k, "word_max_alternatives": cfg.word_max_alternatives}
        if pol.offer_words_max_slots is not None:
            sizes["offer_words_max_slots"] = pol.offer_words_max_slots
        for key, value in sizes.items():
            if type(value) is not int or not 0 <= value < 10**15:
                raise ValueError(f"{key} needs a non-negative portable integer")
        for threshold in (pol.word_conf_threshold, pol.offer_words_min_conf):
            if not math.isfinite(threshold):
                raise ValueError("word confidence thresholds must be finite")
        out["policy"].update(offer_words=True, word_conf_threshold=float(pol.word_conf_threshold),
                             offer_words_min_conf=float(pol.offer_words_min_conf), **sizes)
    if guard.input_kind == "logits":
        from fidetype.trust.dropin import _decoder_name

        label = getattr(guard, "_core_decoder_label", None) or _decoder_name(guard._user_decode, guard._codec.lexicon)
        out["decoder"] = {"name": label,
                          "frame_temperature": _num(cfg.frame_temperature)}
    return out


def export_core(guard: Any, path: str | PathLike[str]) -> Path:
    """Write :func:`core_bundle` of ``guard`` (a ``TrustGuard`` or the path of a saved guard) as JSON."""
    if isinstance(guard, (str, PathLike)):
        guard = _load_guard(guard)
    p = Path(path)
    p.write_text(json.dumps(core_bundle(guard), indent=1, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n",
                 encoding="utf-8", newline="\n")
    return p


def _load_guard(path: str | PathLike[str]) -> Any:
    """Load a saved guard for export. A guard with a custom decoder loads without it (only numbers are read)."""
    from fidetype.trust.dropin import GUARD_SCHEMA, load

    d: Mapping[str, Any] = json.loads(Path(path).read_text(encoding="utf-8"))
    if d.get("schema") != GUARD_SCHEMA:
        raise ValueError(f"not a trust guard file (schema {d.get('schema')!r})")
    saved = d.get("decode_fn") or ""
    if d.get("input", {}).get("kind") == "logits" and saved and not saved.startswith("builtin:"):
        def _placeholder(_: Any) -> list[str]:  # never called: the export reads numbers only
            raise RuntimeError("placeholder decoder")
        g = load(path, decode_fn=_placeholder)
        g._core_decoder_label = saved  # the label in the guard file, not the placeholder's name
        return g
    return load(path)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m fidetype.trust.core_export",
                                 description="Export a saved trust guard as a trust-core bundle for on-device decisions.")
    ap.add_argument("guard", help="a guard file saved with TrustGuard.save")
    ap.add_argument("-o", "--out", required=True, help="the bundle to write (JSON)")
    a = ap.parse_args(argv)
    try:
        p = export_core(a.guard, a.out)
    except ValueError as e:
        ap.exit(2, f"error: {e}\n")
    b = json.loads(p.read_text(encoding="utf-8"))
    print(f"wrote {p} ({b['schema']}, {b['guard_id']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
