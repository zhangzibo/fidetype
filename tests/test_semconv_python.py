"""Python SDK semantic convention keys, generated from the NTS registry."""

import importlib.util
import json
from pathlib import Path

import pytest

import fidetype
from fidetype import semconv


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def generator():
    pytest.importorskip("yaml")
    spec = importlib.util.spec_from_file_location("registry_tool", ROOT / "tools/semconv/semconv.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_constants_match_registry(generator):
    registry = generator.load()
    prefixes = {"header.meta": "META_", "trust_decision.input": "INPUT_",
                "trust_decision.declaration": "DECLARATION_", "trust_decision": "TRUST_DECISION_"}
    assert registry.containers.keys() == prefixes.keys()
    expected = {
        prefixes[attr["_container"]] + attr["key"].replace(".", "_").upper(): attr["key"]
        for attr in registry.attributes
    }
    assert len(expected) == len(registry.attributes)
    assert {k: v for k, v in vars(semconv).items() if not k.startswith("_")} == expected


def test_constants_preserve_wire_keys(tmp_path):
    from fidetype.semconv import DECLARATION_STATUS, INPUT_STREAM_ID, META_DEVICE_MODALITY, META_STREAM_ID

    path = tmp_path / "example.jsonl"
    meta = {META_DEVICE_MODALITY: "emg", META_STREAM_ID: "example"}
    with fidetype.open_stream(path, "w", source="example", meta=meta, frame_period=0.04) as writer:
        writer.frame(0.0, logits=[0.0] * len(fidetype.VOCAB))
    header = json.loads(path.read_text(encoding="utf-8").splitlines()[0])
    assert header["meta"] == {"device.modality": "emg", "stream.id": "example"}
    assert next(fidetype.open_stream(path))["meta"] == meta
    assert fidetype.validate(path).passes("core")
    assert {INPUT_STREAM_ID: meta[META_STREAM_ID]} == {"stream_id": "example"}
    assert DECLARATION_STATUS == "status"


def test_render_order_and_name_collision(generator):
    registry = generator.load()
    original = generator.render_python(registry)
    registry.attributes.reverse()
    assert generator.render_python(registry) == original
    registry.attributes.append({"_container": "header.meta", "key": "device_modality"})
    with pytest.raises(ValueError, match="duplicate Python constant"):
        generator.render_python(registry)


def test_check_detects_missing_and_stale_output_without_writing(generator, tmp_path, monkeypatch):
    registry = generator.load()
    target = tmp_path / "semconv.py"
    monkeypatch.setattr(generator, "PYTHON_KEYS", target)
    doc = generator.DOC.read_bytes()
    monkeypatch.setattr(generator, "DOC", tmp_path / "registry.md")
    monkeypatch.setattr(generator, "ROOT", tmp_path)
    monkeypatch.setattr(generator, "load", lambda: registry)
    generator.DOC.write_bytes(doc)
    assert generator.main(["--check"]) == 1
    assert not target.exists()
    assert generator.main([]) == 0
    generated = target.read_bytes()
    assert generated == generator.render_python(registry).encode()
    assert generator.main(["--check"]) == 0
    target.write_bytes(b"# stale\n")
    assert generator.main(["--check"]) == 1
    assert target.read_bytes() == b"# stale\n"
    assert generator.main([]) == 0
    assert target.read_bytes() == generated
    assert generator.DOC.read_bytes() == doc
