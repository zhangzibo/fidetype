"""Aggregate KT offer replay for one isolated calibration phase. See calibration.md."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any, NoReturn, cast

import numpy as np
from numpy.typing import NDArray

from fidetype.adapters.kt_semg import KEY_VOCAB
from fidetype.live.runner import nbest_of_frames
from fidetype.trust import dropin

if __package__:
    from . import gate
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import gate

Matrix = NDArray[np.float64]
GUARD_SHA256 = "fe739d4ce7eeb1090f9430799cc4ab806a09a28f76cd4471043988476872c280"
SEED = 3305
DRAWS = 300
SCHEMA = "kt-offer-calibration/1"


def _check_guard(guard: dropin.TrustGuard) -> None:
    sh = guard.sheet
    if (guard.config_id != gate.CONFIG or guard.offer_gates != () or guard.input_kind != "nbest"
            or sh is None or sh.config_id != gate.CONFIG or sh.input_kind != "nbest"
            or (sh.n_items, sh.n_fit, sh.n_policy, sh.n_ltt, sh.seed) != (173, 43, 65, 65, 0)
            or sh.null_max_commit_rate != 0.05 or sh.ltt_commits != 0
            or sorted((c.name, c.n, c.n_commit) for c in sh.controls)
            != [("shuffled", 173, 0), ("uniform", 300, 0)]):
        raise ValueError("unexpected KT baseline")


def _frames(bursts: Iterable[object]) -> list[Matrix]:
    phase = []
    for burst in bursts:
        x = gate._snapshot(burst)
        if x is None:
            raise ValueError("invalid calibration matrix")
        phase.append(x)
    if not phase:
        raise ValueError("empty calibration phase")
    return phase


def _shuffled(phase: list[Matrix]) -> Iterable[Matrix]:
    pool = np.concatenate(phase)
    rng = np.random.default_rng(SEED)
    for x in phase:
        yield pool[rng.integers(len(pool), size=len(x))]


def _retention(before: int, after: int) -> dict[str, Any]:
    if type(before) is not int or type(after) is not int or not 0 <= after <= before:
        raise ValueError("inconsistent offers")
    required = (85 * before + 99) // 100
    return {"before": before, "after": after, "required": required,
            "met": before > 0 and after >= required}


def _measure(guard: dropin.TrustGuard, matrices: Iterable[Matrix]) -> dict[str, Any]:
    # No arm, metadata, text or expected count enters the paired path.
    n = before = after = unsupported = 0
    lengths = {key: [0, 0, 0] for key in ("1-5", "6-11", "12+")}
    for x in matrices:
        old, new = gate.paired_decision(guard, x)
        if old is not new and not (
            old.action == "offer" and new.action == "withhold" and new.raw_action == "ABSTAIN"
            and new.config_id == old.config_id and new.seq == old.seq
            and not new.choices and new.text is None and not new.event
            and new.n_words_committed is None and new.complete is None
        ):
            raise ValueError("unexpected decision change")
        # The pinned KT guard never commits. Even an unchanged commit is baseline drift.
        if old.action == "commit":
            raise ValueError("unexpected KT commit")
        n += 1
        before += old.action == "offer"
        after += new.action == "offer"
        # Same support test as gate._evaluate, without repeating its 99 permutations.
        unsupported += len(x) < 6 or gate._profiles(x) is None
        bucket = lengths["1-5" if len(x) < 6 else "6-11" if len(x) < 12 else "12+"]
        bucket[0] += 1
        bucket[1] += old.action == "offer"
        bucket[2] += new.action == "offer"
    return {"n": n, "original_offers": before, "offers": after, "vetoed": before - after,
            "original_withheld": n - before, "withheld": n - after,
            "unsupported": unsupported, "original_commits": 0, "commits": 0,
            "by_frames": {k: {"n": size, "original_offers": m, "offers": kept}
                          for k, (size, m, kept) in lengths.items()}}


def _legacy(guard: dropin.TrustGuard, phase: list[Matrix]) -> dict[str, int]:
    # The SDK's n-best control strips confidences and ties the scores. It
    # has no matrix counterpart, so never credit the candidate with a veto.
    lists = [nbest_of_frames(x, np.arange(len(x)) * 0.25) for x in phase]
    control, = dropin._run_controls(guard, lists, "nbest", np.random.default_rng(SEED), DRAWS, 0.05, None)
    if control.name != "uniform" or control.n != DRAWS or control.n_commit or control.n_offer is None:
        raise ValueError("unexpected list control")
    return {"n": control.n, "original_offers": control.n_offer, "original_commits": control.n_commit}


def replay(guard: dropin.TrustGuard, bursts: Iterable[object], expected_offers: Sequence[int]) -> dict[str, Any]:
    """Supply only the ordered fresh calibration phase and independent baseline counts."""
    _check_guard(guard)
    phase = _frames(bursts)
    indices = np.random.default_rng(SEED).integers(len(phase), size=DRAWS)
    flat = (np.full_like(phase[i], -math.log(len(KEY_VOCAB))) for i in indices)
    real = _measure(guard, phase)
    uniform = _measure(guard, flat)
    shuffled = _measure(guard, _shuffled(phase))
    legacy = _legacy(guard, phase)
    if ([real["n"], uniform["n"], shuffled["n"]] != [len(phase), DRAWS, len(phase)]
            or any(type(k) is not int for k in expected_offers)
            or list(expected_offers) != [r["original_offers"] for r in (real, uniform, shuffled, legacy)]):
        raise ValueError("calibration inventory or baseline mismatch")
    controls = [dropin.ControlResult(name, "", row["n"], row["commits"], row["n"] // 20, row["offers"])
                for name, row in (("uniform_frames", uniform), ("shuffled", shuffled))]
    check = dropin.offer_control(real["n"], real["offers"], controls, rate=0.05, max_ratio=0.5, p_max=0.05)
    # Only use the per-control rows. The SDK's generic rule string describes LTT.
    return {"scope": "calibration only", "seed": SEED, "real": real, "uniform_frames": uniform,
            "shuffled": shuffled, "legacy_equal_score_ungated_only": legacy,
            "retention": _retention(real["original_offers"], real["offers"]),
            "null_checks": check["controls"], "nulls_met": check["passed"],
            "limits": "Shared windows. No held-out or legacy gated result. No certification."}


def _header(fields: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(fields)
    if len(result) != len(fields):
        raise ValueError("duplicate calibration field")
    return result


def _read(path: Path, digest: str) -> list[Matrix]:
    with path.open("rb") as stream:
        data = stream.read(32 * 1024 * 1024 + 1)
    if len(data) > 32 * 1024 * 1024 or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("unexpected phase file")
    rows = iter(data.decode("utf-8").splitlines())
    header = json.loads(next(rows, ""), object_pairs_hook=_header)
    count = header["bursts"]
    if (type(count) is not int or count <= 0
            or header != {"schema": SCHEMA, "columns": list(KEY_VOCAB), "bursts": count}):
        raise ValueError("invalid calibration header")
    phase = []
    for row in rows:
        matrix = json.loads(row)
        if (type(matrix) is not list or not matrix or any(type(r) is not list or len(r) != len(KEY_VOCAB)
                or any(type(v) not in (int, float) for v in r) for r in matrix)):
            raise ValueError("invalid matrix")
        phase.append(np.asarray(matrix, dtype=np.float64))
    if len(phase) != count:
        raise ValueError("incomplete calibration")
    return phase


def _demo() -> dict[str, Any]:
    # A generated always-offer stand-in. No fitted assets and no calibration fit.
    def decide(items: list[dict[str, Any]], input_scale: str | None = None) -> dropin.TrustResult:
        return dropin.TrustResult("offer", None, tuple(item["text"] for item in items), 0.5, 0.5,
                                  "generated", "OFFER", gate.CONFIG, 0)

    sheet = SimpleNamespace(config_id=gate.CONFIG, n_items=173, n_fit=43, n_policy=65, n_ltt=65,
                            input_kind="nbest", null_max_commit_rate=0.05, seed=0, ltt_commits=0,
                            controls=(dropin.ControlResult("uniform", "", 300, 0, 15),
                                      dropin.ControlResult("shuffled", "", 173, 0, 8)))
    stub = SimpleNamespace(sheet=sheet, input_kind="nbest", config_id=gate.CONFIG, offer_gates=(),
                           _decide_quiet=decide)
    wave = np.cos(2 * np.pi * np.arange(31) / 31)
    x = np.stack([np.r_[2., np.roll(wave, i)] for i in range(31)])
    x -= np.logaddexp.reduce(x, axis=1)[:, None]
    phase = [x[:4], x[:10], x[:16], x]
    report = replay(cast(dropin.TrustGuard, stub), phase, [4, DRAWS, 4, DRAWS])
    return dict(report, scope="generated demo with an always-offer stub")


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise ValueError("invalid arguments")


def main(argv: Sequence[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    try:
        if list(argv) == ["--demo"]:
            result = _demo()
        else:
            parser = _Parser(description=__doc__, allow_abbrev=False, epilog="Use --demo alone for generated input.")
            parser.add_argument("--calibration", type=Path, required=True)
            parser.add_argument("--sha256", required=True)
            parser.add_argument("--guard", type=Path, required=True)
            parser.add_argument("--expected-offers", type=int, nargs=4, required=True)
            args = parser.parse_args(argv)
            phase = _read(args.calibration, args.sha256)
            if hashlib.sha256(args.guard.read_bytes()).hexdigest() != GUARD_SHA256:
                raise ValueError("unexpected guard")
            guard = dropin.load(args.guard, offer_gate=False)
            if hashlib.sha256(args.guard.read_bytes()).hexdigest() != GUARD_SHA256:
                raise ValueError("guard changed")
            result = replay(guard, phase, args.expected_offers)
        output = json.dumps(result, allow_nan=False, sort_keys=True)
    except Exception:
        print("KT calibration replay refused. No result.", file=sys.stderr)
        return 2
    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
