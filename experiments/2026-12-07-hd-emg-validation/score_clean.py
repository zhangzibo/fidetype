"""Score independent annotations against the pinned Hyser upstream flags.

Supply a private JSON object with header_sha256 and signal_sha256 matching
validate.FILES, a protocol_sha256 for the separate assessment, blinded=true
and labels as [column, second, quality] rows. Column is the zero-based WFDB
signal column, not a grid-local index. Second s denotes [s, s+1) from sample
zero. Quality is clean, poor or unknown. Omitted cells remain unlabelled.
Verify the assessment's independence separately. The declaration is not proof.
"""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate annotation field")
    return obj


def labels_for(raw, files, stem):
    doc = json.loads(raw, object_pairs_hook=unique)
    keys = {"header_sha256", "signal_sha256", "protocol_sha256", "blinded", "labels"}
    if not isinstance(doc, dict) or set(doc) != keys or doc["blinded"] is not True:
        raise ValueError("expected independent blinded channel-second annotations")
    if (doc["header_sha256"] != files[stem + ".hea"][1]
            or doc["signal_sha256"] != files[stem + ".dat"][1]):
        raise ValueError("annotation recording mismatch")
    digest = doc["protocol_sha256"]
    if (not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest)
            or digest in {value[1] for value in files.values()}):
        raise ValueError("a separate assessment protocol digest is required")
    labels = {}
    if not isinstance(doc["labels"], list):
        raise ValueError("expected annotation rows")
    for row in doc["labels"]:
        if not isinstance(row, list) or len(row) != 3:
            raise ValueError("expected column, second, quality")
        col, second, quality = row
        if (type(col) is not int or not 0 <= col < 256 or type(second) is not int
                or not 0 <= second < 4 or quality not in ("clean", "poor", "unknown")):
            raise ValueError("invalid channel-second annotation")
        if (col, second) in labels:
            raise ValueError("duplicate channel-second")
        labels[col, second] = quality
    return labels, digest


def score(labels, grids, reports):
    if len(grids) != 4 or any(len(g) != 64 for g in grids) or sorted(sum(grids, [])) != list(range(256)):
        raise ValueError("expected four disjoint 64-channel grids")
    counts = dict(flat=0, clipped=0, line_noisy=0, nonfinite=0, any_flag=0)
    clean = 0
    for columns, blocks in zip(grids, reports, strict=True):
        for second, block in zip(range(4), blocks, strict=True):
            if block.partial or block.n != 2048 or block.start != second * 2048:
                raise ValueError("missing or misaligned flag block")
            flags = (block.flat, block.clipped, block.line_noisy, block.nonfinite)
            for col, *values in zip(columns, *flags, strict=True):
                if labels.get((col, second)) != "clean":
                    continue
                clean += 1
                for key, value in zip(counts, [*values, any(values)], strict=True):
                    counts[key] += int(bool(value))
    poor = sum(v == "poor" for v in labels.values())
    return dict(channel_seconds=1024, clean=clean, poor=poor, unknown_or_missing=1024-clean-poor,
                false_flags=counts, false_flag_rate=counts["any_flag"] / clean if clean else None)


def measure(folder, annotations):
    # Reuse the pinned decoder, grid ordering and detector from the original report.
    base = runpy.run_path(str(Path(__file__).with_name("validate.py")))
    raw = annotations.read_bytes()
    labels, protocol = labels_for(raw, base["FILES"], base["STEM"])
    volts, grids = base["read_record"](folder)

    def reports():
        for columns in grids:
            detector = base["preset"]("hd-emg", 2048, len(columns), unit="V", line_hz=50)
            detector.process(volts[:, columns])
            yield detector.flags()

    return dict(score(labels, grids, reports()), annotations_sha256=sha256(raw).hexdigest(),
                protocol_sha256=protocol, independence="declared, requires external verification")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("annotations", type=Path)
    args = parser.parse_args()
    print(json.dumps(measure(args.folder, args.annotations), allow_nan=False, indent=2))
