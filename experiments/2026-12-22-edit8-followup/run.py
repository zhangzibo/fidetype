"""P14-24. Run only after approval, cold review and registration."""
import argparse
import gc
import hashlib
import importlib.metadata
import os
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import control
import inputs
import recipes
from inputs import EXP, require

FAMILIES = ("precision", "updates", "m4-12", "m4-13")


def check_env():
    require(__debug__ and sys.flags.isolated and sys.dont_write_bytecode, "use isolated -I -B")
    require(all(os.environ.get(k) == v for k, v in control.ENV.items()), "CPU masks required")
    require(not any(k.startswith(("TRUST_RERUN_", "F2E3_")) for k in os.environ), "legacy overrides")


def identity(r, family, projection):
    """Bind resumed work to the projection, actual method files, static assets and environment."""
    files = [HERE / name for name in ("run.py", "control.py", "inputs.py", "recipes.py", "compare.py",
                                      "plan.md", "interface.md")]
    files.extend([recipes.COMMON, inputs.PREP / "t15.py", inputs.PREP / "results/prep.json",
                  inputs.SPLIT, r.bt.OUT / "tune.json", r.bt.OUT / "prep.json"])
    files.extend(EXP / v / "run.py" for v in recipes.RUNNERS.values())
    src = EXP.parent / "src/fidetype"
    files.append(src / "lang.py")
    for package in ("trust", "lm", "eval", "streams", "benchmark", "adapters", "utils"):
        files.extend(sorted((src / package).rglob("*.py")))
    files.extend([r.bt.HERE / "config.json", Path(r.t.CONFIG["cmudict"])])
    files.extend(Path(r.bt.CONFIG[k]) for k in ("char_lm", "cmudict", "word_counts_cache"))
    versions = [sys.version, family, projection]
    packages = ["numpy", "scipy", "h5py"]
    if family.startswith("m4-"):
        files.extend([r.f.HERE / "config.json", r.h.HERE / "config.json", r.f.OUT / "results-t15.json"])
        packages.append("llama-cpp-python")
        llm = r.f.CFG["llm"]
        require(r.k.sha256_file(Path(llm["path"])) == llm["sha256"], "GGUF mismatch")
        if family == "m4-12":
            files.append(r.b.OUT / "results.json")
            files.extend(system["guard"]("t15") for system in r.b.SYSTEMS.values())
    versions.extend(importlib.metadata.version(p) for p in packages)
    h = hashlib.sha256(control.encode(versions))
    for path in files:
        h.update(bytes.fromhex(r.k.sha256_file(path)))
    return h.hexdigest()


def execute(r, family, edit, projected, checkpoint):
    data, ids, controls, _ = projected
    dec = recipes.decoder(r.bt, edit)

    def step(name, work):
        return checkpoint.step(f"{family}-{edit}-{name}", lambda: r.previous.clean(work()))

    with tempfile.TemporaryDirectory(dir=checkpoint.root) as scratch:
        if family == "precision":
            return recipes.precision(r, dec, data, Path(scratch))
        if family == "updates":
            return recipes.updates(r, dec, data, Path(scratch), step)
        return recipes.f2(r, family, dec, data, ids, controls, Path(scratch), step)


def pair(family, evaluate, comparator, checkpoint):
    before = checkpoint.step(f"{family}-12", lambda: evaluate(12))
    checkpoint.monitor.stage = family + "-reference"
    comparator.reference(family, before)
    gc.collect()
    after = checkpoint.step(f"{family}-8", lambda: evaluate(8))
    checkpoint.monitor.stage = family + "-compare"
    report = comparator.compare(family, before, after)
    require(checkpoint.step(family + "-comparison", lambda: report) == report, "comparison drift")


def batch(root, families):
    import compare
    r = recipes.original()
    monitor = control.Monitor(root, r.k.private_mb, families)
    with monitor.active():
        require(all((inputs.ROOT / "derived" / name / "DONE").is_file()
                    for name in ("preprint1-audit", "p15-49")), "prior work incomplete")
        monitor.stage = "validation"
        projected = inputs.project(r.k, r.t)
        for family in families:
            monitor.stage = family + "-identity"
            def fingerprint():
                return identity(r, family, projected[-1])

            checkpoint = control.Checkpoints(root, fingerprint(), monitor)

            def evaluate(edit):
                with checkpoint.setting(f"{family}-{edit}", fingerprint) as parts:
                    return r.previous.clean(execute(r, family, edit, projected, parts))

            pair(family, evaluate, compare, checkpoint)
            gc.collect()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "status", "stop"))
    parser.add_argument("family", choices=(*FAMILIES, "all"), nargs="?")
    args = parser.parse_args(argv)
    if (args.action == "run") != bool(args.family):
        parser.error("only run takes a required family or all")
    check_env()
    root = control.output()
    if args.action == "run":
        with control.exclusive(root):
            batch(root, FAMILIES if args.family == "all" else (args.family,))
    print(control.status(root, stop=args.action == "stop"))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # Legacy exceptions may include a candidate, label or absolute path.
        print("Stopped", type(exc).__name__, "check private status and last complete stage", file=sys.stderr)
        sys.exit(2)
