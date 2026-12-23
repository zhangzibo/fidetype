"""Generated CTC paths and a standalone synthetic timing check."""
import ast
from itertools import groupby, product
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import range_ctc as scorer


def load_reference():
    # Execute only the frozen function. Importing the whole runner also sets
    # thread counts and prepares historical output directories.
    path = HERE.parent / "2026-11-20-p11-14-emg-lm-confidence/run.py"
    tree = ast.parse(path.read_bytes())
    fn, = (n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "ctc_logliks")
    namespace = {"np": np}
    exec(compile(ast.Module(body=[fn], type_ignores=[]), path.name, "exec"), namespace)
    return namespace["ctc_logliks"]


reference = load_reference()


def check(ref, actual):
    assert actual.dtype == np.float64 and actual.shape == ref.shape
    for category in (np.isnan, np.isneginf, np.isposinf):
        np.testing.assert_array_equal(category(actual), category(ref))
    good = np.isfinite(ref)
    error = np.max(np.abs(actual[good] - ref[good]), initial=0.)
    assert error <= 1e-8
    return error


@pytest.mark.parametrize("blank", range(3))
def test_enumerated_alignments(blank):
    rng = np.random.default_rng(101 + blank)
    labels = [v for v in range(3) if v != blank]
    seqs = [s for length in range(5) for s in product(labels, repeat=length)]
    seqs += [(), (labels[0],), (labels[0], labels[0])]
    for t in range(1, 6):
        x = np.log(rng.dirichlet(np.ones(3), size=t))
        sums = {}
        for path in product(range(3), repeat=t):
            seq = tuple(k for k, _ in groupby(path) if k != blank)
            prob = np.exp(x[np.arange(t), path].sum())
            sums[seq] = sums.get(seq, 0.) + prob
        expected = np.array([np.log(sums[s]) if s in sums else -np.inf for s in seqs])
        got = scorer.ctc_logliks(x, seqs, blank)
        check(reference(x, seqs, blank), got)
        np.testing.assert_allclose(got, expected, atol=1e-13, rtol=0)


def test_empty_and_invalid():
    for x, seqs in [(np.empty((0, 4)), [(), (1,)]), (np.zeros((2, 1)), []),
                    (np.zeros((2, 1)), [(), ()])]:
        check(reference(x, seqs), scorer.ctc_logliks(x, seqs))
    for bad in (-1, 3, 2**40):
        with pytest.raises(ValueError):
            scorer.ctc_logliks(np.zeros((2, 3)), [(bad,)])
        with pytest.raises(ValueError):
            scorer.ctc_logliks(np.zeros((2, 3)), [()], blank=bad)
    with pytest.raises(TypeError):
        scorer.ctc_logliks(np.zeros((2, 3)), [(1.5,)])


@pytest.mark.parametrize("special", [-np.inf, np.inf, np.nan, -1e5, 1000.])
def test_extreme_emissions(special):
    seqs = [(), (0,), (2,), (0, 0), (0, 2), (2, 0), (2, 0, 2, 0, 2)]
    for pos in np.ndindex(4, 3):
        x = np.full((4, 3), -2.)
        x[pos] = special
        with np.errstate(invalid="ignore"):
            check(reference(x, seqs, 1), scorer.ctc_logliks(x, seqs, 1))


@pytest.mark.parametrize("row", [[0., -60., -60.], [-60., 0., -60.]])
def test_extreme_alignment_mass(row):
    # One arrangement drives the scaled label states below range, the
    # other drives them above it. Reachable paths stay finite in both.
    x = np.tile(row, (64, 1))
    seqs = [(1,), (1, 2) * 14, (2,) * 32, (2,) * 33]
    expected = reference(x, seqs)
    assert np.isfinite(expected[:3]).all() and np.isneginf(expected[-1])
    check(expected, scorer.ctc_logliks(x, seqs))


@pytest.mark.parametrize("blank", [0, 32])
def test_long_low_probability_prefixes(blank):
    # Leave the dominant symbol out of the trie. Otherwise that branch
    # already triggers the range fallback, hiding cumulative roundoff.
    x = np.full((4096, 33), -63.3)
    x[:, 1] = 0.
    x -= np.log(np.exp(x).sum(axis=1, keepdims=True))
    seqs = [(2, 2), (), (2,), (2, 2, 2), (2, 2)]
    expected = reference(x, seqs, blank)
    got = scorer.ctc_logliks(x, seqs, blank)
    check(expected, got)
    np.testing.assert_array_equal(got, expected)


def test_random_trie_and_layout():
    rng = np.random.default_rng(156)
    for _ in range(120):
        t, v = rng.integers(1, 75), rng.integers(2, 34)
        blank = rng.integers(v)
        x = -rng.uniform(size=(t, v * 2)).astype(rng.choice([np.float32, np.float64])) * rng.choice([1, 20, 64])
        x = x[::-1, ::2]
        x.flags.writeable = False
        seqs = [tuple(rng.integers(v, size=rng.integers(30))) for _ in range(15)]
        seqs += [seqs[0], seqs[0][:3], (), (blank,)]
        check(reference(x, seqs, blank), scorer.ctc_logliks(x, seqs, blank))


