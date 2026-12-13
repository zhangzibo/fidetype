"""Stage the local KT-sEMG component using the clean export's release manifest."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory


MODEL = "kt-semg-lda"
MANIFEST = Path(__file__).resolve().parents[2] / "src/fidetype/pretrained/manifests/kt-semg-lda.json"
FILES = {"card": f"{MODEL}.model.json", "weights": f"{MODEL}.weights.json",
         "guard": f"{MODEL}.guard.json"}


def disjoint(a, b):
    return not (a.is_relative_to(b) or b.is_relative_to(a))


def require_local(*paths):
    if os.name == "nt":
        from ctypes import windll

        for path in paths:
            anchor = path.absolute().anchor
            if anchor.startswith("\\\\") or windll.kernel32.GetDriveTypeW(anchor) == 4:
                raise ValueError("private components require local storage")


def check_paths(repo, source, work):
    require_local(source, work)
    repo = repo.resolve(strict=True)
    source = source.resolve(strict=True)
    work = work.resolve()
    require_local(source, work)
    if not source.is_dir() or not all((disjoint(repo, work), disjoint(repo, source),
                                      disjoint(source, work))):
        raise ValueError("use separate private source and build directories outside the checkout")


def stage(manifest, source, dest):
    files = manifest["files"]
    licence = manifest["licence"]
    if (manifest["schema"] != "fidetype.pretrained-manifest/0.1" or manifest["name"] != MODEL
            or len(files) != len(FILES) or {f["role"]: f["name"] for f in files} != FILES
            or licence["weights"] != "CC-BY-4.0" or licence["data.research_only"] is not False
            or not licence["attribution"] or not manifest["limits"]):
        raise ValueError("unexpected model manifest or licence")
    if dest.exists():
        raise FileExistsError("component destination must be fresh")
    source = source.resolve(strict=True)
    with TemporaryDirectory(dir=dest.parent) as tmp:
        component = Path(tmp) / MODEL
        component.mkdir()
        for f in files:
            path = source / f["name"]
            if path.resolve(strict=True).parent != source or not path.is_file():
                raise ValueError("expected a local model file")
            size = f["size"]
            if type(size) is not int or size <= 0 or path.stat().st_size != size:
                raise ValueError("model file size mismatch")
            with path.open("rb") as stream:
                data = stream.read(size + 1)
            if len(data) != size or hashlib.sha256(data).hexdigest() != f["sha256"]:
                raise ValueError("model file integrity mismatch")
            (component / f["name"]).write_bytes(data)
        notice = [manifest["title"], licence["attribution"],
                  "Model weights: CC BY 4.0, https://creativecommons.org/licenses/by/4.0/",
                  "The packaged model files are unmodified.", "", *manifest["limits"],
                  "", manifest["trust"]["offer_control"]["effect"]]
        (component / "NOTICE.txt").write_text("\n".join(notice) + "\n", encoding="utf-8")
        component.rename(dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("check-paths", "stage"))
    parser.add_argument("repo", type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        check_paths(args.repo, args.source, args.destination)
        if args.mode == "stage":
            stage(json.loads(MANIFEST.read_text(encoding="utf-8")), args.source, args.destination)
    except (OSError, ValueError, KeyError, TypeError):
        parser.exit(1, "Invalid private model paths, manifest, or model files.\n")
