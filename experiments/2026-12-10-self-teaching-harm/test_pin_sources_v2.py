"""Pin only generated files. Committed repository metadata is public."""
import hashlib
import json

import pytest

pytest.importorskip("torch")
import pin_sources_v2 as pin
import prepare_cache_v2 as prep


def test_committed_reference_inventory():
    files, expected = pin.expectations()
    assert files == prep.inventory()[1]
    assert len(set(files) - expected.keys()) == 15
    assert expected[f"{prep.M4}/sessions.json"] == "4773a0d282977e2763b4e7b2e3f3865d183d5275e3ffcef8e0c7244b3e24fb63"
    assert expected[prep.BASE] == "2c825ce1efc49306cae84f48043600bec6798d946b01f0edab39090eaa15ebd7"


@pytest.fixture
def inputs(tmp_path, monkeypatch):
    root = tmp_path / "source"
    counts, files = prep.inventory()
    for i, name in enumerate(files):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(bytes([i]) * 37)
    (root / prep.M4 / "sessions.json").write_bytes(json.dumps([r["session"] for r in counts]).encode())
    paths = prep.policy_files()
    def sha(name):
        return hashlib.sha256((root / name).read_bytes()).hexdigest()
    cg = {"sha256": {"<bci-data>/" + k: sha(k) for k in (prep.BASE, paths["guard"])}}
    release = {"files": [dict(role="text", name=name, sha256=sha(paths[k])) for k, name in prep.policy.TEXT.items()]}
    original = pin.committed

    def metadata(path):
        if path.endswith("config.json"):
            return {"frozen": cg}
        if path.endswith("t15-m4-13.json"):
            return release
        return original(path)

    monkeypatch.setattr(pin, "committed", metadata)
    return root, tmp_path / "private.json"


def test_repeat_and_prospective_change(inputs, capsys):
    root, output = inputs
    assert pin.main([str(root), "--output", str(output)]) == 0
    receipt = json.loads(capsys.readouterr().out)
    assert (receipt["committed_digest_matches"], receipt["writer_reconstruction_matches"],
            receipt["prospective_only"]) == (5, 1, 15)
    manifest = prep.parse(prep.checked(output, receipt["source_sha256"]))
    prep.exact_keys(manifest, prep.inventory()[1])
    assert all(prep.checked(root / name, value) == (root / name).read_bytes() for name, value in manifest.items())
    other = output.with_suffix(".copy")
    assert pin.create(root, other) == receipt["source_sha256"]
    assert output.read_bytes() == other.read_bytes()
    (root / prep.FROZEN / "S17.jsonl").write_bytes(b"changed generated input")
    assert pin.create(root, output.with_suffix(".new")) != receipt["source_sha256"]
    with pytest.raises(ValueError):
        pin.create(root, output)
    assert prep.parse(output.read_bytes()) == manifest


def test_private_destination(inputs):
    root, _ = inputs
    for output in (pin.REPO / "private-source-pins.json", root / prep.M4 / "source-pins.json"):
        with pytest.raises(ValueError):
            pin.create(root, output)


@pytest.mark.parametrize("name", [prep.BASE, *prep.policy_files().values(), f"{prep.M4}/sessions.json",
                                  f"{prep.FROZEN}/S26.jsonl"])
def test_reference_drift_or_missing_source(inputs, name, capsys):
    root, output = inputs
    path = root / name
    if name.endswith(".jsonl"):
        path.unlink()
    else:
        # For sessions.json even equivalent JSON with different writer bytes must fail.
        with path.open("ab") as f:
            f.write(b"\n")
    with pytest.raises(SystemExit) as error:
        pin.main([str(root), "--output", str(output)])
    assert error.value.code == 2 and not output.exists()
    result = capsys.readouterr()
    assert result.out == "" and str(root) not in result.err