def generated(seed, frames, length):
    """Blank-heavy synthetic window with 72 unique candidates and scattered edits."""
    rng = np.random.default_rng(seed)
    base = rng.integers(1, 33, length)
    x = rng.normal(0, 2, (frames, 33))
    x[:, 0] += 8
    x[np.linspace(5, frames - 6, length).astype(int), base] += 11
    x -= np.log(np.exp(x).sum(1, keepdims=True))
    seqs = [tuple(base.tolist())]
    for j in rng.choice(length * 31, size=71, replace=False):
        k, delta = divmod(int(j), 31)
        alt = base.copy()
        alt[k] = 1 + (base[k] + delta) % 32
        seqs.append(tuple(alt.tolist()))
    return x, seqs


def challenge(seed, low, peaked):
    """A 98-symbol alphabet, a 98-token target and 71 one-token edits."""
    x, seqs = generated(seed, 1400, 98)
    x = np.pad(x, ((0, 0), (0, 65)), constant_values=low)
    if peaked:
        x.fill(low)
        x[:, 0] = 0.
        x[np.linspace(5, len(x) - 6, 98).astype(int), seqs[0]] = 5.
    else:
        x[::3, 5:9] = low
    x -= np.log(np.exp(x).sum(axis=1, keepdims=True))
    return x, seqs


def forbid_log(*args):
    pytest.fail("unnecessary log-domain restart")


@pytest.mark.parametrize("low,peaked", [(-100., False), (-500., True)])
def test_wide_no_restart(monkeypatch, low, peaked):
    x, seqs = challenge(11, low, peaked)
    assert len(set(seqs)) == 72
    monkeypatch.setattr(scorer, "_log", forbid_log)
    check(reference(x, seqs), scorer.ctc_logliks(x, seqs))


def test_cut_repeats_prefix_endings_and_order(monkeypatch):
    rng = np.random.default_rng(141)
    x = np.log(rng.dirichlet(np.ones(4), size=29))
    seqs = [(1, 2, 2), (2, 2, 2), (1, 2), (1,), (2,), (1, 2, 2), (), (0, 2, 2, 2)]
    monkeypatch.setattr(scorer, "_log", forbid_log)
    for j in range(len(seqs)):
        batch = seqs[j:] + seqs[:j]
        check(reference(x, batch, 3), scorer.ctc_logliks(x, batch, 3))


def test_lost_intermediate_states_and_unused_columns(monkeypatch):
    # Underflow in early prefixes, then a high-probability path through
    # all labels. The unused fourth column also underflows on conversion.
    x = np.tile([0., -500., -350., -10000.], (100, 1))
    x[81::2, 1] = 0.
    seqs = [(1,) * 9, (), (2, 2), (2, 1, 2)]
    monkeypatch.setattr(scorer, "_log", forbid_log)
    check(reference(x, seqs), scorer.ctc_logliks(x, seqs))


def test_only_uncertain_candidates_use_log(monkeypatch):
    # Distinguish uncertain mass from exact zeros. Check the per-label
    # conversion bound even when the terminal itself fits.
    x = np.tile([0., -500., -350., -800., -np.inf], (27, 1))
    x[0, 3] = -640.
    seqs = [(1, 1), (1, 1, 1), (2, 2), (3,), (4,), (), (1, 1, 1)]
    log = scorer._log
    seen = []

    def observe(x, subset, blank, kernel):
        seen.extend(subset)
        return log(x, subset, blank, kernel)

    monkeypatch.setattr(scorer, "_log", observe)
    check(reference(x, seqs), scorer.ctc_logliks(x, seqs))
    assert seen == [seqs[i] for i in (1, 3, 4, 6)]


def test_large_row_correction_requires_original_order(monkeypatch):
    x = np.tile([-21.3, -24.3, -23.3], (1600, 1))
    seqs = [(), (1,), (1, 2)]
    log = scorer._log
    calls = []

    def observe(*args):
        calls.append(True)
        return log(*args)

    monkeypatch.setattr(scorer, "_log", observe)
    check(reference(x, seqs), scorer.ctc_logliks(x, seqs))
    assert calls


def test_random_split_orders(monkeypatch):
    rng = np.random.default_rng(223)
    monkeypatch.setattr(scorer, "_log", forbid_log)
    for _ in range(48):
        x = rng.uniform(-9., 0., (64, 7))
        x -= np.log(np.exp(x).sum(axis=1, keepdims=True))
        anchor = tuple(rng.integers(1, 7, size=17))
        seqs = [anchor] + [tuple(rng.integers(1, 7, size=i)) + anchor[i:] for i in range(18)]
        check(reference(x, seqs), scorer.ctc_logliks(x, seqs))


def benchmark():
    from os import environ

    assert all(environ.get(k) == "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))
    assert all(environ.get(k) == "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"))
    cases = [(-100., False), (-500., False), (-100., True), (-500., True)]
    scorer.ctc_logliks(*challenge(0, *cases[0]))
    samples = np.empty((6, len(cases)))
    worst = 0.
    for i, j in np.ndindex(samples.shape):
        x, seqs = challenge(1 + i * len(cases) + j, *cases[j])
        start = perf_counter_ns()
        y = scorer.ctc_logliks(x, seqs)
        samples[i, j] = (perf_counter_ns() - start) / 1e6
        worst = max(worst, check(reference(x, seqs), y))
    print("Generated batches", samples.size, "maximum absolute error", worst)
    print("ms p50, p95, max", np.percentile(samples, [50, 95, 100], method="linear"))
    print("p95 below 8 ms", np.percentile(samples, 95, method="linear") < 8)


if __name__ == "__main__":
    benchmark()
