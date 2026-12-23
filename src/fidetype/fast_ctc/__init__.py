"""Exact CTC scoring on one CPU thread, with an optional local C build."""

from __future__ import annotations

from collections.abc import Iterable
from operator import index
from os import PathLike
from types import TracebackType
from typing import Literal, Self, SupportsIndex

import numpy as np
from numpy.typing import ArrayLike, NDArray

from ._native import Native
from ._scores import log_scores

__all__ = ["CTCScorer"]


def _token(value: SupportsIndex, width: int) -> int:
    if isinstance(value, (bool, np.bool_)):
        raise TypeError("CTC token IDs must be integers, not booleans")
    token = index(value)
    if not 0 <= token < width:
        raise ValueError("CTC token ID outside the vocabulary")
    return token


class CTCScorer:
    """Sum all CTC alignments for each candidate in a batch.

    The default implementation uses NumPy. Use ``CTCScorer.compile()``
    explicitly for a temporary native build. Use a context manager or call
    ``close()`` to release the library and remove its build directory.
    """

    def __init__(self) -> None:
        self._native: Native | None = None
        self._closed = False

    @classmethod
    def compile(cls, compiler: str | PathLike[str] | None = None) -> Self:
        """Build the packaged source locally using a trusted compiler.

        Supply an executable path or name. Defaults use clang and adjacent
        lld-link on Windows x64, clang on macOS, and cc, gcc or clang on
        Linux. Only use a trusted toolchain and PATH. No build is cached.
        """
        scorer = cls()
        scorer._native = Native(compiler)
        return scorer

    @property
    def backend(self) -> Literal["numpy", "native"]:
        """Return the selected implementation."""
        return "native" if self._native is not None else "numpy"

    def __enter__(self) -> Self:
        if self._closed:
            raise RuntimeError("CTCScorer is closed")
        return self

    def __exit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()

    def close(self) -> None:
        """Release resources. Repeated calls are safe."""
        self._closed = True
        if self._native is not None:
            self._native.close()

    def __call__(
        self,
        log_probs: ArrayLike,
        sequences: Iterable[Iterable[SupportsIndex]],
        blank: SupportsIndex = 0,
    ) -> NDArray[np.float64]:
        """Return float64 log scores in input order, including duplicates.

        Pass a real frame-by-symbol matrix of log weights. Negative infinity
        represents zero mass. Blank and label IDs index the symbol axis.
        Empty candidates use the all-blank score. An empty frame axis gives
        negative infinity for every candidate.
        """
        if self._closed:
            raise RuntimeError("CTCScorer is closed")
        # An __array__ provider can retain even a fresh array. Copy from
        # the ndarray before an iterator or __index__ can reshape it.
        raw = np.asarray(log_probs)
        if raw.dtype.kind not in "iuf":
            raise TypeError("CTC log weights must be real numbers")
        x = np.array(raw, dtype=np.float64, order="C", copy=True, subok=False)
        if x.ndim != 2 or not 0 < x.shape[1] < 2**31:
            raise ValueError("expected a frame-by-symbol matrix with a nonempty vocabulary")
        if np.isnan(x).any() or np.isposinf(x).any():
            raise ValueError("CTC log weights must be finite or negative infinity")
        width = x.shape[1]
        gap = _token(blank, width)
        # Snapshot inputs before releasing the GIL in native code. All
        # labels and doubled trie offsets must fit a signed 32-bit index.
        batch: list[tuple[int, ...]] = []
        size = 2
        if isinstance(sequences, (str, bytes)):
            raise TypeError("expected sequences of integer IDs")
        for seq in sequences:
            if isinstance(seq, (str, bytes)):
                raise TypeError("expected a sequence of integer IDs")
            labels = tuple(_token(v, width) for v in seq)
            size += len(labels)
            if size >= 2**30 or len(batch) >= 2**31 - 1:
                raise OverflowError("too many CTC states")
            batch.append(labels)
        if not len(x) or not batch:
            return np.full(len(batch), -np.inf)
        if self._native is None:
            return log_scores(x, batch, gap)
        return self._native.score(x, batch, gap)
