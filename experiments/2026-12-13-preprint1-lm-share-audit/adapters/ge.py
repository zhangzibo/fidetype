"""D-GE audit adapter: Gaddy silent facial EMG, front end F1g + B0 text decoder (P19-09 step 3). Torch environment.

Our own code (Apache-2.0). Data: Gaddy and Klein 2020, CC BY 4.0. Reuses by import the step-3 code
(``experiments/2026-12-11-gaddy-emg-path``: model loader, feature path, frozen settings) and the packaged phoneme-word
text decoder. Nothing is written to that experiment or to its derived folder.

| Tier | Text stage | Source of the settings |
|---|---|---|
| L0 | phoneme beam + lexicon; char-LM weight 0, **unigram weight 0**, lexicon fallback over all words. No corpus statistic, as D-T12 | ``t12.tier_settings`` |
| L1 | B0: + unigram prior 1.0 + Tatoeba char 6-gram (Gaddy texts blocked), lm_weight 2.0, word bonus 0 | step-3 dev selection (``frozen.json``) |
| L2 | not defined | - |
| L3 | L1 10-best rescored with Qwen2.5-1.5B; the weight must be given | selected on dev recordings only |

The plan's "lm_weight 0" alone would keep the unigram prior and the corpus-count filter, so it is not a no-LM tier.
Input of one item: the cleaned 1 kHz EMG of one recording. Context: ``group/session``. The guard is not used.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

try:
    from . import common as C
    from .t12 import tier_settings
except ImportError:
    import common as C  # type: ignore[no-redef]
    from t12 import tier_settings  # type: ignore[no-redef]

STEP3 = Path(__file__).resolve().parents[2] / "2026-12-11-gaddy-emg-path"
#: Frozen files, relative to <bci-data>, with their SHA-256 (checked before they are loaded).
FILES = {
    "weights": ("runs/gaddy-emg-f1g/best.pt", "ef54725b8938d8c8ed438546d0f6f3e0196a321efdef8011c60d871c4718625b"),
    "char_lm": ("derived/gaddy-emg/lm/eng_tatoeba_6gram_mkn_noGaddy.npz", "33ee0abefd9ba8b7e1f31eba0b6895bbdad37f2a21adfeeb95a9104bedfc1ea7"),
    "word_counts": ("derived/gaddy-emg/lm/eng_tatoeba_word_counts_noGaddy.json", "716aa0ae53d13cb1607e339c8b840cdde82caffdd8be1a7d70cd7c8291e5b743"),
    "lexicon": ("derived/2026-12-11-gaddy-emg-path/step3-test/lexicon-cmudict-plus-train-g2p.dict", "257701c8ff345f398da464eed61c7d84c927db576e8923dfee2a1f6a8a8bb7a5"),
}
TARGETS = ("derived/gaddy-emg/targets-v2.jsonl", "481cfcd03ed2a34073ce010a8fb1a654920218d520eb4deb5c39a73a684fe6ef")
#: Step-3 dev selection (``results/step3/frozen.json``).
LM_WEIGHT, WORD_BONUS = 2.0, 0.0


def _step3(name: str) -> Any:
    """Import a module of the step-3 experiment (read only)."""
    import importlib

    if str(STEP3) not in sys.path:
        sys.path.append(str(STEP3))
    return importlib.import_module(name)


class GaddyAdapter(C.Adapter):
    name = "gaddy-f1g-b0"
    TIERS = ("L0", "L1", "L3")
    language = "en"
    default_llm_weight = None
    l3_base = "L1"

    def __init__(self, model: Any, text_files: dict[str, Path], settings: dict[str, Any], hashes: dict[str, str]) -> None:
        super().__init__()
        self.model = model
        self.text_files = dict(text_files)
        self.settings = copy.deepcopy(settings)
        self.hashes = dict(hashes)
        self._dec: dict[str, Any] = {}

    @classmethod
    def load(cls) -> "GaddyAdapter":
        paths = {k: C.data_root() / rel for k, (rel, _) in FILES.items()}
        hashes = {k: C.check_sha256(paths[k], FILES[k][1], k) for k in FILES}
        import torch

        torch.set_num_threads(1)
        step3 = _step3("run_step3")
        frozen = json.loads((STEP3 / "results/step3/frozen.json").read_text(encoding="utf-8"))
        if frozen["best_pt_sha256"] != hashes["weights"] or (frozen["lm_weight"], frozen["word_bonus"]) != (LM_WEIGHT, WORD_BONUS):
            raise ValueError("the step-3 freeze differs from this adapter")
        s = frozen["settings"]
        s["word_decoder"] = {**s["word_decoder"], "lm_weight": LM_WEIGHT, "word_bonus": WORD_BONUS}
        return cls(step3.ModelG(paths["weights"]), {k: v for k, v in paths.items() if k != "weights"}, s, hashes)

    def provenance(self) -> dict[str, Any]:
        return {**super().provenance(), "files_sha256": self.hashes, "settings": self.settings}

    def _log_probs(self, x: np.ndarray, session: Any) -> np.ndarray:
        from fidetype.data import gaddy_emg as G

        feats = G.emg_features(np.asarray(x, np.float32), clean=False)
        return np.asarray(self.model.log_probs(self.model.norm(feats, session), session), dtype=np.float32)

    def text_decoder(self, tier: str) -> Any:
        dec = self._dec.get(tier)
        if dec is None:
            from fidetype.pretrained.textdec import make_phoneme_words_decode_fn

            dec = self._dec[tier] = make_phoneme_words_decode_fn(self.text_files, tier_settings(self.settings, tier))
        return dec

    def _nbest(self, lp: np.ndarray, tier: str) -> list[dict[str, Any]]:
        return [dict(d) for d in self.text_decoder(tier)(lp)]


def select_rows(rows: list[dict], split: str = "dev", limit_per_session: int | None = None, *,
                allow_test: bool = False) -> list[dict]:
    """Rows of one split with a non-empty text, the first ``limit_per_session`` of each recording session."""
    if split not in ("dev", "test"):
        raise ValueError("split must be 'dev' or 'test'")
    if split == "test" and not allow_test:
        raise ValueError("test recordings: pass allow_test=True only after the freeze")
    n: dict[str, int] = {}
    out = []
    for r in rows:
        key = f"{r['group']}/{r['session']}"
        if r["split"] != split or not r["text"].strip():
            continue
        if limit_per_session is not None and n.get(key, 0) >= limit_per_session:
            continue
        n[key] = n.get(key, 0) + 1
        out.append(r)
    return out


def load_items(split: str = "dev", limit_per_session: int | None = None, *, allow_test: bool = False,
               ) -> tuple[list[np.ndarray], list[str], list[str], list[str]]:
    """Recordings of one split: ``(xs, refs, sessions, ids)``; ``xs`` = cleaned 1 kHz EMG."""
    if split == "test" and not allow_test:  # before any read
        raise ValueError("test recordings: pass allow_test=True only after the freeze")
    from fidetype.data import gaddy_emg as G

    path = C.data_root() / TARGETS[0]
    C.check_sha256(path, TARGETS[1], "targets")
    with open(path, encoding="utf-8") as fh:
        rows = select_rows([json.loads(line) for line in fh], split, limit_per_session, allow_test=allow_test)
    split_file = STEP3.parents[1] / "references/repos/dgaddy-silent-speech-meta/testset_largedev.json"
    parts = G.assign_split(G.discover(C.data_root() / "raw/gaddy-silent-speech/extracted"), G.load_split(split_file))
    by_id = {f"{u.group}__{u.session}__{u.index}": u for u in parts[split]}
    xs = [G.clean_emg(G.load_emg(by_id[r["id"]].emg_path)) for r in rows]
    return xs, [C.collapse(r["text"]) for r in rows], [f"{r['group']}/{r['session']}" for r in rows], [r["id"] for r in rows]
