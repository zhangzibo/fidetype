r"""Write the per-file manifests of the hub registry (``src/fidetype/benchmark/hub/manifests/``).

A manifest lists every file of a dataset form that has no single archive: the path relative to the dataset root,
the size in bytes and the SHA-256 (or null, with a note). It holds metadata only, never data.

Inputs (all local, read only):

- ``--hashes``: a JSON Lines file of streaming SHA-256 hashes of the local copies, one row per file
  (``path`` relative to the data root, ``bytes``, ``sha256``, ``md5``). Make it with ``hash``: it reads each file
  in 4 MiB blocks at low priority and at a rate limit, so a job that shares the disk keeps its speed.
- SpanishBCBL: the Hugging Face file list of the pinned snapshot (``_filelist.tsv``: path, size, LFS SHA-256).
  The tool writes the upstream SHA-256 and stops if any local hash differs from it.
- KT-sEMG: the Dataverse per-file MD5 list. The tool writes our SHA-256 and the upstream MD5, and stops on an
  MD5 difference.
- emg2qwerty: the ``tar -tvzf`` listing of the archive (names and sizes; no per-file checksum is published).
  The standalone emg2qwerty command checks the local compressed archive against the registry, then
  streams it again to hash the exact files in the extracted manifest. It extracts nothing to disk.
  When the archive was not kept, ``emg2qwerty-extracted`` checks a recorded archive SHA-256 against the
  registry, then hashes the extracted folder (read only), after its names and sizes match the manifest.
  Once hashes exist, the listing-only build refuses to replace them.

    python -I tools/benchmark/make_hub_manifests.py hash --root <data root> --out hashes.jsonl <rel path> ...
    python -I tools/benchmark/make_hub_manifests.py build --hashes hashes.jsonl --root <data root>
    python -I tools/benchmark/make_hub_manifests.py emg2qwerty --archive <local.tar.gz>
    python -I tools/benchmark/make_hub_manifests.py emg2qwerty-extracted --root <extracted folder> \
        --archive-record <sha256sum record> [--cache hashes.jsonl]
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import re
import sys
import tarfile
import tempfile
import time
import zlib
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "src" / "fidetype" / "benchmark" / "hub" / "manifests"
SCHEMA = "fidetype.hub.manifest/0.1"
EMG_ROOT = "emg2qwerty-data-2021-08"
EMG_MANIFEST = "emg2qwerty-2021-08.json"


def _emg_pin() -> dict:
    registry = json.loads((OUT.parent / "datasets-0.1.json").read_text(encoding="utf-8"))
    entry, = (d for d in registry["datasets"] if d["id"] == "emg2qwerty")
    archive, = (f for f in entry["forms"] if f["form"] == "tar.gz")
    extracted, = (f for f in entry["forms"] if f["form"] == "extracted")
    pin, = archive["files"]
    if (registry["schema"] != "fidetype.hub.registry/0.1" or entry["version"] != "2021-08"
            or extracted["manifest"] != f"manifests/{EMG_MANIFEST}"
            or pin["name"] != EMG_ROOT + ".tar.gz" or type(pin["bytes"]) is not int or pin["bytes"] <= 0
            or not re.fullmatch("[0-9a-f]{64}", pin["sha256"])):
        raise ValueError("invalid emg2qwerty registry pin")
    return pin


class _DigestReader:
    """Hash the compressed bytes actually consumed, including the gzip trailer."""

    def __init__(self, raw):
        self.raw = raw
        self.digest = hashlib.sha256()

    def read(self, size):
        block = self.raw.read(size)
        self.digest.update(block)
        return block


def _emg_members(raw, expected: dict[str, dict]) -> None:
    seen = set()
    with gzip.GzipFile(fileobj=raw, mode="rb") as gz, tarfile.open(fileobj=gz, mode="r|", bufsize=1 << 20) as tar:
        for member in tar:
            if member.isdir() and member.name == EMG_ROOT and not member.size:
                continue
            prefix = EMG_ROOT + "/"
            name = member.name.removeprefix(prefix)
            if (member.name != prefix + name or name not in expected or name in seen
                    or member.type not in (tarfile.REGTYPE, tarfile.AREGTYPE) or member.issparse()):
                raise ValueError("unexpected, duplicate or non-regular emg2qwerty member")
            row = expected[name]
            if member.size != row["bytes"]:
                raise ValueError("emg2qwerty member size mismatch")
            with tar.extractfile(member) as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            if row.get("sha256") is not None and row["sha256"] != digest:
                raise ValueError("existing emg2qwerty member SHA-256 differs")
            row["sha256"] = digest
            seen.add(name)
        if seen != expected.keys():
            raise ValueError("missing emg2qwerty archive members")
        # Read through tar's buffer, not just gzip's. Reject a second archive after the end marker.
        while padding := tar.fileobj.read(1 << 20):
            if padding.strip(b"\0"):
                raise ValueError("unexpected data after emg2qwerty tar members")


def _emg_baseline() -> tuple[bytes, dict, dict[str, dict]]:
    """The committed extracted manifest (raw bytes, parsed, rows by name), after the shape checks."""
    original = (OUT / EMG_MANIFEST).read_bytes()
    manifest = json.loads(original)
    files = manifest["files"]
    expected = {row["name"]: row for row in files}
    if (manifest["schema"] != SCHEMA or manifest["dataset"] != "emg2qwerty"
            or manifest["version"] != "2021-08" or manifest["form"] != "extracted"
            or not files or len(expected) != len(files) or manifest["n_files"] != len(files)
            or type(manifest["n_files"]) is not int or type(manifest["total_bytes"]) is not int
            or any(name in (".", "..") or not re.fullmatch(r"[^/\\:\0]+", name)
                   or type(row["bytes"]) is not int or row["bytes"] < 0 for name, row in expected.items())
            or manifest["total_bytes"] != sum(row["bytes"] for row in files)):
        raise ValueError("invalid emg2qwerty extracted manifest")
    return original, manifest, expected


def _emg_publish(original: bytes, manifest: dict, pin: dict, checksums: str) -> None:
    """Write the upgraded manifest atomically, unless the manifest or the pin changed meanwhile."""
    target = OUT / EMG_MANIFEST
    manifest.pop("note", None)
    manifest["checksums"] = checksums
    pending = tempfile.NamedTemporaryFile(dir=OUT, delete=False)
    path = Path(pending.name)
    try:
        with pending:
            pending.write((json.dumps(manifest, indent=0, ensure_ascii=False) + "\n").encode())
        if target.read_bytes() != original or _emg_pin() != pin:
            raise ValueError("emg2qwerty manifest or pin changed during verification")
        path.replace(target)
    finally:
        path.unlink(missing_ok=True)
    print(f"wrote {EMG_MANIFEST}: {len(manifest['files'])} verified file hashes")


def hash_emg_archive(archive: Path) -> None:
    """Upgrade only the registered extracted manifest. Never materialize a dataset file."""
    pin = _emg_pin()
    original, manifest, expected = _emg_baseline()

    with archive.open("rb") as raw:
        if os.fstat(raw.fileno()).st_size != pin["bytes"]:
            raise ValueError("emg2qwerty archive size mismatch")
        if hashlib.file_digest(raw, "sha256").hexdigest() != pin["sha256"]:
            raise ValueError("emg2qwerty archive SHA-256 mismatch")
        raw.seek(0)
        reader = _DigestReader(raw)
        _emg_members(reader, expected)
        if reader.digest.hexdigest() != pin["sha256"] or raw.tell() != pin["bytes"]:
            raise ValueError("emg2qwerty archive changed during verification")

    _emg_publish(original, manifest, pin, "Per-file SHA-256 computed locally from the registry-verified "
                 f"{pin['name']} (archive SHA-256 {pin['sha256']}).")


_SHA256SUM_LINE = re.compile(r"([0-9a-f]{64}) [ *](.+)")


def _recorded_archive_digest(record: Path, pin: dict) -> None:
    """The archive is gone after extraction: accept only a sha256sum line (file name or ``-`` for a
    stream) whose digest equals the registry pin. Any other digest line is a conflict."""
    digests = set()
    for line in record.read_text(encoding="utf-8", errors="strict").splitlines():
        m = _SHA256SUM_LINE.fullmatch(line.strip())
        if m and m.group(2) in ("-", pin["name"]):
            digests.add(m.group(1))
    if digests != {pin["sha256"]}:
        raise ValueError("the archive record has no SHA-256 equal to the registry pin (or a conflicting one)")


def _file_digest(path: Path, rate_mb: float) -> str:
    h, n, t0 = hashlib.sha256(), 0, time.time()
    rate = rate_mb * 1e6 if rate_mb > 0 else 0
    with path.open("rb") as f:
        while b := f.read(4 << 20):
            h.update(b)
            n += len(b)
            if rate and (ahead := n / rate - (time.time() - t0)) > 0:
                time.sleep(ahead)
    return h.hexdigest()


def hash_emg_extracted(root: Path, record: Path, cache: Path | None = None, rate_mb: float = 0.0) -> None:
    """Upgrade the extracted manifest from the extracted folder on disk (read only).

    Order: (1) the recorded archive SHA-256 must equal the registry pin; (2) the folder must hold exactly
    the manifest's files (regular files, same names and sizes, nothing else); (3) hash every file; (4)
    re-check every size and mtime, then publish. ``cache`` (JSON Lines) makes a long run resumable: a row
    counts only if its size and mtime still match the file."""
    pin = _emg_pin()
    _recorded_archive_digest(record, pin)
    original, manifest, expected = _emg_baseline()
    if not root.is_dir() or root.is_symlink():
        raise ValueError("emg2qwerty extracted folder not found")
    present = {}
    for p in root.iterdir():
        if p.is_symlink() or not p.is_file():
            raise ValueError(f"emg2qwerty folder holds a non-regular entry: {p.name}")
        present[p.name] = p
    if present.keys() != expected.keys():
        raise ValueError(f"emg2qwerty folder differs from the manifest: {len(expected.keys() - present.keys())} "
                         f"missing, {len(present.keys() - expected.keys())} extra")
    stats = {}
    for name, row in expected.items():
        st = present[name].stat()
        if st.st_size != row["bytes"]:
            raise ValueError(f"emg2qwerty file size mismatch: {name}")
        stats[name] = (st.st_size, st.st_mtime_ns)
    done = {}
    if cache is not None and cache.exists():
        for x in cache.read_text(encoding="utf-8").splitlines():
            if x.strip():
                r = json.loads(x)
                if r.get("name") in stats and (r["bytes"], r["mtime_ns"]) == stats[r["name"]]:
                    done[r["name"]] = r["sha256"]
    out = cache.open("a", encoding="utf-8") if cache is not None else None
    try:
        for i, name in enumerate(sorted(expected), 1):
            if name not in done:
                done[name] = _file_digest(present[name], rate_mb)
                if out is not None:
                    out.write(json.dumps({"name": name, "bytes": stats[name][0], "mtime_ns": stats[name][1],
                                          "sha256": done[name]}) + "\n")
                    out.flush()
            if i % 50 == 0:
                print(f"hashed {i} of {len(expected)}", flush=True)
    finally:
        if out is not None:
            out.close()
    for name, row in expected.items():
        st = present[name].stat()
        if (st.st_size, st.st_mtime_ns) != stats[name]:
            raise ValueError(f"emg2qwerty file changed during hashing: {name}")
        if row.get("sha256") is not None and row["sha256"] != done[name]:
            raise ValueError(f"existing emg2qwerty file SHA-256 differs: {name}")
        row["sha256"] = done[name]
    _emg_publish(original, manifest, pin, (
        f"Per-file SHA-256 computed locally ({time.strftime('%Y-%m-%d')}) from the extracted folder. The folder "
        f"was extracted from a copy of {pin['name']} whose recorded SHA-256 equals the registry value "
        f"({pin['sha256']}); the archive was not kept. Before hashing, the folder held exactly the files of "
        "the archive listing, with the same sizes."))


def hash_files(root: Path, rels: list[str], out: Path, rate_mb: float = 120.0) -> None:
    """Throttled streaming SHA-256 + MD5; resumable (files already in ``out`` are skipped)."""
    done = set()
    if out.exists():
        done = {json.loads(x)["path"] for x in out.read_text(encoding="utf-8").splitlines() if x.strip()}
    rate, t0, n = rate_mb * 1e6, time.time(), 0
    paths = []
    for rel in rels:
        p = root / rel
        paths += sorted(q for q in p.rglob("*") if q.is_file()) if p.is_dir() else [p]
    with open(out, "a", encoding="utf-8") as fo:
        for p in paths:
            rel = os.path.relpath(p, root)
            if rel in done:
                continue
            h, m = hashlib.sha256(), hashlib.md5()
            with open(p, "rb") as f:
                while b := f.read(4 << 20):
                    h.update(b)
                    m.update(b)
                    n += len(b)
                    ahead = n / rate - (time.time() - t0)
                    if ahead > 0:
                        time.sleep(ahead)
            fo.write(json.dumps({"path": rel, "bytes": p.stat().st_size, "sha256": h.hexdigest(),
                                 "md5": m.hexdigest()}) + "\n")
            fo.flush()


def _rows(hashes: Path) -> dict[str, dict]:
    out = {}
    for x in hashes.read_text(encoding="utf-8").splitlines():
        if x.strip():
            r = json.loads(x)
            out[r["path"].replace("\\", "/")] = r
    return out


def _write(name: str, head: dict, files: list[dict]) -> None:
    if name == EMG_MANIFEST:
        _guard_listing_build()
    m = {"schema": SCHEMA, **head, "n_files": len(files), "total_bytes": sum(f["bytes"] for f in files),
         "files": files}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(m, indent=0, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {name}: {len(files)} files, {m['total_bytes']:,} bytes")


def _guard_listing_build() -> None:
    current = OUT / EMG_MANIFEST
    if current.exists() and any(row.get("sha256") is not None
                                for row in json.loads(current.read_bytes())["files"]):
        raise SystemExit("build would discard emg2qwerty hashes; refusing the sizes-only rebuild")


def build(hashes: Path, root: Path) -> None:
    _guard_listing_build()
    rows = _rows(hashes)
    # SpanishBCBL: the MEG files of the pinned snapshot (upstream LFS SHA-256, checked against our hashes)
    up = {}
    for line in (root / "SpanishBCBL" / "_filelist.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        p, s, h = line.split("\t")
        up[p] = (int(s), h)
    files = []
    for p in sorted(k for k in up if k.startswith("MEG/")):
        s, h = up[p]
        r = rows.get(f"SpanishBCBL/{p}")
        if r is None or r["bytes"] != s or r["sha256"] != h:
            raise SystemExit(f"SpanishBCBL {p}: the local copy does not match the upstream file list")
        files.append({"name": p, "bytes": s, "sha256": h})
    _write("spanishbcbl-hf-snapshot-2026-11-08.json", {
        "dataset": "spanishbcbl", "version": "hf-snapshot-2026-11-08", "form": "fif",
        "source": "https://huggingface.co/datasets/bcbl190626/SpanishBCBL (commit "
                  "88f9096c6ce3a3fb17cc7b8e3131ff7f96da5684)",
        "checksums": "SHA-256 = the Git LFS object id of each file in the upstream file list (tree API). A full "
                     "local copy was hashed again on 2026-11-30: all files are equal.",
        "root": "the download folder (holds MEG/)"}, files)
    # KT-sEMG: our SHA-256 + the Dataverse MD5
    md5 = {}
    for line in (root / "raw" / "kt-semg.manifest.tsv").read_text(encoding="utf-8").splitlines():
        parts = line.split("\t")
        if len(parts) >= 4:
            md5[parts[1]] = (int(parts[2]), parts[3])
    files = []
    for name in sorted(md5):
        r = rows.get(f"raw/kt-semg/{name}")
        if r is None or r["md5"] != md5[name][1] or r["bytes"] != md5[name][0]:
            raise SystemExit(f"KT-sEMG {name}: the local copy does not match the Dataverse MD5")
        files.append({"name": name, "bytes": r["bytes"], "sha256": r["sha256"], "md5": md5[name][1]})
    _write("kt-semg-dataverse-v1.1.json", {
        "dataset": "kt-semg", "version": "dataverse-v1.1", "form": "files",
        "source": "https://doi.org/10.7910/DVN/AV6XIR (version 1.1); run2.csv and run3.csv as format=original",
        "checksums": "md5 = the Dataverse API value of each file; sha256 = our hash of a copy whose MD5 values all "
                     "equal the Dataverse values (2026-11-30).",
        "root": "the download folder (run*.csv, run*_keys.txt, run*_ts.txt)"}, files)
    # emg2qwerty: names and sizes of the extracted archive (tar listing); no per-file checksum
    files = []
    for line in (root / "raw" / "emg2qwerty.manifest.txt").read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) >= 6 and parts[0].startswith("-") and parts[5].startswith("emg2qwerty-data-2021-08/"):
            files.append({"name": parts[5].split("/", 1)[1], "bytes": int(parts[2]), "sha256": None})
    files.sort(key=lambda f: f["name"])
    _write(EMG_MANIFEST, {
        "dataset": "emg2qwerty", "version": "2021-08", "form": "extracted",
        "source": "https://fb-ctrl-oss.s3.amazonaws.com/emg2qwerty/emg2qwerty-data-2021-08.tar.gz (tar -tvzf)",
        "note": "No per-file checksum is published. The sizes come from the archive listing. Check the archive "
                "SHA-256 (form tar.gz) before you extract it; after extraction, verify checks the sizes only.",
        "root": "the emg2qwerty-data-2021-08 folder (metadata.csv + *.hdf5)"}, files)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    h = sub.add_parser("hash")
    h.add_argument("--root", required=True)
    h.add_argument("--out", required=True)
    h.add_argument("--rate-mb", type=float, default=120.0)
    h.add_argument("paths", nargs="+")
    b = sub.add_parser("build")
    b.add_argument("--hashes", required=True)
    b.add_argument("--root", required=True)
    e = sub.add_parser("emg2qwerty", help="verify the pinned tar.gz and upgrade only the extracted manifest")
    e.add_argument("--archive", required=True, type=Path)
    x = sub.add_parser("emg2qwerty-extracted",
                       help="check the recorded archive SHA-256, then hash the extracted folder (read only)")
    x.add_argument("--root", required=True, type=Path, help="the emg2qwerty-data-2021-08 folder")
    x.add_argument("--archive-record", required=True, type=Path,
                   help="a sha256sum line of the archive, recorded when it was downloaded")
    x.add_argument("--cache", type=Path, help="JSON Lines file of hashes done so far (resumable run)")
    x.add_argument("--rate-mb", type=float, default=0.0, help="read rate limit in MB/s (0 = none)")
    a = ap.parse_args(argv)
    if a.cmd == "hash":
        hash_files(Path(a.root), a.paths, Path(a.out), a.rate_mb)
    elif a.cmd == "emg2qwerty":
        try:
            hash_emg_archive(a.archive)
        except (OSError, EOFError, ValueError, KeyError, TypeError, tarfile.TarError, zlib.error) as exc:
            ap.error(f"emg2qwerty verification failed: {exc}")
    elif a.cmd == "emg2qwerty-extracted":
        try:
            hash_emg_extracted(a.root, a.archive_record, a.cache, a.rate_mb)
        except (OSError, ValueError, KeyError, TypeError, UnicodeDecodeError) as exc:
            ap.error(f"emg2qwerty verification failed: {exc}")
    else:
        build(Path(a.hashes), Path(a.root))
    return 0


if __name__ == "__main__":
    sys.exit(main())
