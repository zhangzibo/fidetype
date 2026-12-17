"""Read-only P4-40 replay. Aggregate counts only. See plan.md."""
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import json
import os
from pathlib import Path
import runpy
import sys

import numpy as np

from fidetype.signal import preset
from fidetype.signal.stages import BandPass, CommonAverage, Notch

FS, CHANNELS, SECONDS, START = 256, 32, 136, 65
BURSTS = (65, 77, 89, 101, 113, 125)
LEVELS = (20, 100, 500)
SHAPES = ("steady", "varying")
CUTS = (0.5, 0.25)
HERE = Path(__file__).resolve().parent


def require(ok):
    if not ok:
        raise ValueError("replay integrity check failed")


def timing():
    age = np.arange(START, SECONDS)[:, None] - np.asarray(BURSTS)
    on = ((age >= 0) & (age < 6)).any(axis=1)
    first = (age == 0).any(axis=1)
    offset = (age == 6).any(axis=1)
    return dict(exposed=on, onset=first, later=on & ~first,
                offset=offset, other=~(on | offset))


def addition(shape, level):
    require(shape in SHAPES and level in LEVELS)
    x = np.zeros((SECONDS * FS, CHANNELS))
    t = np.arange(6 * FS)[:, None] / FS
    for b, start in enumerate(BURSTS):
        phase = 2 * np.pi * ((np.arange(CHANNELS) + 7*b) % 32) / 32
        y = level * np.sin(2*np.pi*60*t + phase)
        if shape == "varying":
            y *= (1 + np.cos(np.pi*t)) / 2
        x[start*FS:(start+6)*FS] = y
    return x


def pipeline():
    return preset("eeg-research", FS, CHANNELS, line_hz=60, unit="uV")


def evaluate(x):
    pipe = pipeline()
    pipe.reset()
    y = x
    filtered = None
    for i, stage in enumerate(pipe.stages):
        if isinstance(stage, CommonAverage):
            require(i >= 2 and isinstance(pipe.stages[i-2], Notch)
                    and isinstance(pipe.stages[i-1], BandPass))
            filtered = y.copy()
        y = stage.process(y)
    require(filtered is not None and y.shape == x.shape and np.isfinite(y).all())
    reports = pipe.flags()
    require(len(reports) == SECONDS)
    for i, r in enumerate(reports):
        require(not r.partial and r.start == i*FS and r.n == FS
                and r.line_residual is not None and r.line_residual.shape == (CHANNELS,)
                and np.isfinite(r.line_residual).all()
                and np.array_equal(r.line_noisy, r.line_residual >= 0.5))
    return filtered, np.stack([r.line_residual for r in reports[START:]])


def rms_delta(clean, mixed, added):
    delta = mixed - clean
    filters = [s for s in pipeline().stages if isinstance(s, (Notch, BandPass))]
    require(len(filters) == 2)
    expected = added
    for s in filters:
        s.reset()
        expected = s.process(expected)
    require(np.allclose(delta, expected, rtol=1e-6, atol=1e-5))
    blocks = delta[START*FS:].reshape(SECONDS-START, FS, CHANNELS)
    return np.sqrt(np.mean(blocks**2, axis=1))


def pair(a, b):
    require(a.shape == b.shape)
    both = int((a & b).sum())
    return Counter(both=both, untouched_only=int(a.sum()) - both,
                   mixed_only=int(b.sum()) - both, neither=int((~(a | b)).sum()))


def flags(row, mask):
    return Counter(flagged=int(row[mask].sum()), total=int(row[mask].size))


def record(table, base, mixed, rms):
    t = timing()
    for name in ("offset", "other"):
        table.setdefault(name, Counter()).update(flags(mixed, t[name]))
    masks = dict(low=rms <= 1, middle=(rms > 1) & (rms < 10), high=rms >= 10)
    require(np.all(sum(masks.values()) == 1))
    for name in ("exposed", "onset", "later"):
        window = t[name][:, None]
        for label, m in {"all": np.ones_like(rms, dtype=bool), **masks}.items():
            use = window & m
            table.setdefault(name + "_" + label, Counter()).update(pair(base[use], mixed[use]))


def misses(p):
    return p["neither"], p["neither"] + p["mixed_only"]


def describe(p):
    k, n = misses(p)
    return dict(p, missed=k+p["untouched_only"], total=sum(p.values()),
                paired_missed=k, paired_total=n)


def pool(data, stratum):
    out = Counter()
    for row in data["conditions"].values():
        out.update(row[stratum])
    return out


