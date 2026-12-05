"""Synthetic T12 entry-path and publication tests. All inputs and outputs live under tmp_path."""

import copy
import hashlib
import json
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import t12_replay as t12  # noqa: E402


def forbidden(*args, **kwargs):
    pytest.fail("reached a loader or replay stage after a terminal decision")


@pytest.fixture
def inputs(tmp_path, monkeypatch):
    data = tmp_path / "inputs"
    data.mkdir()
    texts = {s: {"val": ["synthetic"], "pool": ["synthetic"]} for s in ("a", "b")}
    (data / "texts.json").write_text(json.dumps(texts), encoding="utf-8")
    (data / "logprobs-meta.json").write_text(json.dumps({"parts": ["val", "pool"], "config": {"stride": 4}}))
    arrays = {f"{s}|{p}|0": np.zeros((2, 41), dtype=np.float32) for s in texts for p in texts[s]}
    np.savez(data / "logprobs.npz", **arrays)
    cfg = copy.deepcopy(t12.CFG)
    guard_hashes = {}
    for name in ("start_guard.json", "guard.json", "sentence_guard.json", "final.pt"):
        path = data / name
        blob = b"hash only, not a checkpoint" if name == "final.pt" else b"{}"
        path.write_bytes(blob)
        guard_hashes[str(path)] = hashlib.sha256(blob).hexdigest()
    cfg["frozen"] = {"guard_dir": str(data), "start_guard": "start_guard.json", "sha256": guard_hashes}
    cfg["t12"].update(derived=str(data), n_sessions=2, sessions_used=[2, 2],
                      counts_small={"sessions": [1, 1], "val": 1, "pool": 1},
                      counts_large={"val": 1, "pool": 1}, block_val=1, block_pool=0, phase_c_pool=1)
    cfg["t12"]["sha256"] = {n: hashlib.sha256((data / n).read_bytes()).hexdigest()
                            for n in ("logprobs.npz", "texts.json")}
    cfg["t12_out"] = str(tmp_path / "p15-cg2-t12")
    monkeypatch.setattr(t12, "CFG", cfg)
    monkeypatch.setattr(t12, "frozen_gate", lambda: (0, "frozen"))
    monkeypatch.setattr(t12.cg2, "code_committed", lambda files: (True, "synthetic"))
    monkeypatch.setattr(t12.cg2, "RESULTS", tmp_path / "results")
    monkeypatch.setattr(t12.cg2, "DERIVED", tmp_path)
    monkeypatch.setattr(t12, "word_route_and_vocab", forbidden)
    monkeypatch.setattr(t12.cg2.ft, "load", forbidden)
    monkeypatch.setattr(t12, "replay_seed", forbidden)
    return data, arrays


@pytest.mark.parametrize("fault", ["digest", "missing_guard", "missing_npz", "texts", "metadata", "stride",
                                   "archive", "unused_shape", "unused_nan", "extra_stream", "object_array"])
