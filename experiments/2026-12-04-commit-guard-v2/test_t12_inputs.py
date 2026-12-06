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

REAL_REPLAY_SEED = t12.replay_seed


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
    public.unlink()
    assert t12.main([]) == t12.FAULT
    assert private.read_bytes() == public.read_bytes()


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
        def failed_seed(*args):
            row = seed_result(t12.CFG, args[-2])
            row["checks"]["one_word"] = row["code_ok"] = False
            return dict(row, _records=[])

        monkeypatch.setattr(t12, "replay_seed", failed_seed)
    assert t12.main([]) == t12.FAULT
    public = (t12.cg2.RESULTS / "t12.json").read_bytes()
    assert json.loads(public)["label"]["label"] == "T-X" and b"synthetic private text" not in public


def seed_result(cfg, seed):
    used = range(cfg["t12"]["sessions_used"][0], cfg["t12"]["sessions_used"][1] + 1)
    sessions = [{"session": i, "certified": False, "reason": "infeasible", "walk_end": "inf",
                 "n_block_commits": 0, "lambda_session": "inf",
                 "commits": 0, "wrong": 0} for i in used]
    n = cfg["t12"]["phase_c_pool"] * len(sessions)
    return {"seed": seed, "items": n, "commits": 0, "wrong": 0, **t12.seed_rates(0, 0, n),
            "sessions": sessions, "certified_sessions": 0, "aci": {"n_observed": 0, "holds": True},
            "checks": dict.fromkeys(("n_min", "floor", "one_word", "aci_threshold", "aci_identity"), True),
            "code_ok": True}


def synthetic_result(cfg, null, shadow, snapshot_dir, private_log):
    T = cfg["t12"]
    per = {s: seed_result(cfg, s) for s in T["seeds"]}
    return {"label": t12.t12_label(per, True, T), "why": [],
            "hashes": t12.hash_checks(cfg, Path(T["derived"])), "per_seed": per,
            "sessions_used": [2], "sessions_not_used": [1], "phase_c_items": 1, "oov_first_word_share": 0,
            "layout_counts": [{"session": i, "val": 1, "pool": 1} for i in (1, 2)],
            "null_substitute": {"n_uniform": 100, "uniform": 0, "n_shuffled": 100, "shuffled": 0} if null else None,
            "shadow_t12_v2_route": {"run": False, "why": t12.SHADOW_UNAVAILABLE if shadow else "not asked"},
            "_records": {2: [{"truth": "synthetic private text"}], 3: [{"truth": "synthetic private text"}]}}


def early_fault_bytes():
    cfg = t12.CFG
    hashes = t12.hash_checks(cfg, Path(cfg["t12"]["derived"]))
    return json.dumps(t12.input_fault(cfg["t12"], hashes, "invalid log-prob archive")).encode()


@pytest.mark.parametrize("wrong,label", [(0, "T-P"), (3, "T-Q"), (15, "T-F")])
def test_recover_scored_bounds(inputs, monkeypatch, wrong, label):
    T = t12.CFG["t12"]
    T.update(block_val=40, block_pool=5, phase_c_pool=100)
    T["counts_large"].update(val=40, pool=105)
    res = synthetic_result(t12.CFG, True, True, None, None)
    del res["_records"]
    res["phase_c_items"] = 100
    res["layout_counts"][1].update(val=40, pool=105)
    for row in res["per_seed"].values():
        row["sessions"][0].update(certified=True, reason=None, n_block_commits=45, walk_end=0.9,
                                  lambda_session=0.9, commits=100, wrong=wrong)
        row.update(commits=100, wrong=wrong, certified_sessions=1, **t12.seed_rates(wrong, 100, 100))
    res["label"] = t12.t12_label(res["per_seed"], True, T)
    assert res["label"]["label"] == label
    private = Path(t12.CFG["t12_out"]) / "t12.json"
    t12.E.save_json(res, private)
    monkeypatch.setattr(t12, "replay_files", forbidden)
    assert t12.main([]) == t12.OK
    assert (t12.cg2.RESULTS / "t12.json").read_bytes() == private.read_bytes()