def choose(data):
    # A lower cut can only add flags. Equal counts imply identical positives.
    default, alternative = (data[c] for c in CUTS)
    baseline = pool(default, "later_high")
    proposed = pool(alternative, "later_high")
    k, n = misses(baseline)
    m, d = misses(proposed)
    extra_clean = alternative["all"]["flagged"] - default["all"]["flagged"]
    extra_off = sum(pool(alternative, name)["flagged"] - pool(default, name)["flagged"]
                    for name in ("offset", "other"))
    low_a, low_b = (pool(item, "exposed_low") for item in (default, alternative))
    extra_small = sum(low_b[k] - low_a[k] for k in ("mixed_only", "both"))
    require(min(extra_clean, extra_off, extra_small) >= 0)
    later_low = sum(pool(default, "later_low").values())
    support = bool(n and d and later_low)
    benefit = support and 10*(k*d - m*n) >= n*d
    tune = benefit and not (extra_clean or extra_off or extra_small)
    return dict(recommend=0.25 if tune else 0.5, support=support, later_low=later_low, benefit=benefit,
                extra_clean=extra_clean, extra_off=extra_off, extra_small=extra_small,
                default_later_high=describe(baseline), alternative_later_high=describe(proposed))


def run(source):
    data = {c: dict(all=Counter(), matched=Counter(), conditions={}) for c in CUTS}
    for count, raw in enumerate(source, 1):
        require(len(raw)//FS == SECONDS and raw.shape[1] == CHANNELS and np.isfinite(raw).all())
        x = np.asarray(raw[:SECONDS*FS], dtype=np.float64)
        clean, base = evaluate(x)
        for cut in CUTS:
            data[cut]["all"].update(flags(base >= cut, slice(None)))
            data[cut]["matched"].update(flags(base >= cut, timing()["exposed"]))
        for shape in SHAPES:
            for level in LEVELS:
                added = addition(shape, level)
                filtered, mixed = evaluate(x + added)
                rms = rms_delta(clean, filtered, added)
                for cut in CUTS:
                    table = data[cut]["conditions"].setdefault(f"{shape}_{level}", {})
                    record(table, base >= cut, mixed >= cut, rms)
                del added, filtered, mixed, rms
        del x, raw, clean, base
        require(count <= 13)
    unit = 13 * CHANNELS
    for item in data.values():
        require(item["all"]["total"] == 71*unit and item["matched"]["total"] == 36*unit
                and len(item["conditions"]) == 6)
        for table in item["conditions"].values():
            require(table["offset"]["total"] == 6*unit and table["other"]["total"] == 29*unit)
            for name, seconds in (("exposed", 36), ("onset", 6), ("later", 30)):
                whole = table[name+"_all"]
                require(sum(whole.values()) == seconds*unit)
                require(sum((table[name+"_"+k] for k in ("low", "middle", "high")), Counter()) == whole)
            require(table["exposed_all"] == table["onset_all"] + table["later_all"])
            require(table["exposed_all"]["both"] + table["exposed_all"]["untouched_only"]
                    == item["matched"]["flagged"])
    decision = choose(data)
    for item in data.values():
        for table in item["conditions"].values():
            for key in table:
                if key not in ("offset", "other"):
                    table[key] = describe(table[key])
    return dict(decision=decision, thresholds=data)


def source():
    root = Path(os.environ.get("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser() / "raw/bigp3bci"
    require(hashlib.sha256((root / "README.md").read_bytes()).hexdigest()
            == "9589d354f3d432fba1906ea94350679e706b30cf0c582c42d507edb44daea86a")
    reader = HERE.parent / "2026-12-16-research-eeg/check.py"
    for path, expected in [(reader, "6768f2e43237639363ecbb0784e50bf4c7c81763"),
                           (HERE.parent / "2026-12-07-eeg-preset-comparison/run.py",
                            "69bbb3df63e3b6a58eef1fe315fcfa0b939d22d0")]:
        code = path.read_bytes().replace(b"\r\n", b"\n")
        require(hashlib.sha1(f"blob {len(code)}\0".encode() + code).hexdigest() == expected)
    return runpy.run_path(str(reader))["recordings"](root)


if __name__ == "__main__":
    require(sys.flags.isolated and sys.dont_write_bytecode and
            all(os.getenv(k) == "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES")) and
            all(os.getenv(k) == "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")))
    try:
        with redirect_stdout(None), redirect_stderr(None):
            report = json.dumps(run(source()), allow_nan=False, indent=2)
    except Exception as error:
        raise SystemExit(f"Stopped ({type(error).__name__}). No results released.") from None
    print(report)