def test_main_emits_terminal_input_fault(inputs, monkeypatch, fault):
    data, arrays = inputs
    hashes = t12.CFG["t12"]["sha256"]
    if fault in ("digest", "missing_guard", "missing_npz"):
        if fault == "digest":
            (data / "texts.json").write_bytes(b"invalid and different")
        else:
            (data / ("start_guard.json" if fault == "missing_guard" else "logprobs.npz")).unlink()
        read_json = t12.E.read_json

        def checked_read(path):
            if path.name in ("texts.json", "logprobs-meta.json"):
                forbidden()
            return read_json(path)

        monkeypatch.setattr(t12.E, "read_json", checked_read)
        monkeypatch.setattr(np, "load", forbidden)
    elif fault == "texts":
        (data / "texts.json").write_bytes(b"{")
        hashes["texts.json"] = hashlib.sha256(b"{").hexdigest()
    elif fault == "metadata":
        (data / "logprobs-meta.json").unlink()
    elif fault == "stride":
        (data / "logprobs-meta.json").write_text('{"config":{"stride":4.5},"parts":["val","pool"]}')
    else:
        archive = data / "logprobs.npz"
        if fault == "archive":
            archive.write_bytes(b"bad archive")
        else:
            if fault == "unused_shape":
                arrays["a|val|0"] = np.zeros((1, 40))
            elif fault == "unused_nan":
                arrays["a|pool|0"][0, 1] = np.nan
            elif fault == "object_array":
                arrays["a|val|0"] = np.array([None], dtype=object)
            else:
                arrays["extra"] = np.zeros((1, 41))
            np.savez(archive, **arrays)
        hashes["logprobs.npz"] = hashlib.sha256(archive.read_bytes()).hexdigest()

    assert t12.main([]) == t12.FAULT
    private = Path(t12.CFG["t12_out"]) / "t12.json"
    public = t12.cg2.RESULTS / "t12.json"
    assert private.read_bytes() == public.read_bytes()
    res = json.loads(public.read_bytes())
    assert res["label"]["label"] == "T-X" and res["why"]
    assert not list(private.parent.glob("items-*"))
    monkeypatch.setattr(t12, "replay_files", forbidden)
    assert t12.main([]) == t12.FAULT


def test_loaded_run_checks_digest_before_stream_access(inputs):
    res = t12.run(None, {}, None, None, None, None, t12.CFG, {"input": {"ok": False}})
    assert res["label"]["label"] == "T-X"


@pytest.mark.parametrize("damaged", ["start_guard.json", "guard.json", "sentence_guard.json", "final.pt"])
def test_each_section_3a_digest_is_terminal_before_parsing(inputs, monkeypatch, damaged):
    data, _ = inputs
    (data / damaged).write_bytes(b"damaged")
    monkeypatch.setattr(np, "load", forbidden)
    monkeypatch.setattr(t12.cg2.torch, "load", forbidden)
    assert t12.main([]) == t12.FAULT
    res = json.loads((t12.cg2.RESULTS / "t12.json").read_bytes())
    assert res["label"]["label"] == "T-X"
    assert set(res["hashes"]) == set(t12.CFG["frozen"]["sha256"]) | {"t12/logprobs.npz", "t12/texts.json"}
    assert [k for k, entry in res["hashes"].items() if not entry["ok"]] == [str(data / damaged)]


def test_both_routes_use_the_hashed_bytes_when_source_paths_change(inputs, monkeypatch):
    import fidetype.pretrained as ftp

    data, arrays = inputs
    guard = data / "start_guard.json"
    hash_checks = t12.hash_checks

    def replace_sources(cfg, derived, snapshots):
        hashes = hash_checks(cfg, derived, snapshots)
        assert all(entry["ok"] for entry in hashes.values())
        assert data / "final.pt" not in snapshots
        guard.write_bytes(b"changed guard")
        (data / "texts.json").write_bytes(b"changed truth")
        np.savez(data / "logprobs.npz", **{k: value + 9 for k, value in arrays.items()})
        return hashes

    loaded = []

    def load_guard(path, **kwargs):
        assert path != guard and path.read_bytes() == b"{}"
        loaded.append(path)
        return object()

    def seed(streams, texts, lay, guard, tap, cfg, seed, user):
        assert texts["b|pool|0"] == "synthetic"
        np.testing.assert_array_equal(streams("b|pool|0"), arrays["b|pool|0"])
        return {"code_ok": True, "commits": 0, "sessions": [], "_records": []}

    def shadow_prefix(guard, tap, lp, k):
        np.testing.assert_array_equal(lp, arrays["b|val|0"])
        return {"top1": "", "risk": 1.0, "score": 0.0, "mono": np.array([]), "words": []}

    monkeypatch.setattr(t12, "hash_checks", replace_sources)
    monkeypatch.setattr(t12.cg2.torch, "load", forbidden)
    monkeypatch.setattr(t12, "word_route_and_vocab", lambda: (object(), {"synthetic"}))
    monkeypatch.setattr(t12.cg2.ft, "load", load_guard)
    monkeypatch.setattr(t12, "replay_seed", seed)
    monkeypatch.setattr(t12.cg2, "prefix_out", shadow_prefix)
    monkeypatch.setattr(ftp, "load", lambda name: SimpleNamespace(guard=lambda: SimpleNamespace(_user_decode=object())))
    assert t12.main(["--no-null"]) == t12.OK
    assert len(loaded) == 2 and loaded[0] == loaded[1] and not loaded[0].exists()
    diag, = Path(t12.CFG["t12_out"]).glob("diagnostics/*/t12.json")
    res = json.loads(diag.read_bytes())
    assert res["label"]["label"] == "T-V" and res["shadow_t12_v2_route"]["run"]


