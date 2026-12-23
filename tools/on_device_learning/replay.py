"""Offline replay of corrected, scored candidate lists through the SDK's update gate."""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import math
import re
import sys
import time
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray

from fidetype.adapters.text_nbest import normalise_item
from fidetype.streams.spec import NeuralTextStream
from fidetype.trust.adaptive import GuardedUpdateLoop
from fidetype.trust.dropin import TrustGuard
from fidetype.trust.personal import PersonalTrust
from fidetype.trust.provenance import ProvenanceLedger, verify
from fidetype.utils.binomial import clopper_pearson

FIT, CHECK, TRIALS = 128, 48, 100
ALPHA, DELTA = 0.05, 0.10
BUDGET = 600.0
SCHEMA = "local-guard-replay/1"
Row = dict[str, Any]
Batch = list[Row]


def require(ok: bool) -> None:
    if not ok:
        raise ValueError("invalid replay evidence")


def unique(pairs: list[tuple[str, Any]]) -> Row:
    obj = dict(pairs)
    require(len(obj) == len(pairs))
    return obj


def read_rows(lines: Iterable[bytes]) -> Iterator[Row]:
    """Consume a local projection one line at a time. No source paths or URLs."""
    for line in lines:
        row = json.loads(line.decode("utf-8"), object_pairs_hook=unique)
        require(type(row) is dict)
        yield row


def candidates(rows: Batch) -> Batch:
    require(type(rows) is list and len(rows) > 0)
    result = []
    seen: set[str] = set()
    previous = math.inf
    for item in rows:
        require(
            type(item) is dict
            and set(item) == {"text", "score"}
            and type(item["score"]) in (int, float)
            and math.isfinite(item["score"])
        )
        entry = normalise_item(item)
        text = entry["text"]
        require(
            text == " ".join(text.split())
            and text not in seen
            and entry["score"] <= previous
        )
        previous = entry["score"]
        seen.add(text)
        result.append(entry)
    return result


def public_rows(
    streams: Iterable[NeuralTextStream],
    roster: Iterable[tuple[int, int, str, str]],
    *,
    held: list[int],
    decoder_sha256: str,
    decode: Callable[[NDArray[np.float32]], Batch],
) -> Iterator[Row]:
    """Join ordered public replay streams to an independently verified single-profile roster.

    The frozen local decoder receives only frame scores. The caller must verify
    session boundaries and supply a fresh, stateless decode for every window.
    """
    yield {"schema": SCHEMA, "decoder_sha256": decoder_sha256, "held": held}
    rng = np.random.default_rng(0)
    signature = None
    for stream, (session, index, key, truth) in zip(streams, roster, strict=True):
        stream.validate()
        track = stream.meta["benchmark.track"]
        require(
            track in ("b2t25-t15", "toronto-semg", "emg2qwerty")
            and re.fullmatch("[0-9a-f]{16}", key) is not None
            and stream.meta["benchmark.unit_hash"] == key
            and len(stream.log_probs) > 1
        )
        name = stream.meta.get("decoder.name")
        version = stream.meta.get("decoder.version")
        require(
            all(
                type(value) is str and value.strip().lower() not in ("", "unknown")
                for value in (name, version)
            )
        )
        current = (
            track,
            stream.source,
            stream.vocab_type,
            tuple(stream.vocab),
            stream.blank_id,
            stream.frame_period,
            name,
            version,
            stream.meta.get("decoder.weights_sha256"),
        )
        if signature is None:
            signature = current
        require(current == signature)
        role = "fit" if index < FIT else "check" if index < FIT + CHECK else "evaluate"
        row = {
            "session": session,
            "index": index,
            "role": role,
            "label_source": "reference",
            "truth": truth,
            "unit": hashlib.sha256(f"{track}/{key}".encode()).hexdigest(),
            "nbest": candidates(decode(stream.log_probs.copy())),
        }
        if role == "fit":
            row["shuffled"] = candidates(
                decode(stream.log_probs[rng.permutation(len(stream.log_probs))])
            )
        yield row


