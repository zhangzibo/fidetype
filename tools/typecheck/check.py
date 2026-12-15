"""Compare the complete package with the reviewed mypy diagnostics."""

import ast
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from functools import lru_cache
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path, PurePosixPath
import re
import sys


@lru_cache(maxsize=32)
def source(path):
    text = Path(path).read_text(encoding="utf-8-sig")
    scopes = [(n.lineno, n.end_lineno, n.name) for n in ast.walk(ast.parse(text))
              if isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))]
    return text.split("\n"), sorted(scopes)


def source_anchor(path, line):
    lines, scopes = source(path)
    if not 1 <= line <= len(lines):
        raise ValueError
    scope = ".".join(name for start, end, name in scopes if start <= line <= end) or "<module>"
    return f"{scope} {sha256(lines[line - 1].encode()).hexdigest()[:20]}"


def identity(item):
    path = item["file"].replace("\\", "/")
    location = PurePosixPath(path)
    if (location.parts[:2] != ("src", "fidetype") or ".." in location.parts
            or location.suffix != ".py" or location.as_posix() != path):
        raise ValueError
    line, column = item["line"], item["column"]
    code, message = item["code"], item["message"]
    if (type(line) is not int or line < 1 or type(column) is not int or column < 0
            or not re.fullmatch("[a-z0-9-]+", code) or not isinstance(message, str) or not message):
        raise ValueError
    # Mypy's Name and Attribute variants refer to the earlier local definition.
    # Keep the symbol and binding distinct without rewriting other numeric values.
    if code == "no-redef":
        match = re.fullmatch(r'((?:Name|Attribute) "[^"]+" already defined) on line ([0-9]+)', message)
        if match:
            previous = source_anchor(path, int(match[2]))
            message = f"{match[1]} at {previous}"
    return f"{path} {source_anchor(path, line)}:{column} [{code}] {json.dumps(message)}"


def diagnostics(output, errors, status):
    if status not in (0, 1) or errors:
        raise ValueError
    found = Counter()
    for line in output.split("\n"):
        if not line:
            continue
        item = json.loads(line)
        if item["severity"] == "note":
            continue
        if item["severity"] != "error":
            raise ValueError
        found[identity(item)] += 1
    if bool(found) != bool(status):
        raise ValueError
    return found


def scan():
    if not (sys.flags.isolated and sys.flags.no_site and sys.version_info[:2] == (3, 12)):
        raise SystemExit("Use Python 3.12 -I -S with the isolated checker directory.")
    if len(sys.argv) != 2:
        raise SystemExit("Supply the checker directory as the only argument.")
    tools = Path(sys.argv[1]).resolve(strict=True)
    sys.path.append(str(tools))
    pins = Path(__file__).with_name("requirements.txt").read_text(encoding="utf-8")
    for pin in pins.splitlines():
        package, required = pin.split("==")
        if version(package) != required:
            raise SystemExit(f"Expected {pin} in the checker directory")
    os.environ.pop("MYPYPATH", None)
    from mypy import api

    os.chdir(Path(__file__).resolve().parents[2])
    return diagnostics(*api.run([
        "--config-file=",
        "--platform", "linux", "--python-version", "3.12", "--check-untyped-defs",
        "--no-incremental", "--cache-dir", os.devnull, "--no-error-summary",
        "-O", "json", "src/fidetype",
    ]))


def check() -> int:
    try:
        with open(os.devnull, "w") as sink, redirect_stdout(sink), redirect_stderr(sink):
            found = scan()
            expected = Counter(Path(__file__).with_name("known.txt").read_text(encoding="utf-8").splitlines())
    except (Exception, SystemExit):
        print("Type check failed. Verify the pinned tools and run mypy locally for details.")
        return 2
    for label, diff in (("New", found - expected), ("Stale", expected - found)):
        print(f"{label}: {diff.total()}")
        for diagnostic, count in diff.most_common(20):
            digest = sha256(diagnostic.encode()).hexdigest()[:20]
            print(f"{label} id={digest} count={count}")
    print(f"mypy: {found.total()} diagnostics, {expected.total()} recorded")
    return int(found != expected)


if __name__ == "__main__":
    sys.exit(check())
