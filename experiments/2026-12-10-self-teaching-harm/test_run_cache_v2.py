"""Generated on-disk bundles only. Exercise the draft CPU argument path."""
import hashlib
import io
import json
import subprocess
import sys
from zipfile import ZipFile

import numpy as np
import pytest

torch = pytest.importorskip("torch")
import run_cache_v2 as runner
import static_policy_v2 as policy
from fidetype.lm import CharNgramLM


def pin(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, obj):
    path.write_text(json.dumps(obj), encoding="utf-8")


@pytest.fixture
def bundle(tmp_path):
    root = tmp_path
    w = np.zeros((41, 1), np.float32)
    w[1] = 1
    np.savez(root / "head.npz", weight=w, bias=np.zeros(41, np.float32))
    roster = {}
    labels = {role: {} for role in ("training", "check", "evaluation")}
    for s, count in runner.PHASE_C.items():
        rows = []
        start = 117 if s == 17 else 69
        for i in range(69 + count):
            key = f"private/{s}/{i}"
            phase = "A" if i < 24 else "B" if i < 69 else "C"
            rows.append(dict(si=s, idx=i, phase=phase, id=key))
            if phase == "B":
                continue
            if i < start:
                labels["check"][key] = [1]
            elif (i - start) % 2 == 0:
                labels["training"][key] = [1] if i == start else None
            else:
                labels["evaluation"][key] = dict(phones=[1], words=["private-token"])
        roster[str(s)] = rows
        keys = sorted(row["id"] for row in rows)
        np.savez(root / f"S{s}.npz", keys=keys, **{f"f{i}": np.ones((2, 1), np.float16)
                                                 for i in range(len(keys))})
    write(root / "roster.json", roster)
    write(root / "labels.json", labels)
    files = {p.name: pin(p) for p in root.iterdir()}
    manifest = dict(schema="self-teaching-cache-v2", origin="generated", policy_sha256="0" * 64, files=files)
    write(root / "manifest.json", manifest)
    return root, manifest


def generated_resources(root, monkeypatch):
    text = root / "text"
    text.mkdir()
    (text / policy.TEXT["cmudict"]).write_text("one W AH1 N\ntwo T UW1\n")
    write(text / policy.TEXT["word_counts_cache"], {"one": 20, "two": 20})
    CharNgramLM(order=3).train(["one two", "two one"] * 8).save(text / policy.TEXT["char_lm"])
    frames = np.random.default_rng(34).normal(size=(160, 6, 41)).astype(np.float32)

    def decode(lp):
        word = "one" if lp[0, 0] > lp[0, 1] else "two"
        return [dict(text=word, score=-1., char_confidences=[0.8] * len(word))]

    guard = policy.trust.calibrate(list(frames), ["one", "two"] * 80, vocab=list(policy.b2t25.SYMBOL_VOCAB),
                                   blank=0, decode_fn=decode, confidence="learned", commit_unit="prefix",
                                   null_trials=20, audit_text=False)
    guard.save(root / "start_guard.json")
    cg = json.loads((policy.CG / "config.json").read_bytes())
    cg["frozen"]["sha256"][cg["frozen"]["guard_dir"] + "/start_guard.json"] = pin(root / "start_guard.json")
    write(root / "config.json", cg)
    manifests = root / "pretrained/manifests"
    manifests.mkdir(parents=True)
    write(manifests / "t15-m4-13.json", {"files": [dict(role="text", name=name, sha256=pin(text / name))
                                                   for name in policy.TEXT.values()]})
    monkeypatch.setattr(policy, "CG", root)
    monkeypatch.setattr(policy, "PACKAGE", root)
    return policy.manifest_sha256()


def invoke(root):
    return runner.main([str(root), "--manifest-sha256", pin(root / "manifest.json")])


def test_complete_cache_cli(bundle, monkeypatch, capsys):
    root, manifest = bundle
    manifest["policy_sha256"] = generated_resources(root, monkeypatch)
    write(root / "manifest.json", manifest)
    assert invoke(root) == 0
    output = capsys.readouterr().out
    report = json.loads(output)
    assert report["complete"] and report["origin"] == "generated"
    assert report["policy_sha256"] == manifest["policy_sha256"]
    assert len(report["cell_evidence"]) == 70 and report["c0_inventory"]["items"] == 396
    for arm in ("CL", "PZ"):
        assert report["arms"][arm]["paired_c0"]["items"] == 1980
    assert all(r["steps"] == 1 and r["bank"]["phones"] == 48 and r["local"]["phones"] == 24
               for r in report["cell_evidence"])
    assert "private/" not in output and "private-token" not in output


@pytest.mark.parametrize("fault", ["features", "last_id", "phase_b_label", "policy", "manifest"])
def test_drift_stops_before_producer(bundle, monkeypatch, capsys, fault):
    root, manifest = bundle
    if fault == "features":
        (root / "S26.npz").write_bytes(b"changed")
    elif fault in ("last_id", "phase_b_label"):
        name = "roster.json" if fault == "last_id" else "labels.json"
        obj = json.loads((root / name).read_bytes())
        if fault == "last_id":
            obj["26"][-1]["id"] = "different-last-id"
        else:
            obj["check"]["private/26/24"] = [1]
        write(root / name, obj)
        manifest["files"][name] = pin(root / name)
        write(root / "manifest.json", manifest)
    monkeypatch.setattr(runner, "produce", lambda *a: pytest.fail("entered producer before validation"))
    digest = "0" * 64 if fault == "manifest" else pin(root / "manifest.json")
    if fault != "policy":
        reason = "schema mismatch" if fault in ("last_id", "phase_b_label") else "digest mismatch"
        with pytest.raises(ValueError, match=reason):
            runner.load_bundle(root, digest)
    assert runner.main([str(root), "--manifest-sha256", digest]) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and "private" not in captured.err


@pytest.mark.parametrize("name, member", [("head.npz", "weight"), ("head.npz", "bias"),
                                          ("S17.npz", "keys"), ("S17.npz", "f0")])
def test_pinned_non_array_member_cli(bundle, name, member):
    root, manifest = bundle
    archive = root / name
    with ZipFile(io.BytesIO(archive.read_bytes())) as src, ZipFile(archive, "w") as dst:
        for entry in src.namelist():
            data = b"private malformed bytes" if entry == member + ".npy" else src.read(entry)
            dst.writestr(entry, data)
    manifest["files"][name] = pin(archive)
    write(root / "manifest.json", manifest)
    digest = pin(root / "manifest.json")
    with pytest.raises(ValueError, match="expected an array archive member"):
        runner.load_bundle(root, digest)

    # The isolated test interpreter may use an external CPU torch installation.
    # Pass its import paths to a fresh interpreter and execute the script as __main__.
    bootstrap = ("import json, runpy, sys; sys.path.extend(json.loads(sys.argv.pop(1))); "
                 "sys.argv.pop(0); runpy.run_path(sys.argv[0], run_name='__main__')")
    result = subprocess.run([sys.executable, "-I", "-c", bootstrap, json.dumps(sys.path),
                             runner.__file__, str(root), "--manifest-sha256", digest],
                            capture_output=True, text=True, check=False)
    assert result.returncode == 2
    assert result.stdout == ""
    assert result.stderr == "Invalid cache, policy resource or scoring input.\n"