@pytest.mark.parametrize("stage", ["guard", "seed"])
def test_main_records_registered_fault_after_valid_inputs(inputs, monkeypatch, stage):
    monkeypatch.setattr(t12, "word_route_and_vocab", lambda: (object(), set()))
    monkeypatch.setattr(t12, "null_substitute", forbidden)
    monkeypatch.setattr(t12, "shadow_route", forbidden)
    if stage == "guard":
        def bad_guard(*args, **kwargs):
            raise ValueError("synthetic private text")

        monkeypatch.setattr(t12.cg2.ft, "load", bad_guard)
    else:
        monkeypatch.setattr(t12.cg2.ft, "load", lambda *args, **kwargs: object())
        monkeypatch.setattr(t12, "replay_seed", lambda *args: {"code_ok": False, "_records": []})
    assert t12.main([]) == t12.FAULT
    public = (t12.cg2.RESULTS / "t12.json").read_bytes()
    assert json.loads(public)["label"]["label"] == "T-X" and b"synthetic private text" not in public


def synthetic_result(cfg, null, shadow, snapshot_dir):
    return {"label": {"label": "T-V"}, "null_substitute": null, "shadow_t12_v2_route": shadow,
            "_records": {2: [{"truth": "synthetic private text"}], 3: [{"truth": "synthetic private text"}]}}


@pytest.mark.parametrize("option", ["--no-null", "--no-shadow", "--diagnostic", "--out"])
def test_diagnostics_never_publish_canonical(inputs, monkeypatch, option):
    monkeypatch.setattr(t12, "replay_files", synthetic_result)
    out = Path(t12.CFG["t12_out"])
    diag = out / "alternate" if option == "--out" else out
    args = [option, str(diag)] if option == "--out" else [option]
    public = t12.cg2.RESULTS / "t12.json"
    assert t12.main(args) == t12.OK
    assert not (out / "t12.json").exists() and not public.exists()
    assert t12.main([]) == t12.OK
    originals = {f: f.read_bytes() for f in (public, out / "t12.json", out / "items-s2.jsonl", out / "items-s3.jsonl")}
    assert b"synthetic private text" not in originals[public]
    assert t12.main(args) == t12.OK
    assert all(f.read_bytes() == content for f, content in originals.items())
    diagnostics = list((diag / "diagnostics").glob("*/t12.json"))
    assert len(diagnostics) == 2
    for f in diagnostics:
        assert json.loads(f.read_bytes())["diagnostic"] == {
            "null_requested": option != "--no-null", "shadow_requested": option != "--no-shadow"}
        assert (f.parent / "items-s2.jsonl").is_file()


