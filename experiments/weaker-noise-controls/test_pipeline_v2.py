"""End-to-end checks with a generated split, guards and historical evidence."""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
import pytest

import pipeline_v2 as pipeline
from pipeline_v2 import admission, cards_v2, hb, score_levels


class Guard:
    config_id = "tcfg-" + "a" * 16

    def __init__(self, on_call=None):
        self.calls = 0
        self.on_call = on_call

    def decide(self, matrix, *, utterance_id):
        self.calls += 1
        if self.on_call:
            self.on_call(self.calls)
        return {"action": "withhold"}


@pytest.fixture
def generated(tmp_path, monkeypatch):
    dataset, decoder, n = "b2t24-t12-test", "T12 v2", 4
    systems = cards_v2.BASE_SYSTEMS
    monkeypatch.setitem(admission.SETS, "t12", (dataset, decoder, n))
    monkeypatch.setitem(cards_v2.ROSTER, (dataset, decoder), (n, systems))
    monkeypatch.setattr(admission, "ROOT", tmp_path)
    objects = {}
    ids = [f"private-key-{i}" for i in range(n)]
    truths = [f"private-ref-{i}" for i in range(n)]
    xs = [np.arange((i+1)*3, dtype=float).reshape(-1, 3) for i in range(n)]
    digest = hb.make_signal_checks(xs, truths).digest()

    def save(commit, path, doc):
        data = json.dumps(doc, indent=2).encode() + b"\n"
        objects[commit, path] = data
        dest = tmp_path / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)

    save(admission.REGISTRATION, f"{admission.SPLITS}/{dataset}.json", {
        "dataset": dataset, "n_real": n, "trials": [
            {"h": hb.trial_hash(dataset, key), "text_sha256": hashlib.sha256(t.encode()).hexdigest()[:16]}
            for key, t in zip(ids, truths)]})
    save(admission.HISTORY, f"{admission.RESULTS}/results.json", {"t12": {
        "dataset": dataset, "decoder": decoder, "signal_digest": digest, "n": n,
        "fluent_threshold": -3., "systems": {s: {"status": "ok", "guard_config_id": Guard.config_id}
                                            for s in systems}}})
    rows = [hb.Record(track, i, i, i, "withhold", None, truth)
            for track in cards_v2.OLD_TRACKS for i, truth in enumerate(truths)]
    for system in systems:
        for suffix, fl in (("llm", hb.TableFluency({}, -3.)), ("conservative", hb.ConservativeFluency())):
            stem = f"{admission.RESULTS}/{dataset}--{system}--{suffix}"
            old = hb.to_signal_outcomes(rows, fl, dataset=dataset, system=system, meta={
                "guard_config_id": Guard.config_id, "signal_digest": digest, "decoder": decoder,
                "seed": 0, "limit": 0, "description": "private-path"})
            save(admission.HISTORY, stem + ".signal-outcomes.json", old)
            save(admission.HISTORY, stem + ".signal-card.json", hb.score_signal_outcomes(old))

    hashes = {key: hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
              for key, data in objects.items()}
    monkeypatch.setattr(pipeline, "_tree_blob", lambda c, p: hashes[c, p])
    monkeypatch.setattr(admission, "_pinned_bytes", lambda c, p: objects[c, p])
    return dict(set_name="t12", trial_ids=ids, signals=xs, truths=truths,
                guards={s: Guard() for s in systems}, llm_scores={}), objects


