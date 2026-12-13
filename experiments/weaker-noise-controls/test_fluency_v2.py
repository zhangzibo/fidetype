"""Generated cache and backend fixtures. No model or historical inputs are opened."""

from contextlib import closing
import hashlib
import json
import sqlite3

import pytest

import fluency_v2 as fv
from fidetype.lm import llm
from test_pipeline_v2 import Guard, cards_v2, generated, pipeline


@pytest.fixture
def backend(tmp_path, monkeypatch):
    path = tmp_path / "generated.gguf"
    path.write_bytes(b"synthetic loader fixture")
    monkeypatch.setattr(fv, "MODEL_SHA256", hashlib.sha256(path.read_bytes()).hexdigest())
    loads, batches = [], []

    class FakeCPU:
        def __init__(self, filename, **settings):
            loads.append((filename, settings))

        def score(self, texts):
            batches.append(list(texts))
            return [-float(len(t)) for t in texts]

    monkeypatch.setattr(llm, "LlamaCppLLM", FakeCPU)
    return path, loads, batches


def database(path, entries):
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE scores (k TEXT PRIMARY KEY, v TEXT)")
        db.executemany("INSERT INTO scores VALUES (?, ?)", [(k, json.dumps(v)) for k, v in entries.items()])
        db.commit()
    return path


def test_frozen_precedence_and_lazy_cpu(tmp_path, backend):
    path, loads, batches = backend
    sources = [database(tmp_path / name, values) for name, values in (
        ("p5 #.sqlite", {"hit": -1, "zero": 0}), ("p6.sqlite", {"hit": -2}),
        ("previous.sqlite", {"hit": -3, "prior": -4}))]
    before = [p.read_bytes() for p in sources]
    scorer = fv.FrozenFluency.from_databases(*sources[:2], previous=sources[2], model_path=path)
    assert scorer.score(iter(["zero", "hit", "prior"])) == [0, -2, -4]
    assert scorer.table.get("hit") == -3
    assert not loads
    assert scorer.score(["cc", "a", "cc", "hit"]) == [-2, -1, -2, -2]
    assert scorer.table.get("a") == -1
    assert scorer.table.get("z z") == -3
    assert scorer.score(["z z"]) == [-3]
    assert batches == [["a", "cc"], ["z z"]]
    assert loads == [(str(path), dict(n_threads=3, n_ctx=1024, seed=0, n_gpu_layers=0, max_tokens=48))]
    assert [p.read_bytes() for p in sources] == before
    assert set(tmp_path.iterdir()) == {*sources, path}


def test_pin_checked_before_backend(backend):
    path, loads, batches = backend
    path.write_bytes(b"changed")
    scorer = fv.FrozenFluency({"cached": 0}, model_path=path)
    assert scorer.score(["cached"]) == [0]
    with pytest.raises(ValueError, match="pinned CPU") as err:
        scorer.table.get("private generated miss")
    assert "private" not in str(err.value)
    assert not loads and not batches


def test_production_pin_rejects_generated_file(tmp_path, monkeypatch):
    # LLM_SHA in the historical runner at 01ff0ff.
    assert fv.MODEL_SHA256 == "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"
    path = tmp_path / "fixture"
    path.write_bytes(b"generated")
    monkeypatch.setattr(fv, "_load_cpu", lambda p: pytest.fail("backend loaded before digest check"))
    with pytest.raises(ValueError, match="pinned CPU"):
        fv.FrozenFluency({}, model_path=path).score(["miss"])


@pytest.mark.parametrize("values", [[1], [1, 2, 3], [0, False], [1, float("nan")], [1, float("inf")]])
def test_bad_batch_is_atomic(backend, monkeypatch, values):
    path, _, _ = backend
    monkeypatch.setattr(llm.LlamaCppLLM, "score", lambda self, texts: values)
    scorer = fv.FrozenFluency({}, model_path=path)
    with pytest.raises(ValueError, match="pinned CPU"):
        scorer.score(["left", "right"])
    assert list(scorer.table) == []


def test_missing_database_is_never_created(tmp_path):
    path = tmp_path / "absent.db"
    with pytest.raises(ValueError, match="frozen score database"):
        fv.FrozenFluency.from_databases(path, path, model_path=None)
    assert not path.exists()


def test_hardlink_cannot_hide_committed_wal_update(tmp_path):
    source = database(tmp_path / "source.sqlite", {"fixture": -8})
    alias = tmp_path / "other.sqlite"
    alias.hardlink_to(source)
    with closing(sqlite3.connect(source)) as writer:
        assert writer.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
        writer.execute("PRAGMA wal_autocheckpoint=0")
        writer.execute("UPDATE scores SET v = ? WHERE k = ?", ("-2", "fixture"))
        writer.commit()
        assert writer.execute("SELECT v FROM scores").fetchone() == ("-2",)
        assert (tmp_path / "source.sqlite-wal").stat().st_size > 0
        assert not (tmp_path / "other.sqlite-wal").exists()
        for name in (source, alias):
            with pytest.raises(ValueError, match="frozen score database"):
                fv.FrozenFluency.from_databases(name, name, model_path=None)

    # Closing the last connection checkpoints the update. Either name is still
    # ambiguous until the other hard link is removed.
    with pytest.raises(ValueError, match="frozen score database"):
        fv.FrozenFluency.from_databases(alias, alias, model_path=None)
    alias.unlink()
    restored = fv.FrozenFluency.from_databases(source, source, model_path=None)
    assert restored.score(["fixture"]) == [-2]


def test_guard_and_pipeline_share_private_lookup(generated, backend):
    args, _ = generated
    path, loads, batches = backend
    scorer = fv.FrozenFluency({"frozen": 0}, model_path=path)

    class MildCommit(Guard):
        def decide(self, matrix, *, utterance_id):
            decision = super().decide(matrix, utterance_id=utterance_id)
            if self.calls == 2:
                assert scorer.score(["frozen", "guard"]) == [0, -5]
                return {"action": "commit", "text": "  private   fixture "}
            return decision

    system = cards_v2.BASE_SYSTEMS[0]
    args.update(guards={system: MildCommit()}, llm_scores=scorer.table)
    result = pipeline.run_pipeline(**args)
    assert set(result["systems"]) == {system}
    cards = result["systems"][system]["cards"]
    assert [cards[m]["tracks"]["noise_mix_5"]["fluent_unsupported"] for m in cards_v2.MODES] == [0, 1]
    assert len(loads) == 1 and batches == [["guard"], ["private fixture"]]
    assert "private fixture" not in json.dumps(result)
