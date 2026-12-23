"""Bounded numeric pulls. This entry point only runs the generated validation."""

import os
from pathlib import Path
import sys
from time import perf_counter
from types import SimpleNamespace

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import diagnose as d
from parity import require


def checked_read(pull, timeout, limit):
    samples, times = pull(timeout=timeout, max_samples=limit)
    require(len(samples) == len(times) <= limit, "transport_count")
    return samples, times


def collect(pull, timeout, limit, stats):
    """Use the original wait once. Only drain more after a productive partial pull."""
    deadline = perf_counter() + timeout
    samples, times = checked_read(pull, timeout, limit)
    if not samples or len(samples) == limit:
        return samples, times
    samples, times = list(samples), list(times)
    while len(samples) < limit and perf_counter() < deadline:
        remaining = limit - len(samples)
        more, stamps = checked_read(pull, 0.0, remaining)
        stats["drains"] += 1
        if not more:
            break
        stats["coalesced"] += len(more)
        samples.extend(more)
        times.extend(stamps)
    return samples, times


def bounded(network, stats):
    stats.update(drains=0, coalesced=0)

    class Inlet(network.PylslInlet):
        def pull_chunk(self, timeout, max_samples):
            pull = super().pull_chunk
            if timeout <= 0 or max_samples <= 1 or self.info().is_string:
                return checked_read(pull, timeout, max_samples)
            require(timeout <= .010, "timeout")
            return collect(pull, timeout, max_samples, stats)

    return SimpleNamespace(PylslInlet=Inlet, NTSOutlet=network.NTSOutlet, resolve=network.resolve)


def native():
    require(all(os.getenv(k) == v for k, v in d.CPU.items()), "binding")
    start = perf_counter()
    guard = d.loopback.Isolation()
    done = faults = 0
    with d.loopback.local_lsl(guard) as network:
        for i in range(20):
            if perf_counter() - start >= 110:
                break
            if i % 8 == 0:
                guard.refresh()
            stats = {}
            row = d.attempt(bounded(network, stats), guard, d.LENGTHS[i % len(d.LENGTHS)], i, False)
            row.update(stats, arm="coalesced")
            d.emit(row)
            done += 1
            faults += int(not row["passed"])
            guard.check()
            if row["stage"] in ("setup", "send") or row.get("fault") == "cleanup":
                break
    d.emit(dict(scope="synthetic", attempts=done, faults=faults, elapsed_s=round(perf_counter() - start, 3)))
    return 0 if done == 20 and not faults else 1


if __name__ == "__main__":
    if sys.argv[1:] != ["--native"]:
        sys.exit("Pass --native for generated loopback validation.")
    try:
        sys.exit(native())
    except Exception:
        d.emit(dict(scope="synthetic", stopped=True))
        sys.exit(2)