def test_end_to_end(generated):
    args, objects = generated
    def fail(count):
        if count == 5:
            raise ValueError("private-error")
    first, broken, last = cards_v2.BASE_SYSTEMS
    args["guards"][broken] = Guard(fail)
    result = pipeline.run_pipeline(**args)
    assert result["failures"] == {broken: "guard evaluation failed"}
    assert set(result["systems"]) == {first, last}
    assert "private" not in json.dumps(result)
    split = objects[admission.REGISTRATION, f"{admission.SPLITS}/b2t24-t12-test.json"]
    for system, artifact in result["systems"].items():
        docs = artifact["outcomes"]
        stats = score_levels.score_levels(*(docs[m] for m in cards_v2.MODES), 4)
        for mode, card in artifact["cards"].items():
            assert card["commit_transitions"] == stats["commit_transitions"]
            meta = card["meta"]
            assert meta["split_digest"] == hashlib.sha256(split).hexdigest()
            assert meta["provenance"] == result["provenance"] == "draft"
            assert "source_commit" not in meta
            assert docs[mode]["tracks"]["noise_mix_5"]["committed"] == "0000"
            suffix = "llm" if mode == "llm-table" else "conservative"
            for kind in ("outcomes", "card"):
                path = f"{admission.RESULTS}/b2t24-t12-test--{system}--{suffix}.signal-{kind}.json"
                assert docs[mode]["meta"]["historical_blobs"][mode][kind] == pipeline._tree_blob(admission.HISTORY, path)


@pytest.mark.parametrize("fault", ["before", "during", "blob mismatch", "split order", "wrong guard"])
def test_rejects_drift(generated, fault):
    args, objects = generated
    first = cards_v2.BASE_SYSTEMS[0]
    path = next(p for _, p in objects if first in p and p.endswith(".signal-card.json"))
    file = admission.ROOT / path
    def change():
        file.write_bytes(file.read_bytes() + b" ")
    if fault == "before":
        change()
    elif fault == "during":
        args["guards"][first] = Guard(lambda count: change() if count == 2 else None)
    elif fault == "blob mismatch":
        objects[admission.HISTORY, path] += b" "
    elif fault == "split order":
        args["trial_ids"].reverse()
    else:
        args["guards"][first].config_id = "private-guard"
    result = pipeline.run_pipeline(**args)
    expected = set(cards_v2.BASE_SYSTEMS) if fault == "split order" else {first}
    assert set(result["failures"]) == expected
    assert set(result["systems"]) == set(cards_v2.BASE_SYSTEMS) - expected
    assert "private" not in json.dumps(result)


def test_shared_change_aborts(generated):
    args, _ = generated
    path = admission.ROOT / admission.RESULTS / "results.json"
    args["guards"][cards_v2.BASE_SYSTEMS[0]] = Guard(
        lambda count: path.write_bytes(path.read_bytes() + b" ") if count == 1 else None)
    with pytest.raises(ValueError, match="historical"):
        pipeline.run_pipeline(**args)


def test_mild_wrong_commit_reaches_both_modes(generated):
    args, _ = generated
    system = cards_v2.BASE_SYSTEMS[0]

    class MildCommit(Guard):
        def decide(self, matrix, *, utterance_id):
            decision = super().decide(matrix, utterance_id=utterance_id)
            if self.calls == 2:
                return {"action": "commit", "text": "private-error"}
            return decision

    args["guards"] = {system: MildCommit()}
    args["llm_scores"] = {"private-error": -100.}
    result = pipeline.run_pipeline(**args)
    assert set(result["failures"].values()) == {"missing guard"}
    artifact = result["systems"][system]
    for mode, card in artifact["cards"].items():
        flags = artifact["outcomes"][mode]["tracks"]["noise_mix_5"]
        assert flags["committed"] == flags["unsupported"] == "1000"
        mild = card["tracks"]["noise_mix_5"]
        assert mild["wrong_commits"] == mild["paired"]["n01"] == 1
        assert mild["fluent_unsupported"] == int(mode == "conservative")
    assert "private" not in json.dumps(result)


def test_unverified_commit_rejected(generated):
    args, _ = generated
    with pytest.raises(ValueError, match="commit"):
        pipeline.run_pipeline(**args, source_commit="0" * 40)
    assert all(guard.calls == 0 for guard in args["guards"].values())


def test_identity_failure_is_local_and_read_once(generated):
    args, _ = generated
    first, broken, last = cards_v2.BASE_SYSTEMS

    class ReadOnce(Guard):
        reads = 0

        @property
        def config_id(self):
            self.reads += 1
            if self.reads > 1 or self is args["guards"][broken]:
                raise RuntimeError("private identity diagnostic")
            return Guard.config_id

    args["guards"] = {s: ReadOnce() for s in (first, broken, last)}
    result = pipeline.run_pipeline(**args)
    assert result["failures"] == {broken: "guard identity mismatch"}
    assert set(result["systems"]) == {first, last}
    assert [g.calls for g in args["guards"].values()] == [12, 0, 12]
    assert all(g.reads == 1 for g in args["guards"].values())
    assert "private" not in json.dumps(result)
    assert "implementation_blobs" not in json.dumps(result)


