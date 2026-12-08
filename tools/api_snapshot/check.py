"""Check the three SDK snapshots. Run from a Python 3.12 project environment.

First build sdk/typescript with npm run build. Cargo and Node must be on PATH.
Use --write to regenerate, and --base REV to enforce package changelog entries
against the previous push or the base of a pull request. Review each diff under
the deprecation rules in docs/versioning.md before accepting it.
"""

import argparse
import ast
from enum import Enum
import importlib
import inspect
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if __name__ == "__main__" and sys.flags.isolated:
    sys.path.insert(0, str(HERE))
from rust_exports import snapshot as rust_snapshot

LOGS = {"python": "CHANGELOG.md", "typescript": "sdk/typescript/CHANGELOG.md", "rust": "sdk/rust/CHANGELOG.md"}


def signature(obj):
    try:
        return str(inspect.signature(obj))
    except ValueError:
        # CPython exposes no class signature for subclasses inheriting BaseException.__init__.
        if isinstance(obj, type) and issubclass(obj, BaseException):
            for base in obj.__mro__[1:]:
                if base.__module__ == "builtins" and obj.__init__ is base.__init__ and obj.__new__ is base.__new__:
                    return f"(inherited {base.__name__} constructor)"
        raise


def python_snapshot():
    names = {}
    for init in sorted((ROOT / "src/fidetype").rglob("__init__.py")):
        # Avoid importing unrelated packages (including optional hardware backends).
        tree = ast.parse(init.read_text(encoding="utf-8"))
        if not any(isinstance(n, ast.Name) and n.id == "__all__" or
                   isinstance(n, ast.alias) and (n.asname or n.name) == "__all__" for n in ast.walk(tree)):
            continue
        module = importlib.import_module(".".join(init.parent.relative_to(ROOT / "src").parts))
        if Path(module.__file__).resolve() != init.resolve():
            raise RuntimeError(f"Install this checkout in editable mode before checking {module.__name__}")
        for name in module.__all__:
            obj = getattr(module, name)
            key = f"{module.__name__}.{name}"
            if not callable(obj):
                names[key] = "data"
                continue
            names[key] = ("class " if inspect.isclass(obj) else "call ") + signature(obj)
            if not inspect.isclass(obj):
                continue
            if issubclass(obj, Enum):
                for member in obj.__members__:
                    names[f"{key}.{member}"] = "enum member"
            for cls in reversed(obj.__mro__):
                if not cls.__module__.startswith("fidetype."):
                    continue
                for attr, value in vars(cls).items():
                    if attr.startswith("_"):
                        continue
                    if isinstance(value, (classmethod, staticmethod)):
                        desc = type(value).__name__ + " " + signature(value.__func__)
                    elif isinstance(value, property):
                        desc = "property " + signature(value.fget)
                        if value.fset:
                            desc += " setter " + signature(value.fset)
                    elif inspect.isfunction(value):
                        desc = "method " + signature(value)
                    else:
                        continue
                    names[f"{key}.{attr}"] = desc
    return names


def entries(text):
    """Release-note bullets, ignoring ordering, wrapping, comments and surrounding prose."""
    lines = re.sub(r"<!--.*?-->", "", text, flags=re.S).splitlines()
    releases = {}
    release = None
    in_section = in_entry = False
    for line in lines:
        if line.startswith("## "):
            heading = re.match(r"## \[?(Unreleased\b|v?\d+\.\d+[\w.-]*)", line, re.I)
            release = heading[1].lower() if heading else None
            if release:
                releases.setdefault(release, [])
            in_section = in_entry = False
        elif line.startswith("### "):
            in_section = release is not None
            in_entry = False
        elif in_section and re.match(r"^[-*] \S", line):
            releases[release].append(line[2:].strip())
            in_entry = True
        elif in_entry and line.startswith("  ") and line.strip():
            releases[release][-1] += " " + line.strip()
        else:
            in_entry = False
    return {key: {" ".join(n.split()) for n in notes} for key, notes in releases.items()}


def new_note(previous, current):
    before, after = entries(previous), entries(current)
    old_text = set().union(*before.values())
    return any(notes - old_text for release, notes in after.items()
               if release == "unreleased" or release not in before)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode("utf-8")


def check_base(language, relative, current, base):
    # Missing path on a known revision is distinct from missing checkout history.
    if not git("ls-tree", base, "--", relative):
        if git("ls-tree", base, "--", "tools/api_snapshot/check.py"):
            return f"{language}: missing baseline snapshot at {base}"
        return None  # The commit introducing the snapshot guard.
    old = json.loads(git("show", f"{base}:{relative}"))
    if old == current:
        return None
    log = LOGS[language]
    if not new_note(git("show", f"{base}:{log}"), (ROOT / log).read_text(encoding="utf-8")):
        return f"{language}: API changed; add an entry in {log}"
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--base", help="revision before this change")
    args = parser.parse_args()
    if args.base:
        base = git("rev-parse", "--verify", "--end-of-options", args.base + "^{commit}").strip()
    snapshots = {
        "python": python_snapshot(),
        "typescript": json.loads(subprocess.check_output(
            ["node", str(HERE / "typescript.cjs"), str(ROOT / "sdk/typescript")], encoding="utf-8")),
        "rust": rust_snapshot(ROOT / "sdk/rust/Cargo.toml"),
    }
    errors = []
    for lang, surface in snapshots.items():
        p = HERE / (lang + ".json")
        content = json.dumps(surface, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
        if args.write:
            p.write_text(content, encoding="utf-8", newline="\n")
        elif not p.exists() or p.read_text(encoding="utf-8") != content:
            errors.append(f"{lang}: stale snapshot {p.name}; rebuild the SDK and run check.py --write")
        if args.base:
            problem = check_base(lang, p.relative_to(ROOT).as_posix(), surface, base)
            if problem:
                errors.append(problem)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print("Public API snapshots match for Python, TypeScript and Rust.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
