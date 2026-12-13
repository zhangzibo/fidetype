"""Generated, text-free evidence for both private selector packets."""

import json
from pathlib import Path
import subprocess
import sys

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from fit_counterbalanced import BETAS
from prepare_selector_inputs import prepare
from produce_counterbalanced import fingerprint, produce, roster_hash
from test_produce_counterbalanced import source


@pytest.mark.parametrize(("tie", "invalid"), [
    (None, None), ("a", None), ("b", None), ("a", "b"), ("b", "a"),
])
def test_pair_through_cli(source, tmp_path, tie, invalid):
    def write(path, value):
        path.write_text(json.dumps(value), encoding="utf-8")

    epochs = [dict(checkpoint=fingerprint(["weights", i]),
                   artifacts={beta: fingerprint([i, beta]) for beta in BETAS}) for i in range(22)]
    write(tmp_path / "library.json", dict(training=fingerprint("training"), epochs=epochs))
    assignments = {
        role: [dict(block=b["block"], ids=b["ids"], roster=roster_hash(b["ids"])) for b in data["blocks"]]
        for role, data in source["assessments"].items()
    }
    args = [sys.executable, "-I", "-B", str(HERE / "fit_counterbalanced.py"), str(tmp_path / "library.json")]
    expected = {}
    for arm in ("a", "b"):
        packet = prepare(assignments, arm)
        packet_path, root = tmp_path / (arm + ".json"), tmp_path / arm
        write(packet_path, packet)
        args.extend(["--packet-" + arm, str(packet_path), "--evidence-" + arm, str(root)])
        chosen = 0 if arm == "a" else 1
        winning_beta = "2" if arm == "a" else "0.5"
        expected[arm] = epochs[chosen]["artifacts"][winning_beta]
        for index, item in enumerate(i for block in packet["visible_ids"] for i in block):
            folder = root / item
            folder.mkdir(parents=True)
            # B improves pooled PER from 3 edits to 2, despite worse mean item PER.
            # Later tied epochs must retain the first best. No data beyond patience.
            for i, epoch in enumerate(epochs[:chosen + 21]):
                edits = 0
                if arm == "b":
                    edits = int(index == 0) * 3 if i == 0 else int(index == 1) * 2
                if arm == invalid and i == index == 0:
                    edits = False
                candidate = epoch["checkpoint"]
                write(folder / (candidate + ".json"), dict(item=item, candidate=candidate,
                                                          edits=edits, phones=30 if index == 0 else 2))
            for beta, candidate in epochs[chosen]["artifacts"].items():
                exact = index == 0 and (beta == winning_beta or (tie == arm and beta == "0"))
                write(folder / (candidate + ".json"), dict(item=item, candidate=candidate, exact=exact))

    run = subprocess.run(args, capture_output=True, cwd=tmp_path)
    if invalid:
        assert run.returncode == 1
        assert run.stderr.splitlines() == [b"Incomplete or invalid selector evidence."]
        assert run.stdout == b""
        return
    if tie:
        assert run.returncode == 2 and b"Pending selection" in run.stderr and run.stdout == b""
        assert set(p.name for p in tmp_path.iterdir()) == {"library.json", "a.json", "b.json", "a", "b"}
        return
    assert run.returncode == 0, run.stderr
    selectors = json.loads(run.stdout)
    source["selectors"] = selectors
    for arm, record in selectors.items():
        assert record["artifact"] == expected[arm]
        manifest = dict(procedure=record["procedure"], artifact=record["artifact"],
                        visible_rosters=[roster_hash(ids) for ids in record["visible_ids"]])
        for assessment in source["assessments"].values():
            assessment["settings"][arm]["selection"] = fingerprint(manifest)
            for block in assessment["blocks"]:
                block[arm]["artifact"] = expected[arm]
    assert produce(source)["counterbalanced"]["selectors"]["b"]["artifact"] == expected["b"]
