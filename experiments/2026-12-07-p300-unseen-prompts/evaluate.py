"""Retrospective evaluation on complete prompts excluded from pooled calibration."""
import argparse
import hashlib
import json
import math
from pathlib import Path

from fidetype.adapters import bigp3bci
from fidetype.demo import p300_speller

MANIFEST = (Path(__file__).resolve().parents[2] / "src/fidetype/benchmark/hub/manifests"
            / "bigp3bci-physionet-1.0.0-study-a-rc.json")
MANIFEST_SHA = "495ebdfa92b3b7d770a0d80487fcac15b942ac28e9c5d1fe074bf349d3d09b29"


def prompt(run):
    if not len(run.trial_target) or any(t < 0 or t >= len(run.item_labels) for t in run.trial_target):
        raise ValueError("missing target identity")
    return tuple(run.item_labels[t] for t in run.trial_target)


def select(subjects):
    calibration = {prompt(r) for s in subjects for r in s.train}
    test = [p300_speller.Subject(s.name, s.train, [r for r in s.test if prompt(r) not in calibration])
            for s in subjects]
    return test, {"calibration_words": len(calibration),
                  "calibration_characters": sum(len(prompt(r)) for s in test for r in s.train),
                  "eligible_words": len({prompt(r) for s in test for r in s.test}),
                  "eligible_runs": sum(len(s.test) for s in test)}


def load_subjects(root):
    raw = MANIFEST.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != MANIFEST_SHA:
        raise ValueError("unexpected Study A manifest")
    people = {}
    for record in sorted(json.loads(raw)["files"], key=lambda row: row["name"]):
        rel = Path(record["name"])
        phase = rel.parts[-3]
        if phase == "Train" and rel.stem[-2:] not in ("01", "02", "03"):
            continue
        path = root / rel
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != record["sha256"]:
                raise ValueError("Study A recording digest differs")
        person = rel.parts[-5]
        if person not in people:
            people[person] = p300_speller.Subject(person, [], [])
        runs = people[person].train if phase == "Train" else people[person].test
        runs.append(bigp3bci.read_run(path))
    return list(people.values())


def score(subjects):
    selected, counts = select(subjects)
    sizes = [sum(len(prompt(r)) for r in s.test) for s in selected]
    if not sizes or min(sizes) == 0 or len(set(sizes)) != 1:
        raise ValueError("interval requires equally exposed participants")
    result = p300_speller.run(selected, print_fn=lambda *args: None)
    rows = list(result["per_user"].values())
    n, wrong = result["test_characters"], result["wrong_commits"]
    if len(rows) != len(sizes) or any(r["characters"] != sizes[0] for r in rows) or n != sum(sizes):
        raise ValueError("scored exposure differs from the eligible test set")
    commits = sum(r["commits"] for r in rows)
    offers = sum(r["offers"] for r in rows)
    radius = math.sqrt(math.log(2 / 0.05) / (2 * len(rows)))
    return {**counts, "participants": len(rows), "characters_per_person": sizes[0],
            "test_characters": n, "commits": commits, "offers": offers, "withholds": n - commits - offers,
            "guard_refused": result["guard_refused"] is not None, "wrong_commits": wrong,
            "wrong_per_item": wrong / n, "participant_hoeffding_95": [max(0, wrong/n-radius), min(1, wrong/n+radius)]}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path, help="download directory containing bigP3BCI-data")
    subjects = load_subjects(cli.parse_args().root)
    retained, counts = select(subjects)
    if (len(subjects), counts["calibration_words"], counts["calibration_characters"],
        counts["eligible_words"], counts["eligible_runs"]) != (13, 3, 273, 2, 26):
        raise ValueError("input differs from the frozen prompt inventory")
    if any(len(s.test) != 2 or sum(len(prompt(r)) for r in s.test) != 15 for s in retained):
        raise ValueError("incomplete participant exposure")
    print(json.dumps(score(subjects), indent=2, allow_nan=False))