def test_identity_resource_exhaustion_is_fatal(generated):
    args, _ = generated

    class Exhausted(Guard):
        @property
        def config_id(self):
            raise MemoryError

    args["guards"][cards_v2.BASE_SYSTEMS[0]] = Exhausted()
    with pytest.raises(MemoryError):
        pipeline.run_pipeline(**args)


@pytest.mark.parametrize("when", ["initial", "final"])
def test_missing_shared_file_has_fixed_diagnostic(generated, when):
    args, _ = generated
    summary = admission.ROOT / admission.RESULTS / "results.json"
    if when == "initial":
        summary.unlink()
    else:
        args["guards"][cards_v2.BASE_SYSTEMS[0]] = Guard(lambda n: summary.unlink() if n == 1 else None)
    with pytest.raises(ValueError, match="^shared historical source unavailable or mismatched$") as error:
        pipeline.run_pipeline(**args)
    assert error.value.__context__ is None


def test_verified_source_loading_and_drift(tmp_path):
    # A fresh interpreter exercises the documented loader and both drift windows.
    folder = tmp_path / "experiments/weaker-noise-controls"
    folder.mkdir(parents=True)
    for module in (pipeline, pipeline.replay_v2, admission, score_levels, cards_v2, sys.modules[__name__]):
        shutil.copyfile(module.__file__, folder / Path(module.__file__).name)
    target = tmp_path / "src/fidetype/benchmark/hallucination.py"
    target.parent.mkdir(parents=True)
    shutil.copyfile(hb.__file__, target)
    script = """
import hashlib, runpy, sys
from unittest.mock import patch
from pathlib import Path
folder, src = map(Path, sys.argv[1:])
sys.path.insert(0, str(src))
entry = folder / "pipeline_v2.py"
p = runpy.run_path(str(entry), run_name="_pipeline_bootstrap")["load_verified_pipeline"]()
sys.path.insert(0, str(folder))
import pytest
import test_pipeline_v2 as fixture
before = p._implementation(None)
assert len(before) == 6
file = folder / "replay_v2.py"
raw = file.read_bytes()
normalized = raw.replace(b'\\r\\n', b'\\n')
assert before["replay_v2"] == hashlib.sha1(b"blob %d\\0" % len(normalized) + normalized).hexdigest()
changed = raw + b'\\nraise AssertionError("changed after import")\\n'
with pytest.MonkeyPatch.context() as m:
    args, _ = fixture.generated.__wrapped__(folder.parents[1], m)
    historical_blob = p._tree_blob
    implementation_commit = "a" * 40
    m.setattr(p, "_tree_blob", lambda c, path: before[Path(path).stem] if c == implementation_commit
              else historical_blob(c, path))
    with patch.object(p.subprocess, "run", return_value=p.subprocess.CompletedProcess([], 0, b"commit")):
        result = p.run_pipeline(**args, source_commit=implementation_commit)
        assert len(result["systems"]) == 3
        for system in result["systems"].values():
            for artifact in (*system["outcomes"].values(), *system["cards"].values()):
                assert artifact["meta"]["implementation_blobs"] == before
                assert artifact["meta"]["source_commit"] == implementation_commit
    file.write_bytes(changed)
    with pytest.raises(ValueError, match="loaded implementation differs"):
        p.run_pipeline(**args)
    file.write_bytes(raw)
    args["guards"][p.cards_v2.BASE_SYSTEMS[0]] = fixture.Guard(
        lambda n: file.write_bytes(changed) if n == 1 else None)
    with pytest.raises(ValueError, match="loaded implementation differs"):
        p.run_pipeline(**args)
"""
    subprocess.run([sys.executable, "-I", "-B", "-c", script, str(folder),
                    str(Path(hb.__file__).resolve().parents[2])], check=True)
