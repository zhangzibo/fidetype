"""Fresh-process CG2 checkpoint recovery on two tiny generated frozen-arm sessions."""

import json
import os
import pickle
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace


CG2 = Path(__file__).resolve().parents[1] / "experiments/2026-12-04-commit-guard-v2"


class Days(list):
    def clone(self):
        return Days(self)


def install_cpu_stubs():
    # No trainer imports (the historical trainer resets thread counts). Serialize the
    # entire checkpoint graph, including E2 versions and CG2's loop, across processes.
    from itertools import groupby
    from fidetype.eval.metrics import edit_distance

    def save(state, path):
        path.write_bytes(pickle.dumps(state))

    def load(path, *, map_location, weights_only):
        assert map_location == "cpu" and not weights_only
        return pickle.loads(path.read_bytes())

    def greedy(lp):
        return [int(k) for k, _ in groupby(lp.argmax(-1)) if k]

    nn = SimpleNamespace(functional=SimpleNamespace())
    sys.modules["torch"] = SimpleNamespace(nn=nn, save=save, load=load, no_grad=lambda: lambda f: f)
    sys.modules["torch.nn"] = nn
    sys.modules["torch.nn.functional"] = nn.functional
    sys.modules["train"] = SimpleNamespace(edit=edit_distance, greedy=greedy)
    sys.modules["t15"] = SimpleNamespace()
    sys.modules["filelock"] = SimpleNamespace(FileLock=None, Timeout=TimeoutError)


def worker(root, mode):
    install_cpu_stubs()
    sys.path.insert(0, str(CG2))
    import cg2
    import numpy as np
    import synthetic as synth
    from fidetype.trust.commit_score import LearnedCommitScore, PREFIX_FEATURES, PREFIX_SCORE_SCHEMA
    from fidetype.trust.dropin import TrustGuard, _Codec
    from fidetype.trust.frozen import FrozenTrustConfig

    # Fixed clock for CG2's diagnostic fields. No timing, training or calibration.
    cg2.time = SimpleNamespace(time=lambda: 0., strftime=lambda fmt: "2000-01-01T00:00:00")
    cfg = cg2.merged_config()
    cfg["loop"].update(n_phase_a=1, n_check=3, delta=0.9)  # allow a three-item test block
    frozen = root / "start_guard.json"
    if mode != "resume":
        root.mkdir()
        zeros = (0.,) * len(PREFIX_FEATURES)
        score = LearnedCommitScore(PREFIX_FEATURES, zeros, (1.,) * len(zeros), zeros,
                                   intercept=0., l2=0., threshold=0.95,
                                   schema=PREFIX_SCORE_SCHEMA, unit="prefix")
        config = FrozenTrustConfig(commit_gate={"min_chars": 1}, policy={"commit_p": float("inf")},
                                   recipe={"commit_score": score.to_dict()})
        decoder = dict(name="generated", modality="emg", version="1")
        codec = _Codec.from_dict(dict(kind="logits", decoder=decoder,
                                      vocab=synth.VOCAB, blank_id=0))
        TrustGuard(config, codec, decode_fn=cg2.E.NBestTap()).save(frozen)
    cfg["frozen"] = dict(guard_dir=str(root), sha256={str(frozen): cg2.sha256_file(frozen)})
    store = synth.FakeStore(replay=(9, 10), n_replay=7)
    ctx = cg2.Ctx(cfg, root, "cpu", print, {"null_trials": 2}, store=store, cmu={})
    ctx.route_fn = lambda: synth.phrase_decoder
    ctx.base_version = lambda: cg2.E.Version("base", {"day_W": Days(range(11)), "day_b": Days(range(11))},
                                             frozenset(), 7)
    ctx.fit_fn = None
    seen = []

    def logits(version, items):
        if mode == "resume":
            # A new base version still has 9 in this slot. S09 copied day 7.
            assert version.delta["day_W"][9] == 7
        seen.extend(it["si"] for it in items)
        return [synth.fake_logits(it["text"], np.random.default_rng([it["si"], it["i"]]))
                for it in items]

    ctx.lps = logits
    run = cg2.Run2(ctx, "F", "U1", 2, cg2.fit_settings(cfg, synth.GRID),
                   [cg2.E.SessionSpec(i) for i in (9, 10)], root / "run")
    assert ctx.tap.inner is None
    if mode == "resume":
        def unexpected_start():
            raise AssertionError("resume discarded the saved checkpoint")

        run.fresh = unexpected_start
    try:
        run.run(stop_after=1 if mode == "pause" else None)
    except cg2.E.Paused:
        if mode != "pause":
            raise
    else:
        assert mode != "pause"
    assert ctx.tap.inner is synth.phrase_decoder
    assert set(seen) == {"full": {9, 10}, "pause": {9}, "resume": {10}}[mode]
    assert run.done == (["S09"] if mode == "pause" else ["S09", "S10"])
    latest = (run.out / "LATEST").read_text().strip()
    state = pickle.loads((run.out / latest / "state.pt").read_bytes())
    assert state["done"] == run.done
    assert state["anchor"] == run.loop.ledger.anchor()
    assert state["live"].last_sess == (9 if mode == "pause" else 10)
    # Ledger IDs and timestamps belong to each independent chain. Compare the
    # actual checkpoint contents that determine the subsequent session instead.
    snapshot = dict(done=state["done"], rows=state["rows"], extra=state["extra"],
                    rng=state["rng"].bit_generator.state, delta=state["live"].delta,
                    config=state["loop"].config_id)
    (root / "saved.json").write_text(json.dumps(cg2.E.jsonable(snapshot), sort_keys=True), encoding="utf-8")


