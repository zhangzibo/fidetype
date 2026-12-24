"""Local CPU replay of corrected key windows. See decoder.md for the stdin contract."""

from __future__ import annotations

import copy
import hashlib
import json
import math
import re
import sys
import time
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from fidetype.adapters.kt_semg import (
    KEY_VOCAB,
    SAMPLE_RATE_HZ,
    WINDOW_POST_S,
    WINDOW_PRE_S,
    LdaKeyDecoder,
    window_features,
)
from fidetype.trust.adaptive import GuardedUpdateLoop, UpdateRecord
from fidetype.trust.content import CommitGate
from fidetype.trust.provenance import ProvenanceLedger, verify

if not __package__:  # Direct execution under python -I.
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.on_device_learning.replay import (  # noqa: E402
    ALPHA,
    BUDGET,
    CHECK,
    DELTA,
    FIT,
    TRIALS,
    Row,
    Totals,
    controls_ok,
    read_rows,
    require,
)

SCHEMA = "local-key-decoder/1"
FRAMES = round((WINDOW_PRE_S + WINDOW_POST_S) * SAMPLE_RATE_HZ)
Array = NDArray[np.float64]


@dataclass(frozen=True)
class Example:
    unit: str
    window: Array
    key: str


class Reader:
    """One chronological source. Start offsets count samples within each session."""

    def __init__(self, rows: Iterable[Row]):
        self.rows = iter(rows)
        header = next(self.rows)
        require(
            set(header) == {"schema", "held", "channels", "rate_hz"}
            and header["schema"] == SCHEMA
            and type(header["held"]) is list
            and type(header["channels"]) is int
            and 1 <= header["channels"] <= 32
            and header["rate_hz"] == SAMPLE_RATE_HZ
        )
        self.channels = header["channels"]
        self.held = tuple(header["held"])
        require(bool(self.held) and all(type(n) is int and n > 0 for n in self.held))
        self.units: set[str] = set()
        self.windows: set[bytes] = set()
        self.end = 0

    def item(self, session: int, index: int, role: str) -> Example:
        row = next(self.rows)
        require(
            set(row) == {"session", "index", "start", "unit", "role", "window", "key", "label_source"}
            and type(row["session"]) is int and row["session"] == session
            and type(row["index"]) is int and row["index"] == index
            and type(row["start"]) is int and row["start"] >= (self.end if index else 0)
            and row["role"] == role
            and row["label_source"] == ("correction" if role == "fit" else "reference")
            and row["key"] in KEY_VOCAB
            and re.fullmatch("[0-9a-f]{64}", row["unit"]) is not None
            and row["unit"] not in self.units
        )
        values = row["window"]
        require(
            type(values) is list and len(values) == FRAMES
            and all(
                type(frame) is list and len(frame) == self.channels
                and all(type(v) in (float, int) for v in frame)
                for frame in values
            )
        )
        window = np.asarray(values, dtype="<f8")
        require(bool(np.isfinite(window).all()))
        window[window == 0] = 0.0
        fingerprint = hashlib.sha256(window.tobytes()).digest()
        require(fingerprint not in self.windows)
        self.windows.add(fingerprint)
        self.units.add(row["unit"])
        self.end = row["start"] + FRAMES
        return Example(row["unit"], window, row["key"])


def features(window: Array) -> Array:
    return window_features(window, [WINDOW_PRE_S])[0]


@dataclass(frozen=True)
class Decoder:
    model: LdaKeyDecoder
    version: str
    trained_on: tuple[str, ...]

    @classmethod
    def fit(cls, rows: list[Example]) -> Decoder:
        x = np.stack([features(row.window) for row in rows])
        y = np.array([KEY_VOCAB.index(row.key) for row in rows])
        require(len(np.unique(y)) >= 2)
        model = LdaKeyDecoder.fit(x, y)
        digest = hashlib.sha256()
        units = tuple(row.unit for row in rows)
        digest.update("".join(units).encode("ascii"))
        for a in (model.means, model.precision, model.log_prior, model.mu, model.scale):
            require(bool(np.isfinite(a).all()))
            digest.update(a.tobytes())
        return cls(model, digest.hexdigest(), units)

    def predict(self, x: Array) -> tuple[float, str, float]:
        logp = self.model.predict_log_proba(x[None, :])[0]
        require(bool(np.isfinite(logp).all()))
        best = int(np.argmax(logp))
        # Temporal evidence independent of label and posterior confidence.
        early, late = x.reshape(2, -1)
        risk = 1.0 - float(np.mean(np.abs(np.tanh(early - late))))
        require(0.0 <= risk <= 1.0)
        return math.exp(float(logp[best])), KEY_VOCAB[best], risk


