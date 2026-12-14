"""Shared parts of the preprint 1 audit adapters (plan.md section 3b). Our own code (Apache-2.0).

Each adapter splits a pipeline in two steps:

1. ``log_probs(x, context)``: the frozen signal model (the expensive step);
2. ``nbest(log_probs, tier)``: the text stage at one LM tier, as a list of dicts ``{"text", "score"}``,
   best first, with the text in the scoring form of the data set.

:func:`make_decode` joins them into the ``decode(x, context) -> str`` function of
:func:`fidetype.benchmark.no_brain.run_audit`. The signal model runs once per distinct input: a
:class:`LogProbCache` keeps its output, so the four tiers of one item cost one model pass. The cache can be
saved to and loaded from a private ``.npz`` file (log-probs only, no text). This lets a model that needs
torch run in the torch environment and the LLM tier run in the repo environment (``llama-cpp-python``).

LM tiers (plan section 3b; each adapter lists the tiers it supports in ``TIERS``):

| Tier | Meaning |
|---|---|
| L0 | no external LM: greedy readout, or the search with every LM weight at 0. A decoder can still hold a prior it learned in training (the SpanishBCBL sentence-context Transformer does: see its module) |
| L1 | the decoder's own n-gram LM stage |
| L2 | a stronger n-gram stage, where the decoder has one |
| L3 | L2 (else L1) n-best, rescored with Qwen2.5-1.5B (``fidetype.lm.llm.rescore``) |
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import time
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

import numpy as np

TIERS = ("L0", "L1", "L2", "L3")

#: The P15-05 LLM (the only LLM of the MVP, owner answer Q3 of D-40). Path relative to ``<bci-data>``.
QWEN_RELPATH = "models/qwen2.5-1.5b-instruct-gguf/qwen2.5-1.5b-instruct-q4_k_m.gguf"
QWEN_SHA256 = "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"
#: The P15-05 LLM weight grid (``experiments/2026-11-16-f2-e3-llm-grounding/config.json``).
LLM_WEIGHT_GRID = (0.1, 0.25, 0.5, 1.0, 2.0)

#: Chat prefix of the LLM sentence score, per language. English is the P15-05 default of ``LlamaCppLLM``.
SCORE_PREFIX = {
    "en": "<|im_start|>user\nWrite one English sentence.<|im_end|>\n<|im_start|>assistant\n",
    "es": "<|im_start|>user\nEscribe una frase en español.<|im_end|>\n<|im_start|>assistant\n",
}


def cpu_only() -> None:
    """The CPU masks of AGENTS.md section 3 (an empty HIP mask does not hide the GPU on this host)."""
    for name in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"):
        os.environ[name] = "-1"
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[name] = "1"


def data_root() -> Path:
    return Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data")))


def sha256_file(path: str | os.PathLike[str], chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def check_sha256(path: str | os.PathLike[str], expected: str, what: str = "file") -> str:
    """Hash ``path`` and raise ``ValueError`` unless it equals ``expected``. Call it **before** loading the file."""
    got = sha256_file(path)
    if got != expected:
        raise ValueError(f"{what} {Path(path).name}: SHA-256 {got[:12]}... differs from the frozen {expected[:12]}...")
    return got


def collapse(text: str) -> str:
    return " ".join(str(text).split())


# ---------------------------------------------------------------------------
# signal-model cache
# ---------------------------------------------------------------------------


def input_key(x: np.ndarray, context: Any = None) -> str:
    """A key of one model input: dtype, shape, bytes and the context."""
    a = np.ascontiguousarray(x)
    h = hashlib.sha256()
    h.update(f"{a.dtype.str}|{a.shape}|{json.dumps(context, sort_keys=True, default=str)}|".encode())
    h.update(a.tobytes())
    return h.hexdigest()


META_KEY = "__meta__"


class LogProbCache:
    """Memo of ``fn(x, context) -> log_probs``, keyed by :func:`input_key`.

    ``fn`` may be ``None`` (lookup only: a miss raises ``KeyError``; for the second pass of a two-environment run).
    Log-probs are stored as float32 (the three decoders compute them in float32, so this loses nothing).
    ``max_entries`` bounds the memo (least recently used out first); ``None`` = no bound. With a bound, a tier
    run after the others may need the model again: that changes the cost, never a result.
    ``save`` / ``load`` use one private ``.npz`` file with log-probs and a ``__meta__`` entry (provenance: for
    example the checkpoint SHA-256, the audit seed and conditions, the NumPy version). It holds no text.
    ``load(expect=...)`` refuses a file whose metadata differ from ``expect`` on any given key.
    """

    def __init__(self, fn: Callable[[np.ndarray, Any], np.ndarray] | None, max_entries: int | None = None) -> None:
        self.fn = fn
        self.max_entries = max_entries
        self.store: dict[str, np.ndarray] = {}
        self.meta: dict[str, Any] = {}
        self.stats = {"run": 0, "cached": 0, "seconds": 0.0}

    def clear(self) -> None:
        self.store.clear()

    def _put(self, k: str, lp: np.ndarray) -> np.ndarray:
        if np.issubdtype(lp.dtype, np.floating) and lp.dtype != np.float32:
            lp = lp.astype(np.float32)
        self.store[k] = lp
        if self.max_entries is not None:
            while len(self.store) > self.max_entries:
                self.store.pop(next(iter(self.store)))
        return lp

    def __call__(self, x: np.ndarray, context: Any = None) -> np.ndarray:
        k = input_key(x, context)
        hit = self.store.get(k)
        if hit is not None:
            self.stats["cached"] += 1
            if self.max_entries is not None:  # mark as recently used
                self.store[k] = self.store.pop(k)
            return hit
        if self.fn is None:
            raise KeyError("input not in the log-prob cache (lookup-only cache)")
        t0 = time.perf_counter()
        lp = np.asarray(self.fn(x, context))
        self.stats["seconds"] += time.perf_counter() - t0
        self.stats["run"] += 1
        return self._put(k, lp)

    def save(self, path: str | os.PathLike[str], meta: Mapping[str, Any] | None = None) -> Path:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(p.name + ".tmp.npz")
        m = {**self.meta, **(meta or {}), "numpy": np.__version__}
        np.savez(tmp, **self.store, **{META_KEY: np.array(json.dumps(m, sort_keys=True, default=str))})
        tmp.replace(p)
        return p

    def load(self, path: str | os.PathLike[str], expect: Mapping[str, Any] | None = None) -> "LogProbCache":
        with np.load(path, allow_pickle=False) as z:
            if META_KEY not in z.files:
                raise ValueError(f"{Path(path).name}: no provenance metadata; refusing a cache of unknown origin")
            meta = json.loads(str(z[META_KEY]))
            want = {**(expect or {}), "numpy": np.__version__}
            bad = {k: (meta.get(k), v) for k, v in want.items() if meta.get(k) != v}
            if bad:
                raise ValueError(f"{Path(path).name}: cache metadata differ from the run: {bad}")
            self.meta = meta
            for k in z.files:
                if k != META_KEY:
                    self.store[k] = z[k]
        return self


# ---------------------------------------------------------------------------
# LLM tier
# ---------------------------------------------------------------------------


def load_qwen(language: str = "en", *, path: str | os.PathLike[str] | None = None, n_threads: int = 1,
              verify: bool = True) -> Any:
    """The P15-05 Qwen2.5-1.5B scorer (``LlamaCppLLM``), one CPU thread, wrapped in a ``CachedScorer``.

    ``verify`` checks the GGUF SHA-256 against :data:`QWEN_SHA256` (about 1 GB read, a few seconds).
    """
    from fidetype.lm.llm import CachedScorer, LlamaCppLLM

    p = Path(path) if path is not None else data_root() / QWEN_RELPATH
    if verify and sha256_file(p) != QWEN_SHA256:
        raise ValueError(f"{p.name}: SHA-256 differs from the P15-05 model file")
    llm = LlamaCppLLM(str(p), n_threads=int(n_threads), n_ctx=1024, seed=0, score_prefix=SCORE_PREFIX[language])
    return CachedScorer(llm)


def llm_rescore(items: Sequence[Mapping[str, Any]], scorer: Any, weight: float) -> list[dict[str, Any]]:
    """``fidetype.lm.llm.rescore``: ``score += weight * log p_llm(text)``, best first.

    Every text is scored, the empty text too (``LlamaCppLLM.score("")`` is log p(end-of-text) after the
    prefix). This is the P15-05 behaviour. Weight 0 returns the n-best unchanged.
    """
    from fidetype.lm.llm import rescore

    return rescore(items, scorer, float(weight))


def merge_nbest(items: Sequence[Mapping[str, Any]], key: Callable[[str], str]) -> list[dict[str, Any]]:
    """Map each n-best text with ``key`` and keep the best score per mapped text (order: best first)."""
    best: dict[str, dict[str, Any]] = {}
    for it in items:
        t = key(str(it["text"]))
        if t not in best or float(it["score"]) > float(best[t]["score"]):
            best[t] = {**dict(it), "text": t}
    return sorted(best.values(), key=lambda d: -float(d["score"]))


def select_llm_weight(nbests: Sequence[Sequence[Mapping[str, Any]]], refs: Sequence[str], scorer: Any,
                      grid: Sequence[float] = LLM_WEIGHT_GRID) -> tuple[float, dict[str, float]]:
    """Pick the LLM weight with the lowest corpus CER on dev items (ties: the smaller weight).

    For the pilot (plan E3) on non-test items only. Returns ``(weight, {weight: cer})``.
    """
    from fidetype.eval.metrics import cer

    scores: dict[str, float] = {}
    for w in grid:
        errs = chars = 0
        for nb, ref in zip(nbests, refs, strict=True):
            r = llm_rescore(nb, scorer, w)
            hyp = r[0]["text"] if r else ""
            errs += cer(ref, hyp) * max(1, len(ref))
            chars += max(1, len(ref))
        scores[str(float(w))] = errs / chars
    best = min(grid, key=lambda v: (scores[str(float(v))], v))
    return float(best), scores


# ---------------------------------------------------------------------------
# decode functions for the audit
# ---------------------------------------------------------------------------


class Adapter:
    """Base class. Subclasses set ``name``, ``TIERS``, ``language`` and implement ``_log_probs`` and ``_nbest``."""

    name = "adapter"
    TIERS: tuple[str, ...] = ()
    language = "en"
    #: LLM weight of L3 when the caller gives none (``None``: the caller must give one).
    default_llm_weight: float | None = None

    def __init__(self) -> None:
        self.cache = LogProbCache(self._log_probs)
        self.llm = None  # a SentenceScorer; set by the caller (``load_qwen``) or a test

    def _log_probs(self, x: np.ndarray, context: Any) -> np.ndarray:  # pragma: no cover - abstract
        raise NotImplementedError

    def _nbest(self, lp: np.ndarray, tier: str) -> list[dict[str, Any]]:  # pragma: no cover - abstract
        raise NotImplementedError

    def provenance(self) -> dict[str, Any]:
        """Frozen-file identities for the report (no text). Subclasses add theirs."""
        return {"name": self.name, "cache_meta": dict(self.cache.meta)}

    def check_tier(self, tier: str) -> None:
        if tier not in self.TIERS:
            raise ValueError(f"{self.name}: tier {tier!r} is not supported; supported: {list(self.TIERS)}")

    def log_probs(self, x: np.ndarray, context: Any = None) -> np.ndarray:
        return self.cache(x, context)

    def nbest(self, lp: np.ndarray, tier: str, *, llm_weight: float | None = None) -> list[dict[str, Any]]:
        self.check_tier(tier)
        if tier != "L3":
            return self._nbest(lp, tier)
        w = self.default_llm_weight if llm_weight is None else llm_weight
        if w is None:
            raise ValueError(f"{self.name}: L3 needs an LLM weight (no dev selection is fixed for this decoder; "
                             "select one on dev items with select_llm_weight)")
        if self.llm is None:
            raise ValueError(f"{self.name}: L3 needs an LLM scorer (adapter.llm = load_qwen(...))")
        return llm_rescore(self._nbest(lp, self.l3_base), self.llm, float(w))

    #: The tier whose n-best L3 rescores.
    l3_base = "L1"

    def decode(self, x: np.ndarray, context: Any = None, *, tier: str = "L1",
               llm_weight: float | None = None) -> str:
        nb = self.nbest(self.log_probs(x, context), tier, llm_weight=llm_weight)
        return collapse(nb[0]["text"]) if nb else ""

    def make_decode(self, tier: str, *, llm_weight: float | None = None,
                    with_context: bool = True) -> Callable[..., str]:
        """The ``decode`` function of ``run_audit`` at one tier."""
        self.check_tier(tier)
        if tier == "L3" and (llm_weight if llm_weight is not None else self.default_llm_weight) is None:
            raise ValueError(f"{self.name}: L3 needs an LLM weight")

        if with_context:
            def decode(x: np.ndarray, context: Any = None) -> str:
                return self.decode(x, context, tier=tier, llm_weight=llm_weight)
        else:
            def decode(x: np.ndarray) -> str:  # type: ignore[misc]
                return self.decode(x, None, tier=tier, llm_weight=llm_weight)
        decode.__name__ = f"{self.name}_{tier}"
        return decode


def audit(adapter: Adapter, xs: Sequence[np.ndarray], refs: Sequence[str], contexts: Sequence[Any] | None, tier: str,
          *, seed: int = 0, n_boot: int = 1000, conditions: Sequence[str] | None = None,
          llm_weight: float | None = None, rows: list[dict] | None = None) -> dict[str, Any]:
    """Run the no-brain audit of one adapter at one tier (aggregate report, no text)."""
    from fidetype.benchmark import no_brain as NB

    conds = tuple(conditions) if conditions is not None else NB.DEFAULT_CONDITIONS
    dec = adapter.make_decode(tier, llm_weight=llm_weight, with_context=contexts is not None)
    t0 = time.perf_counter()
    rep = NB.run_audit(dec, xs, refs, contexts=contexts, conditions=conds, seed=seed, n_boot=n_boot,
                       pipeline=f"{adapter.name}/{tier}", rows=rows)
    rep["seconds"] = round(time.perf_counter() - t0, 2)
    rep["tier"] = tier
    rep["adapter"] = adapter.provenance()
    if tier == "L3":
        rep["llm_weight"] = llm_weight if llm_weight is not None else adapter.default_llm_weight
    return rep


def finite(v: float) -> float | None:
    return float(v) if v is not None and math.isfinite(float(v)) else None
