"""Generated fixtures only. Both original comparison functions run unmodified."""
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from unittest.mock import Mock

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.self_teaching import verify_sources as v
from test_compare_top1_v2 import digest, inputs, write_json

a = v.top
ROUTE = digest(b"generated route")


@pytest.fixture(scope="module")
def generated():
    with TemporaryDirectory() as temp, pytest.MonkeyPatch.context() as patch:
        folder = Path(temp).resolve()
        assert not folder.is_relative_to(v.reproduce.REPO)

        def public(path):
            if path == a.TABLE:
                rows = json.loads((v.reproduce.REPO / path).read_bytes())["sessions"]
                for i, row in enumerate(rows):
                    row["session"] = f"generated-{i}"
                return {"sessions": rows}
            if path == a.RELEASE:
                return dict(architecture=dict(patch=14, stride=4), files=[
                    dict(role="text", name=k, sha256=digest(k.encode())) for k in v.reproduce.policy.TEXT.values()])
            assert path.endswith("commit-guard-v2/config.json")
            return {"frozen": {"sha256": {"<bci-data>/" + k: digest(Path(k).name.encode())
                                          for k in (v.reproduce.BASE, v.reproduce.GUARD)}}}

        def archive(path, **arrays):
            # The standalone top-1 fixture omits unknown features and uses one channel.
            for part in a.PARTS:
                for i in range(int(arrays[part + "_n"])):
                    arrays[f"{part}_X{i}"] = np.zeros((18, 512), np.float16)
                    arrays.setdefault(f"{part}_ph{i}", np.empty(0, np.int16))
            np.savez_compressed(path, **arrays)

        patch.setattr(a, "committed", public)
        patch.setattr(v.m4, "committed", public)
        patch.setattr(np, "savez", archive)
        root, manifest, other, ref = inputs.__wrapped__(folder, patch)
        ref.rename(other / "manifest.json")
        pins = a.parse(manifest.read_bytes())
        for key in pins:
            path = root / key
            if not path.exists():
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_bytes(path.name.encode())
        text = root / a.M4 / "texts.json"
        write_json(text, {r["session"]: {p: ["one"]*r["n_"+p] for p in a.PARTS}
                          for r in public(a.TABLE)["sessions"]})
        pins[a.M4 + "/texts.json"] = digest(text.read_bytes())
        write_json(manifest, pins)
        rebuilt = folder / "rebuilt"
        shutil.copytree(root / a.M4, rebuilt)
        with (rebuilt / "texts.json").open("ab") as f:
            f.write(b"\n")  # same contents, different serialization
        write_json(folder / "rebuild.json", {p.name: digest(p.read_bytes()) for p in rebuilt.iterdir()})
        resources = {role: pins[a.LEXICON if role == "cmudict" else "lm/" + name]
                     for role, name in v.reproduce.policy.TEXT.items()}
        resources["guard"] = pins[v.reproduce.GUARD]
        patch.setattr(v.reproduce.policy, "_inputs", lambda: (ROUTE, {}, resources.copy(), {}))
        yield folder


def seal(kw):
    record = json.dumps({k: kw[k] for k in ("selection_sha256", "rebuild_sha256", "output_sha256",
                                          "producer_sha256", "route_sha256")}).encode()
    kw.update(record=record, record_sha256=digest(record))


@pytest.fixture
def case(generated):
    with TemporaryDirectory() as tmp:
        base = Path(tmp).resolve()
        assert not base.is_relative_to(v.reproduce.REPO)
        shutil.copytree(generated, base, dirs_exist_ok=True)
        kw = dict(selected=base/"source", manifest=base/"source.json", rebuilt=base/"rebuilt",
                  rebuild_manifest=base/"rebuild.json", output=base/"independent",
                  selection_sha256=digest((base/"source.json").read_bytes()),
                  rebuild_sha256=digest((base/"rebuild.json").read_bytes()),
                  output_sha256=digest((base/"independent"/"manifest.json").read_bytes()),
                  producer_sha256=digest(Path(v.reproduce.__file__).read_bytes()), route_sha256=ROUTE)
        seal(kw)
        yield kw


def refused(case):
    with pytest.raises(ValueError, match="^unverified or inconsistent reproduction$") as exc:
        v.verify(**case)
    assert exc.value.__context__ is None


def test_complete_read_only(case, capsys):
    def snapshot():
        root = case["selected"].parent
        return {p: (p.stat().st_mtime_ns, digest(p.read_bytes())) for p in root.rglob("*") if p.is_file()}
    before = snapshot()
    report = v.verify(**case)
    assert before == snapshot() and capsys.readouterr() == ("", "")
    assert set(report) == {"m4", "reproduced"}
    assert report["m4"] == dict(content_match=True, files_compared=9, sessions_index_bytes_match=True,
                                text_index_bytes_match=False, session_archive_byte_matches=7)
    assert report["reproduced"] == dict(files=7, source_rows=1327, training_rows=400, byte_matches=7,
                                        selected_eligible=0, independent_eligible=0, text_differences=0,
                                        phone_label_differences=0, eligibility_differences=0,
                                        permuted_eligibility_differences=0)


