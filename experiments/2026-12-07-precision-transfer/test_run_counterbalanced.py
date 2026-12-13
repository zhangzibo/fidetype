"""Run the private curator CLI as a subprocess on generated selector and assessment records."""

import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from compare import analyze
from fit_counterbalanced import BETAS
from prepare_selector_inputs import prepare
from produce_counterbalanced import fingerprint, produce, roster_hash
from test_produce_counterbalanced import source
import run_counterbalanced


@pytest.fixture
def bundle(tmp_path, source):
    assessments = source["assessments"]
    assignment = {}
    for role, data in assessments.items():
        block = data["blocks"][0]
        data["blocks"] = [block]
        block["ids"] = block["ids"][:2]
        for arm in ("a", "b"):
            block[arm]["decisions"] = block[arm]["decisions"][:2]
        assignment[role] = [dict(block=block["block"], ids=block["ids"], roster=roster_hash(block["ids"]))]

    epochs = [dict(checkpoint=fingerprint(i), artifacts={b: fingerprint([i, b]) for b in BETAS}) for i in range(21)]
    library = dict(training=fingerprint("training"), epochs=epochs)
    procedure = fingerprint(dict(library=library, max_epochs=120, patience=20,
                                 checkpoint="strictly-lower-pooled-greedy-PER", beta="maximum-visible-sentence-exact-count"))
    registered = dict(registration=source["registration"], assignment=fingerprint(assignment),
                      procedure=procedure, settings={})
    files = dict(assignment=assignment, library=library, settings=registered)
    for arm, beta in (("a", "0.5"), ("b", "2")):
        packet = files["packet-" + arm] = prepare(assignment, arm)
        winner = epochs[0]["artifacts"][beta]
        selector = dict(procedure=procedure, artifact=winner, visible_ids=packet["visible_ids"])
        source["selectors"][arm] = selector
        binding = fingerprint(dict(procedure=procedure, artifact=winner, visible_rosters=packet["visible_rosters"]))
        for item in packet["visible_ids"][0]:
            folder = tmp_path / ("evidence-" + arm) / item
            folder.mkdir(parents=True)
            rows = [(e["checkpoint"], dict(edits=0, phones=2)) for e in epochs]
            rows.extend((artifact, dict(exact=artifact == winner)) for artifact in epochs[0]["artifacts"].values())
            for candidate, counts in rows:
                (folder / (candidate + ".json")).write_text(json.dumps(dict(item=item, candidate=candidate, **counts)))
        scored = files["scored-" + arm] = dict(arm=arm, registration=source["registration"], assessments={})
        for role, data in assessments.items():
            settings = data["settings"][arm]
            settings["selection"] = binding
            registered["settings"][role] = {k: v for k, v in settings.items() if k != "selection"}
            block = data["blocks"][0]
            block[arm]["artifact"] = winner
            scored["assessments"][role] = dict(settings=settings, blocks=[dict(block=block["block"], **block[arm])])
    return files, analyze(produce(source))


def invoke(tmp_path, files, *extra):
    args = [sys.executable, "-I", "-B", str(HERE / "run_counterbalanced.py")]
    for name, value in files.items():
        path = tmp_path / (name + ".json")
        path.write_text(json.dumps(value))
        args.extend(["--" + name, str(path)])
    for arm in ("a", "b"):
        args.extend(["--evidence-" + arm, str(tmp_path / ("evidence-" + arm))])
    return subprocess.run([*args, *extra], capture_output=True, cwd=tmp_path, timeout=10)


def test_private_argument_error(tmp_path, bundle):
    files, _ = bundle
    run = invoke(tmp_path, files, "--unknown", str(tmp_path / "private-marker"))
    assert run.stdout == b""
    assert run.stderr.splitlines() == [b"Invalid command arguments."]
    assert run.returncode == 1


def test_substituted_library_rejected_before_fit(tmp_path, bundle, monkeypatch):
    files, _ = bundle
    files["library"]["training"] = fingerprint("substituted")
    paths = {}
    for name, value in files.items():
        path = tmp_path / (name + ".json")
        path.write_text(json.dumps(value))
        paths[name.replace("-", "_")] = path
    args = SimpleNamespace(**paths, evidence_a=tmp_path / "evidence-a", evidence_b=tmp_path / "evidence-b")
    monkeypatch.setattr(run_counterbalanced, "fit_pair", lambda *args: pytest.fail("started evidence lookup"))
    with pytest.raises(ValueError, match="procedure"):
        run_counterbalanced.run(args)


def test_report_only(tmp_path, bundle):
    files, expected = bundle
    run = invoke(tmp_path, files)
    assert run.returncode == 0 and not run.stderr
    assert json.loads(run.stdout) == expected
    for blocks in files["assignment"].values():
        assert all(item.encode() not in run.stdout for block in blocks for item in block["ids"])


@pytest.mark.parametrize("fault", ["packet", "assignment", "procedure", "registration", "settings", "selection",
                                  "artifact", "block", "roster", "missing decision", "missing evidence", "tie",
                                  "tie with substituted library"])
def test_fail_closed(tmp_path, bundle, fault):
    files, _ = bundle
    scored = files["scored-a"]
    record = scored["assessments"]["untouched"]
    row = record["blocks"][0]
    if fault == "packet":
        files["packet-a"] = files["packet-b"]
    elif fault in ("assignment", "procedure"):
        files["settings"][fault] = fingerprint("other")
    elif fault == "registration":
        scored["registration"] = fingerprint("other")
    elif fault in ("settings", "selection"):
        record["settings"]["loss" if fault == "settings" else "selection"] = fingerprint("other")
    elif fault in ("artifact", "block"):
        row[fault] = fingerprint("other")
    elif fault == "roster":
        row["decisions"].reverse()
    elif fault == "missing decision":
        row["decisions"].pop()
    else:
        if fault == "tie with substituted library":
            files["library"]["training"] = fingerprint("substituted")
        epoch = files["library"]["epochs"][0]
        for item in files["packet-b"]["visible_ids"][0]:
            folder = tmp_path / "evidence-b" / item
            if fault == "missing evidence":
                (folder / (epoch["checkpoint"] + ".json")).unlink()
            else:
                path = folder / (epoch["artifacts"]["1"] + ".json")
                path.write_text(json.dumps(dict(json.loads(path.read_text()), exact=True)))
    run = invoke(tmp_path, files)
    assert run.stdout == b""
    if fault == "tie":
        assert run.returncode == 2 and b"Pending selection" in run.stderr
    else:
        assert run.returncode == 1 and run.stderr.splitlines() == [b"Incomplete or mismatched counterbalanced evidence."]
