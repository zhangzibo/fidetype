"""T12 stage 2 trainer boundary and generated rehearsal. Only --dry-run is public.

The private base-fit function is for a separately reviewed queue integration.
This module neither grants admission nor launches a replay. See amendment.md.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
from dataclasses import asdict, dataclass
from fractions import Fraction
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
E2 = "experiments/2026-11-23-e2-self-teaching-t15/"
SNAPSHOT = "3b0ba5be58e8d7b074e7bd53885ed65c1ab9bbc1"
PINS = {
    "t12_stage2_wrapper.py": "aaa5b9eb758bc0f238df37e00345692e2a871ecc",
    "config.json": "e0304c37b0467ee72bc02ae6e2f13667ca658982",
    "amendment-1.md": "0d97c6d51ece738dd15727353bf620aab83b260d",
    "amendment-2.md": "504099307e35996abff1b8ee2295d19c255d80e5",
    "amendment-3.md": "eb55bd4e63c713d65ea572af161dbf20502239b5",
    "e2.py": "67f75bb30f6ce3c50420b8981f1a9004f07a8b27",
}
PARTS = ("train", "val", "pool")
MIN_COMMITS = 45
LR = (0.0001, 0.0003)


def require(condition: bool, reason: str) -> None:
    if not condition:
        raise ValueError(reason)


def _source(name: str) -> bytes:
    raw = subprocess.check_output(
        ["git", "--no-replace-objects", "cat-file", "blob", f"{SNAPSHOT}:{E2}{name}"],
        cwd=ROOT, env=dict(os.environ, GIT_NO_LAZY_FETCH="1"),
    )
    blob = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
    require(blob == PINS[name], "stage two source mismatch")
    return raw


def sources() -> tuple[ModuleType, dict[str, Any]]:
    """Load only the pinned adapter. Never import the T15 launch or replay modules."""
    files = {name: _source(name) for name in PINS}
    adapter = ModuleType("frozen_stage2")
    adapter.__file__ = str(ROOT / E2 / "t12_stage2_wrapper.py")
    exec(compile(files["t12_stage2_wrapper.py"], adapter.__file__, "exec"), vars(adapter))
    return adapter, json.loads(files["config.json"])


@dataclass(frozen=True)
class Session:
    name: str
    counts: tuple[int, int, int]
    partitions: tuple[str, str, str]
    archive: str
    eligible: tuple[tuple[int, ...], tuple[int, ...], tuple[int, ...]]

    @property
    def sizes(self) -> tuple[int, int, int]:
        train, val, pool = self.eligible
        return len(train), len(val), len(pool)


def fingerprint(rows: tuple[Session, ...]) -> str:
    body = json.dumps([asdict(r) for r in rows], sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(body.encode()).hexdigest()


def layout(adapter: ModuleType, rows: tuple[Session, ...], expected: str) -> dict[str, Any]:
    """Compare to a separately supplied manifest digest. This cannot establish its provenance."""
    require(fingerprint(rows) == expected, "manifest changed")
    schedule = adapter.schedule(tuple(row.name for row in rows))
    seen: set[str] = set()
    for day, row in enumerate(rows):
        require(len(row.partitions) == len(row.counts) == len(row.eligible) == 3, "partition layout")
        for digest in (*row.partitions, row.archive):
            require(bool(re.fullmatch("[0-9a-f]{64}", digest)) and digest not in seen, "partition identity")
            seen.add(digest)
        require(all(type(n) is int and n > 0 for n in row.counts), "empty partition")
        require(row.counts[0] >= 20, "normalisation window")
        for n, indices in zip(row.counts, row.eligible, strict=True):
            require(all(type(i) is int and 0 <= i < n for i in indices)
                    and tuple(sorted(set(indices))) == indices, "trial order")
        if day >= 7:
            require(sum(row.sizes) >= 70, "empty phase C")
        else:
            require(min(row.sizes[:2]) > 0, "empty base training or validation")
    return schedule


def check_start(completed: tuple[str, ...], used_seconds: float, *, rented: bool = False) -> None:
    """Necessary arithmetic checks only. The queue must independently authenticate the ledger."""
    required = {f"{arm}-U1-s{seed}" for arm in ("F", "FB", "SH", "ST", "OR", "CR", "FBX") for seed in (0, 1)}
    require(required.issubset(completed) and len(set(completed)) == len(completed), "incomplete T15 U1")
    require(type(rented) is bool and type(used_seconds) in (int, float) and math.isfinite(used_seconds)
            and 0 <= used_seconds <= ((30 if rented else 90) - 8) * 3600, "insufficient budget")


def check_terminal(status: dict[str, Any], metrics: list[dict[str, Any]]) -> None:
    """Apply v2 patience and the E2 last-step stop. Do not select a better earlier PER."""
    require(1 <= len(metrics) <= 120 and type(status["epoch"]) is int and status["epoch"] == len(metrics),
            "base epoch mismatch")
    best, bad = math.inf, 0
    for epoch, row in enumerate(metrics, 1):
        require(type(row["epoch"]) is int and row["epoch"] == epoch and bad < 20, "base epoch sequence")
        for key in ("val_per", "val_loss", "train_loss"):
            require(type(row[key]) in (int, float) and math.isfinite(row[key]), "non-finite base")
        per = row["val_per"]
        require(per >= 0, "invalid PER")
        bad = 0 if per < best else bad + 1
        best = min(best, per)
    require((bad == 20 and status["status"] == "early_stopped") or
            (bad < 20 and len(metrics) == 120 and status["status"] == "done"), "incomplete base")
    require(type(status["bad"]) is int and status["bad"] == bad and type(status["best_epoch"]) is int
            and status["best_epoch"] == len(metrics) - bad and type(status["best_per"]) in (int, float)
            and status["best_per"] == best, "inconsistent validation history")
    require(metrics[-1]["val_per"] <= 0.30, "base stop")


def fit_base(rows: tuple[Session, ...], expected: str, view: Path, output: Path,
             *, completed: tuple[str, ...], used_seconds: float, rented: bool = False) -> Path:
    """For an external, already authorized supervisor in a dedicated process only.

    The supervisor owns the independent manifest, immutable staging and job permissions.
    No CLI accepts these arguments. Never replace the frozen trainer's main or configuration.
    """
    check_start(completed, used_seconds, rented=rented)
    adapter, _ = sources()
    plan = layout(adapter, rows, expected)
    require(output.resolve() == output and output.parts[-3:] == ("derived", "e2-t12", "base")
            and not output.exists() and not output.is_symlink(), "fresh output")
    require(view.resolve(strict=True) == view and view.is_dir() and not view.is_relative_to(ROOT), "base view")
    require(sorted(p.name for p in view.iterdir()) == [name + ".npz" for name in plan["base"]], "base only")
    for row in rows[:7]:
        path = view / (row.name + ".npz")
        require(path.resolve(strict=True) == path and path.is_file(), "regular base archive")
        with path.open("rb") as stream:
            require(hashlib.file_digest(stream, "sha256").hexdigest() == row.archive, "base archive changed")
    adapter.fit_base(tuple(row.name for row in rows), view, output)
    status = json.loads((output / "status.json").read_text(encoding="utf-8"))
    with (output / "metrics.jsonl").open(encoding="utf-8") as stream:
        check_terminal(status, [json.loads(line) for line in stream])
    batches = (sum(row.sizes[0] for row in rows[:7]) + 63) // 64
    require(type(status["step"]) is int and status["step"] == batches * status["epoch"], "base step mismatch")
    checkpoint = output / "latest.pt"
    require(checkpoint.is_file() and checkpoint.resolve() == checkpoint and checkpoint.stat().st_size > 0,
            "missing final checkpoint")
    return checkpoint


def pre_replay(decisions: tuple[bool, ...], n_s7: int) -> None:
    """Require one actual start-guard commit flag per S7 item, in stream order."""
    require(type(n_s7) is int and n_s7 >= 70 and len(decisions) == n_s7
            and all(type(x) is bool for x in decisions), "incomplete calibration")
    require(sum(decisions) >= MIN_COMMITS, "insufficient calibration commits")


def choose_grid(cells: dict[float, dict[int, tuple[int, int]]], n_s7: int) -> tuple[float, int]:
    """S7 FB-U1-s0 live C (edits, words) per zero-based item by LR. Both night lengths tie."""
    require(set(cells) == set(LR), "incomplete grid")
    require(type(n_s7) is int and n_s7 >= 70, "empty phase C")
    scores = {}
    for lr, rows in cells.items():
        require(len(rows) == n_s7 - 69 and all(type(i) is int and 69 <= i < n_s7 for i in rows), "missing C item")
        for edits, words in rows.values():
            require(type(edits) is int and edits >= 0 and type(words) is int and words > 0, "undefined WER")
        scores[lr] = Fraction(sum(e for e, _ in rows.values()), sum(w for _, w in rows.values()))
    a, b = (cells[lr] for lr in LR)
    require(all(a[i][1] == b[i][1] for i in a), "unpaired word counts")
    return min((scores[lr], lr, steps) for lr in LR for steps in (150, 300))[1:]


Item = tuple[int, str, int]


def items(day: int, row: Session) -> tuple[Item, ...]:
    return tuple((day, part, i) for part, indices in zip(PARTS, row.eligible, strict=True) for i in indices)


def check_fit(day: int, phase: str, training: set[Item], stream: tuple[Item, ...],
              previous: set[Item], held: set[Item]) -> None:
    """Check exact identity sets before a fit, including the source of shuffled labels."""
    require(phase in ("day", "nightly") and 7 <= day < 24, "fit phase")
    require(all(8 <= d < day for d, _, _ in previous), "future or tuning history")
    require(all(d == day for d, _, _ in stream) and len(stream) >= 70, "wrong stream")
    permitted = set(stream[:24]) if phase == "day" else previous.union(stream)
    require(training <= permitted and training.isdisjoint(held), "fit leakage")


def _exercise(rows: tuple[Session, ...], name: str, cfg: dict[str, Any], *, tuning: bool = False) -> int:
    """Exercise fit routing with one generated eligible label per item. No model or guard decisions."""
    arm, _, seed = name.split("-")
    pool: set[Item] = set()
    held: set[Item] = set()
    fits = 0
    for day in ([7] if tuning else range(8, 24)):
        stream = items(day, rows[day])
        if arm == "F":
            continue
        if arm == "CR":
            for index, key in enumerate(stream):
                if np.random.default_rng([int(seed[1:]), day, index, 33]).random() < cfg["arms"]["CR"]["holdout_share"]:
                    held.add(key)
        phase_a = set(stream[:24]) - held
        check_fit(day, "day", phase_a, stream, pool, held)
        fits += 1
        if not tuning:
            nightly = pool.union(stream) - held
            check_fit(day, "nightly", nightly, stream, pool, held)
            pool = nightly
            fits += 1
    return fits


def fixture(adapter: ModuleType) -> tuple[Session, ...]:
    # Generated stand-ins exercise digest checks. They identify no archives or recordings.
    def token(name: str, part: str) -> str:
        return hashlib.sha256(f"fixture/{name}/{part}".encode()).hexdigest()

    return tuple(Session(name, (48, 12, 12 + i), (token(name, "train"), token(name, "val"), token(name, "pool")),
                         token(name, "archive"), (tuple(range(48)), tuple(range(12)), tuple(range(12 + i))))
                 for i, name in enumerate(adapter.generated_roster()))


def dry_run() -> dict[str, Any]:
    adapter, cfg = sources()
    rows = fixture(adapter)
    plan = layout(adapter, rows, fingerprint(rows))
    original = adapter.dry_run(tuple(row.name for row in rows), {r.name: r.sizes for r in rows[8:]})
    require(plan["runs"] == cfg["run_order"], "original plan order")
    order = cfg["execution_order"]
    require(order == plan["runs"][:10] + cfg["secondary_runs"][:2] + plan["runs"][10:] + cfg["secondary_runs"][2:],
            "secondary order")
    n = sum(rows[7].sizes)
    pre_replay((True,) * MIN_COMMITS + (False,) * (n - MIN_COMMITS), n)
    grid = {}
    for lr in LR:
        require(_exercise(rows, "FB-U1-s0", cfg, tuning=True) == 1, "unexpected tuning fit")
        grid[lr] = {i: (i % 2, 3) for i in range(69, n)}
    require(choose_grid(grid, n) == (LR[0], 150), "grid tie")
    fits = {name: _exercise(rows, name, cfg) for name in order}
    return {
        "mode": "generated-dry-run", "trainer_blob": original["trainer_blob"],
        "base": list(range(7)), "tuning": 7, "replay": list(range(8, 24)), "primary": list(range(19, 24)),
        "fixture_windows": [[w["phase_a"], w["phase_b"], w["phase_c"]] for w in original["windows"]],
        "execution_order": order, "planned_fit_slots": fits,
        "measured_runs": 0, "admission_checked": False, "training_started": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--dry-run", action="store_true", required=True)
    parser.parse_args()
    print(json.dumps(dry_run(), allow_nan=False))
