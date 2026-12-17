"""Read-only Windows ROCm Inductor inventory. Run with the isolated CPU Python.

No target environment imports, activation, subprocesses or device queries.
Exit 1 for missing or ambiguous installed evidence, 0 for a static candidate
only, 2 for an unreadable input. An optional local wheel never changes exit 1.
"""

import argparse
import csv
from email.parser import Parser
import json
from pathlib import Path
import re
import zipfile


TAG = "cp312-cp312-win_amd64"
PINS = {
    "torch": "2.9.1+rocm7.2.1",
    "rocm": "7.2.1",
    "rocm-sdk-core": "7.2.1",
    "rocm-sdk-devel": "7.2.1",
    "rocm-sdk-libraries-custom": "7.2.1",
}
SDK = "_rocm_sdk_core"
MARKERS = (
    "torch/utils/_triton.py",
    "torch/_inductor/scheduler.py",
    "torch/_inductor/runtime/triton_compat.py",
    f"{SDK}/bin/amdhip64_7.dll",
    f"{SDK}/include/hip/hip_runtime.h",
    f"{SDK}/lib/llvm/amdgcn/bitcode/oclc_isa_version_1101.bc",
)
TRITON = (
    "triton/__init__.py",
    "triton/compiler/compiler.py",
    "triton/runtime/driver.py",
    "triton/backends/amd/compiler.py",
    "triton/backends/amd/driver.py",
)


def headers(text):
    return Parser().parsestr(text, headersonly=True)


def name_of(meta):
    return re.sub(r"[-_.]+", "-", meta.get("Name", "")).lower()


def provider(meta, wheel, files):
    """Check recorded paths for one provider. Never combine two distributions."""
    missing = sorted(set(TRITON) - files)
    if not any(re.fullmatch(r"triton/_C/libtriton(?:\.cp312-win_amd64)?\.pyd", f) for f in files):
        missing.append("triton/_C/libtriton[.cp312-win_amd64].pyd")
    tags = headers(wheel).get_all("Tag", [])
    return {"name": name_of(meta), "version": meta.get("Version"), "tags": tags,
            "missing": missing, "candidate": bool(meta.get("Version") and TAG in tags and not missing)}


def inspect_wheel(path):
    """Inspect a local archive without extracting it or loading any package code."""
    with zipfile.ZipFile(path) as archive:
        files = {f.filename for f in archive.infolist() if f.file_size}
        roots = [f.split("/")[0] for f in files if re.fullmatch(r"[^/]+\.dist-info/METADATA", f)]
        if len(roots) != 1:
            raise ValueError("expected one wheel metadata directory")
        root = roots[0]
        meta = headers(archive.read(f"{root}/METADATA").decode("utf-8"))
        wheel = archive.read(f"{root}/WHEEL").decode("utf-8")
        if "triton" not in name_of(meta):
            raise ValueError("expected a Triton distribution")
        return provider(meta, wheel, files)


def audit(root):
    site = root / "Lib" / "site-packages"
    if not site.is_dir():
        raise ValueError("missing Windows Lib/site-packages")
    cfg = (root / "pyvenv.cfg").read_text(encoding="utf-8")
    settings = {k.strip().lower(): v.strip().lower() for line in cfg.splitlines()
                for k, sep, v in [line.partition("=")] if sep}
    python = settings.get("version_info", settings.get("version", ""))
    issues = []
    if python.split(".")[:2] != ["3", "12"]:
        issues.append("expected Python 3.12")
    if settings.get("include-system-site-packages") != "false":
        issues.append("system site-packages not excluded")
    versions = {key: [] for key in PINS}
    tags = []
    dependencies = []
    providers = []
    for info in sorted(site.glob("*.dist-info")):
        if not (info / "METADATA").is_file():
            continue
        meta = headers((info / "METADATA").read_text(encoding="utf-8"))
        name = name_of(meta)
        if name in versions:
            versions[name].append(meta.get("Version"))
        if name == "torch":
            tags.extend(headers((info / "WHEEL").read_text(encoding="utf-8")).get_all("Tag", []))
            dependencies.extend(r for r in meta.get_all("Requires-Dist", []) if "triton" in r.lower())
        if "triton" not in name:
            continue
        files = set()
        if (info / "RECORD").is_file():
            with (info / "RECORD").open(encoding="utf-8", newline="") as records:
                for row in csv.reader(records):
                    if row and row[0].startswith("triton/") and ".." not in row[0].split("/"):
                        path = site / row[0]
                        if path.is_file() and (path.suffix != ".pyd" or path.stat().st_size > 0):
                            files.add(row[0])
        if files or name in ("triton", "triton-windows", "pytorch-triton-rocm"):
            wheel = (info / "WHEEL").read_text(encoding="utf-8") if (info / "WHEEL").is_file() else ""
            providers.append(provider(meta, wheel, files))
    for package, expected in PINS.items():
        if versions[package] != [expected]:
            issues.append(f"expected one {package}=={expected}")
    if TAG not in tags:
        issues.append(f"expected torch tag {TAG}")
    missing = [path for path in MARKERS if not (site / path).is_file()]
    if missing:
        issues.append("pinned layout incomplete")
    if len(providers) != 1 or not providers[0]["candidate"]:
        issues.append("no unique recorded Triton provider with matching ABI and AMD backend")
    return {
        "target": "gfx1101", "expected_wave_size": 32, "python": python, "versions": versions,
        "torch_tags": tags, "torch_triton_requirements": dependencies, "missing_layout": missing,
        "aotriton": (site / "torch/lib/aotriton_v2.dll").is_file(),
        "triton_directory": (site / "triton").is_dir(), "providers": providers,
        "issues": issues, "status": "incomplete" if issues else "static_candidate",
        "runtime": "untested",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("venv", type=Path, help="Windows venv directory, never its executable")
    parser.add_argument("--wheel", type=Path, help="optional local Triton wheel to inventory separately")
    args = parser.parse_args(argv)
    try:
        report = audit(args.venv)
        if args.wheel:
            report["wheel_only"] = inspect_wheel(args.wheel)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))
    return int(bool(report["issues"]))


if __name__ == "__main__":
    raise SystemExit(main())