def controller(ledger: ProvenanceLedger | None = None) -> GuardedUpdateLoop:
    return GuardedUpdateLoop(
        alpha=ALPHA, delta=DELTA, n_check=CHECK, ledger=ledger,
        commit_gate=CommitGate(max_guard_risk=0.5),
        challenger_test="noninferiority",
    )


def finish(
    loop: GuardedUpdateLoop, decoder: Decoder, uniform: list[Array], shuffled: list[Array]
) -> UpdateRecord:
    require(loop.version == decoder.version)
    loop.check_null_controls(
        uniform=(decoder.predict(x) for x in uniform),
        shuffled=(decoder.predict(x) for x in shuffled),
    )
    decision = loop.finish_update()
    require(
        not decision.unsafe and decision.n_check == CHECK
        and (not decision.accepted or controls_ok(decision.controls))
        and decision.active_version == loop.champion
    )
    return decision


def adapt(
    reader: Reader, day: int, active: Decoder, loop: GuardedUpdateLoop, ledger: ProvenanceLedger
) -> tuple[Decoder, GuardedUpdateLoop, Row]:
    # The before arm checks today's incumbent with identical inputs and starting ACI state.
    before = controller()
    before.aci = copy.deepcopy(loop.aci)
    before.set_champion(active.version, active.trained_on)
    before.start_session(day)
    loop.start_session(day)
    fit = [reader.item(day, i, "fit") for i in range(FIT)]
    candidate = Decoder.fit(fit)
    loop.new_version(candidate.version, candidate.trained_on, kind="decoder")
    for i in range(FIT, FIT + CHECK):
        item = reader.item(day, i, "check")
        x = features(item.window)
        score, key, risk = candidate.predict(x)
        old, old_key, old_risk = active.predict(x)
        loss = float(old_key != item.key)
        before.add_check_item(item.unit, old, loss, text=old_key, guard_risk=old_risk)
        loop.add_check_item(
            item.unit, score, float(key != item.key), text=key, guard_risk=risk,
            champion=(old, loss, old_risk, old_key),
        )
    before.recalibrate()
    loop.recalibrate()
    rng = np.random.default_rng(day)
    shape = (FRAMES, reader.channels)
    uniform = [features(rng.uniform(-1, 1, shape)) for _ in range(TRIALS)]
    shuffled = [features(rng.permutation(item.window, axis=0)) for item in fit]
    baseline = finish(before, active, uniform, shuffled)
    proposal = finish(loop, candidate, uniform, shuffled)
    test = proposal.challenger_test
    require(
        test is not None and test.n == CHECK and test.rule == "decoder"
        and test.method == "noninferiority" and not test.n_unknown
        and proposal.champion_before == active.version
        and proposal.accepted == (proposal.config_id != proposal.parent_config_id)
        and proposal.accepted == (not test.refused and controls_ok(proposal.controls))
    )
    if proposal.accepted:
        active = candidate
        final = proposal
    else:
        # The SDK restored and recalibrated the old decoder. It still needs fresh controls.
        final = finish(loop, active, uniform, shuffled)
        require(final.accepted == baseline.accepted and final.feasible == baseline.feasible)
    require(loop.champion == active.version == loop.version and verify(ledger.entries).ok)
    updates = [e["body"] for e in ledger.entries if e["kind"] == "update"]
    require(len(updates) == 2 * len(loop.updates))
    for record in ([proposal] if final is proposal else [proposal, final]):
        start = 2 * record.index
        a, b = updates[start:start + 2]
        require(
            a["stage"] == "proposed" and a["update_id"] == b["update_id"]
            and b["stage"] == ("accepted" if record.accepted else "rejected")
            and record.accepted == (record.config_id != record.parent_config_id)
        )
    return active, before, {
        "promoted": proposal.accepted,
        "comparison_refused": test.refused,
        "better_only": test.better_only,
        "worse_only": test.worse_only,
        "candidate_null_commits": {c.name: c.n_commit for c in proposal.controls},
        "active_null_commits": {c.name: c.n_commit for c in final.controls},
        "active_gate_accepted": final.accepted,
        "active_threshold_feasible": final.feasible,
    }