def test_independent_projection_without_extra_fields(case):
    manifest = case["output"] / "manifest.json"
    receipt = a.parse(manifest.read_bytes())
    for name in receipt["files"]:
        path = case["output"] / name
        rows = list(map(a.parse, path.read_bytes().splitlines()))
        first = 117 if rows[0]["si"] == 17 else 69
        for i, row in enumerate(rows):
            training = i >= first and (i-first) % 2 == 0
            del row["truth" if training else "top1"]
            if row["phase"] == "B":
                del row["truth"]
        path.write_bytes(b"".join(json.dumps(row).encode() + b"\n" for row in rows))
        receipt["files"][name] = digest(path.read_bytes())
    write_json(manifest, receipt)
    case["output_sha256"] = digest(manifest.read_bytes())
    seal(case)
    report = v.verify(**case)["reproduced"]
    assert report["byte_matches"] == report["text_differences"] == 0


@pytest.mark.parametrize("key", ["selection", "rebuild", "output", "route", "producer", "record"])
def test_mixed_or_stale_pins(case, key):
    case[key + "_sha256"] = "f" * 64
    refused(case)


@pytest.mark.parametrize("key", ["manifest", "rebuild_manifest", "output"])
def test_different_valid_manifest_not_named_by_record(case, key, monkeypatch):
    path = case[key] if key != "output" else case[key] / "manifest.json"
    path.write_bytes(path.read_bytes() + b" ")
    name = dict(manifest="selection", rebuild_manifest="rebuild", output="output")[key]
    case[name + "_sha256"] = digest(path.read_bytes())
    no_read = Mock(side_effect=AssertionError)
    monkeypatch.setattr(a, "committed", no_read)
    refused(case)
    no_read.assert_not_called()


@pytest.mark.parametrize("issue", ["producer", "route", "resource", "missing", "duplicate", "basis", "alias"])
def test_untrusted_even_with_matching_record(case, issue, monkeypatch):
    if issue in ("producer", "route"):
        case[issue + "_sha256"] = "f" * 64
    elif issue == "resource":
        route, cfg, resources, code = v.reproduce.policy._inputs()
        resources["guard"] = "c" * 64
        monkeypatch.setattr(v.reproduce.policy, "_inputs", lambda: (route, cfg, resources, code))
    elif issue == "basis":
        path = case["output"] / "manifest.json"
        write_json(path, dict(a.parse(path.read_bytes()), basis="historical-copy"))
        case["output_sha256"] = digest(path.read_bytes())
    elif issue == "alias":
        path = case["rebuilt"] / "sessions.json"
        path.unlink()
        path.hardlink_to(case["selected"] / a.M4 / path.name)
    elif issue == "missing":
        (case["selected"] / v.reproduce.BASE).unlink()
    else:
        path = case["rebuild_manifest"]
        path.write_bytes(b'{"sessions.json":"conflict",' + path.read_bytes()[1:])
        case["rebuild_sha256"] = digest(path.read_bytes())
    seal(case)
    refused(case)


@pytest.mark.parametrize("role", ["guard", "selection", "rebuild", "output"])
def test_stale_bytes_before_comparison(case, role, monkeypatch):
    path = {"guard": case["selected"] / v.reproduce.GUARD,
            "selection": case["selected"] / a.M4 / "texts.json",
            "rebuild": case["rebuilt"] / "texts.json",
            "output": case["output"] / "S17.jsonl"}[role]
    path.write_bytes(path.read_bytes() + b" ")
    compare = Mock(side_effect=AssertionError)
    monkeypatch.setattr(v.m4, "compare", compare)
    refused(case)
    compare.assert_not_called()


def test_inconsistent_rebuild_blocks_ordered_comparison(case, monkeypatch):
    path = case["rebuilt"] / "texts.json"
    path.write_bytes(path.read_bytes().replace(b'"one"', b'"other"', 1))
    manifest = case["rebuild_manifest"]
    write_json(manifest, {**a.parse(manifest.read_bytes()), path.name: digest(path.read_bytes())})
    case["rebuild_sha256"] = digest(manifest.read_bytes())
    seal(case)
    compare = Mock(side_effect=AssertionError)
    monkeypatch.setattr(a, "compare", compare)
    refused(case)
    compare.assert_not_called()


@pytest.mark.parametrize("idx,value", [(117, "unknown suffix"), (119, "two")])
def test_ordered_mismatch_even_on_dropped_labels(case, idx, value, monkeypatch):
    path = case["output"] / "S17.jsonl"
    rows = list(map(a.parse, path.read_bytes().splitlines()))
    rows[idx]["top1"] = value
    path.write_bytes(b"\n".join(json.dumps(row).encode() for row in rows))
    manifest = case["output"] / "manifest.json"
    receipt = a.parse(manifest.read_bytes())
    receipt["files"][path.name] = digest(path.read_bytes())
    write_json(manifest, receipt)
    case["output_sha256"] = digest(manifest.read_bytes())
    seal(case)
    observed = {}
    compare = a.compare

    def trace(*args):
        observed.update(compare(*args))
        return observed

    monkeypatch.setattr(a, "compare", trace)
    refused(case)
    assert observed["text_differences"] == 1
    assert observed["phone_label_differences"] == observed["eligibility_differences"] == int(idx == 119)
    assert bool(observed["permuted_eligibility_differences"]) == (idx == 119)


def test_mid_comparison_substitution(case, monkeypatch):
    compare = v.m4.compare

    def change(*args):
        result = compare(*args)
        path = case["rebuilt"] / "texts.json"
        path.write_bytes(path.read_bytes() + b" ")
        return result

    monkeypatch.setattr(v.m4, "compare", change)
    refused(case)


def test_private_diagnostics(case, monkeypatch, capsys):
    monkeypatch.setattr(v.m4, "compare", Mock(side_effect=RuntimeError("private sentinel")))
    refused(case)
    assert capsys.readouterr() == ("", "")
