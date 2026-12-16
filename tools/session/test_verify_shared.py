"""Generated Markdown in temporary repositories. No staging, commits or network."""

from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys

import pytest


TOOL = Path(__file__).with_name("verify_shared.py").resolve()
FILES = ("docs/README.md", "README.md", "docs/glossary.md", "wiki/index.md")
PRIVATE = "generated-private-marker"


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "generated checkout"
    root.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    subprocess.run(["git", "init", "--quiet", "--template="], cwd=root, env=env, check=True)
    for name in FILES:
        path = root / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(f"# {PRIVATE}\n| item | note |\n| --- | --- |\n| old | entry |\n".encode())
    yield root
    assert not (root / ".git/index").exists()
    assert not (root / ".git/index.lock").exists()


def invoke(root, action, *options, files=FILES, baseline=None, expected=0):
    target = baseline or root.parent / "private review.json"
    run = subprocess.run([sys.executable, "-I", "-B", str(TOOL), action,
                          "--baseline", str(target), *options, "--", *files],
                         cwd=root, text=True, capture_output=True)
    output = run.stdout + run.stderr
    assert PRIVATE not in output and str(root.parent) not in output and "Traceback" not in output
    assert run.returncode == expected, output
    return output.strip()


def test_reviewed_scope_and_no_writes(repo):
    pin = invoke(repo, "freeze")
    baseline = repo.parent / "private review.json"
    raw = baseline.read_bytes()
    assert PRIVATE.encode() not in raw and str(repo).encode() not in raw
    assert pin == sha256(raw).hexdigest()
    (repo / "other.md").write_bytes(b"unrelated")
    invoke(repo, "check", "--sha256", pin, files=FILES[::-1])
    invoke(repo, "freeze", expected=2)
    invoke(repo, "check", "--sha256", pin, files=FILES[:-1], expected=2)
    invoke(repo, "check", expected=2)
    assert baseline.read_bytes() == raw
    baseline.write_bytes(raw + b" ")
    invoke(repo, "check", "--sha256", pin, expected=2)


def test_foreign_lines_after_review(repo):
    pin = invoke(repo, "freeze")
    docs, table, glossary, wiki = [repo / name for name in FILES]
    docs.write_bytes(docs.read_bytes() + f"{PRIVATE} one\n{PRIVATE} two\n".encode())
    table.write_bytes(table.read_bytes().replace(b"old", PRIVATE.encode()))
    glossary.write_bytes(b"".join(glossary.read_bytes().splitlines(keepends=True)[1:]))
    wiki.unlink()
    before = {p: p.read_bytes() for p in (docs, table, glossary)}
    result = invoke(repo, "check", "--sha256", pin, expected=1)
    assert set(result.splitlines()) == {
        "docs/README.md: foreign insert (current 5-6)",
        "README.md: foreign replace (reviewed 4, current 4)",
        "docs/glossary.md: foreign delete (reviewed 1)",
        "wiki/index.md: missing reviewed file",
    }
    assert all(p.read_bytes() == data for p, data in before.items()) and not wiki.exists()


def test_later_freeze_cannot_replace_reviewed_pin(repo):
    table = repo / "README.md"
    table.write_bytes(table.read_bytes() + b"| reviewed | yes |\n")
    pin = invoke(repo, "freeze")
    table.write_bytes(table.read_bytes() + b"| late | no |\n")
    other = repo.parent / "second.json"
    assert invoke(repo, "freeze", baseline=other) != pin
    invoke(repo, "check", "--sha256", pin, baseline=other, expected=2)
    assert invoke(repo, "check", "--sha256", pin, expected=1) == "README.md: foreign insert (current 6)"


def test_repeated_rows_and_final_newline(repo):
    path = repo / "README.md"
    rows = [b"| same | row |\r\n"] * 250
    path.write_bytes(b"".join(rows))
    pin = invoke(repo, "freeze", files=["README.md"])
    rows[-1] = rows[-1].rstrip()
    path.write_bytes(b"".join(rows))
    assert "reviewed 250, current 250" in invoke(
        repo, "check", "--sha256", pin, files=["README.md"], expected=1)


@pytest.mark.parametrize("name", ["../README.md", "docs", "docs/*.md", ".git/config", PRIVATE, "README.md"])
def test_refuse_unsafe_or_duplicate_scope(repo, name):
    invoke(repo, "freeze", files=["README.md", name], expected=2)
    assert not (repo.parent / "private review.json").exists()


def test_refuse_checkout_baseline_and_wrong_root(repo):
    invoke(repo, "freeze", baseline=repo / "receipt", expected=2)
    assert not (repo / "receipt").exists()
    pin = invoke(repo, "freeze")
    moved = repo.with_name("second checkout")
    moved.mkdir()
    (moved / ".git").mkdir()
    invoke(moved, "check", "--sha256", pin, expected=2)


def test_refuse_linked_input(repo):
    path = repo / "docs/README.md"
    pin = invoke(repo, "freeze")
    path.unlink()
    try:
        path.symlink_to(repo / "README.md")
    except OSError:
        # Windows can require a privilege for symlinks. A directory must also fail closed.
        path.mkdir()
    invoke(repo, "check", "--sha256", pin, expected=2)
