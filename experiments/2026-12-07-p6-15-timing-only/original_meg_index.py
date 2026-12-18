"""Prepare a private timing-runner index for the original SpanishBCBL cohort."""

import argparse
import hashlib
import json
from pathlib import Path
from runpy import run_path as _run_path
import re
import subprocess

_staged = _run_path(str(Path(__file__).resolve().parents[1] / "_publication.py"))["staged"]


REPO = Path(__file__).resolve().parents[2]
REVISION = "074c3b01094443fb8b0af5dc8718aebc590e63cc"
REPORT = "experiments/2026-11-08-m2-real-keystroke/results/decoder.json"
REPORT_BLOB = "5ce59901f60daf29ec24548ad2ed87e503d2c090"


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def historical_order():
    raw = subprocess.check_output(["git", "cat-file", "blob", f"{REVISION}:{REPORT}"], cwd=REPO)
    header = f"blob {len(raw)}\0".encode("ascii")
    if hashlib.sha1(header + raw).hexdigest() != REPORT_BLOB:
        raise ValueError("historical report identity mismatch")
    groups = json.loads(raw, object_pairs_hook=unique_keys)["blocks"]
    paths = []
    for subject, names in groups.items():
        if not isinstance(names, list) or not names:
            raise ValueError("invalid historical subject roster")
        for name in names:
            if (not re.fullmatch(r"S[0-9]+/ses[0-9]+_block[0-9]+\.npz", name)
                    or name.split("/")[0] != subject):
                raise ValueError("invalid historical block identity")
        if names != sorted(names):
            raise ValueError("historical within-subject order disagrees with sidecar order")
        paths.extend(names)
    if len(groups) != 11 or len(paths) != 20 or len(set(paths)) != 20:
        raise ValueError("historical roster must contain 20 distinct blocks from 11 subjects")
    # The report groups by subject. The original writer sorted paths, not numeric subject IDs.
    return sorted(paths)


def select(cache):
    """Validate the original roster in memory, without creating a private index."""
    cache = cache.resolve(strict=True)
    if REPO in cache.parents or cache == REPO:
        raise ValueError("use a private cache outside the checkout")
    expected = historical_order()
    expected_set = set(expected)
    index = cache / "_index.json"
    if not index.is_file() or index.resolve(strict=True) != index:
        raise ValueError("missing or redirected cache index")
    rows = json.loads(index.read_bytes(), object_pairs_hook=unique_keys)["blocks"]
    selected = []
    seen = set()
    for row in rows:
        name = row["npz"]
        # Reject noncanonical names, including aliases masquerading as additional cache rows.
        if (not isinstance(name, str) or not re.fullmatch(r"S[0-9]+/[A-Za-z0-9_-]+\.npz", name)
                or name.casefold() in seen):
            raise ValueError("invalid or duplicate cache block")
        seen.add(name.casefold())
        if name in expected_set:
            selected.append(row)
    if [row["npz"] for row in selected] != expected:
        raise ValueError("cache membership or relative order disagrees with the historical roster")

    blocks = []
    identities = set()
    for ordinal, row in enumerate(selected):
        name = row["npz"]
        subject, stem = name[:-4].split("/")
        session, block = stem.split("_")
        sidecar = name[:-4] + ".json"
        identity = {"subject": subject, "session": session, "block": block}
        if row["sidecar"] != sidecar or any(row[k] != v for k, v in identity.items()):
            raise ValueError("cache row does not identify the historical block")
        for relative in (name, sidecar):
            path = cache / relative
            if not path.is_file() or path.resolve(strict=True) != path:
                raise ValueError("missing or redirected historical file")
            stat = path.stat()
            key = (stat.st_dev, stat.st_ino)
            if key in identities:
                raise ValueError("historical files share a physical identity")
            identities.add(key)
        metadata = json.loads((cache / sidecar).read_bytes(), object_pairs_hook=unique_keys)
        if any(metadata[k] != v for k, v in identity.items()):
            raise ValueError("sidecar identity mismatch")
        blocks.append({"subject": subject, "npz": str(cache / name), "noise_ordinal": ordinal})
    return {"historical_report_blob": REPORT_BLOB, "blocks": blocks}


def build(cache, output):
    cache = cache.resolve(strict=True)
    output = output.resolve()
    if output == REPO or REPO in output.parents or output == cache or cache in output.parents:
        raise ValueError("use a private cache and a separate fresh output outside the checkout")
    document = select(cache)
    output.mkdir(mode=0o700, exist_ok=False)
    try:
        with _staged(output / "_index.json") as _tmp:
            _tmp.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    except OSError:
        output.rmdir()
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    build(args.cache, args.output)


if __name__ == "__main__":
    main()
