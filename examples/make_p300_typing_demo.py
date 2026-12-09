"""Reproduce the typing page's action-only sample from public calibration EEG."""

import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path

from fidetype.adapters import bigp3bci as p300
from fidetype.collector.processors import TrustProcessor


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "src/fidetype/benchmark/hub/manifests/bigp3bci-physionet-1.0.0-study-a-rc.json"
GUARD = ROOT / "examples/collector/trust-example.json"


def read_calibration(root, entry):
    path = root / entry["name"]
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != entry["sha256"]:
            raise ValueError("Calibration file differs from the public manifest")
    return p300.read_run(path)


def generate(root):
    manifest = MANIFEST.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(manifest).hexdigest() != "495ebdfa92b3b7d770a0d80487fcac15b942ac28e9c5d1fe074bf349d3d09b29":
        raise ValueError("Unexpected public recording manifest")
    config = GUARD.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(config).hexdigest() != "166049c421256840c44ab1f03e281e3dfab24a8cbb3938162c3393a77ed0e66d":
        raise ValueError("Unexpected demonstration guard configuration")
    groups = {}
    for entry in json.loads(manifest)["files"]:
        rel = Path(entry["name"])
        if rel.parents[1].name == "Train":
            groups.setdefault(rel.parents[3].name, {})[int(rel.stem[-2:])] = entry
    if len(groups) != 13:
        raise ValueError("Incomplete Study A calibration roster")
    contributors = Counter()
    for person in sorted(groups)[:3]:
        fit = read_calibration(root, groups[person][1])
        mask = fit.flash_trial >= 0
        model = p300.FlashLda.fit(p300.flash_features(fit)[mask], fit.flash_is_target[mask])
        run = read_calibration(root, groups[person][2])
        llr = model.llr(model.score(p300.flash_features(run)))
        scores = p300.item_log_posteriors(run, llr, sequences=2)
        stream = io.StringIO()
        trials = p300.write_replay(stream, run, scores, sequences=2)
        proc = TrustProcessor("demo", lambda _: None, GUARD)
        seen = set()
        finals = 0
        for line in stream.getvalue().splitlines():
            for _, event in proc.process([("demo", json.loads(line))]):
                if event["type"] == "trust_decision" and event["is_final"]:
                    seen.add(event["action"])
                    finals += 1
        if not trials or finals != trials:
            raise ValueError("Incomplete decision replay")
        contributors.update(seen)
    # Only the presence of an action across all three recordings survives.
    # Assign local replay positions and suppress all text, timing and scores.
    rows = []
    for action in sorted(contributors):
        if contributors[action] == 3:
            i = len(rows)
            rows.append({"type": "trust_decision", "action": action, "is_final": True,
                         "seq": i, "utterance": i, "p_top1": None, "score_semantics": "none"})
    if not rows:
        raise ValueError("No shared action categories in this input")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path, help="local directory containing bigP3BCI-data")
    for row in generate(parser.parse_args().data):
        print(json.dumps(row, separators=(",", ":")))
