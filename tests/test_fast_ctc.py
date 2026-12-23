"""Generated CTC alignments and explicit local builds only."""

from __future__ import annotations

import os
import subprocess
import tempfile
from collections.abc import Iterator
from itertools import groupby, product
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest

from fidetype.fast_ctc import CTCScorer, _native


@pytest.fixture(scope="module")
def compiler() -> str:
    name = os.environ.get("FIDETYPE_TEST_COMPILER")
    if name is None:
        pytest.skip("set FIDETYPE_TEST_COMPILER to require the native build")
    assert name, "FIDETYPE_TEST_COMPILER must name a trusted executable"
    return name


@pytest.fixture(scope="module", params=["numpy", "native"])
def scorer(request: pytest.FixtureRequest) -> Iterator[CTCScorer]:
    if request.param == "numpy":
        instance = CTCScorer()
    else:
        instance = CTCScorer.compile(request.getfixturevalue("compiler"))
    with instance:
        assert instance.backend == request.param
        yield instance


def test_numpy_lifetime_and_no_implicit_build() -> None:
    with patch.object(subprocess, "run", side_effect=AssertionError("unexpected build")):
        with CTCScorer() as score:
            assert score.backend == "numpy"
            assert score([[0.0]], [()]).tolist() == [0.0]
        score.close()
        with pytest.raises(RuntimeError, match="closed"):
            score([[0.0]], [()])
        with pytest.raises(RuntimeError, match="closed"):
            with score:
                pytest.fail("reopened a closed scorer")


@pytest.mark.parametrize("blank", range(3))
def test_all_short_alignments(scorer: CTCScorer, blank: int) -> None:
    rng = np.random.default_rng(101 + blank)
    labels = [v for v in range(3) if v != blank]
    seqs = [s for length in range(5) for s in product(labels, repeat=length)]
    seqs += [(), (labels[0],), (labels[0], labels[0])]
    for t in range(1, 6):
        x = np.log(rng.dirichlet(np.ones(3), size=t))
        sums: dict[tuple[int, ...], float] = {}
        for path in product(range(3), repeat=t):
            seq = tuple(k for k, _ in groupby(path) if k != blank)
            weight = np.exp(x[np.arange(t), path].sum())
            sums[seq] = sums.get(seq, 0.0) + weight
        expected = np.array([np.log(sums[s]) if s in sums else -np.inf for s in seqs])
        got = scorer(x, seqs, blank)
        assert got.dtype == np.float64 and got.shape == (len(seqs),)
        np.testing.assert_allclose(got, expected, atol=1e-13, rtol=0)


def test_empty_and_impossible(scorer: CTCScorer) -> None:
    assert scorer(np.empty((0, 2)), [(), (1,)]).tolist() == [-np.inf, -np.inf]
    assert scorer([[0.0]], []).shape == (0,)
    assert scorer([[0.0], [0.0]], [(), ()]).tolist() == [0.0, 0.0]
    x = [[-np.inf, 0.0], [0.0, -np.inf], [-np.inf, 0.0]]
    assert scorer(x, [(1, 1), (1,), (), (1, 1, 1)]).tolist() == [0.0, -np.inf, -np.inf, -np.inf]


def test_strided_arrays_and_iterators(scorer: CTCScorer) -> None:
    rng = np.random.default_rng(22)
    x = rng.normal(size=(12, 8)).astype(">f4")[::-1, ::2]
    x.flags.writeable = False
    seqs = [(0, 1, 1), (1, 1, 1), (0,), (0, 1), (), (1, 1), (0, 1, 1)]
    expected = CTCScorer()(x.copy(), seqs, 3)
    for i in range(len(seqs)):
        batch = (map(np.int32, seq) for seq in seqs[i:] + seqs[:i])
        actual = scorer(x, batch, np.int64(3))
        np.testing.assert_allclose(actual, np.roll(expected, -i), atol=1e-8, rtol=0)


@pytest.mark.parametrize("trigger", ["iterator", "blank", "label"])
def test_snapshot_precedes_caller_callbacks(scorer: CTCScorer, trigger: str) -> None:
    x = np.log([[0.1, 0.2, 0.3, 0.4]])
    expected = x[0, [3, 0]].copy()

    def reshape() -> None:
        x.resize((2, 2), refcheck=False)
        x.fill(-42.0)

    class Token:
        def __init__(self, value: int) -> None:
            self.value = value

        def __index__(self) -> int:
            reshape()
            return self.value

    def sequences() -> Iterator[tuple[int | Token, ...]]:
        if trigger == "iterator":
            reshape()
        yield (Token(3) if trigger == "label" else 3,)
        yield ()

    actual = scorer(x, sequences(), blank=Token(0) if trigger == "blank" else 0)
    assert x.shape == (2, 2)
    np.testing.assert_allclose(actual, expected, atol=1e-13, rtol=0)


