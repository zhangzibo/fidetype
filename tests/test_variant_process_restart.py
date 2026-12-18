"""Fresh-process variant recovery. No devices, measurements, data or model code."""

import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace as NS

import pytest


def _worker(kind, phase, root):
    # Import the actual schedulers with inert backend modules, including the
    # historical trainer that otherwise changes process priority at import.
    conv = kind == "conv"
    folder = "2026-11-29-conv-speed-bench" if conv else "2026-11-28-training-speed-bench"
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments" / folder))
    sys.argv = ["bench.py", "--dry-run", "--out", str(root)]
    nn = NS(functional=NS())
    sys.modules.update({
        "torch": NS(nn=nn, cuda=NS(is_available=lambda: False), __version__="stub",
                    version=NS(), set_num_threads=lambda n: None),
        "torch.nn": nn, "torch.nn.functional": nn.functional,
        "train": NS(T=NS(sessions=lambda: []), TC={"batch": 1}, PAD_BINS=0, bucket_batch=NS()),
        "fused_gru": NS(), "fastconv": NS(),
        "f3s": NS(e1=NS(cfg_json=lambda _: {}), R8=NS(keep_awake=lambda _: None), ED=NS()),
        "fidetype.utils.power": NS(set_keep_awake=lambda _: None),
    })
    import bench

    bench.time = NS(time=lambda: 0, strftime=lambda _: "fixture")
    bench.set_priority = lambda _: None
    bench.register_viewer = lambda *_: None
    bench.load_items = lambda *_: []
    bench.model_cfg = lambda *_: NS(to_dict=lambda: {})
    bench.make_job = lambda *_: NS(pool=[], budget=0, dates=[], env=NS(max_frames=lambda: 0, trunk=None))
    bench.CFG.update(out=str(root), parts=False)
    # The feed wrappers validate saved controls with the configured window.
    bench.CFG["dry_run"].update(torch_threads=1, window=bench.CFG["window"])

    def variant(v, env, out):
        assert env["dev"] == "cpu"
        name = v["name"]
        if name.startswith(("B3_", "B4_")):
            assert bench.step_base.keywords["asynchronous"] == (kind == "pinned")
            assert env["floor"] > 0
        if phase == "pause" and name == "A_repeat":
            (out.d / "pause").touch()
            raise bench.Paused(out.flag())
        with (root / "updates").open("a", encoding="utf-8") as stream:
            print(name, file=stream)
        return dict(name=name, status="done", steps=v["steps"], nonfinite=0,
                    losses=[1.01 if name == "A_repeat" else 1.0] * v["steps"])

    bench.run_variant = variant
    if kind in ("pageable", "pinned"):
        import bench_pageable

        main = bench.main
        bench.main = lambda args: main([*sys.argv[1:], *args])
        return bench_pageable.run(bench, asynchronous=kind == "pinned")
    names = [v["name"] for v in bench.CFG["variants"][:3]]
    return bench.main([*sys.argv[1:], "--only", ",".join(names)])


@pytest.mark.parametrize("kind", ["training", "conv", "pageable", "pinned"])
def test_variant_restart(tmp_path, kind):
    def leg(name, phase, expected):
        root = tmp_path / name
        env = dict(os.environ, FIDETYPE_BCI_DATA=str(root), HIP_VISIBLE_DEVICES="-1",
                   CUDA_VISIBLE_DEVICES="-1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
                   OPENBLAS_NUM_THREADS="1", RAYON_NUM_THREADS="1")
        result = subprocess.run([sys.executable, "-I", "-B", str(Path(__file__).resolve()),
                                 kind, phase, str(root)], cwd=tmp_path, env=env, timeout=60)
        assert result.returncode == expected
        out, = (p.parent for p in root.rglob("variants"))
        assert (out / "DONE").exists() == (expected == 0)
        assert (out / "results.json").exists() == (expected == 0)
        return out

    def snapshot(out):
        return {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in (out / "variants").glob("*.json")}

    # Both feed wrappers mandate a process boundary after saving the controls.
    wrapper = kind in ("pageable", "pinned")
    if wrapper:
        controls = leg("control", "standard", 3)
        assert set(snapshot(controls)) == {"A_base", "A_repeat"}
    control = leg("control", "standard", 0)
    split = leg("split", "pause", 3)
    assert set(snapshot(split)) == {"A_base"}
    (split / "pause").unlink()
    if wrapper:
        assert leg("split", "resume", 3) == split
        assert set(snapshot(split)) == {"A_base", "A_repeat"}
    assert leg("split", "resume", 0) == split
    expected = (tmp_path / "control" / "updates").read_text().splitlines()
    assert expected[:2] == ["A_base", "A_repeat"] and len(set(expected)) == len(expected) == 3
    assert (tmp_path / "split" / "updates").read_text().splitlines() == expected
    assert snapshot(split) == snapshot(control)
    summary = json.loads((split / "results.json").read_text())
    assert summary == json.loads((control / "results.json").read_text())
    assert [v["name"] for v in summary["variants"] if v["status"] == "done"] == expected


if __name__ == "__main__":
    raise SystemExit(_worker(sys.argv[1], sys.argv[2], Path(sys.argv[3])))
