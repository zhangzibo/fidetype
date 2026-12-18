"""Offline reference build checks using the site builder and disposable generator output."""
from pathlib import Path
import os
import runpy
import shutil
import subprocess

import pytest


SITE = Path(__file__).resolve().parent
BUILD = runpy.run_path(str(SITE / "build_sdk_reference.py"))["build"]
NODE = shutil.which("node")


@pytest.mark.skipif(not NODE, reason="full site needs Node")
@pytest.mark.parametrize(("ts", "rust"), [(True, True), (False, True), (True, False), (False, False)])
def test_sdk_routes(tmp_path, monkeypatch, capsys, ts, rust):
    out = tmp_path / "site"
    which = {"node": NODE, "cargo": "cargo" if rust else None, "rustdoc": "rustdoc" if rust else None}
    monkeypatch.setattr(shutil, "which", which.get)
    monkeypatch.setitem(BUILD.__globals__, "typedoc_command", lambda node: ["typedoc"] if ts else None)
    run = subprocess.run

    def generate(args, **kwargs):
        if args[0] == NODE:
            return run(args, **kwargs)
        assert kwargs["check"]
        if args[0] == "typedoc":
            assert args[-2:] == ["src/index.ts", "src/node.ts"]
            dest = Path(args[args.index("--out") + 1])
            entry = dest / "index.html"
        else:
            assert args[:6] == ["cargo", "doc", "--locked", "--offline", "--lib", "--no-deps"]
            dest = Path(args[args.index("--target-dir") + 1]) / "doc"
            entry = dest / "fidetype/index.html"
        entry.parent.mkdir(parents=True)
        if args[0] == "cargo":
            (dest / "help.html").write_text('<a href="./index.html">crate index</a>')
        entry.write_text('<a href="symbol.html">symbol</a>')
        entry.with_name("symbol.html").write_text("API")

    monkeypatch.setattr(subprocess, "run", generate)
    BUILD(out)
    warnings = capsys.readouterr().err
    board = (out / "benchmark/index.html").read_text(encoding="utf-8")
    assert 'href="../docs/sdks.html"' in board
    for lang in ("python", "typescript", "rust"):
        route = f"sdk/{lang}/api/index.html"
        assert (f'href="../{route}"' in board) == (out / route).is_file()
    if (out / "sdk/python/api/index.html").is_file():
        assert (out / "sdk/cli/index.html").is_file()
        guide = (out / "docs/sdks.html").read_text(encoding="utf-8")
        assert 'href="../sdk/cli/index.html"' in guide and 'href="../sdk/python/api/index.html"' in guide
    assert (out / "conformance/compliance-matrix/index.html").is_file()
    for language, enabled in (("typescript", ts), ("rust", rust)):
        guide = out / "sdk" / language / "index.html"
        assert ('href="api/index.html"' in guide.read_text(encoding="utf-8")) == enabled
        api = guide.parent / "api"
        assert api.exists() == enabled
        if enabled:
            entry = api / "index.html"
            if language == "rust":
                assert 'href="fidetype/index.html"' in entry.read_text()
                entry = api / "fidetype/index.html"
            assert 'href="symbol.html"' in entry.read_text() and entry.with_name("symbol.html").is_file()
        else:
            assert ("TypeDoc unavailable" if language == "typescript" else "Cargo or rustdoc unavailable") in warnings


def test_rust_without_node_and_generator_failure(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(shutil, "which", {"cargo": "cargo", "rustdoc": "rustdoc"}.get)
    def rustdoc(args, **kwargs):
        entry = Path(args[-1]) / "doc/fidetype/index.html"
        entry.parent.mkdir(parents=True)
        entry.write_text("Rust API")
    monkeypatch.setattr(subprocess, "run", rustdoc)
    BUILD(tmp_path / "standalone")
    assert (tmp_path / "standalone/sdk/rust/api/fidetype/index.html").is_file()
    assert "Node unavailable" in capsys.readouterr().err

    def failed(args, **kwargs):
        raise subprocess.CalledProcessError(1, args)
    monkeypatch.setattr(subprocess, "run", failed)
    with pytest.raises(subprocess.CalledProcessError):
        BUILD(tmp_path / "failed")
    assert not (tmp_path / "failed/sdk/rust/api").exists()


@pytest.mark.parametrize("tag", ['<a href="missing.html">symbol</a>', '<script src="https://example.invalid/app.js"></script>'])
def test_incomplete_or_remote_reference_is_rejected(tmp_path, tag):
    generated = tmp_path / "generated"
    generated.mkdir()
    (generated / "index.html").write_text(tag)
    with pytest.raises(ValueError, match="missing local reference|external resource"):
        BUILD.__globals__["publish_reference"](generated, tmp_path / "site", "typescript")
    assert not (tmp_path / "site/sdk/typescript/api").exists()


def test_sdk_local_compiler():
    sdk = SITE.parents[1] / "sdk/typescript"
    compiler = sdk / "node_modules/typescript/bin/tsc"
    if not NODE or not compiler.is_file():
        pytest.skip("requires Node and the SDK development dependencies")
    subprocess.run([NODE, compiler, "--noEmit", "--project", SITE / "typedoc.tsconfig.json"], cwd=sdk, check=True)


def test_directory_link_needs_index(tmp_path):
    source = tmp_path / "generated"
    symbols = source / "symbols"
    symbols.mkdir(parents=True)
    (source / "index.html").write_text('<a href="symbols/">symbols</a>')
    publish = BUILD.__globals__["publish_reference"]
    with pytest.raises(ValueError, match="missing local reference"):
        publish(source, tmp_path / "site", "typescript")
    (symbols / "index.html").write_text("Symbols")
    publish(source, tmp_path / "site", "typescript")
    assert (tmp_path / "site/sdk/typescript/api/symbols/index.html").is_file()


def test_preserve_existing_output(tmp_path, monkeypatch):
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: pytest.fail("generator reached"))
    marker = tmp_path / ".nojekyll"
    marker.touch()
    unrelated = tmp_path / "keep"
    unrelated.write_bytes(b"keep")
    with pytest.raises(ValueError, match="empty output"):
        BUILD(tmp_path)
    assert marker.is_file() and unrelated.read_bytes() == b"keep"


def test_reject_output_aliases(tmp_path, monkeypatch):
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: pytest.fail("generator reached"))
    target = tmp_path / "original"
    target.mkdir()
    alias = tmp_path / "alias"
    if os.name == "nt":
        import _winapi
        _winapi.CreateJunction(str(target), str(alias))
    else:
        alias.symlink_to(target, target_is_directory=True)
    for path in (alias, alias / "child", target / ".." / "original"):
        with pytest.raises(ValueError, match="aliases"):
            BUILD(path)
    assert not list(target.iterdir())