@pytest.mark.parametrize("interrupted_at", ["items-s3.jsonl", "t12.json", "mirror"])
def test_retry_finishes_interrupted_publication(inputs, monkeypatch, interrupted_at):
    monkeypatch.setattr(t12, "replay_files", synthetic_result)
    out = Path(t12.CFG["t12_out"])
    public = t12.cg2.RESULTS / "t12.json"
    target = public if interrupted_at == "mirror" else out / interrupted_at
    move = t12.move_if_absent

    def interrupt(path, dest):
        if dest == target:
            raise InterruptedError("synthetic interruption")
        return move(path, dest)

    with monkeypatch.context() as patch:
        patch.setattr(t12, "move_if_absent", interrupt)
        with pytest.raises(InterruptedError):
            t12.main([])
    monkeypatch.setattr(t12, "replay_files", forbidden)
    assert t12.main([]) == t12.OK
    assert public.read_bytes() == (out / "t12.json").read_bytes()
    for seed in (2, 3):
        assert json.loads((out / f"items-s{seed}.jsonl").read_bytes()) == {"truth": "synthetic private text"}
    # Recover a single surviving canonical copy in either location.
    for f in (out / "t12.json", public):
        original = f.read_bytes()
        f.unlink()
        assert t12.main([]) == t12.OK and f.read_bytes() == original


def test_conflicting_canonical_aggregates_remain_intact(inputs, monkeypatch):
    monkeypatch.setattr(t12, "replay_files", synthetic_result)
    assert t12.main([]) == t12.OK
    private = Path(t12.CFG["t12_out"]) / "t12.json"
    public = t12.cg2.RESULTS / "t12.json"
    original = private.read_bytes()
    conflicting = b'{"label":{"label":"T-X"}}'
    public.write_bytes(conflicting)
    monkeypatch.setattr(t12, "replay_files", forbidden)
    assert t12.main([]) == t12.REFUSED
    assert private.read_bytes() == original and public.read_bytes() == conflicting


@pytest.mark.parametrize("point", ["partial_copy", "after_install"])
def test_interrupted_shared_publication_exposes_only_complete_bytes(inputs, monkeypatch, point):
    out = Path(t12.CFG["t12_out"])
    out.mkdir()
    public = t12.cg2.RESULTS / "t12.json"
    original = b'{"label":{"label":"T-X"},"why":["synthetic fault"]}'
    (out / "t12.json").write_bytes(original)
    move = t12.move_if_absent

    def partial_copy(reader, writer):
        writer.write(reader.read(1))
        writer.flush()
        assert not public.exists()
        raise InterruptedError

    def after_install(src, dest):
        move(src, dest)
        assert public.read_bytes() == original
        raise InterruptedError

    with monkeypatch.context() as patch:
        if point == "partial_copy":
            patch.setattr(t12.shutil, "copyfileobj", partial_copy)
        else:
            patch.setattr(t12, "move_if_absent", after_install)
        with pytest.raises(InterruptedError):
            t12.main([])
    assert public.exists() == (point == "after_install")
    monkeypatch.setattr(t12, "replay_files", forbidden)
    assert t12.main([]) == t12.FAULT
    assert public.read_bytes() == original


def test_distinct_roots_racing_to_publish_keep_the_first_complete_aggregate(inputs, tmp_path, monkeypatch):
    public = t12.cg2.RESULTS / "t12.json"
    roots = [tmp_path / name for name in ("private-a", "private-b")]
    originals = []
    for root, label in zip(roots, ("T-X", "T-V")):
        root.mkdir()
        content = json.dumps({"label": {"label": label}}).encode()
        (root / "t12.json").write_bytes(content)
        originals.append(content)

    barrier = threading.Barrier(2)
    move = t12.move_if_absent

    def simultaneous_publish(src, dest):
        if dest == public:
            assert src.read_bytes() in originals and not dest.exists()
            barrier.wait(timeout=10)
        move(src, dest)

    monkeypatch.setattr(t12, "move_if_absent", simultaneous_publish)
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(t12.canonical_result, root) for root in roots]
        outcomes = [f.exception(timeout=15) for f in futures]
    winner = outcomes.index(None)
    assert isinstance(outcomes[1 - winner], t12.FrozenResultError)
    assert public.read_bytes() == originals[winner]
    assert [(root / "t12.json").read_bytes() for root in roots] == originals
    with pytest.raises(t12.FrozenResultError):
        t12.canonical_result(roots[1 - winner])
    assert public.read_bytes() == originals[winner]