class Reader:
    """One ordered replay for a single frozen decoder and one local profile."""

    def __init__(self, rows: Iterable[Row]):
        self.rows = iter(rows)
        header = next(self.rows)
        require(
            set(header) == {"schema", "decoder_sha256", "held"}
            and header["schema"] == SCHEMA
            and re.fullmatch("[0-9a-f]{64}", header["decoder_sha256"]) is not None
        )
        self.decoder = header["decoder_sha256"]
        held = header["held"]
        require(type(held) is list)
        # The producer can retain and mutate its list when iteration resumes.
        self.held = tuple(held)
        require(len(self.held) > 0 and all(type(n) is int and n > 0 for n in self.held))
        self.seen: set[str] = set()

    def item(self, session: int, index: int, role: str) -> tuple[Batch, str, Batch]:
        row = next(self.rows)
        fields = {"session", "index", "role", "unit", "nbest", "truth", "label_source"}
        if role == "fit":
            fields.add("shuffled")
        require(
            set(row) == fields
            and type(row["session"]) is int
            and row["session"] == session
            and type(row["index"]) is int
            and row["index"] == index
            and row["role"] == role
            and re.fullmatch("[0-9a-f]{64}", row["unit"]) is not None
            and row["unit"] not in self.seen
        )
        self.seen.add(row["unit"])
        truth = row["truth"]
        require(
            row["label_source"] in ("reference", "correction")
            and isinstance(truth, str)
            and bool(truth)
            and truth == " ".join(truth.split())
        )
        require(role != "evaluate" or row["label_source"] == "reference")
        return (
            candidates(row["nbest"]),
            truth,
            candidates(row["shuffled"]) if role == "fit" else [],
        )


@dataclass
class Totals:
    items: int = 0
    commits: int = 0
    wrong: int = 0

    def observe(self, guard: TrustGuard, result: Any, truth: str) -> None:
        require(result.action in ("commit", "offer", "withhold"))
        self.items += 1
        if result.action == "commit":
            self.commits += 1
            right = guard.is_right(result, truth)
            require(right is not None)
            self.wrong += not right

    def report(self) -> Row:
        return {
            "items": self.items,
            "commits": self.commits,
            "wrong": self.wrong,
            "coverage": self.commits / self.items,
            "precision": 1 - self.wrong / self.commits if self.commits else None,
            "wrong_commit_rate": self.wrong / self.items,
            "cp95": clopper_pearson(self.wrong, self.items, ndigits=None),
            "point_within_bound": self.wrong / self.items <= ALPHA,
            "fewer_than_ten_commits": self.commits < 10,
        }


def controls_ok(controls: Sequence[Any]) -> bool:
    return (
        len(controls) == 2
        and {c.name for c in controls} == {"uniform", "shuffled"}
        and all(
            c.n == (TRIALS if c.name == "uniform" else FIT)
            and c.passed
            and 0 <= c.n_commit <= c.allowed == math.floor(ALPHA * c.n)
            for c in controls
        )
    )


def initial(reader: Reader, ledger: ProvenanceLedger) -> PersonalTrust:
    xs, labels, nulls = zip(
        *(reader.item(0, i, "fit") for i in range(FIT)), strict=True
    )
    loop = GuardedUpdateLoop(alpha=ALPHA, delta=DELTA, n_check=CHECK, ledger=ledger)
    controller = PersonalTrust.from_calibration(
        "local",
        xs,
        labels,
        alpha=ALPHA,
        delta=DELTA,
        null_inputs=nulls,
        calibrate_kwargs={
            "decoder_name": "local-nbest",
            "decoder_version": reader.decoder,
            "audit_text": False,
            "null_trials": TRIALS,
            "seed": 0,
        },
        loop=loop,
        n_recal=FIT,
        n_check=CHECK,
        recalibrate_every=FIT,
        on_score_drift="ignore",
        on_risk_drift="ignore",
        seed=0,
        null_trials=TRIALS,
    )
    require(controls_ok(controller.guard.sheet.controls))
    return controller


def adapt(
    reader: Reader, session: int, controller: PersonalTrust, ledger: ProvenanceLedger
) -> str:
    before = controller.guard.config_id
    require(controller.n_labels == 0)
    nulls = []
    for i in range(FIT + CHECK):
        x, label, shuffled = reader.item(session, i, "fit" if i < FIT else "check")
        if i < FIT:
            nulls.append(shuffled)
        controller.feedback(controller.decide(x), label)
    require(controller.n_labels == FIT + CHECK and controller.guard.config_id == before)
    controller.null_inputs = nulls
    outcome = controller.maybe_recalibrate(session=session)
    require(outcome is not None and outcome.record is not None)
    rec = outcome.record
    after = controller.guard.config_id
    require(
        outcome.config_id_before == before
        and outcome.config_id_after == after
        and rec.accepted == outcome.accepted == (before != after)
        and not rec.unsafe
        and controller.n_labels == 0
    )
    pair = [e["body"] for e in ledger.entries if e["kind"] == "update"]
    require(
        len(pair) == session * 2
        and pair[-1]["update_id"] == pair[-2]["update_id"]
        and pair[-2]["stage"] == "proposed"
        and pair[-1]["stage"] == ("accepted" if rec.accepted else "rejected")
        and verify(ledger.entries).ok
    )
    if not rec.accepted:
        if not rec.controls:
            if any(
                reason.startswith("calibration refused: NullControlError:")
                for reason in rec.reasons
            ):
                return "null_refused"
            return "calibration_refused"
        return "gate_refused"
    test = rec.challenger_test
    require(
        controls_ok(controller.guard.sheet.controls)
        and controls_ok(rec.controls)
        and rec.n_check == CHECK
        and test is not None
        and test.n == CHECK
        and test.method == "noninferiority"
        and test.rule == "recalibration"
        and not test.refused
    )
    return "accepted" if rec.feasible else "accepted_offer_only"