def test_snapshot_detaches_retained_provider_array(scorer: CTCScorer) -> None:
    original = np.log([[0.1, 0.2, 0.3, 0.4]])

    class Provider:
        def __array__(
            self, dtype: np.dtype | None = None, copy: bool | None = None,
        ) -> np.ndarray:
            self.retained = original.astype(dtype or np.float64, copy=True)
            return self.retained

    provider = Provider()

    def sequences() -> Iterator[tuple[int, ...]]:
        provider.retained.resize((2, 2), refcheck=False)
        provider.retained.fill(-42.0)
        yield (3,)
        yield ()

    actual = scorer(provider, sequences())
    assert provider.retained.shape == (2, 2)
    np.testing.assert_allclose(actual, original[0, [3, 0]], atol=1e-13, rtol=0)


def test_validate_before_native_access(scorer: CTCScorer) -> None:
    for x in (np.zeros(3), np.zeros((0, 0)), np.zeros((1, 1, 1))):
        with pytest.raises(ValueError):
            scorer(x, [()])
    for value in (np.nan, np.inf):
        with pytest.raises(ValueError):
            scorer([[0.0, value]], [()])
    for value in (1j, "1", True, object()):
        with pytest.raises(TypeError):
            scorer(np.array([[value]]), [()])
    x = np.zeros((0, 3))
    for bad in (-1, 3, 2**64, np.uint64(2**63)):
        with pytest.raises(ValueError):
            scorer(x, [(bad,)])
        with pytest.raises(ValueError):
            scorer(x, [], blank=bad)
    for invalid in (1.5, "2", False, np.bool_(True)):
        with pytest.raises(TypeError):
            scorer(x, [(invalid,)])  # type: ignore[list-item]
        with pytest.raises(TypeError):
            scorer(x, [], blank=invalid)  # type: ignore[arg-type]


def test_large_log_magnitude(scorer: CTCScorer) -> None:
    x = np.full((4096, 4), -63.3)
    x[:, 1] = 0.0
    seqs = [(2, 2), (), (2,), (2, 2, 2), (2, 2)]
    np.testing.assert_allclose(scorer(x, seqs), CTCScorer()(x, seqs), rtol=0, atol=1e-8)


def test_compiler_argument_is_one_executable() -> None:
    with patch.object(subprocess, "run", side_effect=AssertionError("unexpected command")):
        with pytest.raises(ValueError):
            CTCScorer.compile("clang --version")
        with pytest.raises(ValueError):
            CTCScorer.compile("library.dll")
        with tempfile.TemporaryDirectory() as root:
            with pytest.raises(FileNotFoundError):
                CTCScorer.compile(Path(root) / "clang")


def test_native_lifetime_and_cleanup(compiler: str, monkeypatch: pytest.MonkeyPatch) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setattr(tempfile, "tempdir", tmp)
        with CTCScorer.compile(compiler=compiler) as score:
            assert score.backend == "native" and any(Path(tmp).iterdir())
            assert score([[0.0]], [()]).tolist() == [0.0]
        score.close()
        assert not list(Path(tmp).iterdir())
        with pytest.raises(RuntimeError, match="closed"):
            score([[0.0]], [()])
        with patch.object(subprocess, "run", side_effect=subprocess.CalledProcessError(1, "cc")):
            with pytest.raises(RuntimeError, match="build failed"):
                CTCScorer.compile(compiler)
        assert not list(Path(tmp).iterdir())


def test_native_range_and_selective_fallback(compiler: str) -> None:
    with CTCScorer.compile(compiler) as score:
        x = np.tile([0.0, -500.0, -350.0, -800.0, -np.inf], (27, 1))
        x[0, 3] = -640.0
        seqs = [(1, 1), (1, 1, 1), (2, 2), (3,), (4,), (), (1, 1, 1)]
        with patch.object(_native, "log_scores", wraps=_native.log_scores) as log:
            got = score(x, seqs)
            log.assert_called_once()
            assert log.call_args.args[1] == [seqs[i] for i in (1, 3, 4, 6)]
        np.testing.assert_allclose(got, CTCScorer()(x, seqs), atol=1e-8, rtol=0)

        rng = np.random.default_rng(73)
        anchor = tuple(rng.integers(1, 33, size=98).tolist())
        edits = [anchor[:i] + (1 + anchor[i] % 32,) + anchor[i + 1:] for i in range(71)]
        batch = [anchor, *edits]
        x = np.full((1400, 98), -500.0)
        x[:, 0] = 0.0
        x[np.linspace(5, len(x) - 6, len(anchor)).astype(int), anchor] = 5.0
        x[:, -1] = -10000.0
        x -= np.log(np.exp(x).sum(axis=1, keepdims=True))
        with patch.object(_native, "log_scores", side_effect=AssertionError("unexpected fallback")):
            actual = score(x, batch)
        np.testing.assert_allclose(actual, CTCScorer()(x, batch), atol=1e-8, rtol=0)
