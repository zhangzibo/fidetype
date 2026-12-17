"""D-T12 audit adapter: the ``t12-v2`` GRU-CTC phoneme decoder (Brain-to-Text '24, participant T12) with its LM stages.

Our own code (Apache-2.0). Reuses the packaged runtime and text decoder by import:
``fidetype.pretrained.load("t12-v2")`` and ``fidetype.pretrained.textdec.make_phoneme_words_decode_fn``.

Input of one item: the (T, 512) rolling-z-scored features of one trial (``fidetype.pretrained.readers``).
Context: the session name (it selects the per-session day layer). Text: ``normalize_words`` form (lower case,
a-z, apostrophe, single spaces).

| Tier | Text stage | Source of the settings |
|---|---|---|
| L0 | phoneme beam + CMUdict lexicon; word LM weight 0, unigram weight 0, and the lexicon fallback over **all** lexicon words (``fallback_min_count`` 0, so no Tatoeba count filter). Left: acoustic + lexicon edit cost + word bonus. No corpus statistic enters L0 | packaged settings, LM terms removed (our choice) |
| L1 | packaged ``phoneme-words-v1`` route: + unigram prior + Tatoeba char 6-gram | packaged ``word_decoder`` settings of ``t12-v2`` |
| L2 | packaged ``phoneme-words-v1+word3`` route: L1 + 2.0 x Tatoeba word trigram (the ``t12-v2`` guard decoder) | manifest ``trust.decoder_settings`` |
| L3 | L2 10-best rescored with Qwen2.5-1.5B, weight 0.5 | P15-05 T12 weight (``results/summary-t12.json``) |

**Origin of the L3 weight (exposure).** P15-05 picked 0.5 on its "val_select" set: the 480 ``pool`` trials of
the 14 ``fit_a`` + ``calibration`` sessions. These are ``competitionData/test`` trials of *other* sessions
(``experiments/2026-11-13-confirmatory-t12-v2/prep.py``), also the T12 guard calibration pool. So the audit
loader (:func:`load_items` with ``part="test"``) reads only the 400 trials of the 10 ``test``-role sessions,
never those 480.
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any, Sequence

import numpy as np

try:
    from . import common as C
except ImportError:  # loaded as a top-level module (tests, smoke)
    import common as C  # type: ignore[no-redef]

MODEL = "t12-v2"
#: P15-05 T12 LLM weight (``experiments/2026-11-16-f2-e3-llm-grounding/results/summary-t12.json``).
LLM_WEIGHT = 0.5
#: Session roles of the T12 confirmatory split (14 fit_a + calibration, 10 test).
PREP = Path(__file__).resolve().parents[3] / "experiments/2026-11-13-confirmatory-t12-v2/results/prep.json"
#: P19-05 D1 test sessions (17-24, 1-based): no label read before its CPU scoring stage (preregistration section 4).
P19_05_HOLD = ("t12.2022.07.27", "t12.2022.07.29", "t12.2022.08.02", "t12.2022.08.11", "t12.2022.08.13",
               "t12.2022.08.18", "t12.2022.08.23", "t12.2022.08.25")


def role_sessions(role: str) -> list[str]:
    """Sessions of one role (``fit_a``, ``calibration`` or ``test``) of the confirmatory split."""
    import json

    rows = json.loads(PREP.read_text(encoding="utf-8"))["sessions"]
    out = [r["session"] for r in rows if r["role"] == role]
    if not out:
        raise ValueError(f"no session with role {role!r}")
    return out


def tier_settings(settings: dict[str, Any], tier: str) -> dict[str, Any]:
    """The text-decoder settings of one n-gram tier, from the packaged ``+word3`` settings."""
    s = copy.deepcopy(dict(settings))
    if tier == "L2":
        if "word_lm" not in s:
            raise ValueError("L2 needs the word_lm settings")
        return s
    s.pop("word_lm", None)
    if tier == "L1":
        return s
    if tier == "L0":
        s["word_decoder"] = {**s["word_decoder"], "lm_weight": 0.0, "unigram_weight": 0.0}
        s["fallback_min_count"] = 0  # fallback over every lexicon word: no corpus-count filter
        return s
    raise ValueError(tier)


class T12Adapter(C.Adapter):
    name = "t12-v2"
    TIERS = ("L0", "L1", "L2", "L3")
    language = "en"
    default_llm_weight = LLM_WEIGHT
    l3_base = "L2"

    def __init__(self, model: Any, text_files: dict[str, Path], settings: dict[str, Any]) -> None:
        super().__init__()
        self.model = model
        self.text_files = dict(text_files)
        self.settings = dict(settings)
        self._dec: dict[str, Any] = {}

    @classmethod
    def load(cls, cache_dir: str | Path | None = None) -> "T12Adapter":
        """The local, hash-checked ``t12-v2`` release (weights and the four text files)."""
        from fidetype import pretrained

        m = pretrained.load(MODEL, cache_dir=cache_dir)
        return cls.from_model(m)

    @classmethod
    def from_model(cls, m: Any) -> "T12Adapter":
        from fidetype.pretrained import resolve_files

        t = m.manifest.trust
        files = resolve_files(m.manifest, weights=m._weights_arg, cache_dir=m._cache_dir, roles=("text",),
                              accept_research_only=True)
        by_name = {p.name: p for p in files.values()}
        role_files = {k: by_name[v] for k, v in t["text_files"].items()}
        return cls(m, role_files, t["decoder_settings"])

    @property
    def weights_sha256(self) -> str:
        return self.model.weights_sha256

    def provenance(self) -> dict[str, Any]:
        files = {k: C.sha256_file(v) for k, v in sorted(self.text_files.items())}
        return {**super().provenance(), "weights_sha256": self.weights_sha256, "text_files_sha256": files,
                "llm_weight_origin": "P15-05 val_select: 480 competitionData/test pool trials of the 14 "
                                     "fit_a + calibration sessions"}

    def _log_probs(self, x: np.ndarray, session: Any) -> np.ndarray:
        return np.asarray(self.model.decode_array(x, session=session).log_probs, dtype=np.float32)

    def text_decoder(self, tier: str) -> Any:
        dec = self._dec.get(tier)
        if dec is None:
            from fidetype.pretrained.textdec import make_phoneme_words_decode_fn

            s = tier_settings(self.settings, tier)
            files = {k: v for k, v in self.text_files.items() if k != "word_lm" or "word_lm" in s}
            dec = self._dec[tier] = make_phoneme_words_decode_fn(files, s)
        return dec

    def _nbest(self, lp: np.ndarray, tier: str) -> list[dict[str, Any]]:
        return [dict(d) for d in self.text_decoder(tier)(lp)]


def load_items(root: str | Path, part: str = "train", sessions: Sequence[str] | None = None,
               limit_per_session: int | None = None, *, role: str | None = None,
               allow_p19_05_hold: bool = False) -> tuple[list[np.ndarray], list[str], list[str], list[str]]:
    """Trials of the B2T '24 ``competitionData/<part>/`` files: ``(xs, refs, sessions, keys)``.

    ``part="train"``: decoder training and validation blocks (smoke checks only); ``sessions`` or ``role``
    select sessions (default: all 24).
    ``part="pool"``: dev items for the harness pilot: the 480 test-file trials of the 14 ``fit_a`` + ``calibration``
    sessions. They selected the L3 weight and calibrated the guard, so they are never audit items.
    ``part="test"``: the audit set. It needs ``role="test"`` and reads only the 10 test-role sessions (400
    trials); ``sessions`` must be ``None`` or a subset of them. The 480 test-file trials of the ``fit_a`` and
    ``calibration`` sessions are refused: they selected the L3 weight and calibrated the T12 guard. Eight of the
    10 test sessions are under the P19-05 D1 label hold (:data:`P19_05_HOLD`); reading them needs
    ``allow_p19_05_hold=True``, after checking that hold. Never read ``test`` before the freeze.
    ``refs`` are in ``normalize_words`` form. Items with an empty reference are dropped.
    """
    from fidetype.adapters.b2t25 import normalize_words
    from fidetype.pretrained import load_manifest
    from fidetype.pretrained.readers import read_b2t24_session

    if part not in ("train", "test", "pool"):
        raise ValueError("part must be 'train', 'pool' or 'test'")
    root = Path(root)
    folder = "test" if part == "pool" else part
    if part == "test":
        if role != "test":
            raise ValueError("part='test' needs role='test' (only the 10 test-role sessions, 400 trials)")
        allowed = role_sessions("test")
        names = list(sessions) if sessions is not None else allowed
        if not set(names) <= set(allowed):
            raise ValueError("part='test' reads only test-role sessions; the others tuned L3 and the guard")
        held = sorted(set(names) & set(P19_05_HOLD))
        if held and not allow_p19_05_hold:
            raise ValueError(f"{len(held)} session(s) are under the P19-05 D1 label hold; "
                             "pass allow_p19_05_hold=True only after checking that hold")
    elif part == "pool":
        allowed = role_sessions("fit_a") + role_sessions("calibration")
        names = list(sessions) if sessions is not None else allowed
        if role is not None or not set(names) <= set(allowed):
            raise ValueError("part='pool' reads only the fit_a and calibration sessions (no role argument)")
    elif role is not None:
        names = role_sessions(role) if sessions is None else [s for s in sessions if s in role_sessions(role)]
    else:
        names = list(sessions) if sessions is not None else list(load_manifest(MODEL).architecture["sessions"])
    xs, refs, ctx, keys = [], [], [], []
    for s in names:
        p = root / folder / f"{s}.mat"
        if not p.is_file():
            continue
        for it in read_b2t24_session(p, limit=limit_per_session):
            ref = normalize_words(it.truth or "")
            if not ref:
                continue
            xs.append(np.asarray(it.x, dtype=np.float32))
            refs.append(ref)
            ctx.append(it.session)
            keys.append(it.key)
    return xs, refs, ctx, keys
