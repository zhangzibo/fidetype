"""Generated, full-size source rosters. No historical trial inputs."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepare_t15 as prep


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


@pytest.fixture
def source():
    head = prep.replay.frozen_head()
    roster = {part: [digest(f"generated/{part}/{i}") for i in range(n)] for part, n in prep.SIZES.items()}
    features = [None, *head.mean[1:]]
    score = head.score(features)
    fit = set(np.random.default_rng(0).permutation(722)[:180])
    references, decisions, losses = {}, {}, {}
    for part, keys in roster.items():
        for i, key in enumerate(keys):
            location = dict(partition=part, position=i)
            if part == "val_select" and i in fit:
                references[key] = dict(**location, reference_logp_per_word=-i)
                continue
            candidate = digest(key + "/candidate")
            decisions[key] = dict(**location, candidate=candidate, zero_cutoff_action="OFFER" if i % 3 else "COMMIT",
                                  native_score=score, features=features)
            if part in ("val_select", "val_eval"):
                losses[key] = dict(**location, candidate=candidate, truth=digest(key) if i % 2 else candidate,
                                   sentence_deficit=None, max_word_deficit=0, logp_per_word=None)
    return dict(metadata=dict(schema="t15-joint-sources/1", registration=prep.REGISTRATION,
                              checkpoint_sha256=prep.CHECKPOINT, guard_sha256=prep.replay.GUARD_SHA,
                              llm_sha256=prep.QWEN, features=list(head.features)), roster=roster,
                references=references, decisions=decisions, losses=losses)


def command(source, tmp_path):
    raw = source if isinstance(source, str) else json.dumps(source)
    path = tmp_path / "source.json"
    path.write_bytes(raw.encode())
    return ["--sources", str(path), "--sources-sha256", digest(raw), "--candidate", str(tmp_path / "out.json")]


def test_generated_cli(source, tmp_path):
    args = command(source, tmp_path)
    subprocess.run([sys.executable, "-I", "-B", prep.__file__, *args], check=True)
    output = tmp_path / "out.json"
    before = output.read_bytes()
    data = json.loads(before)
    perm = np.random.default_rng(0).permutation(722)
    for role, wanted in zip(("fit", "policy", "ltt"), (perm[:180], perm[180:451], perm[451:]), strict=True):
        assert [r["key"] for r in data["parts"][role]] == [source["roster"]["val_select"][i] for i in wanted]
    parts, cutoff = prep.replay.partitions(data, prep.replay.frozen_head())
    assert cutoff == np.median(-perm[:180])
    for part in ("eval", "uniform", "shuffled"):
        assert [r["key"] for r in data["parts"][part]] == source["roster"].get(part, source["roster"]["val_eval"])
    assert parts["eval"][0].can_commit and not parts["eval"][0].wrong
    assert not parts["eval"][1].can_commit and parts["eval"][1].wrong and parts["eval"][1].fluent
    assert set(data["parts"]["uniform"][0]) == {"key", "position", "features", "can_commit"}
    with pytest.raises(FileExistsError):
        prep.main(args)
    assert output.read_bytes() == before


@pytest.mark.parametrize("table", ["references", "decisions", "losses"])
@pytest.mark.parametrize("form", ["pairs", "conflicting pairs", "duplicate object key"])
def test_reject_ambiguous_evidence_before_publication(source, tmp_path, table, form):
    records = source[table]
    key = next(iter(records))
    conflicting = dict(records[key], position=-1)
    if form == "duplicate object key":
        # Serialize the duplicate explicitly so both entries reach the JSON parser.
        members = json.dumps(records)[1:]
        raw_table = "{" + json.dumps(key) + ": " + json.dumps(conflicting) + ", " + members
        raw = json.dumps(source).replace(json.dumps(records), raw_table, 1)
        message = "duplicate JSON field or source key"
    else:
        pairs = list(records.items())
        if form == "conflicting pairs":
            pairs.insert(0, (key, conflicting))
        source[table] = pairs
        raw = json.dumps(source)
        message = f"{table} must be a JSON object"
    with pytest.raises(ValueError, match=message):
        prep.main(command(raw, tmp_path))
    assert not (tmp_path / "out.json").exists()


@pytest.mark.parametrize("fault", ["head order", "fit swap", "shared draw", "candidate join",
                                   "native score", "missing null", "source position", "digest"])
def test_reject_before_publication(source, tmp_path, fault):
    key = source["roster"]["val_eval"][0]
    if fault == "head order":
        source["metadata"]["features"].reverse()
    elif fault == "fit swap":
        fit = next(iter(source["references"]))
        source["references"][key] = source["references"].pop(fit)
    elif fault == "shared draw":
        source["roster"]["uniform"][0] = source["roster"]["shuffled"][0]
    elif fault == "candidate join":
        source["losses"][key]["candidate"] = digest("other")
    elif fault == "native score":
        source["decisions"][key]["native_score"] = np.nextafter(source["decisions"][key]["native_score"], 1.)
    elif fault == "missing null":
        del source["decisions"][source["roster"]["uniform"][0]]
    elif fault == "source position":
        source["roster"]["val_eval"][:2] = reversed(source["roster"]["val_eval"][:2])
    args = command(source, tmp_path)
    if fault == "digest":
        args[3] = "0" * 64
    with pytest.raises(ValueError):
        prep.main(args)
    assert not (tmp_path / "out.json").exists()
