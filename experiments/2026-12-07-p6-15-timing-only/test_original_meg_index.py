"""Generated roster and cache fixtures. No recordings or decoder imports."""

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest


spec = importlib.util.spec_from_file_location("original_meg_index", Path(__file__).with_name("original_meg_index.py"))
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


def historical_fixture(monkeypatch, groups, *, pin=True):
    report = json.dumps({"blocks": groups}).encode()
    if pin:
        digest = hashlib.sha1(f"blob {len(report)}\0".encode() + report).hexdigest()
        monkeypatch.setattr(builder, "REPORT_BLOB", digest)

    def cat_file(args, cwd):
        assert args == ["git", "cat-file", "blob", f"{builder.REVISION}:{builder.REPORT}"]
        assert cwd == builder.REPO
        return report

    monkeypatch.setattr(builder.subprocess, "check_output", cat_file)


@pytest.fixture
def fixture(tmp_path, monkeypatch):
    cache = tmp_path / "cache"
    groups = {}
    rows = []
    for i in range(1, 13):
        subject = f"S{i}"
        (cache / subject).mkdir(parents=True)
        for j in range(2 if i <= 9 else 1):
            block = f"block{j}"
            name = f"{subject}/ses0_{block}"
            identity = {"subject": subject, "session": "ses0", "block": block}
            (cache / (name + ".json")).write_text(json.dumps(identity))
            (cache / (name + ".npz")).write_bytes(b"generated sentinel; never loaded")
            rows.append(dict(identity, npz=name + ".npz", sidecar=name + ".json"))
            if i <= 11:
                groups.setdefault(subject, []).append(name + ".npz")
    rows.sort(key=lambda row: row["sidecar"])
    (cache / "_index.json").write_text(json.dumps({"blocks": rows}))
    historical_fixture(monkeypatch, groups)
    return cache, tmp_path / "private", groups, rows


def test_cli_restricts_expanded_index_and_preserves_noise_ordinals(fixture):
    cache, out, groups, rows = fixture
    selected = builder.select(cache)
    assert not out.exists()
    builder.main(["--cache", str(cache), "--output", str(out)])
    doc = json.loads((out / "_index.json").read_bytes())
    assert doc == selected
    assert doc["historical_report_blob"] == builder.REPORT_BLOB
    expected = [r for r in rows if r["subject"] in groups]
    assert doc["blocks"] == [
        {"subject": row["subject"], "npz": str(cache / row["npz"]), "noise_ordinal": ordinal}
        for ordinal, row in enumerate(expected)
    ]
    assert len(expected) == 20
    assert [i for i, row in enumerate(rows) if row in expected] != list(range(20))
    with pytest.raises(FileExistsError):
        builder.build(cache, out)


def test_redirected_cache_index_refused_before_read(fixture, monkeypatch):
    cache, out, _, _ = fixture
    index = cache / "_index.json"
    external = index.rename(cache.parent / "external-index.json")
    try:
        index.symlink_to(external)
    except OSError as exc:
        if getattr(exc, "winerror", None) != 1314:
            raise
        # Exercise the resolved-path check even without Windows symlink privileges.
        index.touch()
        resolve = Path.resolve

        def resolve_index(path, strict=False):
            return external if path == index else resolve(path, strict=strict)

        monkeypatch.setattr(Path, "resolve", resolve_index)

    def unexpected_read(path):
        pytest.fail("builder opened a file before rejecting the redirected index")

    monkeypatch.setattr(Path, "read_bytes", unexpected_read)
    with pytest.raises(ValueError, match="redirected cache index"):
        builder.main(["--cache", str(cache), "--output", str(out)])
    assert not out.exists()


@pytest.mark.parametrize("change", ["extra", "missing", "duplicate", "substituted digest"])
def test_historical_evidence_required(fixture, monkeypatch, change):
    cache, out, groups, _ = fixture
    if change == "extra":
        groups["S1"].append("S1/ses0_block9.npz")
    elif change == "missing":
        groups["S1"].pop()
    elif change == "duplicate":
        groups["S1"][1] = groups["S1"][0]
    else:
        groups["S1"][1] = "S1/ses0_block8.npz"
    historical_fixture(monkeypatch, groups, pin=change != "substituted digest")
    with pytest.raises(ValueError):
        builder.build(cache, out)
    assert not out.exists()


@pytest.mark.parametrize("change", ["duplicate", "missing", "order", "subject", "sidecar path",
                                    "sidecar identity", "absent sidecar", "absent npz", "path alias"])
def test_inconsistent_cache_refused_before_output(fixture, change):
    cache, out, _, rows = fixture
    first = rows[0]
    if change == "duplicate":
        rows.append(first)
    elif change == "missing":
        rows.pop(0)
    elif change == "order":
        rows[0], rows[1] = rows[1], rows[0]
    elif change == "subject":
        first["subject"] = "S2"
    elif change == "sidecar path":
        first["sidecar"] = rows[1]["sidecar"]
    elif change == "sidecar identity":
        (cache / first["sidecar"]).write_text(json.dumps(dict(first, block="block9")))
    elif change == "absent sidecar":
        (cache / first["sidecar"]).unlink()
    elif change == "absent npz":
        (cache / first["npz"]).unlink()
    else:
        rows.append(dict(first, npz="S1/../" + first["npz"]))
    (cache / "_index.json").write_text(json.dumps({"blocks": rows}))
    with pytest.raises(ValueError):
        builder.build(cache, out)
    assert not out.exists()
