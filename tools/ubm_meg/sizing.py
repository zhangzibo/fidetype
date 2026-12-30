"""P19-10 prospective CPU Base sizing only. No loading, fitting or execution authority.

Before measure(), independently pin release.inventory_digest and selection_digest
for one fixed SDK participant and ALL their ordered (block ordinal, trial index)
training pairs, including aliases. Only label-free inventory metadata spans roles.
geometry(ordinal) returns (observed ordinal, n200, verified positions).
read_train(request) returns (observed request, float32 [306, hi-lo]) for
request = (ordinal, trial index, lo, hi), half-open processed 200 Hz ticks.
Require an authenticated, train-isolated provider. Never hand it a mixed block,
process other splits then crop, or upsample the 100 Hz cache. If isolated Base
processing cannot be verified, stop. encode is a frozen CPU token callable.

Supply positive wall-ns and process high-water byte ceilings. Checks are
cooperative. Use a fresh externally limited process. Peaks are cumulative
since process start, not per-arm allocations. Arm time includes provider calls,
encoding and pooling, excludes prior loading and shared inventory/geometry
setup. Pooled bytes count outputs discarded immediately. No extrapolation.
Rights, alignment, processor parity, model pins, actual thread enforcement,
registration and separate CPU approval remain upstream. Noncommercial research.
"""
from functools import cache
import os
import sys
from time import perf_counter_ns

import numpy as np

from . import base, release, study
from .study import check


def selection_digest(inventory_sha256, participant, pairs):
    """Independent publisher only. Keep this receipt and all inputs private."""
    return release._digest(["ubm-sizing-v1", inventory_sha256, participant, pairs])


@cache
def _windows_reader():
    """Bind GetProcessMemoryInfo once, without caching the measurement."""
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD),
                    ("peak", ctypes.c_size_t), ("rest", ctypes.c_size_t * 7)]

    read = ctypes.WinDLL("psapi").GetProcessMemoryInfo
    read.argtypes = (wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD)
    read.restype = wintypes.BOOL

    def sample():
        info = Counters()
        info.cb = ctypes.sizeof(info)
        check(read(wintypes.HANDLE(-1), ctypes.byref(info), info.cb))
        return info.peak

    return sample


def _peak_bytes():
    if sys.platform == "win32":
        return _windows_reader()()
    check(sys.platform in ("linux", "darwin"))
    import resource
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1024 if sys.platform == "linux" else 1)


def _pool(item, geometry, encode, read_train, mark):
    n200, pos = geometry
    trial = item.trial
    origins = tuple(dict.fromkeys(2 * k // study.STRIDE * study.STRIDE for k in trial.key_abs))
    calls = reads = 0

    def tokens(**kw):
        nonlocal calls
        check(calls < len(origins))
        mark()
        result = encode(**kw)
        mark()
        calls += 1
        return result

    def processor(key, *, starts, duration):
        nonlocal reads
        check(key == (item.ordinal, trial.trial_idx) and reads == calls < len(origins))
        origin = origins[reads]
        start = min(origin, n200 - study.WINDOW)
        check(starts == [start / 200] and duration == 8)
        # Study clips after calling the processor. Request only ticks that
        # survive that clipping, even at EOF when physical starts coincide.
        lo = max(origin, 2 * trial.start)
        hi = min(origin + study.WINDOW, 2 * trial.end, n200)
        check(start <= lo < hi <= start + study.WINDOW)
        check(all(t.split == "train" or 2 * t.end <= lo or hi <= 2 * t.start for t in item.block.trials))
        request = (*key, lo, hi)
        mark()
        observed, values = read_train(request)
        mark()
        check(type(observed) is tuple and all(type(i) is int for i in observed) and observed == request)
        check(type(values) is np.ndarray and values.dtype == np.float32
              and values.shape == (study.CHANNELS, hi - lo) and np.isfinite(values).all())
        x = np.full((1, study.CHANNELS, study.WINDOW), np.nan, np.float32)
        x[0, :, lo-start:hi-start] = values
        reads += 1
        return dict(x=x, channel_positions=pos)

    mark()
    if read_train is None:
        pooled = study.pooled_keys(item, n200, pos, tokens, timing=True)
    else:
        pooled = study.pooled_keys(item, n200, pos, tokens, processor=processor,
                                   recording=(item.ordinal, trial.trial_idx))
        check(reads == len(origins))
    check(calls == len(origins) and type(pooled) is np.ndarray and pooled.dtype == np.float16
          and pooled.shape == (len(trial.key_abs), 4 * study.WIDTH) and np.isfinite(pooled).all())
    return calls, pooled.nbytes


def measure(index, blocks, *, participant, inventory_sha256, selection_sha256,
            geometry, read_train, encode, max_elapsed_ns, max_peak_bytes):
    """Return only complete aggregate costs for ubm and ubm_timing, or raise."""
    try:
        check(all(os.environ.get(k) == v for k, v in base.LIMITS.items()))
        check(all(type(v) is int and v > 0 for v in (max_elapsed_ns, max_peak_bytes)))
        check(type(participant) is str and type(selection_sha256) is str)
        check(all(map(callable, (geometry, read_train, encode))))
        start = last = perf_counter_ns()
        peak = 0
        check(type(start) is int and start >= 0)

        def mark():
            nonlocal last, peak
            memory, now = _peak_bytes(), perf_counter_ns()
            check(type(memory) is int and 0 < memory <= max_peak_bytes and memory >= peak)
            check(type(now) is int and last <= now and now - start < max_elapsed_ns)
            peak, last = memory, now
            return now

        mark()
        inventory = release.Inventory(index, blocks, expected=inventory_sha256)
        arms = {}
        for arm in ("ubm", "ubm_timing"):
            rows = tuple(x for x in inventory.fit("train", arm).items if x.person == participant)
            check(rows and all(x.trial.split == "train" for x in rows))
            pairs = tuple((x.ordinal, x.trial.trial_idx) for x in rows)
            check(selection_digest(inventory_sha256, participant, pairs) == selection_sha256)
            arms[arm] = rows

        layouts = {}
        for ordinal in dict.fromkeys(x.ordinal for x in arms["ubm"]):
            mark()
            observed, length, positions = geometry(ordinal)
            mark()
            check(type(observed) is int and observed == ordinal)
            layouts[ordinal] = length, study._numpy(positions).copy()

        report = {}
        for arm, rows in arms.items():
            begin = mark()
            keys = windows = size = 0
            for item in rows:
                length, pos = layouts[item.ordinal]
                n, count = _pool(item, (length, pos.copy()), encode, read_train if arm == "ubm" else None, mark)
                keys += len(item.trial.key_abs)
                windows += n
                size += count
                mark()
            elapsed = mark() - begin
            check(elapsed > 0)
            report[arm] = dict(trials=len(rows), keys=keys, windows=windows, pooled_bytes=size,
                               elapsed_ns=elapsed, keys_per_second=keys * 1e9 / elapsed,
                               windows_per_second=windows * 1e9 / elapsed, peak_process_bytes=peak)
        return dict(arms=report, elapsed_ns=mark() - start, peak_process_bytes=peak)
    except Exception:
        # Provider diagnostics can contain private identities. Never return a partial arm.
        pass
    raise ValueError("incomplete CPU sizing pass")