def launch(root, mode):
    env = dict(os.environ, HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1", OMP_NUM_THREADS="1",
               MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", FIDETYPE_BCI_DATA=str(root / "unused"))
    subprocess.run([sys.executable, "-I", "-B", str(Path(__file__).resolve()), str(root), mode],
                   check=True, env=env, cwd=root.parent, timeout=60)


def test_cg2_restart(tmp_path):
    full, split = tmp_path / "full", tmp_path / "split"
    launch(split, "pause")
    out = split / "run"
    assert (out / "LATEST").read_text().strip() == "ckpt-001"
    assert not (out / "result.json").exists()
    saved = out / "ckpt-001"
    assert (saved / "state.pt").stat().st_size > 0
    ledger = (saved / "ledger.jsonl").read_bytes()
    assert ledger and ledger == (out / "ledger.jsonl").read_bytes()
    first = (out / "items/S09.jsonl").read_bytes()
    assert len(first.splitlines()) == 7 and not (out / "items/S10.jsonl").exists()
    paused = json.loads((split / "saved.json").read_bytes())
    # A partial write after the checkpoint must be replaced from the saved ledger.
    (out / "ledger.jsonl").write_bytes(b"interrupted")
    launch(split, "resume")
    assert (out / "items/S09.jsonl").read_bytes() == first
    assert (out / "ledger.jsonl").read_bytes().startswith(ledger)
    launch(full, "full")
    final = json.loads((split / "saved.json").read_bytes())
    assert final["rows"][:1] == paused["rows"]
    assert final == json.loads((full / "saved.json").read_bytes())
    for folder in (full / "run", out):
        assert (folder / "LATEST").read_text().strip() == "ckpt-002"
        assert (folder / "ckpt-002/ledger.jsonl").read_bytes() == (folder / "ledger.jsonl").read_bytes()
    for name in ("items/S09.jsonl", "items/S10.jsonl", "ckpt-002/live_guard.json", "ckpt-002/start_guard.json"):
        assert (out / name).read_bytes() == (full / "run" / name).read_bytes()
    actual = json.loads((out / "result.json").read_bytes())
    assert actual["sessions"] == ["S09", "S10"] and actual["items"] == 6
    assert actual["h_id"]["ledger_verify_ok"] and not actual["ledger_errors"]
    assert actual == json.loads((full / "run/result.json").read_bytes())


if __name__ == "__main__":
    worker(Path(sys.argv[1]), sys.argv[2])
