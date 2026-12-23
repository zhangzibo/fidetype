"""Generated KT inputs only. No dependency on a local calibration archive."""
import hashlib
import importlib.util
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("kt_cpu", HERE / "run_cpu.py")
cpu = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cpu)
fixtures = runpy.run_path(str(HERE / "test_order_gate.py"))
RUNS = ("run14", "run15", "run16", "run19", "run22", "run23")


@pytest.fixture
def tmp_path():
    # The private report must live outside the checkout, even with a local pytest cache.
    with TemporaryDirectory() as folder:
        yield Path(folder)


def test_registered_inventory_and_source_pins(tmp_path):
    runs = cpu.procedure()["gate"]["RUNS"]
    assert runs == RUNS
    paths = [p.name for p, _, _ in cpu.inventory(tmp_path, tmp_path, runs)]
    assert paths[:4] == ["kt-semg-lda.model.json", "kt-semg-lda.weights.json",
                         "kt-semg-lda.guard.json", "eng_tatoeba_6gram_mkn.npz"]
    assert paths[4:] == [r + s for r in RUNS for s in (".csv", "_keys.txt", "_ts.txt")]
    changed = tmp_path / "recheck.py"
    changed.write_bytes(b"changed")
    with pytest.raises(ValueError, match="unexpected source"):
        cpu.pinned(changed, hashlib.sha256(b"original").hexdigest())


def test_collect_and_burst_alignment(tmp_path, monkeypatch):
    signal = np.zeros((10000, 32), dtype=np.float32)
    events = [cpu.kt_semg.KeyEvent(t + i * .2, c)
              for t, text in [(.3, "abx\bcd"), (3.6, "     ")] for i, c in enumerate(text)]
    monkeypatch.setattr(cpu.kt_semg, "read_emg_csv", lambda p: SimpleNamespace(emg=signal, n_samples=len(signal)))
    monkeypatch.setattr(cpu.build, "kt_run_events", lambda *args: events)
    decoder = cpu.model.KeyWindowModel(
        SimpleNamespace(predict_log_proba=lambda z: np.full((len(z), 32), -np.log(32))),
        dict(sample_rate=2000, channels=32, window=dict(pre_s=.15, post_s=.05, n_sub=2)))
    rows, sizes, pool = cpu.collect(decoder, tmp_path, "run14")
    assert sizes == [4, 0] and pool.shape == (11, 32)
    src = cpu.sources.ArraySource(signal, 2000, cpu.build.kt_markers(events, cpu.build.kt_segments(events)),
                                  speed=0, chunk_s=.5)
    assert rows == cpu.build.collect_nbests(decoder, src)
    original = cpu.runner.LiveDecoder.run

    def reorder(self):
        stats = original(self)
        self.collected.reverse()
        return stats

    monkeypatch.setattr(cpu.runner.LiveDecoder, "run", reorder)
    with pytest.raises(ValueError, match="misordered"):
        cpu.collect(decoder, tmp_path, "run14")


@pytest.fixture
def archive(monkeypatch, tmp_path):
    for key in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"):
        monkeypatch.setenv(key, "-1")
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        monkeypatch.setenv(key, "1")
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    monkeypatch.delenv("FIDETYPE_PRETRAINED_DIR", raising=False)
    path = tmp_path / "run14.csv"
    path.write_bytes(b"input")
    files = [(path, 5, hashlib.sha256(b"input").hexdigest())]
    monkeypatch.setattr(cpu, "inventory", lambda *args: files)
    return path, tmp_path / "derived" / HERE.name / "report.json"


def test_verify_and_refuse_before_load(archive, monkeypatch):
    path, report = archive
    monkeypatch.setattr(cpu.dropin, "load", lambda *a, **kw: pytest.fail("decoded during preflight"))
    cpu.main(["--verify"])
    path.write_bytes(b"other")
    with pytest.raises(ValueError, match="checksum"):
        cpu.main(["--run"])
    path.write_bytes(b"shorter")
    with pytest.raises(ValueError, match="wrong file"):
        cpu.main(["--run"])
    getenv = cpu.os.getenv

    def simulated_getenv(key, default=None):
        return "" if key == "HIP_VISIBLE_DEVICES" else getenv(key, default)

    monkeypatch.setattr(cpu, "os", SimpleNamespace(getenv=simulated_getenv))
    with pytest.raises(ValueError, match="CPU masks"):
        cpu.main(["--run"])
    assert not report.exists()


def test_guard_identity_precedes_collection(archive, monkeypatch):
    _, report = archive
    guard = fixtures["Guard"]()
    monkeypatch.setattr(cpu.dropin, "load", lambda *a, **kw: guard)
    monkeypatch.setattr(cpu.model, "load_model", lambda p: pytest.fail("unexpected model load"))
    guard.offer_gates = ("unexpected",)
    with pytest.raises(ValueError, match="ungated"):
        cpu.main(["--run"])
    guard.offer_gates = ()
    guard.config_id = "other"
    with pytest.raises(ValueError, match="ungated"):
        cpu.main(["--run"])
    assert not report.exists()


@pytest.mark.parametrize("eligible", [False, True])
def test_private_run_and_lazy_sampling(archive, monkeypatch, eligible):
    _, target = archive
    guard = fixtures["Guard"]()
    nb = fixtures["nb"]
    seen, draws = [], []
    lengths = [i % 7 for i in range(173)]
    pool = np.arange(12 * 32, dtype=float).reshape(12, 32)
    pool -= np.logaddexp.reduce(pool, axis=1)[:, None]

    def collect(decoder, raw, run):
        i = len(seen)
        seen.append(run)
        sizes = lengths[29 * i:29 * (i + 1)]
        return [nb()] * len(sizes), sizes, pool[2 * i:2 * i + 2]

    def draw(frames, times):
        draws.append((frames, times, len(guard.calls)))
        return nb("baba" if eligible else "abab")

    def load(path, *, offer_gate):
        assert offer_gate is False and path.name == "kt-semg-lda.guard.json"
        return guard

    monkeypatch.setattr(cpu.dropin, "load", load)
    monkeypatch.setattr(cpu.model, "load_model", lambda p: object())
    monkeypatch.setattr(cpu.ngram.CharNgramLM, "load", lambda p: fixtures["LM"])
    monkeypatch.setattr(cpu, "collect", collect)
    monkeypatch.setattr(cpu.runner, "nbest_of_frames", draw)
    cpu.main(["--run"])
    assert tuple(seen) == RUNS
    text = target.read_text(encoding="utf-8")
    report = json.loads(text)
    assert "abab" not in text and "baba" not in text
    assert report["passed"] is eligible and ("after" in report) is eligible
    order = np.random.default_rng(0).permutation(173)
    phases = [(3305, [lengths[i] for i in order[:108]], 0)]
    if eligible:
        phases.append((0, lengths, 516))
    for seed, sizes, calls in phases:
        rng = np.random.default_rng(seed)
        for length in sizes:
            frames, times, at = draws.pop(0)
            k = max(1, length)
            assert at == calls
            np.testing.assert_array_equal(frames, pool[rng.integers(0, 12, size=k)])
            np.testing.assert_array_equal(times, np.arange(k) * .25)
    assert not draws
    with pytest.raises(ValueError, match="new private report"):
        cpu.main(["--run"])
    assert target.read_text(encoding="utf-8") == text
