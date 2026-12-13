"""Stage the locked desktop LSL wheel and upstream notices in a new component tree."""
import argparse
import hashlib
from pathlib import Path
import shutil
import tomllib
from urllib.request import urlopen
from zipfile import ZipFile


# The upstream pylsl 1.18.6 publishing workflow packages liblsl v1.18.0.b6.
TAGS = {"windows": "win_amd64", "mac-arm64": "macosx_11_0_universal2",
        "linux-x64": "manylinux_2_35_x86_64"}
NOTICES = {
    "pylsl": ("labstreaminglayer/pylsl/v1.18.6/LICENSE", "472f0214ae095e9e1a3dd0121bd1d3aa9f470dcc343574d9086c4e20faa8db24"),
    "liblsl": ("sccn/liblsl/v1.18.0.b6/LICENSE", "8bdb24b98360b96b74ffc982d43b2db05e8bc74cc8a1081fb3e72ab6d213fd76"),
    "boost": ("sccn/liblsl/v1.18.0.b6/src/portable_archive/license.txt", "c9bff75738922193e67fa726fa225535870d2aa1059f91452c411736284ad566"),
    "loguru": ("sccn/liblsl/v1.18.0.b6/thirdparty/loguru/LICENSE", "2451ccbf03af22f08ceff984e3a10321aebaee5d11e6d905b2d44b47bdf91762"),
    "pugixml": ("zeux/pugixml/v1.15/LICENSE.md", "0d0b3772af2fa45628a548a3b34583707ebcc68bb6f83ec48ca273aab4a510f1"),
}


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


def stage(target, lock, cache, dest):
    package, = [p for p in lock["package"] if p["name"] == "pylsl"]
    if package["version"] != "1.18.6":
        raise ValueError("review native libraries and notices before changing the LSL pin")
    name = f"pylsl-1.18.6-py3-none-{TAGS[target]}.whl"
    wheel, = [w for w in package["wheels"] if w["url"].endswith("/" + name)]
    path = pinned(cache, name, wheel["url"], wheel["hash"].removeprefix("sha256:"))
    dest.mkdir()
    with ZipFile(path) as archive:
        archive.extractall(dest)
    notices = dest / "pylsl-1.18.6.dist-info" / "licenses"
    notices.mkdir()
    for library, (source, sha256) in NOTICES.items():
        notice = pinned(cache, f"{library}-{sha256}.txt", "https://raw.githubusercontent.com/" + source, sha256)
        shutil.copyfile(notice, notices / f"{library}.txt")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("target", choices=TAGS)
    p.add_argument("lock", type=Path)
    p.add_argument("cache", type=Path)
    p.add_argument("dest", type=Path)
    args = p.parse_args()
    with args.lock.open("rb") as file:
        stage(args.target, tomllib.load(file), args.cache, args.dest)
