"""Wrap a staged payload as a Debian archive or an unsigned macOS installer package."""
import argparse
import io
from pathlib import Path, PurePosixPath
import platform
import shutil
import subprocess
import tarfile
from tempfile import TemporaryDirectory


def debian(build, version):
    with_lsl = (build / "with-lsl").exists()
    if with_lsl:
        version += "+lsl"
    libraries = "libc6 (>= 2.35), libgcc-s1, libstdc++6 (>= 12)" if with_lsl else "libc6 (>= 2.28), libgcc-s1, libstdc++6"
    out = build / f"fidetype_{version}_amd64.deb"
    with TemporaryDirectory(dir=build) as tmp:
        root = Path(tmp)
        (root / "debian-binary").write_bytes(b"2.0\n")
        control = (f"Package: fidetype\nVersion: {version}\nArchitecture: amd64\nSection: science\n"
                   f"Priority: optional\nMaintainer: Fidetype contributors\nDepends: {libraries}\n"
                   "Description: Local synthetic typing demo and browser interface\n").encode()
        # dpkg accepts GNU long path and link records but rejects PAX headers.
        with tarfile.open(root / "control.tar.gz", "w:gz", format=tarfile.GNU_FORMAT) as ctl:
            info = tarfile.TarInfo("./control")
            info.size = len(control)
            ctl.addfile(info, io.BytesIO(control))
        with tarfile.open(build / "payload.tar") as src, tarfile.open(
            root / "data.tar.gz", "w:gz", format=tarfile.GNU_FORMAT, compresslevel=6
        ) as dst:
            directories = set()
            for m in src:
                if not m.name.startswith(("opt/fidetype/", "usr/share/applications/")):
                    raise ValueError("expected the Linux package payload")
                for parent in reversed(PurePosixPath(m.name).parents):
                    if parent == PurePosixPath(".") or parent in directories:
                        continue
                    d = tarfile.TarInfo("./" + str(parent))
                    d.type, d.mode = tarfile.DIRTYPE, 0o755
                    dst.addfile(d)
                    directories.add(parent)
                dst.addfile(m.replace(name="./" + m.name), src.extractfile(m) if m.isfile() else None)
        members = ["debian-binary", "control.tar.gz", "data.tar.gz"]
        if shutil.which("ar"):
            subprocess.run(["ar", "rc", "package.deb", *members], cwd=root, check=True)
        else:
            subprocess.run(["tar", "--format", "ar", "-cf", "package.deb", *members], cwd=root, check=True)
        (root / "package.deb").rename(out)
    return out


def macos(build, version):
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        raise SystemExit("the Apple Silicon package needs pkgbuild on an Apple Silicon Mac")
    suffix = "-lsl" if (build / "with-lsl").exists() else ""
    out = build / f"fidetype-{version}-macos-arm64{suffix}.pkg"
    with TemporaryDirectory(dir=build) as tmp, tarfile.open(build / "payload.tar") as archive:
        if not all(m.name.startswith("Applications/Fidetype/") for m in archive.getmembers()):
            raise ValueError("expected the macOS package payload")
        archive.extractall(tmp, filter="data")
        subprocess.run(["/usr/bin/pkgbuild", "--root", tmp, "--identifier", "org.fidetype.typing",
                        "--version", version, "--install-location", "/", "--ownership", "recommended", str(out)],
                       check=True)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("target", choices=["linux-x64", "mac-arm64"])
    p.add_argument("build", type=Path, help="directory created by payload.py")
    args = p.parse_args()
    build = args.build.resolve()
    ver = (build / "version").read_text(encoding="ascii").strip()
    print((debian if args.target == "linux-x64" else macos)(build, ver))
