"""Offline h5py wheel check for standard CPython 3.15 on glibc x86-64 Linux.

Read uv.lock by default. --pypi-json reads the pinned release JSON on stdin.
Exit 0 for a candidate wheel, 1 for none, 2 for invalid input.
"""

import argparse
import json
from pathlib import Path
import sys
import tomllib
from urllib.parse import unquote, urlsplit

from packaging.specifiers import SpecifierSet
from packaging.tags import compatible_tags, cpython_tags
from packaging.utils import canonicalize_name, parse_wheel_filename
from packaging.version import Version


LOCK = Path(__file__).resolve().parents[2] / "uv.lock"


def linux_tags(glibc_minor):
    # Explicit target even when running the audit on Windows or another Python.
    platforms = ["linux_x86_64"]
    platforms += [f"manylinux_2_{n}_x86_64" for n in range(5, glibc_minor + 1)]
    platforms += [f"manylinux{name}_x86_64" for n, name in
                  [(5, "1"), (12, "2010"), (17, "2014")] if n <= glibc_minor]
    return set(cpython_tags((3, 15), ["cp315"], platforms)) | set(
        compatible_tags((3, 15), "cp315", platforms)
    )


def audit(version, files, glibc_minor=39):
    supported = linux_tags(glibc_minor)
    matches = []
    direct = wheels = 0
    for file in files:
        if file["packagetype"] == "sdist":
            continue
        if file["packagetype"] != "bdist_wheel":
            raise ValueError("unexpected release file type")
        filename = file["filename"]
        name, release, _, tags = parse_wheel_filename(filename)
        if name != "h5py" or release != Version(version):
            raise ValueError("wheel does not belong to the locked h5py release")
        wheels += 1
        direct += any(tag.interpreter == "cp315" for tag in tags)
        if file.get("yanked") or not tags.intersection(supported):
            continue
        if SpecifierSet(file.get("requires_python") or "").contains("3.15.2"):
            matches.append(filename)
    return {"files": len(files), "wheels": wheels, "cp315_interpreter": direct,
            "candidates": sorted(matches)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pypi-json", action="store_true")
    parser.add_argument("--glibc-minor", type=int, default=39, help="target glibc 2.N (default 39)")
    args = parser.parse_args(argv)
    if not 5 <= args.glibc_minor <= 99:
        parser.error("expected glibc minor between 5 and 99")
    try:
        packages = tomllib.loads(LOCK.read_text(encoding="utf-8"))["package"]
        package, = [p for p in packages if p["name"] == "h5py"]
        version = package["version"]
        if args.pypi_json:
            data = json.load(sys.stdin)
            info = data["info"]
            if canonicalize_name(info["name"]) != "h5py" or info["version"] != version:
                raise ValueError("expected PyPI release JSON for h5py " + version)
            files = data["urls"]
            if not isinstance(files, list) or not files:
                raise ValueError("expected a nonempty release file list")
        else:
            files = [{"filename": unquote(urlsplit(w["url"]).path.rsplit("/", 1)[-1]),
                      "packagetype": "bdist_wheel"} for w in package["wheels"]]
        report = audit(version, files, args.glibc_minor)
    except (KeyError, ValueError, TypeError, AttributeError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps({"source": "PyPI" if args.pypi_json else "lock wheels",
                      "h5py": version, "target": f"CPython 3.15.2 cp315 Linux x86_64 glibc 2.{args.glibc_minor}",
                      **report}))
    return 0 if report["candidates"] else 1


if __name__ == "__main__":
    sys.exit(main())
