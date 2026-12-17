"""D-HW audit adapter: the ``willett-hw`` causal TCN character CTC decoder (implant, attempted handwriting, T5).

Our own code (Apache-2.0). Data: Willett et al. 2021, CC0 1.0. Reuses by import
``fidetype.pretrained.load("willett-hw")`` and its packaged LM readout, as the 2026-12-10 audit did.

| Tier | Text stage | Source of the settings |
|---|---|---|
| L0 | greedy CTC | the packaged readout |
| L1 | CTC prefix beam 8 with in-beam Tatoeba char 6-gram (all Willett texts blocked), w 0.5, bonus 1, **no gate** | manifest ``readouts.lm`` (settings fixed on emg2qwerty validation data) |
| L2 | not defined | - |
| L3 | L1 8-best rescored with Qwen2.5-1.5B; the weight must be given | selected on the ``val`` blocks only |

The packaged readout has a no-signal gate. The audit scores the text **before** any guard (prereg.md section 4),
so the gate is off here. Input of one item: the (T, 192) threshold crossings of one sentence. Context: the session
name (it selects the per-session input layer). Text: the intended text of the reader, with the space runs collapsed.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

try:
    from . import common as C
    from .e2q import intended_text
except ImportError:
    import common as C  # type: ignore[no-redef]
    from e2q import intended_text  # type: ignore[no-redef]

MODEL = "willett-hw"
RAW = "raw/willett-handwriting/extracted/handwritingBCIData/Datasets"  # relative to <bci-data>
#: P15-08 block split, relative to <bci-data>: ``test_blocks`` and ``val_blocks`` by session index.
SPLITS_FILE = "derived/p15-08/willett/splits.json"


class WillettAdapter(C.Adapter):
    name = "willett-hw"
    TIERS = ("L0", "L1", "L3")
    language = "en"
    default_llm_weight = None
    l3_base = "L1"

    def __init__(self, model: Any, readout: Any) -> None:
        super().__init__()
        if readout.gate is not None:
            raise ValueError("the audit scores the text before any guard: pass a readout without a gate")
        self.model = model
        self.readout = readout

    @classmethod
    def load(cls, cache_dir: str | Path | None = None) -> "WillettAdapter":
        """The local release: weights and char LM, both SHA-256 checked against the manifest."""
        from fidetype import pretrained

        m = pretrained.load(MODEL, cache_dir=cache_dir or C.data_root() / "pretrained")
        return cls(m, m.lm_readout(gate=False))

    @property
    def sessions(self) -> list[str]:
        return list(self.model.manifest.architecture["sessions"])

    def provenance(self) -> dict[str, Any]:
        return {**super().provenance(), "weights_sha256": self.model.weights_sha256,
                "settings": dict(self.readout.settings), "gate": None}

    def _log_probs(self, x: np.ndarray, session: Any) -> np.ndarray:
        return np.asarray(self.model.log_probs(x, session), dtype=np.float32)

    def _nbest(self, lp: np.ndarray, tier: str) -> list[dict[str, Any]]:
        from fidetype.pretrained.lmreadout import greedy_tokens

        if tier == "L0":
            return [{"text": intended_text(self.readout.tokens_text(greedy_tokens(lp))), "score": 0.0}]
        if tier == "L1":
            return C.merge_nbest(self.readout.nbest(lp, use_gate=False), intended_text)
        raise ValueError(tier)


def block_of(split: str, index: int, splits: dict[str, Any], *, allow_test: bool = False) -> int:
    """The block of session ``index``. The ``test`` blocks open only with ``allow_test=True`` (after the freeze)."""
    if split not in ("val", "test"):
        raise ValueError("split must be 'val' or 'test'")
    if split == "test" and not allow_test:
        raise ValueError("test blocks: pass allow_test=True only after the freeze")
    val, test = int(splits["val_blocks"][str(index)]), int(splits["test_blocks"][str(index)])
    if val == test:
        raise ValueError(f"session {index}: the val block equals the test block")
    return val if split == "val" else test


def load_items(sessions: list[str], split: str = "val", *, root: str | Path | None = None,
               splits: dict[str, Any] | None = None, allow_test: bool = False,
               ) -> tuple[list[np.ndarray], list[str], list[str], list[str]]:
    """Sentences of one block per session: ``(xs, refs, sessions, keys)``. ``sessions``: in manifest order.

    Same items as the packaged test and val split: usable sentences with every character in the vocabulary.
    """
    from fidetype.pretrained._xbody import VOCAB
    from fidetype.pretrained.readers import read_willett_session

    if splits is None:
        splits = json.loads((C.data_root() / SPLITS_FILE).read_text(encoding="utf-8"))
    blocks = [block_of(split, i, splits, allow_test=allow_test) for i in range(len(sessions))]  # before any read
    root = Path(root) if root is not None else C.data_root() / RAW
    vocab = set(VOCAB[1:])
    xs, refs, ctx, keys = [], [], [], []
    for s, b in zip(sessions, blocks):
        for it in read_willett_session(root / s, blocks=[b]):
            ref = intended_text(it.truth or "")
            if not ref or not all(c in vocab for c in it.truth):
                continue
            xs.append(np.asarray(it.x))
            refs.append(ref)
            ctx.append(it.session)
            keys.append(it.key)
    return xs, refs, ctx, keys
