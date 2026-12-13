"""T12 stage-2 roster and base-trainer adapter. The CLI only describes a generated fixture."""

import argparse
import ast
from datetime import date
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from types import ModuleType


ROOT = Path(__file__).resolve().parents[2]
REV = "29c1dc96461b7477552d96f03b0bece9f3015108"
V2 = "experiments/2026-11-13-confirmatory-t12-v2/"
TRAINER = V2 + "train_decoder.py"
PINS = {
    TRAINER: "6d3251706142ede343786943fcb7c73483ec33dc",
    V2 + "config.json": "410629bdb6bfff712bf76775a113a758f7e6c982",
    V2 + "preregistration.md": "699611ee7565351e21d9f2ba3b74ee9deb6cb50b",
    "experiments/2026-11-16-f1-e2-selfimprove-pilot/plan.md": "90354683734b837915b6b086f5a88ffdc905dd75",
    "experiments/2026-11-23-e2-self-teaching-t15/plan.md": "b55b3d7d79c55f170e1024e172bfad89455980cb",
}


def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def frozen_source():
    """Use the E2 registration snapshot, including the pre-checkpoint-maintenance trainer."""
    for path, digest in PINS.items():
        data = subprocess.check_output(["git", "cat-file", "blob", f"{REV}:{path}"], cwd=ROOT)
        if git_blob(data) != digest:
            raise ValueError("frozen source digest mismatch")
        if path == TRAINER:
            source = data
        if path == V2 + "config.json":
            # The trainer reads its adjacent config at import. Allow Git checkout CRLF.
            if (ROOT / path).read_bytes().replace(b"\r\n", b"\n") != data:
                raise ValueError("adjacent v2 configuration differs from registration")
    return source


def schedule(session_names):
    """The caller supplies the complete chronological roster of v2 archive stems."""
    names = tuple(session_names)
    if len(names) != 24 or len(set(names)) != 24 or names != tuple(sorted(names)):
        raise ValueError("expected 24 unique sessions in chronological order")
    for name in names:
        day = date.fromisoformat(name.removeprefix("t12.").replace(".", "-"))
        if name != "t12." + day.isoformat().replace("-", "."):
            raise ValueError("expected a canonical v2 session stem")
    runs = [f"{arm}-{user}-s{seed}" for user in ("U1", "U2")
            for arm, seed in (("F", 0), ("FB", 0), ("F", 1), ("FB", 1),
                              ("SH", 0), ("SH", 1), ("ST", 0), ("ST", 1), ("OR", 0), ("OR", 1))]
    return dict(base=names[:7], tuning=names[7], replay=names[8:], primary=names[19:], runs=runs)


def dry_run(session_names, replay_counts):
    plan = schedule(session_names)
    # Check the frozen call surface without importing torch or opening an archive.
    functions = {node.name: node for node in ast.parse(frozen_source()).body
                 if isinstance(node, ast.FunctionDef)}
    if functions["main"].args.args or [arg.arg for arg in functions["load_parts"].args.args] != ["parts"]:
        raise ValueError("unexpected frozen trainer entry point")
    if tuple(replay_counts) != plan["replay"]:
        raise ValueError("expected counts for S8-S23 in order")
    windows = []
    for session, counts in replay_counts.items():
        if (len(counts) != 3 or any(type(n) is not int or n < 0 for n in counts)
                or sum(counts) < 70):
            raise ValueError("fixture requires train/val/pool counts and a nonempty phase C")
        windows.append({"session": session, "phase_a": 24, "phase_b": 45,
                        "phase_c": sum(counts) - 69, "primary": session in plan["primary"]})
    return {"mode": "generated-dry-run", "trainer_blob": PINS[TRAINER], **plan, "windows": windows}


def _load_trainer():
    filename = str(ROOT / TRAINER)
    module = ModuleType("stage2_frozen_t12_trainer")
    module.__file__ = filename
    exec(compile(frozen_source(), filename, "exec"), module.__dict__)
    return module


def fit_base(session_names, base_view, output):
    """Single-process adapter for a future admitted base fit. No real-run CLI.

    base_view is a prepared, immutable directory containing only the seven base archives.
    The original load_parts selects train and val inside each one. No argv overrides.
    """
    base = schedule(session_names)["base"]
    view = Path(base_view).resolve(strict=True)
    archives = sorted(view.glob("t12.*.npz"))
    if tuple(p.stem for p in archives) != base or any(
            not p.is_file() or p.resolve() != p for p in archives):
        raise ValueError("base view must contain exactly the seven admitted base archives")
    out = Path(output).resolve()
    if (out.name != "base" or out.parent.name != "e2-t12" or out.exists() or out.is_relative_to(view)
            or view.is_relative_to(out) or out.is_relative_to(ROOT)):
        raise ValueError("expected a fresh external e2-t12/base output")

    trainer = _load_trainer()
    trainer.DERIVED = view
    trainer.RUN = out
    previous_argv, previous_path = sys.argv, sys.path.copy()
    try:
        sys.argv = [trainer.__file__]
        trainer.main()
    finally:
        sys.argv = previous_argv
        sys.path[:] = previous_path


def generated_roster():
    return [f"t12.2000.01.{day:02d}" for day in range(1, 25)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", required=True)
    parser.parse_args()
    roster = generated_roster()
    counts = {name: (48, 12, 12 + i) for i, name in enumerate(roster[8:])}
    print(json.dumps(dry_run(roster, counts), indent=2))