def snapshot(guard: TrustGuard) -> TrustGuard:
    # PersonalTrust.profile.load_guard uses a temporary file. For this fixed
    # n-best route the guard constructor can reuse the codec entirely in memory.
    require(guard.input_kind == "nbest" and guard.commit_score is None)
    return TrustGuard(guard.config, guard._codec, guard.sheet, audit_text=False)


def replay(rows: Iterable[Row]) -> Row:
    """Adapt once per session. Read the paired evaluation suffix only after the decision."""
    start = time.process_time()
    reader = Reader(rows)
    ledger = ProvenanceLedger()
    controller = initial(reader, ledger)
    setup = time.process_time() - start
    costs: list[float] = []
    if setup > BUDGET:
        return {
            "status": "budget_exceeded",
            "cpu_budget_s": BUDGET,
            "initial_cpu_s": setup,
        }
    outcomes = dict.fromkeys(
        (
            "accepted",
            "accepted_offer_only",
            "null_refused",
            "calibration_refused",
            "gate_refused",
        ),
        0,
    )
    before, after = Totals(), Totals()
    for session, n in enumerate(reader.held, 1):
        start = time.process_time()
        previous = snapshot(controller.guard)
        require(previous.config_id == controller.guard.config_id)
        outcomes[adapt(reader, session, controller, ledger)] += 1
        updated = snapshot(controller.guard)
        require(updated.config_id == controller.guard.config_id)
        costs.append(time.process_time() - start)
        if costs[-1] > BUDGET:
            return {
                "status": "budget_exceeded",
                "cpu_budget_s": BUDGET,
                "initial_cpu_s": setup,
                "adaptation_cpu_s": costs,
            }
        for i in range(n):
            x, truth, _ = reader.item(session, FIT + CHECK + i, "evaluate")
            old = previous.decide(x)
            new = updated.decide(x)
            before.observe(previous, old, truth)
            after.observe(updated, new, truth)
    end = object()
    require(next(reader.rows, end) is end)
    return {
        "status": "complete",
        "initial_cpu_s": setup,
        "adaptation_cpu_s": costs,
        "cpu_budget_s": BUDGET,
        "sessions": len(costs),
        "proposals": outcomes,
        "ledger_verified": True,
        "alpha": ALPHA,
        "accepted_controls_checked": outcomes["accepted"]
        + outcomes["accepted_offer_only"],
        "before": before.report(),
        "after": after.report(),
    }


def example(refuse: bool = False, sessions: int = 1) -> Iterator[Row]:
    """Toy scores with a shift in top-choice accuracy. Optionally fail the last null check."""
    yield {
        "schema": SCHEMA,
        "decoder_sha256": hashlib.sha256(b"toy").hexdigest(),
        "held": [20] * sessions,
    }
    for session in range(sessions + 1):
        count = FIT + CHECK + 20 if session else FIT
        rng = np.random.default_rng(session)
        for i in range(count):
            texts = rng.permutation(["aa", "bb", "cc", "dd"]).tolist()
            gap = rng.uniform(2, 7)
            role = "fit" if i < FIT else "check" if i < FIT + CHECK else "evaluate"
            row = {
                "session": session,
                "index": i,
                "role": role,
                "label_source": "reference",
                "unit": hashlib.sha256(f"{session}/{i}".encode()).hexdigest(),
                "nbest": [{"text": t, "score": -j * gap} for j, t in enumerate(texts)],
                "truth": texts[int(session == 0 and i % 10 < 3)],
            }
            if role == "fit":
                step = 10.0 if session == sessions and refuse else 0.01
                row["shuffled"] = [
                    {"text": t, "score": -j * step}
                    for j, t in enumerate(reversed(texts))
                ]
            yield row


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--demo", choices=("accept", "refuse"))
    mode.add_argument("--stdin", action="store_true", help="local UTF-8 JSON Lines")
    args = parser.parse_args(argv)
    try:
        with (
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            rows = (
                read_rows(sys.stdin.buffer)
                if args.stdin
                else example(args.demo == "refuse")
            )
            report = replay(rows)
            output = json.dumps(report, allow_nan=False)
    except Exception:  # noqa: BLE001 - private input errors must never reach the terminal
        print('{"status":"incomplete"}')
        return 2
    print(output)
    return 0 if report["status"] == "complete" else 2


if __name__ == "__main__":
    raise SystemExit(main())
