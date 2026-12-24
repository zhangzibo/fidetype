"""F6.2.7 gate G-E0: hash the EMG-EPN-612 zip and list its members (prereg section 2).

Reads the zip central directory only (names, sizes, CRC-32). It extracts nothing and opens no member.
Output: results/zip_listing.json (hashes and counts; no member content, no photo).

    OMP_NUM_THREADS=1 .venv/Scripts/python.exe -I experiments/2026-12-24-firewall-emg-intent/zip_listing.py \
        D:/bci-data/raw/emg-epn-612/EMG_EPN612_Dataset.zip
"""
from __future__ import annotations

import collections
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ZENODO = dict(record=4243260, version="2.0", license="cc-by-4.0", size=5705707254,
              md5="928e1642bc641b329d05e7ab3e19306f")


def main(path: str) -> dict:
    md5, sha = hashlib.md5(), hashlib.sha256()
    size = 0
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            md5.update(b)
            sha.update(b)
            size += len(b)
    infos = zipfile.ZipFile(path).infolist()
    listing = "\n".join(f"{i.filename}\t{i.file_size}\t{i.CRC:08x}" for i in infos) + "\n"
    groups: dict = {}
    for grp in ("trainingJSON", "testingJSON"):
        js = [i for i in infos if f"/{grp}/" in i.filename and i.filename.endswith(".json")]
        ids = sorted(int(m.group(1)) for i in js if (m := re.search(r"/user(\d+)/user\1\.json$", i.filename)))
        photos = sum(1 for i in infos if f"/{grp}/" in i.filename and re.search(r"\.(png|jpg)$", i.filename))
        sizes = sorted(i.file_size for i in js)
        groups[grp] = dict(n_json=len(js), n_json_name_ok=len(ids), ids_1_to_306=ids == list(range(1, 307)),
                           photo_files=photos, json_bytes_min=sizes[0], json_bytes_max=sizes[-1],
                           json_bytes_total=sum(sizes))
    ext = collections.Counter(i.filename.rsplit(".", 1)[-1] for i in infos if not i.filename.endswith("/"))
    return dict(card="F6.2.7 gate G-E0", file=Path(path).name, bytes=size, md5=md5.hexdigest(),
                sha256=sha.hexdigest(), zenodo=ZENODO,
                md5_matches_zenodo=md5.hexdigest() == ZENODO["md5"], size_matches_zenodo=size == ZENODO["size"],
                n_members=len(infos), uncompressed_bytes=sum(i.file_size for i in infos),
                extensions=dict(sorted(ext.items())), groups=groups,
                member_listing_sha256=hashlib.sha256(listing.encode("utf-8")).hexdigest())


if __name__ == "__main__":
    res = main(sys.argv[1])
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "zip_listing.json").write_bytes((json.dumps(res, indent=1, sort_keys=True) + "\n").encode())
    print(json.dumps(res, indent=1))
