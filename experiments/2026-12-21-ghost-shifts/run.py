"""Private offline replay. Requires an independently reviewed, committed plan and code."""
import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import sys
import warnings

for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"
os.environ["HIP_VISIBLE_DEVICES"] = os.environ["CUDA_VISIBLE_DEVICES"] = "-1"

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "src")]

import numpy as np
import scipy

import regenerate
import shift_inputs
from shift_stats import diagnose, require

LOCK = "dfc7dd060c5d6e683d26e1c58c55d91f172898335b2f9a2f062b1d19f893ab58"


def sha(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def verify():
    lock = HERE / "freeze.json"
    require(sha(lock) == LOCK)
    pins = json.loads(lock.read_bytes())
    for name, digest in pins["sha256_lf"].items():
        require(sha(ROOT / name) == digest)
    sources = {name: sha(HERE / name) for name in
               ("run.py", "shift_inputs.py", "shift_stats.py", "regenerate.py")}
    for name in ("shift_stats", "shift_inputs", "regenerate"):
        require(Path(sys.modules[name].__file__).resolve() == HERE / (name + ".py"))
    for name, mod in list(sys.modules.items()):
        if name.startswith(("fidetype.ghost.detectors.", "fidetype.adapters.toronto_semg")):
            require(Path(mod.__file__).resolve() == ROOT / "src" / (name.replace(".", "/") + ".py"))
    return pins, dict(freeze_sha256_lf=LOCK, sources_sha256_lf=sources,
                      python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write(folder, name, value):
    with (folder / name).open("x", encoding="utf8") as out:
        json.dump(value, out, allow_nan=False, indent=2)
        out.write("\n")


class Inputs:
    """Byte receipts are private. The report contains no file or subject keys."""

    def __init__(self, root, folder):
        self.root, self.folder = root, folder
        self.files, self.manifests = {}, {}
        self.checks = []

    def file(self, relative):
        path = (self.root / relative).resolve(strict=True)
        require(path.is_relative_to(self.root) and not path.is_relative_to(ROOT))
        self.files[path] = digest(path)
        return path

    def npz(self, relative):
        return np.load(self.file(relative), allow_pickle=False)

    def bind(self, name, manifest, check):
        self.manifests[name] = manifest
        self.checks.append(check)

    def record(self, number):
        write(self.folder, f"inputs-{number}.json",
              dict(cache_sha256=list(self.files.values()), manifest=self.manifests))

    def recheck(self):
        for path, expected in self.files.items():
            require(digest(path) == expected)
        for check in self.checks:
            check()


def evaluate(root, folder, pins):
    loaders = [shift_inputs.error, shift_inputs.surprise, shift_inputs.confirm,
               shift_inputs.workload, regenerate.mattered, regenerate.attention_inputs]
    report, checks = {}, []
    for number, loader in enumerate(loaders, 1):
        ctx = Inputs(root, folder)
        indices = (6, 7) if number == 6 else (number,)
        try:
            inputs = loader(ctx)
            ctx.record(number)
        except (FileNotFoundError, PermissionError):
            for i in indices:
                report[pins["arms"][i - 1]] = dict(status="unavailable")
            continue
        except (Exception, SystemExit):
            for i in indices:
                report[pins["arms"][i - 1]] = dict(status="invalid", stage="inputs")
            continue
        checks.append((indices, ctx))
        for i in indices:
            key = pins["arms"][i - 1]
            try:
                rows = regenerate.forecast(inputs, i) if number == 6 else inputs
                report[key] = dict(status="scored", **diagnose(rows, i))
            except (Exception, SystemExit):
                report[key] = dict(status="invalid", stage="scoring")

    for indices, ctx in checks:
        try:
            ctx.recheck()
        except (Exception, SystemExit):
            for i in indices:
                report[pins["arms"][i - 1]] = dict(status="invalid", stage="recheck")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, help="new private run name")
    name = parser.parse_args().output
    try:
        require(re.fullmatch("[a-z0-9][a-z0-9-]{0,48}", name))
        pins, provenance = verify()
        root = Path(os.environ.get("FIDETYPE_BCI_DATA", Path.home() / "bci-data")).resolve(strict=True)
        base = (root / "derived").resolve(strict=True)
        folder = (base / HERE.name / name).resolve()
        require(base.is_relative_to(root) and folder.parent == base / HERE.name
                and not folder.is_relative_to(ROOT))
        folder.mkdir(parents=True, exist_ok=False)
        write(folder, "provenance.json", provenance)
        with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink), \
                contextlib.redirect_stderr(sink), warnings.catch_warnings():
            report = evaluate(root, folder, pins)
        require(verify() == (pins, provenance))
        write(folder, "aggregate.json", dict(provenance=provenance, reference=pins["reference"], arms=report))
        for label, result in report.items():
            print(label, result["status"])
        return 0 if all(r["status"] == "scored" for r in report.values()) else 1
    except (Exception, SystemExit):
        print("Replay stopped. Check pins and private directory.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