def test_full_layout_publication_and_shadow_privacy(inputs, monkeypatch):
    import fidetype.pretrained as ftp

    data, _ = inputs
    T = t12.CFG["t12"]
    registration = t12.cg2.merged_config()["t12"]
    for key in ("n_sessions", "counts_small", "counts_large", "sessions_used", "block_val", "block_pool", "phase_c_pool"):
        T[key] = registration[key]
    texts = {}
    streams = {}
    for day in range(1, 25):
        n = 20 if day <= 4 else 40
        name = f"generated-{day:02d}"
        texts[name] = {"val": ["yes"] * n, "pool": ["yes"] * n}
        for part in texts[name]:
            for i in range(n):
                streams[f"{name}|{part}|{i}"] = np.zeros((2, 41), dtype=np.float32)
    (data / "texts.json").write_text(json.dumps(texts))
    np.savez(data / "logprobs.npz", **streams)
    for name in T["sha256"]:
        T["sha256"][name] = hashlib.sha256((data / name).read_bytes()).hexdigest()
    # Restore the production scoring function masked by the input-fault fixture.
    monkeypatch.setattr(t12, "replay_seed", REAL_REPLAY_SEED)
    monkeypatch.setattr(t12, "word_route_and_vocab", lambda: (object(), {"yes"}))
    guard = SimpleNamespace(commit_score=SimpleNamespace(threshold=0.9))
    monkeypatch.setattr(t12.cg2.ft, "load", lambda *_args, **_kwargs: guard)
    monkeypatch.setattr(t12.cg2, "prefix_out", lambda *_: {
        "top1": "", "risk": 1.0, "score": 0, "mono": np.array([]), "words": [], "offered": []})
    marker = "generated-private-route-detail"

    def unavailable(_):
        raise FileNotFoundError(marker)

    monkeypatch.setattr(ftp, "load", unavailable)
    assert t12.main([]) == t12.OK
    public = t12.cg2.RESULTS / "t12.json"
    out = Path(t12.CFG["t12_out"])
    aggregate = json.loads(public.read_bytes())
    assert aggregate["label"]["label"] == "T-V"
    assert [(s["items"], s["commits"]) for s in aggregate["per_seed"].values()] == [(700, 0), (700, 0)]
    assert aggregate["layout_counts"] == [{"session": i, "val": 20 if i <= 4 else 40,
                                         "pool": 20 if i <= 4 else 40} for i in range(1, 25)]
    assert aggregate["shadow_t12_v2_route"] == {"run": False, "why": t12.SHADOW_UNAVAILABLE}
    assert marker in (out / "run.log").read_text() and marker.encode() not in public.read_bytes()
    assert (out / "t12.json").read_bytes() == public.read_bytes()
    public.unlink()
    aggregate["label"]["label"] = "T-P"
    original = json.dumps(aggregate).encode()
    (out / "t12.json").write_bytes(original)
    monkeypatch.setattr(t12, "replay_files", forbidden)
    assert t12.main([]) == t12.REFUSED and not public.exists()
    assert (out / "t12.json").read_bytes() == original


@pytest.mark.parametrize("change", ["seed", "session", "counts", "check", "upper", "lower", "per_item", "layout",
                                     "missing_layout", "labels", "digest", "shadow", "null"])
def test_contradictory_survivor_cannot_restore_mirror(inputs, monkeypatch, change):
    public = t12.cg2.RESULTS / "t12.json"
    private = Path(t12.CFG["t12_out"]) / "t12.json"
    monkeypatch.setattr(t12, "replay_files", synthetic_result)
    assert t12.main([]) == t12.OK
    private.unlink()
    report = json.loads(public.read_bytes())
    seed = report["per_seed"]["2"]
    if change == "seed":
        del report["per_seed"]["3"]
    elif change == "session":
        seed["sessions"][0]["session"] = 1
    elif change == "counts":
        seed["commits"] = 1
    elif change == "check":
        seed["checks"]["one_word"] = False
    elif change == "upper":
        seed["cp95_precision"] = 0
    elif change == "lower":
        seed["lb95"] = 0
    elif change == "per_item":
        seed["cp95_per_item"] = 0
    elif change == "layout":
        report["layout_counts"][0]["val"] += 1
    elif change == "missing_layout":
        del report["layout_counts"]
    elif change == "labels":
        report["label"] = t12.t12_label({}, False, t12.CFG["t12"])
    elif change == "digest":
        report["hashes"]["t12/logprobs.npz"]["sha256"] = None
    elif change == "shadow":
        report["shadow_t12_v2_route"]["why"] = "private exception"
    elif change == "null":
        report["null_substitute"]["n_uniform"] -= 1
    original = json.dumps(report).encode()
    public.write_bytes(original)
    monkeypatch.setattr(t12, "replay_files", forbidden)
    assert t12.main([]) == t12.REFUSED and not private.exists()
    assert public.read_bytes() == original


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
    original = early_fault_bytes()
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
    normal = synthetic_result(t12.CFG, True, True, None, None)
    normal.pop("_records")
    for root, content in zip(roots, (early_fault_bytes(), json.dumps(normal).encode())):
        root.mkdir()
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
