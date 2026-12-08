"""Focused compatibility-guard tests, independent of any installed model or device."""

import importlib
import json
from pathlib import Path
import shutil
import subprocess
from types import SimpleNamespace

import pytest


@pytest.fixture
def guard(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parent))
    return importlib.import_module("check")


def test_python_uses_export_list_and_signatures(tmp_path, monkeypatch, guard):
    package = tmp_path / "src/fidetype"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("__all__ = ['decode']", encoding="utf-8")

    def decode(value, /, *, rate=2):
        pass

    api = SimpleNamespace(__name__="fidetype", __file__=str(package / "__init__.py"),
                          __all__=["decode"], decode=decode, private=object())
    monkeypatch.setattr(guard, "ROOT", tmp_path)
    monkeypatch.setattr(guard.importlib, "import_module", lambda _: api)
    assert guard.python_snapshot() == {"fidetype.decode": "call (value, /, *, rate=2)"}
    api.decode = lambda value: value
    assert guard.python_snapshot() == {"fidetype.decode": "call (value)"}
    api.__all__.clear()
    assert guard.python_snapshot() == {}


def test_rust_public_paths_and_reexport(tmp_path, guard):
    from rust_exports import paths

    crate = tmp_path / "demo"
    crate.mkdir()
    (crate / "index.html").write_text("""
        <dl class="item-table reexports"><dt id="reexport.Alias"><code>pub use
        <a class="struct" href="struct.Writer.html" title="struct demo::Writer">Writer</a>
        as Alias;</code></dt></dl><dl class="item-table"><dt><a class="struct"
        href="struct.Writer.html" title="struct demo::Writer">Writer</a></dt></dl>""", encoding="utf-8")
    (crate / "struct.Writer.html").write_text("""
        <h2 id="implementations"></h2><section id="method.send"></section>
        <h2 id="blanket-implementations"></h2><section id="method.into"></section>""", encoding="utf-8")
    (crate / "struct.Private.html").write_text("", encoding="utf-8")
    assert paths(crate) == {"struct demo::Writer", "struct demo::Alias",
                            "demo::Writer::method.send", "demo::Alias::method.send"}


def test_typescript_resolves_star_alias_type_only_and_namespace(tmp_path, guard):
    if not shutil.which("node") or not (guard.ROOT / "sdk/typescript/node_modules/typescript").is_dir():
        pytest.skip("requires the SDK's npm ci dependencies")
    manifest = {"exports": {".": {"types": "./main.d.ts"}, "./node": {"types": "./node.d.ts"}}}
    (tmp_path / "package.json").write_text(json.dumps(manifest), encoding="utf-8")
    (tmp_path / "node.d.ts").write_text("export interface Reader {}", encoding="utf-8")
    (tmp_path / "source.d.ts").write_text("export class Writer {}\nexport type Rate = number;", encoding="utf-8")
    (tmp_path / "main.d.ts").write_text(
        'export * as model from "./source"; export type {Writer as W} from "./source"; '
        'export * from "./node";', encoding="utf-8")
    output = subprocess.check_output(["node", str(guard.HERE / "typescript.cjs"), str(tmp_path)])
    assert json.loads(output) == {
        ".": "entry", ".::model": "value+namespace", ".::model::Writer": "value+type",
        ".::model::Rate": "type", ".::W": "type", ".::Reader": "type",
        "./node": "entry", "./node::Reader": "type",
    }


@pytest.mark.parametrize("change,allowed", [
    ("- New API entry", True), ("<!-- - New API entry -->", False),
    ("- Existing   public entry", False), ("### Changed", False),
])
def test_new_changelog_bullet(guard, change, allowed):
    old = "## [Unreleased]\n### Added\n- Existing public entry\n"
    assert guard.new_note(old, old + change + "\n") is allowed


def test_historical_edit_and_moved_note_do_not_count(guard):
    old = "## [Unreleased]\n### Added\n- Public name\n## [0.1.0]\n### Fixed\n- Earlier fix\n"
    assert not guard.new_note(old, old.replace("Earlier fix", "Different old fix"))
    release = old.replace("[Unreleased]", "[0.2.0]")
    assert not guard.new_note(old, release)
    assert guard.new_note(old, release.replace("Public name", "Added a new public name"))


def test_each_changed_snapshot_needs_its_package_note(tmp_path, monkeypatch, guard):
    old = "## [Unreleased]\n### Changed\n- Original entry\n"
    new = old + "- Added public entry\n"
    previous = {"old": "call ()"}
    def git(*args):
        if args[0] == "ls-tree":
            return "exists"
        return old if args[1].endswith("CHANGELOG.md") else json.dumps(previous)

    monkeypatch.setattr(guard, "ROOT", tmp_path)
    monkeypatch.setattr(guard, "git", git)
    for language, path in guard.LOGS.items():
        log = tmp_path / path
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(old, encoding="utf-8")
        snapshot = f"tools/api_snapshot/{language}.json"
        assert guard.check_base(language, snapshot, previous, "base") is None
        assert path in guard.check_base(language, snapshot, {}, "base")
        log.write_text(new, encoding="utf-8")
        assert guard.check_base(language, snapshot, {}, "base") is None


def test_normal_check_rejects_stale_snapshot_until_regenerated(tmp_path, monkeypatch, guard):
    monkeypatch.setattr(guard, "HERE", tmp_path)
    monkeypatch.setattr(guard, "python_snapshot", lambda: {"test.public": "call ()"})
    monkeypatch.setattr(guard, "rust_snapshot", lambda _: {"both": ["fn test::public"]})
    monkeypatch.setattr(guard.subprocess, "check_output", lambda *a, **kw: '{".::public":"value"}')
    monkeypatch.setattr(guard.sys, "argv", ["check.py", "--write"])
    assert guard.main() == 0
    monkeypatch.setattr(guard.sys, "argv", ["check.py"])
    assert guard.main() == 0
    for lang in guard.LOGS:
        file = tmp_path / f"{lang}.json"
        old = file.read_bytes()
        file.write_text("{}", encoding="utf-8")
        assert guard.main() == 1
        file.write_bytes(old)
