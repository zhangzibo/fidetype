"""Section 11 via fresh dry CLI processes, generated state and no torch or data."""
import json
import os
from pathlib import Path
import subprocess
import sys
from types import ModuleType, SimpleNamespace


def child(out, action):
    # Avoid the trainers' import-time thread changes. Exercise main, run_all,
    # Job.unit, the real dependency order, and atomic JSON publication.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    for name in ("torch", "torch.nn", "torch.nn.functional", "train", "train_decoder", "t15"):
        sys.modules[name] = ModuleType(name)
    torch = sys.modules["torch"]
    torch.nn = sys.modules["torch.nn"]
    torch.nn.Module = object
    torch.nn.functional = sys.modules["torch.nn.functional"]
    torch.no_grad = lambda: lambda f: f
    torch.set_num_threads = lambda n: None
    import mpd

    mpd.time = SimpleNamespace(time=lambda: 0., strftime=lambda fmt: "generated")
    mpd.CFG["out"] = str(out / "unused")
    mpd.hash_checks = lambda dry: {}
    mpd.input_checks = lambda ctx: []
    steps = dict(L=1, J=1, O=1)
    mpd.Ctx = lambda out, dev, log, dry, clock: SimpleNamespace(
        out=out, results=out / "results", clock=clock, log=log, dry=dry,
        t12=SimpleNamespace(names=[], n=[]), n_calib=0, ks=[25], steps=steps,
        draws=lambda: {"k": {"1": {"25": []}}})
    if not (out / "budget.json").exists():
        mpd.save_json(dict(steps, OFULL=1), out / "timing.json")
        mpd.save_json(dict(chosen_m=steps, s_per_step=steps, decode_s_per_item=0), out / "pilot.json")
        ids = [mpd.L.unit_id(a, 25, 1) for a in ("L", "J")]
        mpd.save_json(dict(kept=ids), out / "budget.json")

    def fit(job, uid, arm, keys, seed, steps, init, labels):
        d = job.units_dir / uid
        checkpoint = d / "latest.pt"
        with (out / "calls").open("a", encoding="ascii") as f:
            f.write(arm + (" resume" if checkpoint.exists() else " start") + "\n")
        if arm == "L":
            if not checkpoint.exists():
                checkpoint.write_bytes(b"generated checkpoint")
            assert checkpoint.read_bytes() == b"generated checkpoint"
            if action == "pause":
                raise mpd.Paused("pause")
            if action != "success":
                raise mpd.Broken("non-finite loss" if action == "interrupt" else "non-finite weights")
        (d / "final.pt").write_bytes(b"generated final")
        return None, {}

    mpd.Job.run_e2 = fit
    mpd.Job.decode_e2 = lambda *args: None
    if action == "interrupt":
        def log(*args):
            if "broken:" in args:
                os._exit(71)
        mpd.Log = lambda path: log
    if action == "before_marker":
        save = mpd.save_json

        def stop_before_marker(obj, path):
            if path.name == "failed.json":
                os._exit(72)
            save(obj, path)
        mpd.save_json = stop_before_marker
    return mpd.main(["dry", "--out", str(out), "--device", "cpu"])


def launch(out, action, expected):
    env = dict(os.environ, HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1",
               FIDETYPE_BCI_DATA=str(out / "generated"), OMP_NUM_THREADS="1",
               MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", RAYON_NUM_THREADS="1")
    proc = subprocess.run([sys.executable, "-I", "-B", __file__, str(out), action],
                          env=env, capture_output=True, text=True, timeout=45)
    assert proc.returncode == expected, proc.stdout + proc.stderr


def read(path):
    return json.loads(path.read_bytes())


def unit_dir(out):
    return out / "models" / read(out / "budget.json")["kept"][0]


def check_failed(out):
    a, b = read(out / "budget.json")["kept"]
    states = read(out / "execution.json")["units"]
    assert (states[a], states[b]) == ("failed", "N")
    assert read(out / "models" / b / "skipped.json")["reason"] == f"needs {a}"
    assert read(unit_dir(out) / "failed.json")["reason"] == "non-finite weights"
    assert not (unit_dir(out) / "done.json").exists()
    assert (out / "calls").read_text().splitlines() == ["L start", "L resume"]


def test_second_failure_after_restart(tmp_path):
    launch(tmp_path, "interrupt", 71)
    launch(tmp_path, "broken", 0)
    check_failed(tmp_path)


def test_crash_before_failed_marker(tmp_path):
    launch(tmp_path, "before_marker", 72)
    launch(tmp_path, "success", 0)
    check_failed(tmp_path)


def test_pause_then_success(tmp_path):
    launch(tmp_path, "interrupt", 71)
    launch(tmp_path, "pause", 3)
    assert read(unit_dir(tmp_path) / "started.json")["broken_count"] == 1
    launch(tmp_path, "success", 0)
    assert (tmp_path / "calls").read_text().splitlines() == ["L start", "L resume", "L resume", "J start"]
    assert (unit_dir(tmp_path) / "done.json").exists()


def test_ambiguous_progress_refused(tmp_path):
    launch(tmp_path, "interrupt", 71)
    path = unit_dir(tmp_path) / "started.json"
    state = read(path)
    assert state["broken_count"] == 1
    for raw in ("{", '{"start":"legacy","used_h":0}', json.dumps(dict(state, broken_count=True)),
                json.dumps(dict(state, broken_count=-1)), json.dumps(dict(state, id="other")),
                '{"broken_count":0,' + json.dumps(state)[1:]):
        path.write_text(raw, encoding="utf-8")
        launch(tmp_path, "success", 5)
        assert "counter" in read(tmp_path / "FAULT")["fault"]
        (tmp_path / "FAULT").unlink()
    path.write_text(json.dumps(state), encoding="utf-8")
    path.with_suffix(".json.tmp").write_text("{}", encoding="utf-8")
    launch(tmp_path, "success", 5)
    assert (tmp_path / "calls").read_text().splitlines() == ["L start"]
    assert not (tmp_path / "DONE").exists()


if __name__ == "__main__":
    sys.exit(child(Path(sys.argv[1]), sys.argv[2]))
