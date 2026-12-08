"""Build a native installer payload from the committed wheel and hash-checked runtime."""
import argparse
import hashlib
import io
from pathlib import Path
import re
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
import tomllib
from urllib.request import urlopen
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[3]
RELEASE = "https://github.com/astral-sh/python-build-standalone/releases/download/20260211/"
PLATFORMS = {
    "mac-arm64": ("aarch64-apple-darwin", "22625deaf5757e7c266cf1a096c9151a06b598b1e14632a2ec9993d58ec5fe84",
                  "macosx_14_0_arm64", "Applications/Fidetype"),
    "linux-x64": ("x86_64-unknown-linux-gnu", "1dbaa624a09e15afe7efbdac08d42993135a68db8d34f986ef6977a6d77bdc3c",
                  "manylinux_2_27_x86_64.manylinux_2_28_x86_64", "opt/fidetype"),
}
NOTICES = ("https://codeload.github.com/astral-sh/python-build-standalone/tar.gz/refs/tags/20260211",
           "a70d814140fb061d5724c477aeecfdf263e890d3a3515546763adc727f929628")
EXPORT = ["pyproject.toml", "README.md", "LICENSE", "uv.lock", "src/fidetype", "spec/conformance",
          "benchmark/results/v0.1", "benchmark/results/v0.2"]


def pinned(cache, name, url, digest):
    path = cache / name
    if not path.exists():
        with urlopen(url, timeout=90) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"download checksum mismatch: {name}")
        with path.open("xb") as dst:
            dst.write(data)
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != digest:
            raise ValueError(f"cache checksum mismatch: {name}")
    return path


def source_wheel(work):
    archive = work / "source.zip"
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    subprocess.run(["git", "archive", "--format=zip", "-o", str(archive), commit, "--", *EXPORT],
                   cwd=ROOT, check=True)
    src = work / "src"
    with ZipFile(archive) as z:
        z.extractall(src)
    subprocess.run([sys.executable, "-I", "-m", "pip", "--isolated", "wheel", "--no-cache-dir", "--no-index",
                    "--no-deps", "--no-build-isolation", "-w", str(work), str(src)], check=True)
    wheel, = work.glob("fidetype-*-py3-none-any.whl")
    return src, wheel, commit


def add_bytes(tar, name, data, mode=0o644):
    info = tarfile.TarInfo(name)
    info.size, info.mode = len(data), mode
    tar.addfile(info, io.BytesIO(data))


def add_wheel(tar, site, path):
    with ZipFile(path) as wheel:
        for member in wheel.infolist():
            if member.is_dir():
                continue
            name = member.filename
            if name.startswith("/") or ".." in name.split("/") or ".data/" in name:
                raise ValueError("unsupported wheel layout")
            add_bytes(tar, f"{site}/{name}", wheel.read(member), (member.external_attr >> 16) & 0o777 or 0o644)


def launcher(command):
    return (f'#!/bin/sh\nset -eu\nbase=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)\n'
            f'exec "$base/runtime/bin/python3.12" -I -B -m fidetype {command} "$@"\n').encode()


def build(target, cache, out):
    machine, digest, tag, base = PLATFORMS[target]
    cache.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=False)
    with TemporaryDirectory() as tmp:
        src, wheel, commit = source_wheel(Path(tmp))
        version = wheel.name.split("-")[1]
        if not re.fullmatch(r"\d+(?:\.\d+){2}", version):
            raise ValueError("native packaging requires a numeric major.minor.patch version")
        lock = tomllib.loads((src / "uv.lock").read_text(encoding="utf-8"))
        numpy, = [p for p in lock["package"] if p["name"] == "numpy"]
        suffix = f"cp312-cp312-{tag}.whl"
        selected, = [w for w in numpy["wheels"] if w["url"].endswith(suffix)]
        npwheel = pinned(cache, target.split("-")[0] + "-numpy.whl", selected["url"], selected["hash"].removeprefix("sha256:"))
        runtime = pinned(cache, target + ".tar.gz", RELEASE + f"cpython-3.12.12%2B20260211-{machine}-install_only_stripped.tar.gz", digest)
        notices = pinned(cache, "python-build-source.tar.gz", *NOTICES)
        with tarfile.open(out / "payload.tar", "x") as package:
            with tarfile.open(runtime) as archive:
                for m in archive:
                    rel = m.name.removeprefix("python/")
                    if rel == m.name or not (m.isfile() or m.issym()):
                        raise ValueError("unexpected standalone runtime entry")
                    package.addfile(m.replace(name=f"{base}/runtime/{rel}", uid=0, gid=0, uname="root", gname="root"),
                                    archive.extractfile(m) if m.isfile() else None)
            site = f"{base}/runtime/lib/python3.12/site-packages"
            for item in (npwheel, wheel):
                add_wheel(package, site, item)
            with tarfile.open(notices) as archive:
                for m in archive:
                    if m.isfile() and re.fullmatch(r"python-build-standalone-20260211/LICENSE(?:\.[^/]+)?", m.name):
                        add_bytes(package, f"{base}/notices/{Path(m.name).name}", archive.extractfile(m).read())
            add_bytes(package, f"{base}/LICENSE.txt", (src / "LICENSE").read_bytes())
            credits = (f"Fidetype {version} (Apache-2.0), source revision {commit}.\n"
                       f"CPython 3.12.12, python-build-standalone 20260211. See notices/ and runtime/lib/python3.12/LICENSE.txt.\n"
                       f"NumPy {numpy['version']} (BSD-3-Clause) and its bundled libraries: see NumPy dist-info/licenses/.\n")
            add_bytes(package, f"{base}/THIRD-PARTY-NOTICES.txt", credits.encode())
            for title, command in (("Typing Page", "ui"), ("Synthetic Demo", "demo")):
                name = title + ".command" if target == "mac-arm64" else command
                add_bytes(package, f"{base}/{name}", launcher(command), 0o755)
                if target == "linux-x64":
                    desktop = (f"[Desktop Entry]\nType=Application\nName=Fidetype {title}\n"
                               f"Exec=/{base}/{command}\nTerminal=true\nCategories=Education;\n")
                    add_bytes(package, f"usr/share/applications/fidetype-{command}.desktop", desktop.encode())
        (out / "version").write_text(version + "\n", encoding="ascii")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("target", choices=PLATFORMS)
    p.add_argument("--cache", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path, help="new build directory")
    a = p.parse_args()
    build(a.target, a.cache.resolve(), a.out.resolve())
