"""Private, single-threaded replay adapter for the historical Qwen sentence scorer.

Pass the scorer to the guard and scorer.table to pipeline_v2.run_pipeline as
llm_scores. Table keys are the benchmark's whitespace-normalized unsupported
texts; guard candidates are scored exactly as supplied. Both paths share misses.
Supply local files on a trusted, stable filesystem and the CPU llama-cpp wheel.
"""

from collections.abc import Mapping
from contextlib import closing
import hashlib
import json
import math
from numbers import Real
from pathlib import Path
import sqlite3


# LLM_SHA in the registered historical runner (01ff0ff).
MODEL_SHA256 = "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"


def _local_file(path):
    path = Path(path)
    if path.as_posix().startswith("//"):
        raise ValueError("expected a local file")
    path = path.resolve(strict=True)
    if path.as_posix().startswith("//") or not path.is_file():
        raise ValueError("expected a local file")
    return path


def _read_scores(path):
    # Immutable mode never creates SQLite sidecars. Reject uncheckpointed inputs
    # since immutable readers would ignore recovery state.
    try:
        path = _local_file(path)
        # SQLite names journals after the opened path. A second hard link could
        # hide a committed WAL update under the other name.
        if path.stat().st_nlink != 1:
            raise ValueError("expected a single-link score database")
        if any(Path(str(path) + suffix).exists() for suffix in ("-wal", "-journal")):
            raise ValueError("expected a closed, checkpointed score database")
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
            return {key: json.loads(value) for key, value in db.execute("SELECT k, v FROM scores")}
    except (OSError, sqlite3.Error, ValueError, TypeError):
        raise ValueError("frozen score database unavailable or invalid") from None


def _score_value(value):
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError("invalid sentence score")
    score = float(value)
    # The historical backend returns -inf when a candidate exceeds its context.
    # Admission separately requires a finite score for a nonempty wrong commit.
    if math.isnan(score) or score == math.inf:
        raise ValueError("invalid sentence score")
    return score


def _load_cpu(path):
    from fidetype.lm.llm import LlamaCppLLM

    return LlamaCppLLM(str(path), n_threads=3, n_ctx=1024, seed=0, n_gpu_layers=0, max_tokens=48)


class _FluencyTable(Mapping):
    def __init__(self, scorer):
        self._scorer = scorer

    def __getitem__(self, text):
        # LiveScorer.table() overlays the historical run's private cache last.
        if text in self._scorer._mine:
            return self._scorer._mine[text]
        return self._scorer.score([text])[0]

    def __iter__(self):
        yield from self._scorer._frozen
        yield from (t for t in self._scorer._mine if t not in self._scorer._frozen)

    def __len__(self):
        return len(self._scorer._frozen) + sum(t not in self._scorer._frozen for t in self._scorer._mine)


class FrozenFluency:
    """Use a P5/P6 frozen lookup and optional prior signal-run scores in memory."""

    def __init__(self, frozen, *, model_path, previous=None):
        self._frozen = {t: _score_value(v) for t, v in frozen.items()}
        self._mine = {} if previous is None else {t: _score_value(v) for t, v in previous.items()}
        self._path = model_path
        self._model = None
        self.table = _FluencyTable(self)

    @classmethod
    def from_databases(cls, p5, p6, *, model_path, previous=None):
        """Read closed, single-link local SQLite snapshots; P6 overrides P5 as in run_set."""
        frozen = _read_scores(p5)
        frozen.update(_read_scores(p6))
        return cls(frozen, model_path=model_path, previous=None if previous is None else _read_scores(previous))

    def score(self, texts):
        texts = tuple(texts)
        miss = sorted({t for t in texts if t not in self._frozen and t not in self._mine})
        if miss:
            try:
                if self._model is None:
                    path = _local_file(self._path)
                    with path.open("rb") as source:
                        digest = hashlib.file_digest(source, "sha256").hexdigest()
                    if digest != MODEL_SHA256:
                        raise ValueError("model digest mismatch")
                    self._model = _load_cpu(path)
                fresh = {t: _score_value(v) for t, v in zip(miss, self._model.score(miss), strict=True)}
            except MemoryError:
                raise
            except Exception:
                raise ValueError("pinned CPU fluency scoring unavailable or invalid") from None
            self._mine.update(fresh)
        return [self._frozen[t] if t in self._frozen else self._mine[t] for t in texts]
