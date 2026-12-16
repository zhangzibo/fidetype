"""Freeze and verify reviewed shared Markdown files without changing Git state."""

import argparse
from difflib import SequenceMatcher
from hashlib import sha256
import json
from pathlib import Path
import re
import sys


SHARED = {"README.md", "docs/README.md", "docs/index.md", "docs/glossary.md", "wiki/index.md"}


def digest(data: bytes) -> str:
    return sha256(data).hexdigest()


def lines(root: Path, name: str) -> list[str]:
    path = root / name
    if (path.is_symlink() or path.parent.is_symlink() or path.parent.is_junction()
            or path.resolve(strict=True) != path or not path.is_file()):
        raise ValueError
    with path.open("rb") as stream:
        return [digest(line) for line in stream]


def span(start: int, end: int) -> str:
    return str(start + 1) if end == start + 1 else f"{start + 1}-{end}"


def report(name: str, before: list[str], after: list[str]) -> None:
    for op, a, b, c, d in SequenceMatcher(None, before, after, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        positions = []
        if a < b:
            positions.append(f"reviewed {span(a, b)}")
        if c < d:
            positions.append(f"current {span(c, d)}")
        print(f"{name}: foreign {op} ({', '.join(positions)})")


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # argparse normally echoes unexpected arguments, which may contain private paths.
        self.exit(2, "Invalid arguments. See --help.\n")


def main(argv: list[str] | None = None) -> int:
    parser = Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("action", choices=["freeze", "check"])
    parser.add_argument("--baseline", required=True, type=Path, help="private file outside this checkout")
    parser.add_argument("--sha256", help="required for check, from the reviewed freeze")
    parser.add_argument("files", nargs="+", help="exact repo-relative paths with forward slashes")
    args = parser.parse_args(argv)
    names = sorted(args.files)
    if (not set(names) <= SHARED or len(set(names)) != len(names)
            or (args.action == "check") != (args.sha256 is not None)):
        parser.error("invalid scope")
    try:
        root = Path.cwd().resolve(strict=True)
        target = args.baseline
        if (not (root / ".git").is_dir() or target.is_symlink()
                or target.resolve().is_relative_to(root)):
            raise ValueError
        identity = digest(str(root).encode())
        if args.action == "freeze":
            snapshot = {name: lines(root, name) for name in names}
            raw = json.dumps({"version": 1, "root": identity, "files": snapshot},
                             sort_keys=True, separators=(",", ":")).encode()
            with target.open("xb") as stream:
                stream.write(raw)
            print(digest(raw))
            return 0

        if not target.is_file():
            raise ValueError
        raw = target.read_bytes()
        if digest(raw) != args.sha256:
            raise ValueError
        frozen = json.loads(raw)
        snapshot = frozen["files"]
        if (frozen["version"] != 1 or frozen["root"] != identity
                or not isinstance(snapshot, dict) or sorted(snapshot) != names):
            raise ValueError
        changed = False
        for name in names:
            before = snapshot[name]
            if not isinstance(before, list) or not all(re.fullmatch("[0-9a-f]{64}", line) for line in before):
                raise ValueError
            try:
                after = lines(root, name)
            except FileNotFoundError:
                print(f"{name}: missing reviewed file")
                changed = True
                continue
            if before != after:
                report(name, before, after)
                changed = True
        if changed:
            return 1
        print(f"Verified {len(names)} reviewed file(s).")
        return 0
    except (OSError, ValueError, TypeError, KeyError, RuntimeError):
        print("Verification refused. Check checkout, paths, baseline, digest and file list.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
