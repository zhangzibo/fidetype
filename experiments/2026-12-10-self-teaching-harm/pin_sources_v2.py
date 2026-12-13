"""Create a private, prospective P19-08 source manifest from explicit local paths.

Usage with the same isolated CPU Python environment as prepare_cache_v2.py:
    pin_sources_v2.py <local-data-root> --output <new-private-file>

Choose an existing private output directory on a filesystem supporting hard links.
Keep the reported source_sha256 separately for the preparer's --source-sha256 option.
The five committed references cover the base, guard and three text resources.
sessions.json has a writer-derived reference digest. The remaining 15 entries
identify the current bytes of texts.json, seven NPZ files and seven replay logs.
The manifest supplies no independent evidence of historical replay contents.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

os.environ.update(HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1", OMP_NUM_THREADS="1")
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
REVISION = "1e944799daaaab6e3f9961a2ce5189244d20c4af"


def committed(path):
    data = subprocess.check_output(["git", "show", f"{REVISION}:{path}"], cwd=REPO, stderr=subprocess.DEVNULL)
    return json.loads(data)


def expectations():
    # Import the reviewed inventory only on explicit use. No implicit data-root discovery.
    import prepare_cache_v2 as prep

    counts, files = prep.inventory()
    table = committed(prep.PREP.relative_to(REPO).as_posix())["sessions"]
    prep.require(counts == table and len(files) == len(set(files)) == 21, "inventory drift")
    cg = committed((prep.policy.CG / "config.json").relative_to(REPO).as_posix())["frozen"]
    release = committed("src/fidetype/pretrained/manifests/t15-m4-13.json")
    text_pins = {row["name"]: row["sha256"] for row in release["files"] if row["role"] == "text"}
    paths = prep.policy_files()
    expected = {prep.BASE: cg["sha256"]["<bci-data>/" + prep.BASE],
                paths["guard"]: cg["sha256"]["<bci-data>/" + paths["guard"]]}
    for role, name in prep.policy.TEXT.items():
        expected[paths[role]] = text_pins[name]
    # Match the original writer, including default JSON separators and lack of final newline.
    sessions = json.dumps([row["session"] for row in table]).encode("utf-8")
    expected[f"{prep.M4}/sessions.json"] = prep.digest(sessions)
    prep.require(len(expected) == 6 and expected.keys() <= set(files), "reference inventory drift")
    return files, expected


def local(path):
    if path.drive.startswith("\\\\"):
        raise ValueError("expected a local path")
    path = path.resolve()
    if path.drive.startswith("\\\\"):
        raise ValueError("expected a local path")
    return path


def create(root, output):
    root, output = local(root), local(output)
    if output.is_relative_to(REPO) or output.exists():
        raise ValueError("expected a new private output path outside the repository")
    if output.is_relative_to(root) and not output.is_relative_to(root / "derived/p19-08-self-teaching-harm-v2"):
        raise ValueError("output overlaps another data directory")
    files, expected = expectations()
    pins = {}
    for name in files:
        path = local(root / name)
        if not path.is_relative_to(root) or path == output or not path.is_file():
            raise ValueError("invalid source path")
        with path.open("rb") as source:
            value = hashlib.file_digest(source, "sha256").hexdigest()
        if name in expected and value != expected[name]:
            raise ValueError("source differs from reference digest")
        pins[name] = value

    data = json.dumps(pins, sort_keys=True, separators=(",", ":")).encode("utf-8")
    # Publish complete bytes without overwriting an existing manifest, including concurrent creation.
    with tempfile.NamedTemporaryFile(dir=output.parent, delete_on_close=False) as tmp:
        tmp.write(data)
        tmp.close()
        os.link(tmp.name, output)
    return hashlib.sha256(data).hexdigest()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="explicit local source directory")
    parser.add_argument("--output", required=True, type=Path, help="new private manifest outside the repository")
    args = parser.parse_args(argv)
    try:
        pin = create(args.root, args.output)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError):
        parser.exit(2, "Source pinning failed. Check the local inputs, reference digests and output path.\n")
    print(json.dumps({"source_sha256": pin, "reference_revision": REVISION, "committed_digest_matches": 5,
                      "writer_reconstruction_matches": 1, "prospective_only": 15}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
