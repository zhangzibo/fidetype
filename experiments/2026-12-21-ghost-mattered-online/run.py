"""One CPU process. Always re-extract into a fresh private directory."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PREVIOUS = HERE.parent / "2026-12-21-ghost-mattered"
DETECTORS = ROOT / "src/fidetype/ghost/detectors"


def digest(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def verify():
    pins = json.loads((HERE / "freeze.json").read_text(encoding="utf-8"))["sha256_lf"]
    paths = [HERE / "prereg.md", PREVIOUS / "run.py", PREVIOUS / "prereg.md",
             PREVIOUS / "freeze.json", DETECTORS / "mattered.py",
             DETECTORS / "errp.py", DETECTORS / "_baseline.py"]
    actual = {p.relative_to(ROOT).as_posix(): digest(p) for p in paths}
    if pins != actual:
        raise SystemExit("Frozen protocol or dependency changed")
    return actual


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def load_private(old):
    """Keep loader messages, paths and failing row values out of the report."""
    base = (old.DATA / "derived" / HERE.name).resolve()
    if base.is_relative_to(ROOT) or base.is_relative_to(old.OUT.resolve()):
        raise SystemExit("A separate private data root is required")
    old.check_hashes()
    base.mkdir(parents=True, exist_ok=True)
    old.OUT = Path(tempfile.mkdtemp(prefix="replay-", dir=base))
    old.log = lambda _: None
    return old.load_all(old.load_sha_list())


def public_metrics(metrics):
    """Small reliability bins can identify single outcomes. Release pooled scores only."""
    models = {
        name: {key: value for key, value in model.items() if key != "reliability"}
        for name, model in metrics["models"].items()
    }
    return {**metrics, "models": models}


def main():
    for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        os.environ[key] = "1"
    os.environ["HIP_VISIBLE_DEVICES"] = os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
    pins = verify()
    sources = {p.name: digest(p) for p in (HERE / "run.py", HERE / "analysis.py", HERE / "freeze.json")}
    sys.path.insert(0, str(ROOT / "src"))
    old = load_module("mattered_source", PREVIOUS / "run.py")
    analysis = load_module("online_analysis", HERE / "analysis.py")
    from fidetype.ghost.detectors import _baseline, errp, mattered

    for module in (_baseline, errp, mattered):
        if Path(module.__file__).resolve() != DETECTORS / (module.__name__.split(".")[-1] + ".py"):
            raise SystemExit("Unexpected detector import")
    # The old loader always writes a feature cache. Keep it outside both
    # the checkout and the earlier study, even on a repeat verification.
    try:
        data = load_private(old)
    except (Exception, SystemExit):
        raise SystemExit("Private input or feature verification failed") from None
    try:
        metrics = analysis.analyse(old, data)
    except (Exception, SystemExit):
        raise SystemExit("Analysis failed. No aggregate published.") from None
    if verify() != pins or any(digest(HERE / name) != value for name, value in sources.items()):
        raise SystemExit("Frozen input changed during replay")
    report = {
        "protocol_sha256_lf": pins[(HERE / "prereg.md").relative_to(ROOT).as_posix()],
        "freeze_sha256_lf": sources["freeze.json"],
        "runner_sha256_lf": sources["run.py"],
        "analysis_sha256_lf": sources["analysis.py"],
        "metrics": public_metrics(metrics),
    }
    output = json.dumps(report, indent=2, allow_nan=False) + "\n"
    try:
        (old.OUT / "aggregate.json").write_text(output, encoding="utf-8")
    except OSError:
        raise SystemExit("Private aggregate write failed") from None
    print(output, end="")


if __name__ == "__main__":
    main()
