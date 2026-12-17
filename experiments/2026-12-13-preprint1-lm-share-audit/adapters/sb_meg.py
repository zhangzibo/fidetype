"""D-SB audit adapter: the M1-15 full-r1 sentence-context keystroke decoder (SpanishBCBL MEG, synchronous). RESEARCH ONLY.

Our own code (Apache-2.0). The decoder is our own design (``fidetype.decoders.sentence_context``); no
Brain2Qwerty code (CC BY-NC 4.0) is copied or imported. SpanishBCBL data: CC BY-NC 4.0, research use only;
publish aggregates only.

Needs torch: run with the torch environment (``C:\\venvs\\fidetype-rocm\\Scripts\\python.exe -I``) and the CPU
masks (``common.cpu_only()``; ``torch.set_num_threads(1)``). The torch environment has no ``llama-cpp-python``:
for L3, fill the log-prob cache in the torch environment (``LogProbCache.save``), then run L3 in the repo
environment with ``SpanishSyncAdapter.lookup_only(cache_file)``. The text stages are NumPy only.

Setting: synchronous, oracle key times (the v1 setting). Input of one item: the stacked MEG windows of one
sentence, ``x`` [K, 306, 50] (one -0.2..+0.3 s window per key press, 100 Hz). Axis 0 (the audit's "time" axis)
is the key index, so the audit's duration is the number of key presses (the event count). Context: the
participant (it selects the participant layer). Text: ``target_text``, lower case, single spaces.

| Tier | Text stage | Source of the settings |
|---|---|---|
| L0 | **no external LM**: greedy argmax per key. The sentence-context Transformer still holds a character prior it learned from the training sentences (SpanishBCBL repeats sentences), and the key count is close to the reference length | ``infer_sentence.greedy_text`` |
| L1 | ``RETUNED`` CTC prefix beam (beam 256) + Spanish Tatoeba char 6-gram (``lm/spa_tatoeba_6gram_mkn.npz``; 226 SpanishBCBL targets removed), LM weight 1.25 | weight picked on real val by the full-r1 run (``<bci-data>/streams/m1-15-sentence-context-full-r1/metrics.json``) |
| L2 | not defined | - |
| L3 | L1 20-best rescored with Qwen2.5-1.5B (Spanish score prefix); the weight must be given | no dev selection yet: pick it on val sentences (pilot E3) |

Timing-only null (plan 3a, P6-15 method): :class:`TimingOnlySentences` gives the same key windows cut from a
synthetic standard-normal recording per cache block (``fidetype.benchmark.timing_only.noise_samples``, the
block's ordinal in the cache index, seed 0). The method needs a decoder **refit** on these inputs (GPU
training of the full-r1 recipe), which this adapter does not do.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Sequence

import numpy as np

try:
    from . import common as C
except ImportError:
    import common as C  # type: ignore[no-redef]

RUN = "runs/m1-15-sentence-context-full-r1"  # relative to <bci-data>
CHECKPOINT = "best.pt"
CACHE = "cache/spanishbcbl/v1"
LM_FILE = "lm/spa_tatoeba_6gram_mkn.npz"
#: Selected on real val by the full-r1 run (metrics.json ``lm_weight``).
LM_WEIGHT = 1.25
#: Frozen SHA-256 values, checked before the files are loaded.
CHECKPOINT_SHA256 = "d6a7e8ce04f04760170f703177e775e607115269a3d3f9ae343462a0b1e50297"
LM_SHA256 = "f5f39f1c0302f684d7e5c35c52bd761729f93139d03d954ea915082023d0cbb1"
#: Key-frame spacing of the synthetic stream times (the beam does not read times).
KEY_DT = 0.25
#: Blocks of the full-r1 roster (config ``blocks: null`` = every cached block).
FULL_R1_BLOCKS = 80


def norm_text(t: str) -> str:
    return C.collapse(str(t).lower())


class SpanishSyncAdapter(C.Adapter):
    name = "spanishbcbl-m1-15-full-r1"
    TIERS = ("L0", "L1", "L3")
    language = "es"
    default_llm_weight = None
    l3_base = "L1"

    def __init__(self, model: Any = None, subject_map: dict[str, int] | None = None, lm: Any = None,
                 lm_weight: float = LM_WEIGHT) -> None:
        super().__init__()
        self.model = model
        self.subject_map = dict(subject_map or {})
        self.lm = lm
        self.lm_weight = float(lm_weight)
        self.checkpoint_sha256: str | None = None
        if model is None:
            self.cache.fn = None  # lookup only

    @classmethod
    def load(cls, run_dir: str | Path | None = None, lm_path: str | Path | None = None,
             checkpoint: str = CHECKPOINT, *, checkpoint_sha256: str = CHECKPOINT_SHA256,
             lm_sha256: str = LM_SHA256, verify: bool = True) -> "SpanishSyncAdapter":
        """The full-r1 checkpoint on CPU (needs torch) and the Spanish char LM.

        Both files are hashed and compared with the frozen SHA-256 **before** they are loaded (the checkpoint
        is a pickle). A mismatch raises ``ValueError``. ``verify=False`` only records the hashes (tests).
        """
        path = Path(run_dir or C.data_root() / RUN) / checkpoint
        lm_file = Path(lm_path or C.data_root() / LM_FILE)
        check = C.check_sha256 if verify else (lambda p, *_: C.sha256_file(p))
        ck_sha = check(path, checkpoint_sha256, "checkpoint")
        lm_sha = check(lm_file, lm_sha256, "char LM")

        import torch

        from fidetype.decoders.infer_sentence import load_checkpoint
        from fidetype.lm import CharNgramLM

        torch.set_num_threads(1)
        model, ck = load_checkpoint(path, torch.device("cpu"))
        a = cls(model, ck["subject_map"], CharNgramLM.load(str(lm_file)))
        a.checkpoint_sha256, a.lm_sha256 = ck_sha, lm_sha
        a.cache.meta = {"checkpoint_sha256": ck_sha, "model": cls.name}
        a.config = ck["config"]
        return a

    @classmethod
    def lookup_only(cls, cache_file: str | Path, lm_path: str | Path | None = None,
                    lm_weight: float = LM_WEIGHT, *, checkpoint_sha256: str = CHECKPOINT_SHA256,
                    lm_sha256: str = LM_SHA256, verify: bool = True,
                    expect: dict[str, Any] | None = None) -> "SpanishSyncAdapter":
        """No model: the log-probs come from a cache file written in the torch environment.

        The cache must carry the frozen checkpoint SHA-256 (and every key of ``expect``, for example the
        audit ``seed`` and ``conditions``); the char LM is hash-checked before it is loaded.
        """
        from fidetype.lm import CharNgramLM

        lm_file = Path(lm_path or C.data_root() / LM_FILE)
        lm_sha = C.check_sha256(lm_file, lm_sha256, "char LM") if verify else C.sha256_file(lm_file)
        a = cls(None, None, CharNgramLM.load(str(lm_file)), lm_weight)
        a.cache.load(cache_file, expect={"checkpoint_sha256": checkpoint_sha256, "model": cls.name, **(expect or {})})
        a.checkpoint_sha256, a.lm_sha256 = checkpoint_sha256, lm_sha
        return a

    lm_sha256: str | None = None

    def provenance(self) -> dict[str, Any]:
        return {**super().provenance(), "checkpoint_sha256": self.checkpoint_sha256, "lm_sha256": self.lm_sha256,
                "lm_weight": self.lm_weight}

    def _log_probs(self, x: np.ndarray, participant: Any) -> np.ndarray:
        import torch

        if self.model is None:
            raise KeyError("lookup-only adapter")
        xt = torch.from_numpy(np.ascontiguousarray(x, dtype=np.float32))[None]
        K = xt.shape[1]
        if K == 0:
            return np.zeros((0, 27))
        km = torch.ones(1, K, dtype=torch.bool)
        subj = torch.tensor([self.subject_map[participant]], dtype=torch.long)
        kt = torch.arange(K, dtype=torch.float32)[None] * KEY_DT
        with torch.no_grad():
            out = self.model(xt, km, subj, kt)
        return out["logits"].float().log_softmax(-1)[0].numpy().astype(np.float64)

    def _stream(self, lp: np.ndarray) -> Any:
        from fidetype.decoders.keystroke import keystroke_stream

        return keystroke_stream(lp, np.arange(lp.shape[0]) * KEY_DT, {})

    def _nbest(self, lp: np.ndarray, tier: str) -> list[dict[str, Any]]:
        from fidetype.decoders.keystroke import KEY_CLASSES
        from fidetype.lm import RETUNED, ctc_prefix_beam_search

        if lp.shape[0] == 0:
            return [{"text": "", "score": 0.0}]
        if tier == "L0":
            return [{"text": norm_text("".join(KEY_CLASSES[int(i)] for i in lp.argmax(-1))), "score": 0.0}]
        if tier == "L1":
            kw = {**dict(RETUNED), "lm_weight": self.lm_weight}
            hs = ctc_prefix_beam_search(self._stream(lp), self.lm, align=False, **kw)
            return C.merge_nbest([{"text": h.text, "score": float(h.score)} for h in hs], norm_text)
        raise ValueError(tier)


def load_items(split: str = "val", *, cache_root: str | Path | None = None, subject_map: dict[str, int],
               limit: int | None = None, dataset_cls: Any = None, mmap_dir: str | Path | None = None,
               allow_test: bool = False, **dataset_kw: Any) -> tuple[list[np.ndarray], list[str], list[str], list[str]]:
    """Sentences of one cache split: ``(xs, refs, participants, keys)``.

    ``split``: ``train`` or ``val`` for smoke checks and the pilot; ``test`` only for the pre-registered audit,
    and it needs ``allow_test=True`` (re-review N1).
    ``subject_map``: the checkpoint's participant map. ``dataset_cls``: ``KeySentences`` (default) or
    :class:`TimingOnlySentences`.
    """
    if split not in ("train", "val", "test"):
        raise ValueError("split must be 'train', 'val' or 'test'")
    if split == "test" and not allow_test:
        raise ValueError("split='test' needs allow_test=True; use it only after the freeze")
    from fidetype.decoders.sentence_context import KeySentences

    cls = dataset_cls or KeySentences
    ds = cls(str(cache_root or C.data_root() / CACHE), (split,), None, subject_map, None,
             mmap_dir=mmap_dir, max_segments=limit, **dataset_kw)
    xs, refs, ctx, keys = [], [], [], []
    for i in range(len(ds)):
        it = ds[i]
        xs.append(it["x"].numpy())
        refs.append(norm_text(it["target_text"]))
        ctx.append(it["participant"])
        seg = ds.segments[i]
        keys.append(f"{seg.subject}|{seg.session}|{seg.block}|{seg.trial_idx}")
    return xs, refs, ctx, keys


# ---------------------------------------------------------------------------
# timing-only inputs (P6-15 method) for the full-r1 roster
# ---------------------------------------------------------------------------


def roster(cache_root: str | Path | None = None, expect: int | None = FULL_R1_BLOCKS) -> list[dict[str, Any]]:
    """The cache blocks in ``_index.json`` order with their noise ordinals (0, 1, ...).

    The full-r1 run used every cached block (config ``blocks: null``), so its roster is the whole index;
    ``expect`` checks the block count (80 at the full-r1 run). Metadata only: no signal is read.
    """
    root = Path(cache_root or C.data_root() / CACHE)
    rows = json.loads((root / "_index.json").read_text(encoding="utf-8"))["blocks"]
    names = [r["npz"] for r in rows]
    if len(set(n.casefold() for n in names)) != len(names):
        raise ValueError("duplicate block in the cache index")
    if expect is not None and len(rows) != expect:
        raise ValueError(f"cache index has {len(rows)} blocks, the full-r1 roster has {expect}")
    return [{"npz": r["npz"], "subject": r.get("subject"), "participant": r.get("participant"), "noise_ordinal": i}
            for i, r in enumerate(rows)]


def _timing_only_dataset_cls():
    from fidetype.benchmark.timing_only import noise_samples
    from fidetype.decoders.sentence_context import KeySentences

    class TimingOnlySentences(KeySentences):
        """``KeySentences`` whose blocks are replaced by a synthetic recording of the same shape.

        Each block gets ``noise_samples(ordinal, 0, n_times, channels, seed=seed).T``, with ``ordinal`` its
        position in the cache index (:func:`roster`). The key windows are cut **after** the substitution,
        at the same key samples, so key count, key times, window overlap and edges stay. Labels and texts
        are unchanged. One block is kept in memory at a time.
        """

        def __init__(self, root: str, *args: Any, noise_seed: int = 0, expect_blocks: int | None = FULL_R1_BLOCKS,
                     **kw: Any) -> None:
            super().__init__(root, *args, **kw)
            self.ordinals = {r["npz"]: r["noise_ordinal"] for r in roster(root, expect_blocks)}
            self.noise_seed = int(noise_seed)
            real_array = self.base._array
            last: dict[str, np.ndarray] = {}

            def noise_array(rel: str) -> np.ndarray:
                if rel not in last:
                    shape = real_array(rel).shape  # memory-mapped; only the shape and sfreq are read
                    channels, samples = int(shape[0]), int(shape[1])
                    last.clear()
                    last[rel] = noise_samples(self.ordinals[rel], 0, samples, channels, seed=self.noise_seed).T
                return last[rel]

            self.base._array = noise_array

    return TimingOnlySentences


def __getattr__(name: str) -> Any:  # lazy: torch is imported only when the class is used
    if name == "TimingOnlySentences":
        return _timing_only_dataset_cls()
    raise AttributeError(name)


def roster_summary(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    return {"blocks": len(rows), "subjects": len({r["subject"] for r in rows}),
            "participants": len({r["participant"] for r in rows})}
