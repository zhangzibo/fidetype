"""D-E2Q audit adapter: the ``emg2qwerty-p11-01`` causal ring-TCN CTC decoder (wrist EMG typing). RESEARCH ONLY.

Our own code (Apache-2.0). Data and weights: CC BY-NC-SA 4.0, research use only; publish aggregates only.
Reuses by import: ``fidetype.pretrained.load("emg2qwerty-p11-01")`` (NumPy runtime) and the P11-07 in-beam
character LM search ``fidetype.pretrained.lmreadout.LmReadout`` (packaged copy of the P11-07 ``LMBeam``).

The packaged decoder has no LM stage. This adapter adds the plan's tiers from existing repo LM code:

| Tier | Text stage | Source of the settings |
|---|---|---|
| L0 | greedy CTC over the 98 key tokens | the packaged readout |
| L1 | CTC prefix beam with in-beam Tatoeba char 6-gram (``eng_tatoeba_6gram_mkn_noE2Q.npz``: emg2qwerty prompts removed), readout "F": w 0.5, bonus 1, beam 8, prune -8, no gate | P11-07, tuned on 765 track-val prompts (``experiments/2026-11-20-p11-07-emg-beam-lm/results.md``) |
| L2 | not defined (the plan lists L0, L1, L3 for D-E2Q) | - |
| L3 | L1 8-best, mapped to intended text, rescored with Qwen2.5-1.5B; the weight must be given | no dev selection exists yet: pick it on ``generic_val`` prompts with ``common.select_llm_weight`` (pilot E3) |

Input of one item: the raw (n, 32) EMG of one text prompt at 2 kHz, decoded alone (no left context; the
P11-07 "each evaluation window decoded alone" form). Context: none (the generic model has no per-user layer).
Text: the intended text (rule ``intended-text/1``: Backspace removes the last character, Enter is ignored,
space runs collapse); upper case and punctuation are kept.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np

try:
    from . import common as C
except ImportError:
    import common as C  # type: ignore[no-redef]

MODEL = "emg2qwerty-p11-01"
#: P11-01 session split, relative to <bci-data>.
SPLITS_FILE = "derived/p11-01-emg-decoder/splits.json"
LM_FILE = "pretrained/text/eng_tatoeba_6gram_mkn_noE2Q.npz"  # relative to <bci-data>
#: Frozen SHA-256 of the L1 char LM, checked before it is loaded.
LM_SHA256 = "7c4f133c1eb5b46d67d185eb61b6ec282b009b652112591274c3c865757a06b8"
#: Readout "F" of P11-07 (beam 8).
SETTINGS_F = {"lm_weight": 0.5, "bonus": 1.0, "beam": 8, "prune_logp": -8.0, "n_best": 8}

_BS = {"⌫", "\x08"}
_EN = {"⏎", "\r", "\n"}


def intended_text(keys: str) -> str:
    """Key characters -> intended text (rule ``intended-text/1`` of ``fidetype.benchmark.registry``)."""
    out: list[str] = []
    for c in keys:
        if c in _BS:
            if out:
                out.pop()
        elif c in _EN:
            continue
        else:
            out.append(c)
    return " ".join("".join(out).split())


class Emg2QwertyAdapter(C.Adapter):
    name = "emg2qwerty-p11-01"
    TIERS = ("L0", "L1", "L3")
    language = "en"
    default_llm_weight = None
    l3_base = "L1"

    def __init__(self, model: Any, lm: Any, settings: dict[str, Any] | None = None) -> None:
        super().__init__()
        from fidetype.pretrained import _crt
        from fidetype.pretrained.lmreadout import LmReadout

        self.model = model
        self.vocab = list(_crt.VOCAB)
        self.settings = dict(SETTINGS_F if settings is None else settings)
        self.readout = LmReadout(self.vocab, lm, self.settings, gate=None, blank=0)

    @classmethod
    def load(cls, cache_dir: str | Path | None = None, lm_path: str | Path | None = None, *,
             lm_sha256: str = LM_SHA256, verify: bool = True) -> "Emg2QwertyAdapter":
        """The hash-checked release weights (``pretrained.load``) and the char LM (SHA-256 checked first)."""
        from fidetype import pretrained
        from fidetype.lm import CharNgramLM

        m = pretrained.load(MODEL, cache_dir=cache_dir, accept_research_only=True)
        path = Path(lm_path or C.data_root() / LM_FILE)
        sha = C.check_sha256(path, lm_sha256, "char LM") if verify else C.sha256_file(path)
        a = cls(m, CharNgramLM.load(str(path)))
        a.lm_sha256 = sha
        return a

    lm_sha256: str | None = None

    def provenance(self) -> dict[str, Any]:
        return {**super().provenance(), "weights_sha256": self.weights_sha256, "lm_sha256": self.lm_sha256,
                "settings": dict(self.settings)}

    @property
    def weights_sha256(self) -> str:
        return self.model.weights_sha256

    def _log_probs(self, x: np.ndarray, context: Any) -> np.ndarray:
        return np.asarray(self.model.decode_array(x).log_probs, dtype=np.float64)

    def _nbest(self, lp: np.ndarray, tier: str) -> list[dict[str, Any]]:
        from fidetype.pretrained.lmreadout import greedy_tokens

        if tier == "L0":
            return [{"text": intended_text(self.readout.tokens_text(greedy_tokens(lp))), "score": 0.0}]
        if tier == "L1":
            return C.merge_nbest(self.readout.nbest(lp, use_gate=False), intended_text)
        raise ValueError(tier)


def check_sessions(sessions: Sequence[str], splits: Mapping[str, Any] | None = None, *, allow_test: bool = False) -> None:
    """Refuse every session that is not open for the audit (re-review N1).

    ``generic_val`` is always open. ``generic_test`` needs ``allow_test=True`` (the pre-registered audit only,
    after the freeze). All other sessions (decoder training, personal, unknown) are refused.
    """
    if splits is None:
        splits = json.loads((C.data_root() / SPLITS_FILE).read_text(encoding="utf-8"))
    rest = set(sessions) - set(splits["generic_val"])
    test = rest & set(splits["generic_test"])
    if rest - test:
        raise ValueError(f"{len(rest - test)} session(s) are not in generic_val or generic_test; refused")
    if test and not allow_test:
        raise ValueError(f"{len(test)} generic_test session(s); pass allow_test=True only after the freeze")


def load_items(root: str | Path, sessions: Sequence[str], limit_per_session: int | None = None,
               min_samples: int = 84, *, splits: Mapping[str, Any] | None = None,
               allow_test: bool = False) -> tuple[list[np.ndarray], list[str], list[str]]:
    """Prompts of emg2qwerty session files: ``(xs, refs, keys)``. ``refs`` in intended-text form.

    ``sessions``: session stems (``<root>/<stem>.hdf5``). Use ``generic_val`` sessions of the P11-01 split for
    smoke checks and the pilot; the audit sample is named in the pre-registration. Prompts with an empty
    intended text or fewer than ``min_samples`` samples are dropped. :func:`check_sessions` runs before any read.
    """
    check_sessions(sessions, splits, allow_test=allow_test)
    from fidetype.pretrained.readers import read_emg2qwerty_session

    xs, refs, keys = [], [], []
    for stem in sessions:
        sess, items = read_emg2qwerty_session(Path(root) / f"{stem}.hdf5")
        try:
            n = 0
            for it in items:
                if limit_per_session is not None and n >= limit_per_session:
                    break
                ref = intended_text(it.truth or "")
                lo, hi = it.extra["lo"], it.extra["hi"]
                if not ref or hi - lo < min_samples:
                    continue
                xs.append(np.asarray(sess.read_emg(lo, hi), dtype=np.float32))
                refs.append(ref)
                keys.append(it.key)
                n += 1
        finally:
            sess.close()
    return xs, refs, keys
