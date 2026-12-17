"""D-T15 audit adapter: the ``t15-m4-13`` causal GRU-CTC phoneme decoder (Brain-to-Text '25, participant T15).

Our own code (Apache-2.0). Data: Card et al. 2024, CC0 1.0. The decoder has the same output (41 phoneme classes) and
the same packaged text decoder as ``t12-v2``, so the tiers are those of :mod:`t12`:

| Tier | Text stage | Source of the settings |
|---|---|---|
| L0 | phoneme beam + CMUdict lexicon, no corpus statistic (``t12.tier_settings``) | packaged ``t15-m4-13`` settings, LM terms removed |
| L1 | packaged ``phoneme-words-v1``: + unigram prior + Tatoeba char 6-gram | packaged ``t15-m4-13`` settings |
| L2 | L1 + 2.0 x Tatoeba word trigram | the ``t12-v2`` trigram file and weight, by analogy; not tuned on T15 |
| L3 | L2 10-best rescored with Qwen2.5-1.5B; the weight must be given | selected on ``val_select`` trials only |

P15-05 picked an LLM weight of 1.0 for T15, but on another decoder (M4-12) and on an n-best without the trigram. It
is not reused here.

**Split** (M4-01/02 ``prep.py``): the trials of ``data_val.hdf5`` in sorted key order; even index = ``val_select``
(it chose the checkpoint), odd index = ``val_eval`` (the 701 audit trials). Trials with a word outside CMUdict are
dropped, as in the M4-13 evaluation. Context: the session name (it selects the day layer).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Sequence

import numpy as np

try:
    from . import common as C
    from . import t12 as T12
except ImportError:  # loaded as a top-level module (tests, harness)
    import common as C  # type: ignore[no-redef]
    import t12 as T12  # type: ignore[no-redef]

MODEL = "t15-m4-13"
RAW = "brain-to-text-25/neural/extracted"  # relative to <bci-data>
PARTS = {"val_select": 0, "val_eval": 1}  # parity of the sorted trial index


class T15Adapter(T12.T12Adapter):
    name = "t15-m4-13"
    default_llm_weight = None

    @classmethod
    def load(cls, cache_dir: str | Path | None = None) -> "T15Adapter":
        """The local release; weights, text files and the ``t12-v2`` word trigram are SHA-256 checked."""
        from fidetype import pretrained

        cache_dir = cache_dir or C.data_root() / "pretrained"
        m = pretrained.load(MODEL, cache_dir=cache_dir)
        t = m.manifest.trust
        files = pretrained.resolve_files(m.manifest, cache_dir=cache_dir, roles=("text",), accept_research_only=True)
        by_name = {p.name: p for p in files.values()}
        role_files = {k: by_name[v] for k, v in t["text_files"].items()}
        donor = pretrained.load_manifest(T12.MODEL)
        name = donor.trust["text_files"]["word_lm"]
        want = next(f.sha256 for f in donor.files_of("text") if f.name == name)
        w3 = role_files["lexicon"].parent / name
        C.check_sha256(w3, want, "word trigram")
        return cls(m, {**role_files, "word_lm": w3},
                   {**t["decoder_settings"], "word_lm": dict(donor.trust["decoder_settings"]["word_lm"])})

    def provenance(self) -> dict[str, Any]:
        return {**super().provenance(), "settings": self.settings,
                "llm_weight_origin": "lowest CER on val_select trials (even val index); never on val_eval"}


def part_indices(part: str, n: int, *, allow_test: bool = False) -> list[int]:
    """Trial positions of one part. ``val_eval`` opens only with ``allow_test=True`` (after the freeze)."""
    if part not in PARTS:
        raise ValueError(f"part must be one of {sorted(PARTS)}")
    if part == "val_eval" and not allow_test:
        raise ValueError("val_eval is the audit set: pass allow_test=True only after the freeze")
    return list(range(PARTS[part], n, 2))


def lexicon_words(path: str | Path) -> set[str]:
    """Every CMUdict head word that has a pronunciation (variants share one entry)."""
    import re

    out = set()
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        p = line.split("#")[0].split()
        if len(p) >= 2:
            out.add(re.sub(r"\(\d+\)$", "", p[0].lower()))
    return out


def load_items(sessions: Sequence[str], lexicon: str | Path, part: str = "val_select", *,
               root: str | Path | None = None, limit_per_session: int | None = None, allow_test: bool = False,
               ) -> tuple[list[np.ndarray], list[str], list[str], list[str]]:
    """Trials of one part: ``(xs, refs, sessions, keys)``. Only the trials of that part are read."""
    from fidetype.adapters.b2t25 import normalize_words
    from fidetype.pretrained.readers import count_b2t25_hdf5, read_b2t25_hdf5

    part_indices(part, 0, allow_test=allow_test)  # refuse before any read
    root = Path(root) if root is not None else C.data_root() / RAW
    words = lexicon_words(lexicon)
    where = {p.parent.name: p for p in root.rglob("data_val.hdf5")}
    xs, refs, ctx, keys = [], [], [], []
    for s in sessions:
        if s not in where:  # some sessions have no validation file
            continue
        n_kept = 0
        for i in part_indices(part, count_b2t25_hdf5(where[s]), allow_test=allow_test):
            if limit_per_session is not None and n_kept >= limit_per_session:
                break
            it = read_b2t25_hdf5(where[s], indices=[i])[0]
            ref = normalize_words(it.truth or "")
            if not ref or not all(w in words for w in ref.split()):
                continue
            n_kept += 1
            xs.append(np.asarray(it.x, dtype=np.float32))
            refs.append(ref)
            ctx.append(s)
            keys.append(it.key)
    return xs, refs, ctx, keys
