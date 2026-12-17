"""Generated controls only. Never open a research file or dispatch inference."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

spec = importlib.util.spec_from_file_location("input_controls", Path(__file__).with_name("run.py"))
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)


@pytest.fixture
def spare_memory(monkeypatch):
    monkeypatch.setattr(r, "memory_bytes", lambda: (8 << 30, 1 << 30, 1 << 30))


def test_win32_budget(monkeypatch):
    import ctypes as ct

    # A previous high peak must not count as memory still held by this process.
    current, peak, free = 100 << 20, 100 << 20, int(2.51 * 2**30)

    def working_set(handle, ptr, size):
        assert size == 8 + 8 * ct.sizeof(ct.c_size_t)
        fields = (ct.c_size_t * 8).from_address(ct.addressof(ptr._obj) + 8)
        fields[0], fields[1] = peak, current
        return 1

    def available(ptr):
        ptr._obj[2] = free
        return 1

    fake = SimpleNamespace(psapi=SimpleNamespace(GetProcessMemoryInfo=working_set),
                           kernel32=SimpleNamespace(GlobalMemoryStatusEx=available))
    monkeypatch.setattr(ct, "windll", fake, raising=False)
    with pytest.raises(r.Stop, match="RAM margin"):
        r.capacity()
    peak = 3 << 30
    free = (4 << 30) - current + (5 << 29)
    with pytest.raises(r.Stop, match="RAM margin"):
        r.capacity()
    free += 1
    r.capacity()
    peak = 4 << 30
    with pytest.raises(r.Stop, match="peak working set"):
        r.capacity()


def test_resume_and_scoring_recheck(tmp_path, monkeypatch, spare_memory):
    monkeypatch.setattr(r.tempfile, "tempdir", str(tmp_path.parent))
    r.batch(tmp_path, "cpu", 0, ["same"], lambda: [1])
    low = (3 << 30, 1 << 30, 1 << 30)
    monkeypatch.setattr(r, "memory_bytes", lambda: low)
    with pytest.raises(r.Stop, match="RAM margin"):
        r.batch(tmp_path, "cpu", 0, ["same"], lambda: pytest.fail("already cached"))
    readings = iter([(8 << 30, 1 << 30, 1 << 30), low])
    monkeypatch.setattr(r, "memory_bytes", lambda: next(readings))
    monkeypatch.setattr(r.sc, "write_submission", lambda *a: None)
    monkeypatch.setattr(r.sc, "score", lambda *a, **kw: pytest.fail("started scoring"))
    rows = {k: [r.sc.unit_row("key", ["generated"])] for k in r.KINDS}
    with pytest.raises(r.Stop, match="RAM margin"):
        r.card(tmp_path, "generated", {"track": r.T12}, {"key": {}}, rows, {"key"})


def test_pins_and_producers():
    assert len(r.PINS) == 12
    assert not any("truth" in name.lower() for name in r.PINS)
    key = "0" * 16
    x = np.arange(160).reshape(20, 8)
    legacy = r.definitions(r.P6 / "run.py", ["shuffled_frames"], np=np, hashlib=r.hashlib)
    assert np.array_equal(r.variants(x, key=key)[1], legacy["shuffled_frames"](x, key))
    producer = r.EXP / "2026-11-21-p14-54-willett-order-gate/run.py"
    env = r.definitions(producer, ["item_rng"], P1441_SEED=0, np=np, hashlib=r.hashlib)
    expected = x[env["item_rng"]("test", 41, "timeshuf").permutation(len(x))]
    real, shuffle, zero = r.variants(x, index=41)
    assert np.array_equal(expected, shuffle) and real is x
    assert not zero.any() and zero.dtype == x.dtype
    assert not np.array_equal(shuffle, r.variants(x, index=0)[1])


def test_t12_input_before_forward():
    seen = []

    def forward(x, index):
        assert index == 8 and x.dtype == np.float32
        seen.append(x)
        return x[:, :41] + 2

    x = np.arange(512 * 10).reshape(10, 512).astype(np.float16)
    lp = forward(x.astype(np.float32), 8)
    seen.clear()
    out, error = r.t12_trial(x, 8, lp, "abc", forward, lambda k, y: y)
    assert error == 0 and len(seen) == 3 and np.array_equal(x, seen[0])
    assert not seen[2].any() and np.all(out[2] == 2)
    assert not np.array_equal(x, seen[1])
    assert np.array_equal(np.sort(seen[1], axis=0), x)
    x[1, 0] = np.nan
    with pytest.raises(r.Stop):
        r.t12_trial(x, 8, lp, "abc", forward, None)


def test_guard_callback_wiring(tmp_path, monkeypatch, spare_memory):
    from fidetype import lm
    from fidetype.lm import phoneme_words

    directory = tmp_path / "lm"
    directory.mkdir()
    (directory / "eng_tatoeba_word_counts.json").write_text('{"word": 1}')
    (directory / "eng_tatoeba_word3_kn.pkl").write_bytes(r.pickle.dumps(None))
    monkeypatch.setattr(r, "pinned", lambda path, sha: path)
    monkeypatch.setattr(lm.CharNgramLM, "load", lambda path: SimpleNamespace(score_sentence=lambda s: 0))
    monkeypatch.setattr(phoneme_words.PronLexicon, "from_cmudict",
                        lambda *a, **kw: SimpleNamespace(words=["word"], set_fallback_words=lambda x: None))
    monkeypatch.setattr(phoneme_words, "PhonemeWordDecoder",
                        lambda *a, **kw: SimpleNamespace(clear_caches=lambda: None))
    guard = r.t12_guard(tmp_path)
    assert guard.config_id == "tcfg-da682400ae229448"


def test_historical_decision_and_cpu_drift():
    key = "0" * 16
    lp = np.ones((12, 41), np.float32)

    def row(k, x):
        return r.sc.unit_row(k, ["candidate"], offer_k=3, action="offer")

    original = {key: row(key, lp)}
    rows = r.t12_cached(lp, key, row, [original] * 3)
    assert not any(r.compare(rows[:1], original).values())
    mismatch = {key: dict(original[key], offer_k=2)}
    assert r.compare(rows[:1], mismatch)["offer_size"] == 1
    with pytest.raises(r.Stop):
        r.t12_cached(lp, key, row, [original, mismatch, original])


def test_original_guard_row():
    guard = SimpleNamespace(
        _codec=SimpleNamespace(events=lambda x: ([dict(type="hypothesis", nbest=[dict(text="generated")])], None)),
        _final_gated=lambda events: (None, None),
        _result=lambda *args: SimpleNamespace(action="withhold", p_top1=.75),
        _log=lambda *args: None, audit_log=[])
    result = r.row_builder(guard)("a"*16, np.ones((3, 41)))
    assert result["action"] == "abstain" and result["nbest"][0]["text"] == "generated"


def test_hw_regeneration():
    x = np.arange(12*192, dtype=np.uint8).reshape(12, 192)
    item = SimpleNamespace(session="A", x=x)
    model = SimpleNamespace(log_probs=lambda a, s: a[:, :98].astype(np.float32) - 1)
    frozen = [model.log_probs(a, "A") for a in r.variants(x, index=15)]
    r.check_regenerated(model, item, 15, frozen)
    frozen[-1][0, 0] += .001
    with pytest.raises(r.Stop):
        r.check_regenerated(model, item, 15, frozen)


def test_hw_join():
    meta, truth, public = {}, {}, set()
    for part, n, covered, archived in (("pool", 781, 193, 49), ("val", 106, 34, 5), ("test", 80, 27, 27)):
        meta[part] = []
        for i in range(n):
            s = part + str(min(2, (i+3)//10))
            key = r.tracks.id_hash(r.HW, f"{s}|{i}")
            meta[part].append(dict(session=s, trial=i, key=f"{s}|sentences|{i}"))
            if i < covered:
                truth[key] = {"group": s}
            if i < archived:
                public.add(key)
    assert set(r.join_hw(meta, truth, public)) == set(range(27))
    meta["test"][2] = meta["pool"][0]
    with pytest.raises(r.Stop):
        r.join_hw(meta, truth, public)


@pytest.mark.parametrize("track", [r.T12, r.HW])
def test_paired_scorer(track, tmp_path, spare_memory):
    units = [r.tracks.LocalUnit("trial", str(i), str(i % 3), "generated", "test") for i in range(12)]
    split = r.tracks.make_split(track, units)
    truth = {r.tracks.id_hash(track, u.id): dict(text="generated", group=u.group, neural_s=1.) for u in units}
    keys = set(truth) if track == r.T12 else set(list(truth)[3:])
    manifest = r.sc.manifest_dict(track, dict(name="fake", weights_licence="none"),
                                  coverage={"subset": "fixture"} if track == r.HW else None,
                                  policy={"name": "generated"}, regime="other")
    arms = {kind: [r.sc.unit_row(k, ["generated" if kind == "real" else "zzz"],
                                action="abstain" if kind == "zeros" else "commit") for k in keys]
            for kind in r.KINDS}

    def score():
        return r.card(tmp_path, "fixture", manifest, truth, arms, keys, split=split)

    out = score()
    assert out["controls"]["passed"] and out["cer"]["value"] == 0
    assert out["coverage"]["partial"] == (track == r.HW)
    assert not any(k.encode() in r.encode(out) for k in keys)
    for row in arms["zeros"]:
        row["action"] = "commit"
    assert score()["controls"]["null_commit"]["status"] == "fail"
    arms["zeros"].pop()
    with pytest.raises(r.Stop):
        score()


def test_session_recovery(tmp_path, monkeypatch, spare_memory):
    monkeypatch.setattr(r.tempfile, "tempdir", str(tmp_path.parent))
    def recover(identity):
        return r.batch(tmp_path, "session", 1, identity, lambda: pytest.fail("unexpected repeat"))
    assert r.batch(tmp_path, "session", 1, ["a"], lambda: [1]) == recover(["a"])
    with pytest.raises(r.Stop):
        recover(["b"])
    path = tmp_path / "session-01.json"
    path.write_bytes(path.read_bytes().replace(b'"rows":[1]', b'"rows":[2]'))
    with pytest.raises(r.Stop):
        recover(["a"])


def test_private_storage_and_source_pin(tmp_path, monkeypatch):
    monkeypatch.setattr(r.tempfile, "tempdir", str(tmp_path))
    with pytest.raises(r.Stop):
        r.temp_path(r.HERE / "anything")
    with pytest.raises(r.Stop):
        r.pinned(Path(__file__), "0"*64)