@dataclass
class Evaluation(Totals):
    errors: int = 0

    def score(self, loop: GuardedUpdateLoop, decoder: Decoder, x: Array, truth: str) -> None:
        require(loop.version == decoder.version)
        score, key, risk = decoder.predict(x)
        decision = loop.decide(score, text=key, guard_risk=risk)
        wrong = key != truth
        self.items += 1
        self.errors += wrong
        self.commits += decision.commit
        self.wrong += decision.commit and wrong
        loop.observe(decision, float(wrong) if decision.commit else None)

    def report(self) -> Row:
        return {**super().report(), "key_errors": self.errors, "key_error_rate": self.errors / self.items}


def replay(rows: Iterable[Row]) -> Row:
    start = time.process_time()
    reader = Reader(rows)
    ledger = ProvenanceLedger()
    loop = controller(ledger)
    active = Decoder.fit([reader.item(0, i, "base") for i in range(FIT)])
    loop.set_champion(active.version, active.trained_on)
    setup = time.process_time() - start
    report: Row = {"status": "budget_exceeded", "cpu_budget_s": BUDGET, "initial_cpu_s": setup}
    if setup > BUDGET:
        return report
    sessions = []
    before, after = Evaluation(), Evaluation()
    for day, count in enumerate(reader.held, 1):
        start = time.process_time()
        previous = active
        active, shadow, summary = adapt(reader, day, previous, loop, ledger)
        elapsed = time.process_time() - start
        if elapsed > BUDGET:
            return {**report, "adaptation_cpu_s": elapsed}
        sessions.append({**summary, "adaptation_cpu_s": elapsed})
        for i in range(FIT + CHECK, FIT + CHECK + count):
            row = reader.item(day, i, "evaluate")
            x = features(row.window)
            before.score(shadow, previous, x, row.key)
            after.score(loop, active, x, row.key)
    require(next(reader.rows, None) is None)
    aci = loop.aci.report()
    require(not aci["pending"] and not aci["n_missing"])
    return {
        **report, "status": "complete", "sessions": sessions, "ledger_verified": True,
        "before": before.report(), "after": after.report(),
        "active_alarms": loop.n_alarms, "active_aci_observed": aci["n_observed"],
        "active_aci_certificate": aci["certificate"] if math.isfinite(aci["certificate"]) else None,
    }


def example(refuse: bool) -> Iterator[Row]:
    """Two keys with reversed sensor patterns after setup, then optional bad corrections."""
    rng = np.random.default_rng(17)
    held = [20, 20] if refuse else [20]
    yield {"schema": SCHEMA, "held": held, "rate_hz": SAMPLE_RATE_HZ, "channels": 2}
    for day, count in enumerate([0, *held]):
        roles = ["base"] * FIT if not day else ["fit"] * FIT + ["check"] * CHECK + ["evaluate"] * count
        for index, role in enumerate(roles):
            label = index % 2
            pattern = label ^ int(day > 0)
            window = rng.integers(-8, 9, (FRAMES, 2))
            window[:FRAMES // 2, pattern] *= 8
            window[FRAMES // 2:, 1 - pattern] *= 8
            if day == 2 and role == "fit":
                label ^= 1
            yield {
                "session": day, "index": index, "start": index * FRAMES, "role": role,
                "unit": hashlib.sha256(f"example-{day}-{index}".encode()).hexdigest(),
                "key": ("KeyA", "KeyB")[label], "window": window.tolist(),
                "label_source": "correction" if role == "fit" else "reference",
            }


def main() -> int:
    if sys.argv[1:] in (["--help"], ["-h"]):
        print("Usage: decoder.py (--stdin | --demo accept | --demo refuse)")
        return 0
    try:
        args = sys.argv[1:]
        require(args in (["--stdin"], ["--demo", "accept"], ["--demo", "refuse"]))
        rows = read_rows(sys.stdin.buffer) if args == ["--stdin"] else example(args[-1] == "refuse")
        with np.errstate(over="raise", divide="raise", invalid="raise"):
            result = replay(rows)
        result["input"] = "stdin" if args == ["--stdin"] else "generated"
        print(json.dumps(result, allow_nan=False))
        return 0 if result["status"] == "complete" else 2
    except Exception:
        print('{"status":"incomplete"}')
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
