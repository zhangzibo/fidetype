r"""Upload one released pretrained model to Hugging Face, then check the upload. Our own code (Apache-2.0).

Only the models in ``RELEASE`` can go up. Research-only models are refused. The tool uploads exactly the
files of the model manifest (``src/fidetype/pretrained/manifests/<model>.json``) plus the model card
(``tools/pretrained/hf_cards/<model>/README.md``). Steps:

1. Find each manifest file in the local release folders (under ``FIDETYPE_BCI_DATA`` or ``~/bci-data``) and
   check its size and SHA-256 against the manifest.
2. Check the payload: a weights file holds exactly the allowed tensor names, all float32 and finite, no pickle.
   A text file is a pickle-free NumPy archive. A guard file is JSON with no internal codes. The card has the
   right licence and every checksum.
3. Load the model from these files and compute a reference output on generated input.
4. Create the Hugging Face repository if it is missing, and upload the files in one commit.
5. Fetch the files back at that commit into an empty temporary folder. Check the file list, every SHA-256,
   and that the model loads and gives the same reference output. Then check the immutable resolve URLs
   with the fidetype downloader.

``--dry-run`` does all steps except the network: step 4 is printed, and step 5 runs on a local copy.

The token comes only from the standard ``huggingface_hub`` login cache (``hf auth login``). The tool never
prints or stores it. After a successful upload, ``--write-urls <commit>`` writes the resolve URLs into the
packaged manifest.

Usage (repo root, CPU only)::

    .venv\Scripts\python.exe -I tools/pretrained/hf_upload.py --model willett-hw-v2 --dry-run
    .venv\Scripts\python.exe -I tools/pretrained/hf_upload.py --model willett-hw-v2
    .venv\Scripts\python.exe -I tools/pretrained/hf_upload.py --model willett-hw-v2 --write-urls <commit>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np

REPO = Path(__file__).resolve().parents[2]
CARD_DIR = Path(__file__).resolve().with_name("hf_cards")
MANIFEST_DIR = REPO / "src" / "fidetype" / "pretrained" / "manifests"
DEFAULT_ORG = "fidetype"
HF = "https://huggingface.co"

#: The models that may be uploaded: weights licence (SPDX), Hugging Face licence id, and the local release
#: folders (relative to the data root) that hold the manifest files.
RELEASE: dict[str, dict[str, Any]] = {
    "willett-hw-v2": {"licence": "CC0-1.0", "hf_license": "other",
                      "sources": ["pretrained/willett-hw-v2", "pretrained/text", "derived/p14-65/release"]},
    "toronto-semg-cnn": {"licence": "CC-BY-4.0", "hf_license": "cc-by-4.0",
                         "sources": ["pretrained/toronto-semg-cnn"]},
}

#: Strings that must not be in a public file (internal codes).
GUARD_MARKERS = ("p14-", "P14-", "P5-", "paper1")
CARD_CODES = re.compile(r"\b(P\d{1,2}-\d{2,3}|D-\d{2,3}|FEP-\d{4}|tcfg-[0-9a-f]{6,}|gap \d+)\b")
COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
REPO_PART = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,95}$")
#: Files that Hugging Face adds to a new repository.
HF_EXTRA = {".gitattributes"}


class ReleaseError(RuntimeError):
    """A check failed. Nothing more is done."""


def log(msg: str) -> None:
    print(msg, flush=True)


def data_root() -> Path:
    v = os.environ.get("FIDETYPE_BCI_DATA")
    return Path(v).expanduser() if v else Path.home() / "bci-data"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def spec_of(model: str) -> dict[str, Any]:
    if model not in RELEASE:
        raise ReleaseError(f"{model!r} is not a released model. Allowed: {', '.join(sorted(RELEASE))}")
    return RELEASE[model]


def repo_id(org: str, model: str) -> str:
    if not REPO_PART.match(org) or not REPO_PART.match(model):
        raise ReleaseError(f"bad repository name {org!r}/{model!r}")
    return f"{org}/{model}"


def resolve_url(org: str, model: str, commit: str, name: str) -> str:
    """The immutable download URL of one file at one commit."""
    if not COMMIT_RE.match(commit):
        raise ReleaseError(f"commit must be a 40-character hex id, got {commit!r}")
    return f"{HF}/{repo_id(org, model)}/resolve/{commit}/{name}"


# ---------------------------------------------------------------------------------------------------
# manifest and local files
# ---------------------------------------------------------------------------------------------------


def load_release_manifest(model: str, manifest_path: Path | None = None) -> Any:
    from fidetype.pretrained.manifest import load_manifest

    spec = spec_of(model)
    m = load_manifest(str(manifest_path) if manifest_path else model)
    if m.name != model:
        raise ReleaseError(f"manifest name {m.name!r} is not {model!r}")
    if m.research_only or m.licence.get("data.research_only") is not False:
        raise ReleaseError(f"{model}: research-only models are never uploaded")
    if m.status != "available":
        raise ReleaseError(f"{model}: status is {m.status!r}, not 'available'")
    if m.licence.get("weights") != spec["licence"]:
        raise ReleaseError(f"{model}: weights licence {m.licence.get('weights')!r}, expected {spec['licence']!r}")
    if not m.files:
        raise ReleaseError(f"{model}: the manifest lists no files")
    return m


def search_dirs(model: str, extra: Sequence[Path] = (), root: Path | None = None) -> list[Path]:
    root = root or data_root()
    return [*map(Path, extra), *(root / s for s in spec_of(model)["sources"])]


def find_files(m: Any, dirs: Sequence[Path]) -> dict[str, Path]:
    """Manifest file name -> local path whose size and SHA-256 equal the manifest."""
    out: dict[str, Path] = {}
    for f in m.files:
        seen = []
        for d in dirs:
            p = d / f.name
            if not p.is_file():
                continue
            size, sha = p.stat().st_size, sha256_file(p)
            if size == f.size and sha == f.sha256:
                out[f.name] = p
                break
            seen.append(f"{p} (size {size}, sha256 {sha[:12]}...)")
        if f.name not in out:
            where = "; ".join(seen) if seen else "not found"
            raise ReleaseError(f"{m.name}: no local copy of {f.name} matches the manifest "
                               f"(size {f.size}, sha256 {f.sha256[:12]}...). Looked in {[str(d) for d in dirs]}: {where}")
    return out


def allowed_tensors(m: Any) -> list[str]:
    """The tensor names that the runtime reads: the allowlist of the weights file."""
    a = m.architecture
    if m.runtime == "xbody-ctc":
        from fidetype.pretrained import _xbody

        return _xbody.required_keys(len(a["dilations"]))
    if m.runtime == "key-cnn":
        from fidetype.pretrained import _cnn

        return _cnn.required_keys(len(a.get("kernels", _cnn.KERNELS)))
    raise ReleaseError(f"{m.name}: no tensor allowlist for runtime {m.runtime!r}")


def check_payload(m: Any, files: Mapping[str, Path]) -> list[str]:
    """Check the content of each file. Returns one line per file."""
    notes = []
    for f in m.files:
        p = files[f.name]
        if f.role == "weights":
            allow = set(allowed_tensors(m))
            with np.load(p, allow_pickle=False) as z:
                keys = set(z.files)
                if keys != allow:
                    raise ReleaseError(f"{f.name}: tensors not on the allowlist: {sorted(keys - allow)[:5]}; "
                                       f"missing: {sorted(allow - keys)[:5]}")
                for k in z.files:
                    a = z[k]
                    if a.dtype != np.float32 or not np.isfinite(a).all():
                        raise ReleaseError(f"{f.name}: tensor {k} is {a.dtype} or not finite")
            notes.append(f"{f.name}: {len(keys)} tensors, all on the allowlist, float32, finite, no pickle")
        elif p.suffix == ".npz":
            with np.load(p, allow_pickle=False) as z:
                bad = [k for k in z.files if z[k].dtype == object]
                if bad:
                    raise ReleaseError(f"{f.name}: object arrays {bad[:5]}")
                notes.append(f"{f.name}: {len(z.files)} arrays, no pickle")
        elif p.suffix == ".json":
            text = p.read_text(encoding="utf-8")
            json.loads(text)
            hit = [s for s in GUARD_MARKERS if s in text]
            if hit:
                raise ReleaseError(f"{f.name}: internal codes in a public file: {hit}")
            notes.append(f"{f.name}: valid JSON, no internal codes")
        else:
            raise ReleaseError(f"{f.name}: unknown file type for role {f.role!r}")
    return notes


def render_card(m: Any, org: str, card_path: Path | None = None) -> bytes:
    """The model card for ``org``: checked (licence, checksums, no internal codes), UTF-8 with LF."""
    spec = spec_of(m.name)
    p = card_path or CARD_DIR / m.name / "README.md"
    text = p.read_text(encoding="utf-8").replace("\r\n", "\n")
    head = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not head:
        raise ReleaseError(f"{p}: no YAML front matter")
    lic = re.search(r"^license:\s*(\S+)\s*$", head.group(1), re.M)
    if not lic or lic.group(1) != spec["hf_license"]:
        raise ReleaseError(f"{p}: license must be {spec['hf_license']}, got {lic.group(1) if lic else None}")
    for f in m.files:
        if f.sha256 not in text or str(f.size) not in text:
            raise ReleaseError(f"{p}: the card lacks the SHA-256 or the size of {f.name}")
    codes = CARD_CODES.findall(text)
    if codes:
        raise ReleaseError(f"{p}: internal codes in the card: {sorted(set(codes))}")
    if f"{DEFAULT_ORG}/{m.name}" not in text:
        raise ReleaseError(f"{p}: the card must name the repository {DEFAULT_ORG}/{m.name}")
    return text.replace(f"{DEFAULT_ORG}/{m.name}", repo_id(org, m.name)).encode("utf-8")


# ---------------------------------------------------------------------------------------------------
# reference output on generated input
# ---------------------------------------------------------------------------------------------------


def _action(d: Any) -> str:
    return str(getattr(d.action, "value", d.action)).lower()


def reference_output(model: str, weights: str | Path | None, cache_dir: str | Path,
                     manifest: str | Path | None = None) -> dict[str, Any]:
    """Load the model from ``weights`` (a folder; None: the cache only) and run it on fixed generated input.

    ``manifest``: a manifest path (default: the packaged manifest of ``model``).
    """
    import fidetype.pretrained as ftp

    src = str(manifest) if manifest else model

    rng = np.random.default_rng(20261219)
    if model == "willett-hw-v2":
        m = ftp.load(src, weights=weights, cache_dir=cache_dir)
        x = rng.poisson(0.4, size=(300, 192)).astype(np.float32)
        st = m.decode(x, session="t5.2020.01.15")
        lp = np.asarray(st.log_probs, np.float32)
        return {"log_probs": lp, "text": m.text(st), "text_lm": m.text(st, readout="lm"),
                "guard": _action(m.guard().decide(lp)), "guard_lm": _action(m.guard(readout="lm").decide(lp)),
                "weights_sha256": m.weights_sha256}
    if model == "toronto-semg-cnn":
        m = ftp.load(src, weights=weights, cache_dir=cache_dir)
        x = rng.standard_normal((8, 16, 700)).astype(np.float32)
        st = m.decode(x)
        return {"logits": m.logits(x), "log_probs": np.asarray(st.log_probs, np.float32), "text": m.text(st),
                "weights_sha256": m.weights_sha256}
    raise ReleaseError(f"no reference input for {model!r}")


def same_output(a: Mapping[str, Any], b: Mapping[str, Any]) -> list[str]:
    """Keys whose values differ (arrays must be bit-equal)."""
    bad = [k for k in a if k not in b]
    for k in a:
        if k in b and isinstance(a[k], np.ndarray):
            if not (isinstance(b[k], np.ndarray) and a[k].shape == b[k].shape and np.array_equal(a[k], b[k])):
                bad.append(k)
        elif k in b and a[k] != b[k]:
            bad.append(k)
    return bad


def output_digest(ref: Mapping[str, Any]) -> str:
    h = hashlib.sha256()
    for k in sorted(ref):
        v = ref[k]
        h.update(k.encode())
        h.update(np.ascontiguousarray(v).tobytes() if isinstance(v, np.ndarray) else str(v).encode())
    return h.hexdigest()


# ---------------------------------------------------------------------------------------------------
# checks of a fetched folder, manifest URLs
# ---------------------------------------------------------------------------------------------------


def listed_files(folder: Path) -> set[str]:
    """Relative file names in ``folder``, without the ``.cache`` folder of huggingface_hub."""
    return {p.relative_to(folder).as_posix() for p in folder.rglob("*")
            if p.is_file() and p.relative_to(folder).parts[0] != ".cache"}


def verify_folder(folder: Path, m: Any, card: bytes, ref: Mapping[str, Any], cache_dir: Path,
                  manifest: str | Path | None = None) -> list[str]:
    """Check a fetched folder: exact file list, every SHA-256, the card bytes, and the reference output."""
    want = {f.name for f in m.files} | {"README.md"}
    got = listed_files(folder)
    extra, missing = got - want - HF_EXTRA, want - got
    if extra or missing:
        raise ReleaseError(f"fetched files differ: extra {sorted(extra)}, missing {sorted(missing)}")
    notes = []
    for f in m.files:
        p = folder / f.name
        if p.stat().st_size != f.size or sha256_file(p) != f.sha256:
            raise ReleaseError(f"fetched {f.name}: size or SHA-256 differs from the manifest")
        notes.append(f"{f.name}: sha256 ok")
    if (folder / "README.md").read_bytes() != card:
        raise ReleaseError("fetched README.md differs from the card that was uploaded")
    notes.append("README.md: equal to the uploaded card")
    bad = same_output(ref, reference_output(m.name, folder, cache_dir, manifest))
    if bad:
        raise ReleaseError(f"fetched model output differs from the reference: {bad}")
    notes.append("model loads and reproduces the reference output")
    return notes


def set_manifest_urls(manifest_path: Path, org: str, model: str, commit: str,
                      out_path: Path | None = None) -> dict[str, Any]:
    """Set every ``files[].url`` (and the ``hosting`` block) to the resolve URLs at ``commit``.

    Writes ``out_path`` (default: the manifest itself) in the manifest format (indent 1, LF, final newline).
    The result must still parse as a manifest. Returns the new document.
    """
    from fidetype.pretrained.manifest import parse_manifest

    spec_of(model)
    doc = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    if doc.get("name") != model:
        raise ReleaseError(f"{manifest_path}: name {doc.get('name')!r} is not {model!r}")
    for f in doc["files"]:
        f["url"] = resolve_url(org, model, commit, f["name"])
    doc["hosting"] = {"host": "huggingface", "release": f"{HF}/{repo_id(org, model)}/tree/{commit}",
                      "notes": f"Hugging Face model repository {repo_id(org, model)}; files pinned to commit {commit}"}
    parse_manifest(doc, Path(manifest_path).name)
    dst = Path(out_path) if out_path else Path(manifest_path)
    with open(dst, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
    return doc


# ---------------------------------------------------------------------------------------------------
# token and network
# ---------------------------------------------------------------------------------------------------


def login_token() -> str | None:
    """The token of the standard huggingface_hub login cache, or None. Never printed or stored."""
    from huggingface_hub import constants

    p = Path(constants.HF_TOKEN_PATH)
    if not p.is_file():
        return None
    t = p.read_text(encoding="utf-8").strip()
    return t or None


def upload(rid: str, m: Any, files: Mapping[str, Path], card: bytes, token: str) -> str:
    """Create the repository if missing and upload the files in one commit. Returns the commit id."""
    from huggingface_hub import CommitOperationAdd, HfApi

    api = HfApi(token=token)
    api.create_repo(rid, repo_type="model", exist_ok=True)
    present = set(api.list_repo_files(rid, repo_type="model"))
    allowed = {f.name for f in m.files} | {"README.md"} | HF_EXTRA
    if present - allowed:
        raise ReleaseError(f"{rid} already holds other files: {sorted(present - allowed)}. Nothing uploaded.")
    ops = [CommitOperationAdd(path_in_repo=f.name, path_or_fileobj=str(files[f.name])) for f in m.files]
    ops.append(CommitOperationAdd(path_in_repo="README.md", path_or_fileobj=card))
    info = api.create_commit(rid, ops, repo_type="model",
                             commit_message=f"{m.name} version {m.version}: release files and model card")
    commit = getattr(info, "oid", None)
    if not commit or not COMMIT_RE.match(commit):
        raise ReleaseError(f"upload gave no commit id ({info!r})")
    return commit


def fetch(rid: str, commit: str, dst: Path, token: str) -> None:
    from huggingface_hub import snapshot_download

    snapshot_download(rid, repo_type="model", revision=commit, local_dir=str(dst), token=token)


# ---------------------------------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------------------------------


def run(model: str, org: str = DEFAULT_ORG, *, dry_run: bool, extra_dirs: Sequence[Path] = (),
        manifest_path: Path | None = None, card_path: Path | None = None, data: Path | None = None) -> dict[str, Any]:
    rid = repo_id(org, model)
    m = load_release_manifest(model, manifest_path)
    mpath = Path(manifest_path) if manifest_path else MANIFEST_DIR / f"{model}.json"
    log(f"== {rid} ({'dry run, no network' if dry_run else 'UPLOAD'})")
    log(f"manifest: {m.name} version {m.version}, weights licence {m.licence['weights']}, {len(m.files)} files")

    files = find_files(m, search_dirs(model, extra_dirs, data))
    for f in m.files:
        log(f"  found {f.name} ({f.size} bytes) sha256 ok: {files[f.name]}")
    for line in check_payload(m, files):
        log(f"  payload {line}")
    card = render_card(m, org, card_path)
    log(f"  card README.md ({len(card)} bytes): licence and checksums ok, no internal codes")

    with tempfile.TemporaryDirectory(prefix="fidetype-hf-") as tmp:
        t = Path(tmp)
        stage = t / "stage"
        stage.mkdir()
        for name, p in files.items():
            shutil.copyfile(p, stage / name)
        ref = reference_output(model, stage, t / "cache-ref", manifest_path)
        digest = output_digest(ref)
        log(f"  reference output on generated input: sha256 {digest}")

        fetched = t / "fetched"
        fetched.mkdir()
        if dry_run:
            log(f"[dry run] would create {HF}/{rid} if missing (model repository)")
            log(f"[dry run] would upload in one commit: {', '.join([f.name for f in m.files] + ['README.md'])}")
            commit = "0" * 40
            for name in files:
                shutil.copyfile(stage / name, fetched / name)
            (fetched / "README.md").write_bytes(card)
            log("[dry run] fetch-back simulated with a local copy")
        else:
            token = login_token()
            if token is None:
                raise ReleaseError("no Hugging Face login found. Run `hf auth login` first.")
            commit = upload(rid, m, files, card, token)
            log(f"uploaded: commit {commit}")
            fetch(rid, commit, fetched, token)
            log(f"fetched {rid} at {commit} into an empty folder")
        for line in verify_folder(fetched, m, card, ref, t / "cache-fetched", manifest_path):
            log(f"  fetched {line}")

        tmp_manifest = t / f"{model}.json"
        set_manifest_urls(mpath, org, model, commit, out_path=tmp_manifest)
        if dry_run:
            load_release_manifest(model, tmp_manifest)
            log("[dry run] URL writer ok on a temporary copy of the manifest")
        else:
            import fidetype.pretrained as ftp

            ftp.download(str(tmp_manifest), cache_dir=t / "cache-url")
            bad = same_output(ref, reference_output(model, None, t / "cache-url", tmp_manifest))
            if bad:
                raise ReleaseError(f"download through the resolve URLs gives another output: {bad}")
            log("  resolve URLs: fidetype download ok, sha256 ok, same reference output")

    urls = {f.name: resolve_url(org, model, commit, f.name) for f in m.files}
    if dry_run:
        log("[dry run] all checks passed. Nothing was uploaded.")
    else:
        log("all checks passed. Resolve URLs:")
        for u in urls.values():
            log(f"  {u}")
        log(f"next: write them into the manifest with: --model {model} --org {org} --write-urls {commit}")
    return {"repo_id": rid, "commit": commit, "urls": urls, "reference_sha256": digest}


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], allow_abbrev=False)
    ap.add_argument("--model", required=True, choices=sorted(RELEASE))
    ap.add_argument("--org", default=DEFAULT_ORG, help="Hugging Face user or organization (default: %(default)s)")
    ap.add_argument("--dry-run", action="store_true", help="all checks, no network")
    ap.add_argument("--source", action="append", type=Path, default=[],
                    help="extra folder with release files (searched first; repeatable)")
    ap.add_argument("--write-urls", metavar="COMMIT",
                    help="only write the resolve URLs at COMMIT into the packaged manifest (no network)")
    a = ap.parse_args(argv)
    try:
        if a.write_urls:
            path = MANIFEST_DIR / f"{a.model}.json"
            set_manifest_urls(path, a.org, a.model, a.write_urls)
            log(f"wrote the resolve URLs at {a.write_urls} into {path.relative_to(REPO)}")
            return 0
        run(a.model, a.org, dry_run=a.dry_run, extra_dirs=a.source)
    except ReleaseError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
