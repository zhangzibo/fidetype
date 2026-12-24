"""P11-02 read-only, aggregate-only ascertainment. Never publish pins or start a fit."""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import struct
import sys
import zlib
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import ClassVar

from fidetype.data import spanishbcbl as sb

if __package__:
    from . import blocks as b
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import blocks as b

SHOTS = 8
ORIGINAL, INDEXED, MATCHED = 81, 80, 57
# Raw clock -> (distinct ses1 people, distinct two-session targets).
INVENTORY = {1000: (3, 1), 2048: (10, 3)}
FIRST = ("ses1", "block1")
PAIR = ("block1", "block2")


def require(ok):
    if not ok:
        raise ValueError("unsupported or inconsistent metadata")


def read(path, limit=2_000_000):
    require(path.stat().st_size <= limit)
    return path.read_text(encoding="utf-8")


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs))
    return result


def header(path):
    """SDK indent=1 prefix only. Stop at the opening bracket, before the first trial."""
    with path.open("rb", buffering=0) as f:
        prefix, closing = bytearray(), bytearray()
        quoted = escaped = False
        key_start = None
        line_start = 0
        while len(prefix) < 65536:
            ch = f.read(1)
            require(ch and len(prefix) - line_start < 4096)
            if ch == b"\n":
                line_start = len(prefix) + 1
            if quoted:
                if escaped:
                    escaped = False
                elif ch == b"\\":
                    escaped = True
                elif ch == b'"':
                    quoted = False
                    if key_start is not None and json.loads(prefix[key_start:] + ch) == "segments":
                        # Recognize the key before its value. Never read past a bad opener.
                        require(closing == b"}" and prefix[line_start:].lstrip() + ch == b'"segments"')
                        require(len(prefix) + 4 <= 65536 and len(prefix) - line_start + 4 <= 4096)
                        for expected in (b":", b" ", b"["):
                            require(f.read(1) == expected)
                        root = json.loads(prefix + b'":null}', object_pairs_hook=unique)
                        del root["segments"]
                        return root
            elif ch == b'"':
                quoted = True
                is_key = closing[-1:] == b"}" and prefix.rstrip()[-1:] != b":"
                key_start = len(prefix) if is_key else None
            elif ch == b"[":
                # Only metadata arrays can reach this branch. Validate their parent first.
                require(len(closing) > 1 and closing[:1] == b"}")
                root = json.loads(prefix + b"null" + closing[::-1], object_pairs_hook=unique)
                require(next(reversed(root)) in ("source", "preprocessing", "qc"))
                closing.extend(b"]")
            elif ch == b"{":
                closing.extend(b"}")
            elif ch in (b"}", b"]"):
                require(closing and closing.pop() == ch[0])
            prefix.extend(ch)
    raise ValueError("missing metadata boundary")


