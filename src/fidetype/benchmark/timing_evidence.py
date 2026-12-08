"""Local evidence for paired timing-only diagnostics on full oracle EMG submissions."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from fidetype.benchmark.submission import SubmissionError
from fidetype.benchmark.timing_only import paired_accuracy


DECODERS = {
    "kt-semg": ("shrinkage-LDA key decoder (adapter reference, oracle key timing)", {"cross-session"}),
    "emg2qwerty": ("shrinkage-LDA key decoder per user (adapter reference, oracle key timing)", {"personalised"}),
    "toronto-semg": ("Key-press CNN + en char 6-gram beam (Fidetype)",
                     {"session-calibrated", "cross-session", "cross-subject"}),
}
SCHEMA = "fidetype.decoder-timing-evidence/2"


class ReferenceDigest:
    """Commit to each unit, cluster and ordered label sequence without retaining trial text."""

    def __init__(self):
        self.rows = {}

    def add(self, key, group, text):
        if key in self.rows:
            raise SubmissionError("duplicate unit in timing references")
        row = json.dumps([key, group, text], ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.rows[key] = hashlib.sha256(row).digest()

    def digest(self):
        # The key contains the stable parent hash and, for EMG prompts, its within-session index.
        return hashlib.sha256(b"".join(self.rows[key] for key in sorted(self.rows))).hexdigest()


def run_binding(folder, split):
    from fidetype.benchmark.scorecard import CONTROL_KINDS, load_manifest

    folder = Path(folder)
    manifest = load_manifest(folder)
    track = split["track"]
    allowed = DECODERS.get(track)
    if (manifest.track != track or not allowed or allowed[0] != manifest.base.decoder["name"]
            or manifest.regime not in allowed[1] or manifest.coverage or manifest.target is not None):
        raise SubmissionError("timing evidence requires the corresponding full oracle decoder submission")
    paths = ["submission.json", "units.jsonl"]
    for kind in CONTROL_KINDS:
        if (folder / "controls" / kind).is_dir():
            raise SubmissionError("oracle timing evidence requires JSONL submission controls")
        rel = f"controls/{kind}.jsonl"
        if (folder / rel).is_file():
            paths.append(rel)
    if not (folder / "units.jsonl").is_file():
        raise SubmissionError("oracle timing evidence requires JSONL decoder outputs")
    sha = hashlib.sha256()
    for name in paths:
        digest = hashlib.sha256()
        with (folder / name).open("rb") as f:
            while chunk := f.read(1 << 20):
                digest.update(chunk)
        sha.update(name.encode("ascii") + b"\0" + digest.digest())
    return dict(track=track, regime=manifest.regime, split_digest=split["digest"], submission_sha256=sha.hexdigest())


def read_result(path, binding, denominators, reference_sha256):
    try:
        evidence = json.loads(Path(path).read_bytes())
        if (not isinstance(evidence, dict) or evidence.get("schema") != SCHEMA
                or evidence.get("binding") != binding):
            raise SubmissionError("timing evidence does not match the submission and split")
        if evidence.get("reference_sha256") != reference_sha256:
            raise SubmissionError("timing evidence does not match the held-out references")
        counts = evidence["counts"]
        if not isinstance(counts, list) or not all(
            isinstance(row, list) and len(row) == 3 and all(type(x) is int and 0 <= x <= 2**31-1 for x in row)
            for row in counts
        ):
            raise SubmissionError("invalid timing evidence counts")
        if sorted(r[0] for r in counts if r[0]) != sorted(n for n in denominators if n):
            raise SubmissionError("timing evidence cluster denominators differ from the scored truth")
        result = paired_accuracy(counts)
    except (OSError, ValueError, KeyError) as err:
        raise SubmissionError(f"cannot apply timing evidence: {err}") from err
    return dict(**binding, metric="held-out top-1 key accuracy", seed=0,
                cluster="run" if binding["track"] == "kt-semg" else "participant", **result)
