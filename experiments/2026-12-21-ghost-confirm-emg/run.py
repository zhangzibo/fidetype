"""Offline EMG replay. Emit one aggregate JSON report on stdout."""
import fnmatch
from decimal import Decimal
from fractions import Fraction
import hashlib
import importlib.util
import io
from itertools import pairwise
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import sys
import warnings
from xml.etree import ElementTree as ET
from zipfile import ZipFile

for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"
os.environ["HIP_VISIBLE_DEVICES"] = os.environ["CUDA_VISIBLE_DEVICES"] = "-1"

import numpy as np

HERE = Path(__file__).resolve().parent
FROZEN = "4aae3d23b2277a65e5eb58755f44fcea1d5153b7bf199a0a610ce50e7f4ad828"
spec = importlib.util.spec_from_file_location("_confirm_wrist", HERE / "wrist.py")
w = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)
require = w.require


def sha(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def provenance():
    lock = HERE / "freeze.json"
    require(sha(lock) == FROZEN, "freeze changed")
    frozen = json.loads(lock.read_bytes())
    sources = {name: sha(HERE / name) for name in ("run.py", "wrist.py", "prereg.md", "freeze.json")}
    require(sources["prereg.md"] == frozen["sha256_lf"][f"experiments/{HERE.name}/prereg.md"],
            "plan changed")
    pins = frozen["archives"]
    info = dict(sources_sha256_lf=sources, python=platform.python_version(), numpy=np.__version__,
                inputs={k: {field: v[field] for field in ("doi", "licence", "record", "sha256", "bytes")}
                        for k, v in pins.items()},
                licence_url="https://creativecommons.org/licenses/by/4.0/",
                transformations="Clock alignment, episode selection, window features and offline detection")
    return pins, info


def archive(path, pin):
    blob = path.read_bytes()
    require(len(blob) == pin["bytes"] and hashlib.sha256(blob).hexdigest() == pin["sha256"],
            "archive checksum mismatch")
    with ZipFile(io.BytesIO(blob)) as z:
        require(len(set(z.namelist())) == len(z.infolist()) == pin["entries"]
                and sum(not i.is_dir() for i in z.infolist()) == pin["files"]
                and z.testzip() is None, "invalid archive inventory or CRC")
    return blob


def table(z, name, header):
    sep = "\t" if "\t" in header else ","
    # Preserve the native CSV clock directly from each token, including sub-float gaps.
    parse = dict(dtype=np.float64)
    if sep == ",":
        parse = dict(dtype=object, converters={0: Decimal}, encoding="ascii")
    with z.open(name) as source:
        require(source.readline().rstrip(b"\r\n") == header.encode(), "table header mismatch")
        data = np.loadtxt(source, delimiter=sep, comments=None, ndmin=2, **parse)
    require(len(data) > 1 and data.shape[1] == len(header.split(sep)), "invalid signal table")
    if sep == ",":
        require(all(t.is_finite() for t in data[:, 0])
                and np.isfinite(data[:, 1:].astype(np.float64)).all(), "invalid signal table")
    else:
        require(np.isfinite(data).all(), "invalid signal table")
    require((data[1:, 0] >= data[:-1, 0]).all(), "invalid signal table")
    return data


def uci_grid(data):
    require(np.isin(data[:, -1], np.arange(8)).all(), "invalid gesture code")
    times = data[:, 0] - data[0, 0]
    grid = np.arange(int(times[-1] // 5) + 1) * 5
    index = np.searchsorted(times, grid, side="right") - 1
    return data[index, 1:9], grid - times[index] <= 25, data[index, -1].astype(int)


def split():
    order = np.random.default_rng(422).permutation(36)
    roles = np.empty(36, dtype=object)
    roles[order[:18]], roles[order[18:24]], roles[order[24:]] = "fit", "calibration", "test"
    return roles


def uci(z, pin):
    folders = {}
    for name in fnmatch.filter(z.namelist(), pin["pattern"]):
        path = PurePosixPath(name)
        series = int(path.name[0])
        files = folders.setdefault(path.parent.name, {})
        require(len(path.parts) == 3 and series not in files, "duplicate or malformed series")
        files[series] = name
    require(len(folders) == 36 and all(set(f) == {1, 2} for f in folders.values()), "invalid UCI roster")
    roles = {k: [] for k in ("fit", "calibration", "test")}
    excluded = {k: dict(short_episodes=0, short_seconds=0, unmarked_seconds=0) for k in roles}
    for person, (folder, role) in enumerate(zip(sorted(folders), split(), strict=True)):
        counts = excluded[role]
        for series in (1, 2):
            x, valid, codes = uci_grid(table(z, folders[folder][series], pin["header"]))
            edges = np.flatnonzero(np.r_[True, codes[1:] != codes[:-1], True])
            for start, end in zip(edges[:-1], edges[1:]):
                code, n = codes[start], int(end - start)
                if code == 0:
                    counts["unmarked_seconds"] += n / 200
                elif n < 200:
                    counts["short_episodes"] += 1
                    counts["short_seconds"] += n / 200
                else:
                    kind = {1: "rest", 3: "flexion", 4: "extension"}.get(code, "other")
                    roles[role].append(w.Episode(person, series, kind,
                                                 *w.windows(x[start:end], valid[start:end])))
    return roles, excluded


def actions(workbook, headers):
    """Resolve only the folder/action cells, including merged labels."""
    with ZipFile(io.BytesIO(workbook)) as book:
        sheets = fnmatch.filter(book.namelist(), "xl/worksheets/sheet*.xml")
        require(len(sheets) == 1, "invalid workbook")
        sheet = ET.fromstring(book.read(sheets[0]))
        refs = {f"{col}{row}" for col in "JK" for row in range(2, 19)}
        cells = {c.get("r"): c for c in sheet.iterfind(".//{*}c") if c.get("r") in refs}
        for merge in sheet.iterfind(".//{*}mergeCell"):
            start, end = merge.get("ref").split(":")
            if start in refs:
                require(start[0] == end[0] and end in refs, "invalid action merge")
                for r in range(int(start[1:]), int(end[1:]) + 1):
                    cells[f"{start[0]}{r}"] = cells[start]
        keys = {ref: int(c.findtext("{*}v")) for ref, c in cells.items() if c.get("t") == "s"}
        shared = {}
        if keys:
            strings = ET.fromstring(book.read("xl/sharedStrings.xml")).findall("{*}si")
            shared = {k: "".join(strings[k].itertext()) for k in set(keys.values())}

        def value(ref):
            if ref in keys:
                return shared[keys[ref]].strip()
            c = cells[ref]
            return "".join(c.itertext()).strip()

        require(all(value(ref) == s for ref, s in headers.items()), "invalid mapping headers")
        result = {}
        for r in range(3, 19):
            number = re.search(r"(\d+)$", value(f"J{r}"))
            label = value(f"K{r}").casefold()
            require(number and label, "missing activity mapping")
            index = int(number[1])
            require(index not in result and not ("rest" in label and "typ" in label),
                    "ambiguous activity mapping")
            result[index] = "rest" if "rest" in label else "typing" if "typ" in label else None
    require(all(list(result.values()).count(k) == 4 for k in ("rest", "typing")), "activity totals")
    return result


def native(data):
    n = len(data)
    require(13000 <= n <= 15000, "external duration")
    # Exact ratios avoid rounding both the difference and the unit conversion.
    times = [Fraction(t) if isinstance(t, Decimal) else Fraction(str(t)) for t in data[:, 0]]
    span = times[-1] - times[0]
    expected = Fraction(n - 1, 200)
    scales = [u for u in (1, 1000, 10**6, 10**9) if abs(span / u - expected) <= expected / 20]
    require(len(scales) == 1, "external clock scale")
    unit = scales[0]
    limit = Fraction(unit, 10)
    valid = np.array([True, *(b - a <= limit for a, b in pairwise(times))])
    take = slice(1000, min(13000, n - 1000))
    return data[take, 1:].astype(np.float64, copy=False), valid[take], float(span / unit)


def physical(z, pin):
    mapping = actions(z.read(pin["mapping"]), pin["mapping_headers"])
    files = {}
    for name in fnmatch.filter(z.namelist(), pin["pattern"]):
        folder = PurePosixPath(name).parent.name
        match = re.fullmatch(r"file_(\d+)", folder)
        require(match and int(match[1]) not in files, "external folder mismatch")
        files[int(match[1])] = name
    require(files.keys() == mapping.keys(), "external inventory mismatch")
    episodes = []
    spans = {k: dict(nominal_seconds=0, timestamp_span_seconds=0, trimmed_seconds=0)
             for k in ("rest", "typing")}
    for index, name in sorted(files.items()):
        kind = mapping[index]
        if kind is None:
            continue
        data = table(z, name, pin["header"])
        x, valid, duration = native(data)
        totals = spans[kind]
        totals["nominal_seconds"] += len(data) / 200
        totals["timestamp_span_seconds"] += duration
        totals["trimmed_seconds"] += (len(data) - len(x)) / 200
        episodes.append(w.Episode(0, index, kind, *w.windows(x, valid)))
    return episodes, dict(skipped_activities=len(files) - len(episodes), spans=spans)


def replay(folder):
    pins, info = provenance()
    blobs = {name: archive(folder / name, pin) for name, pin in pins.items()}
    with ZipFile(io.BytesIO(blobs["uci481.zip"])) as z:
        roles, excluded = uci(z, pins["uci481.zip"])
    with ZipFile(io.BytesIO(blobs["physical-action-v2.zip"])) as z:
        external, spans = physical(z, pins["physical-action-v2.zip"])
    report = w.analyse(roles, external)
    require(provenance() == (pins, info), "sources changed")
    return dict(provenance=info, accounting=dict(uci=excluded, physical_action=spans), **report)


def main():
    try:
        root = Path(os.environ.get("FIDETYPE_BCI_DATA", Path.home() / "bci-data"))
        with warnings.catch_warnings(), np.errstate(over="raise", divide="raise", invalid="raise"):
            # Parser warnings can contain a private member path.
            warnings.simplefilter("error")
            report = replay(root / "raw/g4-emg-transfer")
        output = json.dumps(report, allow_nan=False, indent=2)
    except Exception as exc:
        reason = str(exc) if isinstance(exc, w.Invalid) else "input or calculation error"
        print(json.dumps(dict(verdict="invalid", invalid_reasons=[reason])))
        return 1
    print(output)
    return int(report["verdict"] == "invalid")


if __name__ == "__main__":
    sys.exit(main())