def mat_counts(path):
    """Little-endian compressed MAT v5. Read dimensions and the ntrials scalar only."""
    found = {}
    with path.open("rb", buffering=0) as f:
        magic = f.read(128)
        require(magic.startswith(b"MATLAB 5.0") and magic[126:] == b"IM")
        for _ in range(256):
            kind, size = struct.unpack("<II", f.read(8))
            end = f.tell() + size
            require(kind == 15 and end <= os.fstat(f.fileno()).st_size)
            stream = zlib.decompressobj()

            def take(n):
                # Cap inflation at the current header field. Seek over payloads.
                require(0 < n <= 128)
                buf = b""
                while len(buf) < n:
                    chunk = stream.unconsumed_tail or f.read(min(128, end - f.tell()))
                    require(chunk and not stream.eof)
                    buf += stream.decompress(chunk, n - len(buf))
                return buf

            def field():
                tag = take(8)
                code, length = struct.unpack("<II", tag)
                if code >> 16:
                    require(code >> 16 <= 4)
                    return code & 65535, tag[4:4 + (code >> 16)]
                return code, take((length + 7) // 8 * 8)[:length]

            require(struct.unpack("<II", take(8))[0] == 14)
            flags, dims, name = field()[1], field()[1], field()[1]
            if name in (b"sequences", b"sequences_tr", b"ntrials"):
                require(name not in found)
                rows, cols = struct.unpack("<ii", dims)
                require(rows == 1 and cols > 0)
                if name == b"ntrials":
                    require(cols == 1 and flags[0] == 6)
                    code, value = field()
                    require(code == 2 and len(value) == 1)
                    found[name] = value[0]
                else:
                    require(flags[0] == 1)
                    found[name] = cols
            if len(found) == 3:
                require(found[b"sequences_tr"] == sb.N_TRAINING_TRIALS)
                require(found[b"sequences"] == found[b"ntrials"] + sb.N_TRAINING_TRIALS)
                return found[b"sequences"]
            f.seek(end)
    raise ValueError("missing trial inventory")


def fif_info(path):
    """Follow FIFF tags in MEAS_INFO. Only read block numbers, Hz and device-to-head."""
    stack, transforms, hpi, rates = [], [], [], []
    hpi_blocks = 0
    with path.open("rb", buffering=0) as f:
        for _ in range(8192):
            kind, dtype, size, nxt = struct.unpack(">iiii", f.read(16))
            end = f.tell() + size
            require(0 <= size and nxt >= 0 and kind != 300)  # never traverse data buffers
            if kind in (104, 105):
                require(size == 4)
                block, = struct.unpack(">i", f.read(4))
                if kind == 104:
                    require(block not in (102, 112, 119))
                    hpi_blocks += block == 109
                    stack.append(block)
                else:
                    require(stack and stack.pop() == block)
                    if block == 101:
                        if not transforms and hpi_blocks == 1:
                            transforms = hpi  # MNE read_meas_info fallback
                        require(len(transforms) == len(rates) == 1)
                        return rates[0], transforms[0]
            elif stack[-2:] == [100, 101] and kind == 201:
                require(dtype == 4 and size == 4)
                rates.append(struct.unpack(">f", f.read(4))[0])
            elif stack in ([100, 101], [100, 101, 109]) and kind == 222:
                require(dtype == 35 and size == 104)
                if struct.unpack(">ii", f.read(8)) == (1, 4):
                    v = struct.unpack(">12f", f.read(48))
                    target = hpi if stack[-1] == 109 else transforms
                    target.append([[*v[3*i:3*i+3], v[9+i]] for i in range(3)] + [[0., 0., 0., 1.]])
            f.seek(nxt or end)
    raise ValueError("missing measurement header")


@dataclass(frozen=True, repr=False)
class Fold:
    hz: int
    sources: tuple[str, ...]
    target: str
    shots: ClassVar[int] = SHOTS
    test_policy: ClassVar[str] = "all_ses2_test"

    def identities(self):
        return tuple(b._order(self.sources, self.target))


def select(eligible):
    """In-memory identities only. Resolve repeats by lowest eligible numeric code."""
    folds = []
    for hz, (n_people, n_targets) in INVENTORY.items():
        sessions = eligible.get(hz, set())
        first, both = {}, {}
        for subject in sorted({s for s, _, _ in sessions}, key=lambda s: int(s[1:])):
            if all((subject, "ses1", k) in sessions for k in PAIR):
                person = b.run.person(subject)
                first.setdefault(person, subject)
                if all((subject, "ses2", k) in sessions for k in PAIR):
                    both.setdefault(person, subject)
        require((len(first), len(both)) == (n_people, n_targets))
        for person, target in both.items():
            sources = tuple(s for p, s in first.items() if p != person)
            require(len(sources) >= 2)
            folds.append(Fold(hz, sources, target))
    require(len({b.run.person(f.target) for f in folds}) == len(folds))
    return tuple(folds)


def screen(headers):
    """Recheck ascertainment before consulting independent corroboration."""
    eligible = {hz: set() for hz in INVENTORY}
    dests, dirs, files, versions = {}, {}, set(), set()
    for identity, d in sorted(headers.items()):
        s = identity[0]
        hz, n = d["source"]["sfreq_raw"], d["n_times"]
        require(hz in INVENTORY and type(n) is int and n > 0)
        require(b.run.person(s) == d["participant"])
        require(type(d["schema"]) is int and d["schema"] == b.pp.SIDECAR_SCHEMA)
        require(d["sfreq"] == b.CONFIG.sfreq_out)
        # Reuse the source validator with only the metadata it reads, never a candidate Plan.
        context = SimpleNamespace(plan=SimpleNamespace(raw_hz=hz), directories=dirs, files=files)
        b._Audit.source(context, d, SimpleNamespace(identity=identity, samples=n))
        prep = d["preprocessing"]
        require(prep["version"] == b.CONFIG.version and b._digest(prep["config"]) == b._digest(b.CONFIG.to_dict()))
        versions.add(prep["mne_version"])
        dest, out = prep["destination_dev_head_t"], prep["dev_head_t_out"]
        require(dests.setdefault(s, dest) == dest and transforms_match(dest, out))
        q = d["qc"]["alignment"]
        if q["key_matched_fraction"] == 1.:
            b._alignment(q, q["n_keys"])
            eligible[hz].add(identity)
    require(len(versions) == 1 and next(iter(versions)).strip())
    require(sum(map(len, eligible.values())) == MATCHED)
    return select(eligible)


def transforms_match(a, c):
    return (len(a) == len(c) == 4 and all(len(row) == 4 for row in a + c)
            and all(math.isfinite(x) and abs(x - y) <= 2**-23
                    for left, right in zip(a, c) for x, y in zip(left, right)))


def history(lines):
    """Keep a DONE only with the corresponding run, queue item, start and head source."""
    completed = {}
    current, heads, queued, running = False, {}, {}, {}
    for line in lines:
        msg = line.partition(" INFO ")[2]
        if msg.startswith("START pid="):
            current = f" preset=default version={b.CONFIG.version} " in msg
            heads, queued, running = {}, {}, {}
        elif msg.startswith("destination "):
            _, subject, _, key = msg.split()
            heads[subject] = key
        elif msg.startswith("QUEUED "):
            key, fif = msg[7:].split(" (", 1)
            queued[key] = fif.rsplit(", est ", 1)[0]
        elif msg.startswith("START "):
            key = msg.split()[1]
            completed.pop(key, None)
            running[key] = (current, queued.get(key), heads.get(key.partition("/")[0]))
        elif msg.startswith("DONE "):
            m = re.match(r"DONE (\S+) in \d+s: segments=(\d+) keys matched=([\d.]+) ", msg)
            require(m and m[1] in running)
            completed[m[1]] = (*running.pop(m[1]), int(m[2]), float(m[3]), "(log reassigned)" not in msg)
    return completed

def index_cache(cache):
    idx = json.loads(read(cache / "_index.json"), object_pairs_hook=unique)
    require(idx["schema"] == b.pp.SIDECAR_SCHEMA and len(idx["blocks"]) == INDEXED)
    headers, counts = {}, {}
    for row in idx["blocks"]:
        identity = s, session, block = tuple(row[k] for k in ("subject", "session", "block"))
        require(identity not in headers and session in ("ses1", "ses2") and block in PAIR)
        b.run.person(s)
        stem = f"{s}/{session}_{block}"
        require(row["sidecar"] == stem + ".json" and row["npz"] == stem + ".npz")
        require((cache / row["npz"]).is_file())
        path = cache / row["sidecar"]
        require(not path.is_symlink() and not path.parent.is_symlink() and not path.parent.is_junction())
        d = header(path)
        require(all(d[k] == row[k] for k in ("subject", "session", "block", "participant", "sfreq", "n_times", "qc")))
        require(d["preprocessing"]["version"] == row["version"])
        require(type(row["n_segments"]) is int and row["n_segments"] > sb.N_TRAINING_TRIALS)
        headers[identity], counts[identity] = d, row["n_segments"]
    for suffix in ("json", "npz"):
        require(len(list(cache.glob(f"S*/ses*_block*.{suffix}"))) == len(headers))
    return headers, counts


def inventory(raw):
    def listing(path):
        entries = {}
        for line in read(path).splitlines():
            if line.startswith("MEG/"):
                rel, size, oid = line.split("\t")
                require(rel not in entries and re.fullmatch("[0-9a-f]{64}", oid))
                require("\\" not in rel and not set(rel.split("/")) & {"", ".", ".."} and ":" not in rel)
                entries[rel] = int(size), oid
        return entries

    receipt, = raw.glob("_download*.tsv")
    snapshot, = raw.glob("_*.json")
    table = listing(raw / "_filelist.tsv")
    require(table == listing(receipt))
    # Discover the remote inventory independently of both local lists.
    rows = json.loads(read(snapshot), object_pairs_hook=unique)
    remote = {}
    for row in rows:
        rel = row["path"]
        if not rel.startswith("MEG/"):
            continue
        if row.get("type") == "directory":
            require(not rel.lower().endswith((".fif", ".mat")) and "lfs" not in row)
            continue
        require(row.get("type", "file") == "file" and rel not in remote)
        require(type(row.get("size")) is int and isinstance(row.get("lfs"), dict))
        remote[rel] = row["size"], row["lfs"].get("oid")
    require(table and remote == table)
    fif = [k for k in table if k.startswith("MEG/FIF/") and k.lower().endswith(".fif")]
    logs = [k.split("/")[-1] for k in table if k.startswith("MEG/logs/") and k.lower().endswith(".mat")]
    specs = sb.discover_blocks(fif, logs).blocks
    by_id = unique([((s.subject, s.session, s.block), s) for s in specs])
    require(len(specs) == ORIGINAL and len({s.log for s in specs}) == len(specs))
    require(all(next(k for k in by_id if k[0] == s)[1:] == FIRST for s in {k[0] for k in by_id}))
    return table, by_id


def corroborate(raw, table, specs, traces, headers, counts, selected):
    totals, passes, heads = Counter(), set(), {}
    for identity in sorted(selected):
        subject = identity[0]
        spec = specs[identity]
        first = specs[subject, *FIRST]
        d = headers[identity]
        src, qc = d["source"], d["qc"]
        paths = [spec.fif, *spec.split_parts, spec.log]
        checks = {
            "recording_identity": (src["fif"], src["split_parts"], src["session_dir"]) ==
                                  (spec.fif, spec.split_parts, spec.session_dir),
            "original_log": src["log"] == spec.log == qc["log_used"] and qc["log_reassigned"] is False,
            "inventory_sizes": all((raw / rel).stat().st_size == table[rel][0] for rel in paths),
            "versioned_completion": traces.get(spec.key) ==
                                    (True, spec.fif, first.key, counts[identity], 1., True),
        }
        if checks["inventory_sizes"]:
            if subject not in heads:
                heads[subject] = fif_info(raw / first.fif)
            hz = heads[subject][0] if identity[1:] == FIRST else fif_info(raw / spec.fif)[0]
            checks["recording_clock"] = hz == src["sfreq_raw"]
            checks["first_block_head"] = transforms_match(heads[subject][1], d["preprocessing"]["destination_dev_head_t"])
            checks["scheduled_count"] = mat_counts(raw / spec.log) == counts[identity]
        totals.update(checks)
        if all(checks.values()):
            passes.add(identity)
    return dict(totals), passes


def preflight(base):
    raw = base / "SpanishBCBL"
    cache = base / "cache/spanishbcbl/v1"
    headers, counts = index_cache(cache)
    folds = screen(headers)
    selected = {key for fold in folds for key in fold.identities()}
    table, specs = inventory(raw)
    traces = history(read(cache / "_preprocess.log").splitlines())
    objects = [table[name][1] for k in selected for name in (specs[k].fif, *specs[k].split_parts, specs[k].log)]
    require(len(objects) == len(set(objects)))
    checks, passed = corroborate(raw, table, specs, traces, headers, counts, selected)
    return {
        "status": "blocked", "shots": SHOTS, "evaluation": Fold.test_policy, "indexed_blocks": len(headers),
        "original_blocks": len(specs), "inventory_entries_agree": len(table),
        "indexed_with_completion": sum(specs[k].key in traces for k in headers),
        "fully_matched_blocks": sum(d["qc"]["alignment"]["key_matched_fraction"] == 1 for d in headers.values()),
        "cohorts": [{"raw_hz": hz, "targets": sum(f.hz == hz for f in folds),
                     "unresolved_blocks": sum(headers[k]["source"]["sfreq_raw"] == hz for k in selected - passed),
                     "sources_per_target": len(next(f.sources for f in folds if f.hz == hz))}
                    for hz in INVENTORY],
        "required_blocks": len(selected), "distinct_inventory_objects": len(objects),
        "required_blocks_passing": checks,
        "all_metadata_checks": len(passed),
        "folds_passing_metadata": sum(set(f.identities()) <= passed for f in folds),
        "unverified": ["actual_logged_trial_roster", "current_content_hashes", "trusted_publisher_manifest",
                       "channel_order", "split_counts_and_windows", "independent_review"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--preflight", required=True, action="store_true")
    parser.parse_args()
    try:
        report = preflight(Path(os.environ.get("FIDETYPE_BCI_DATA") or "~/bci-data").expanduser())
    except Exception:
        print(json.dumps({"status": "blocked", "reason": "incomplete or inconsistent metadata"}))
        return 1
    print(json.dumps(report, allow_nan=False))
    return 3  # Metadata alone can never clear the provenance gate.


if __name__ == "__main__":
    sys.exit(main())
