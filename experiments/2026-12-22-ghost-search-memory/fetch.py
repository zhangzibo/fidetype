"""Private, resumable ds005189 acquisition. No data access on import."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re
import sys
import threading
import time
from typing import NamedTuple
import xml.etree.ElementTree as ET

import numpy as np
import requests

HERE = Path(__file__).resolve().parent
S3 = "https://s3.amazonaws.com/openneuro.org/"
LIST = S3 + "?list-type=2&prefix=ds005189/"
PIN = "7091b9a28ec7dea3dde7cb981b5ccbac5b823bad7ab5fedc4978fce2b2107708"
SUFFIXES = (".vhdr", ".vmrk", ".eeg", "Encode_beh.tsv", "Test_beh.tsv")
STRIDE = 62 * 4
THREAD = threading.local()


def check(ok):
    if not ok:
        raise ValueError("source or cache check failed")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


class Source(NamedTuple):
    key: str
    size: int
    etag: str


class Job(NamedTuple):
    source: Source
    start: int = 0
    stop: int | None = None  # exclusive, None for an entire small object

    @property
    def name(self):
        basename = self.source.key.split("/")[-1]
        return basename if self.stop is None else f"{basename}.{self.start}.bin"

    @property
    def size(self):
        return self.source.size if self.stop is None else self.stop - self.start


def validate_response(response, job):
    h = response.headers
    check(h.get("Content-Encoding", "identity") == "identity")
    if job is None:
        check(response.status_code == 200)
        return
    check(h.get("ETag") == job.source.etag and int(h["Content-Length"]) == job.size)
    if job.stop is None:
        check(response.status_code == 200 and "Content-Range" not in h)
    else:
        check(response.status_code == 206 and h.get("Content-Range") ==
              f"bytes {job.start}-{job.stop - 1}/{job.source.size}")


def download(job=None):
    if not hasattr(THREAD, "session"):
        THREAD.session = requests.Session()
        THREAD.session.trust_env = False
    url = LIST if job is None else S3 + job.source.key
    headers = {"Accept-Encoding": "identity"}
    if job is not None:
        check(job.source.key.endswith(".eeg") == (job.stop is not None))
        headers["If-Match"] = job.source.etag
        if job.stop is not None:
            check(0 <= job.start < job.stop <= job.source.size and job.size == STRIDE * 3500)
            headers["Range"] = f"bytes={job.start}-{job.stop - 1}"
    for retry in range(4):
        try:
            with THREAD.session.get(url, headers=headers, stream=True, timeout=(8, 30),
                                    allow_redirects=False) as response:
                if response.status_code in (429, 500, 502, 503, 504):
                    raise requests.ConnectionError()
                validate_response(response, job)  # reject a full EEG response before reading
                body = response.content
                check(len(body) == job.size if job else len(body) <= 2_000_000)
                return body
        except requests.RequestException:
            if retry == 3:
                raise
            time.sleep(2**retry)


def inventory(xml):
    root = ET.fromstring(xml)
    check(root.findtext("{*}IsTruncated") == "false")
    rows = [Source(t.findtext("{*}Key"), int(t.findtext("{*}Size")), t.findtext("{*}ETag"))
            for t in root.findall("{*}Contents") if t.findtext("{*}Key").endswith(SUFFIXES)]
    return canonical(sorted(rows))


def roster(manifest):
    check((HERE / "inventory.sha256").read_text("ascii").strip() == PIN == sha(manifest))
    sources = [Source(*row) for row in json.loads(manifest)]
    check(len(sources) == len({s.key for s in sources}) == 150)
    groups = {}
    for s in sources:
        prefix, who, folder, name = s.key.split("/")
        check(prefix == "ds005189" and re.fullmatch(r"sub-[A-Za-z0-9]+", who)
              and re.fullmatch(r'"[0-9a-f]{32}"', s.etag) and s.size > 0)
        ext, = [e for e in SUFFIXES if name.endswith(e)]
        stem = who + "_task-SearchSupRecFam"
        check((folder, name) == (("eeg", stem + "_eeg" + ext) if ext.startswith(".")
                                 else ("beh", stem + ext)))
        groups.setdefault(who, {})[ext] = s
    check(len(groups) == 30 and all(set(g) == set(SUFFIXES) for g in groups.values()))
    return [groups[k] for k in sorted(groups)]


def sections(blob):
    result = {}
    current = None
    for raw in blob.decode("utf-8-sig").splitlines():
        line = raw.strip()
        if line == "[Comment]":
            break
        if line.startswith("[") and line.endswith("]"):
            check(line not in result)
            current = result[line] = {}
        elif "=" in line and not line.startswith(";"):
            key, value = line.split("=", 1)
            check(current is not None and key not in current)
            current[key] = value
    return result


def header(blob, group):
    data = sections(blob)
    c, b = data["[Common Infos]"], data["[Binary Infos]"]
    check(c["DataFile"] == Job(group[".eeg"]).name and c["MarkerFile"] == Job(group[".vmrk"]).name)
    check(c["DataFormat"] == "BINARY" and c["DataOrientation"] == "MULTIPLEXED"
          and c["SamplingInterval"] == "1000" and c["NumberOfChannels"] == "62"
          and b["BinaryFormat"] == "IEEE_FLOAT_32"
          and all(s.get("UseBigEndianOrder", "NO") == "NO" for s in (b, c)))
    info = data["[Channel Infos]"]
    check(len(info) == 62)
    channels = []
    for i in range(1, 63):
        label, _, resolution, unit = info[f"Ch{i}"].split(",")
        check(label and float(resolution) == 1 and unit in ("µV", "μV", "uV"))
        channels.append(label)
    check(len(set(channels)) == 62)
    return tuple(channels)


def scenes(blob, eeg):
    data = sections(blob)
    check(data["[Common Infos]"]["DataFile"] == Job(eeg).name and eeg.size % STRIDE == 0)
    markers = data["[Marker Infos]"]
    events = []
    cue_to_scene = {101: 10, 201: 20}
    pending = None
    last = 0
    for i in range(1, len(markers)+1):
        kind, code, pos, *_ = markers[f"Mk{i}"].split(",")
        check(kind == ("New Segment" if i == 1 else "Stimulus"))
        pos = int(pos)
        check(last <= pos <= eeg.size // STRIDE and pos >= 1)
        last = pos
        if i == 1:
            continue
        code = int(code)
        if pending is not None:
            expected, cue_pos = pending
            check(code == expected and pos > cue_pos)
            events.append((code, pos-1))  # BrainVision sample positions start at one
            pending = None
        elif code in cue_to_scene:
            check(not events or pos-1 > events[-1][1])
            pending = cue_to_scene[code], pos
        else:
            check(code not in (10, 20))  # no scene without its own cue
    check(pending is None)
    codes = [code for code, _ in events]
    n = codes.count(10)
    check(n == codes.count(20) and n in (50, 55)
          and codes in ([10]*n + [20]*n, [20]*n + [10]*n)
          and len(set(p for _, p in events)) == 2*n)
    return codes[0], [p for code, p in events if code == 10]


def task_order(blob, leading):
    reader = csv.reader(io.StringIO(blob.decode("utf-8-sig")), delimiter="\t", strict=True)
    columns = [re.sub("[ _-]", "", c.lower().strip()) for c in next(reader)]
    check(len(set(columns)) == len(columns))
    task, = [columns.index(k) for k in ("task", "taskname") if k in columns]
    order = ["search", "memorization"] if leading == 10 else ["memorization", "search"]
    rows = list(reader)
    check(len(rows) == 100)
    for i, row in enumerate(rows):
        check(len(row) == len(columns) and row[task].strip().lower() == order[i//50])
        if "tasknum" in columns:
            check(int(row[columns.index("tasknum")]) == i//50 + 1)
        if "trialnum" in columns:
            check(int(row[columns.index("trialnum")]) == i%50 + 1)


def window(eeg, onset):
    start, stop = (onset-1000)*STRIDE, (onset+2500)*STRIDE
    check(0 <= start < stop <= eeg.size)
    return Job(eeg, start, stop)


def private_root(base):
    root = Path(base).resolve(strict=True) / "raw" / "ghost-search-memory"
    check(root.resolve() == root and not root.is_relative_to(HERE.parents[1]))
    return root


def local(path):
    check(path.is_file() and path.resolve(strict=True) == path and path.stat().st_nlink == 1)
    return path.read_bytes()


def save(path, body):
    # Install complete bytes only. A killed writer can leave a partial file.
    if path.exists():
        check(local(path) == body)
        return
    partial = path.with_name(path.name + ".part")
    check(not path.is_symlink() and not partial.is_symlink())
    if partial.exists():
        check(partial.is_file() and partial.stat().st_nlink == 1)
    with partial.open("wb") as out:
        out.write(body)
    partial.replace(path)


def receipt(job, body):
    check(len(body) == job.size)
    if job.stop is None:
        # These pinned S3 objects all have single-part MD5 ETags.
        check(hashlib.md5(body, usedforsecurity=False).hexdigest() == job.source.etag[1:-1])
    return canonical(dict(source=job.source, start=job.start, stop=job.stop, sha256=sha(body)))


def cached(root, job, acquire=False):
    path = root / job.name
    proof = root / (job.name + ".json")
    if acquire and not path.exists():
        body = download(job)
        save(proof, receipt(job, body))
        save(path, body)
    body = local(path)
    expected = receipt(job, body)
    check(local(proof) == expected)
    return body, sha(expected)


def prepare(root, acquire):
    manifest = root / "manifest.json"
    if acquire:
        current = inventory(download())
        roster(current)
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        save(manifest, current)
    groups = roster(local(manifest))
    index = {}

    def ensure(job):
        _, digest = cached(root, job, acquire)
        return job.name, digest

    def batch(jobs):
        if acquire:
            pool = ThreadPoolExecutor(max_workers=2)
            try:
                index.update(pool.map(ensure, jobs))
            finally:
                pool.shutdown(wait=True, cancel_futures=True)
        else:
            index.update(map(ensure, jobs))

    def checked(job):
        body, digest = cached(root, job)
        check(index[job.name] == digest)
        return body

    batch(Job(g[e]) for g in groups for e in (".vhdr", ".vmrk"))
    selected = []
    for g in groups:
        channels = header(checked(Job(g[".vhdr"])), g)
        leading, positions = scenes(checked(Job(g[".vmrk"])), g[".eeg"])
        if len(positions) == 50:
            selected.append((g, channels, leading, positions))
    check(len(selected) == 29)  # sole 55+55 excluded before accessing any TSV
    batch(Job(g[e]) for g in groups for e in ("Encode_beh.tsv", "Test_beh.tsv"))
    plan = []
    for g, channels, leading, positions in selected:
        enc, test = Job(g["Encode_beh.tsv"]), Job(g["Test_beh.tsv"])
        task_order(checked(enc), leading)
        plan.append((enc, test, channels, [window(g[".eeg"], p) for p in positions]))
    batch(job for _, _, _, jobs in plan for job in jobs)
    check(len(index) == 120 + 29*50)
    completion = canonical(dict(inventory=PIN, receipts=index,
                                fetch_sha256_lf=sha(Path(__file__).read_bytes().replace(b"\r\n", b"\n"))))
    proof = root / "receipt.json"
    if acquire:
        save(proof, completion)
    check(local(proof) == completion)
    return plan, checked


def records(base):
    """Offline only. Verify all bytes before yielding in sorted roster order."""
    try:
        root = private_root(base)
        plan, checked = prepare(root, False)
        for enc, test, channels, jobs in plan:
            epochs = np.empty((50, 62, 3500), np.float32)
            for i, job in enumerate(jobs):
                epochs[i] = np.frombuffer(checked(job), dtype="<f4").reshape(3500, 62).T
            checked(enc)
            checked(test)
            yield root / enc.name, root / test.name, channels, epochs
    except Exception:
        raise ValueError("private input verification failed") from None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("inventory", "fetch", "verify"))
    args = parser.parse_args(argv)
    try:
        check(all(os.getenv(k) == "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES")))
        check(all(os.getenv(k) == "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")))
        if args.mode == "inventory":
            roster(inventory(download()))
            print("Verified 150 source objects")
        else:
            root = private_root(os.getenv("FIDETYPE_BCI_DATA", Path.home() / "bci-data"))
            prepare(root, args.mode == "fetch")
            print("Verified 29 complete records and 1450 windows")
        return 0
    except Exception:
        print("Acquisition or verification failed", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
