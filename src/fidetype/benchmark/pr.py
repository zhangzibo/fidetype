"""Benchmark submission by pull request, scored by CI against a private truth store.

Guides: ``docs/benchmark-pull-requests.md`` (submitters) and
``docs/benchmark-truth-store.md`` (maintainers: setup of the truth store).

A pull request adds one folder::

    benchmark/submissions/<track>/<entry>/
      submission.json      the manifest (format v0.2, docs/benchmark-submission.md)
      outputs.json         the pointer: URL + SHA-256 + size of every output file
      training_data.json   optional (named by submission.json training_data.file)
      README.md            optional, plain text about the entry

The decoded text never enters git. ``outputs.json`` points to the files::

    {"schema": "fidetype.benchmark.outputs/0.1",
     "files": {"units.jsonl":             {"url": "https://...", "sha256": "<64 hex>", "bytes": 12345},
               "controls/shuffled.jsonl": {...},
               "controls/zeros.jsonl":    {...}}}

Instead of a ``.jsonl`` file you can give a ``.zip`` of NeuralTextStream files
(``streams.zip``, ``controls/shuffled.zip``, ``controls/zeros.zip``). Each zip
member is ``<unit key>.jsonl`` at the top level.

Two workflows, two trust levels
-------------------------------
1. ``benchmark-submission.yml`` (event ``pull_request``, no secrets, read-only
   token). It runs :func:`prepare`: it checks the folder, downloads the outputs,
   checks their SHA-256, runs the format check and uploads everything as a
   workflow artifact. This job runs code that the pull request can change, so
   the next job trusts none of its results.
2. ``benchmark-score.yml`` (event ``workflow_run``). GitHub runs it from the
   default branch, so the pull request cannot change it. It never checks out or
   runs code of the pull request. :func:`gate` checks again, with the code of
   the default branch: the pull request is open, its head is the validated
   commit, a maintainer put the label ``benchmark: score`` on it, it changes
   only one submission folder, and the downloaded outputs have the SHA-256 that
   ``outputs.json`` at the pull request head gives. Only then
   :func:`fetch_truth` reads the truth file of the track from the private store
   (token in that one step only) and :func:`score_pr` writes the score card.
   :func:`leak_findings` checks the card and the comment for truth text before
   anything is published. A second job with write access posts the comment.

Local test mode: ``python -m fidetype.benchmark.pr local <folder> --truth-store
<dir> --outputs-dir <dir>`` runs the same checks and the scorer on your disk.
``python -m fidetype.benchmark.pr selftest`` does it all on a fake dataset and
a fake truth store (synthetic text, no real labels).
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable

from fidetype.benchmark import scorecard as SC
from fidetype.benchmark import tracks as TR
from fidetype.benchmark.submission import SubmissionError

POINTER_SCHEMA = "fidetype.benchmark.outputs/0.1"
PR_INFO_SCHEMA = "fidetype.benchmark.pr/0.1"
SUBMISSIONS_DIR = "benchmark/submissions"
SCORE_LABEL = "benchmark: score"
COMMENT_MARKER = "<!-- fidetype-benchmark-score -->"
#: Layout of the private truth store: one truth file per track (``truth`` command output).
TRUTH_STORE_PATH = "v0.2/{track}/truth.jsonl"
USER_AGENT = "fidetype-benchmark-ci"

#: Files of a submission folder in git, with their size limit in bytes. Nothing else is allowed.
PR_FILES = {"submission.json": 64 * 1024, "outputs.json": 16 * 1024, "training_data.json": 1024 * 1024,
            "README.md": 64 * 1024}
REQUIRED_PR_FILES = ("submission.json", "outputs.json")
#: Output files that ``outputs.json`` may name. A ``.jsonl`` file and the ``.zip`` of the same part exclude each other.
OUTPUT_PARTS = {"real": ("units.jsonl", "streams.zip"),
                "shuffled": ("controls/shuffled.jsonl", "controls/shuffled.zip"),
                "zeros": ("controls/zeros.jsonl", "controls/zeros.zip")}
OUTPUT_FILES = tuple(n for pair in OUTPUT_PARTS.values() for n in pair)
MAX_OUTPUT_BYTES = 64 * 1024 * 1024
MAX_TOTAL_BYTES = 256 * 1024 * 1024
MAX_ZIP_MEMBERS = 50_000
MAX_ZIP_MEMBER_BYTES = 4 * 1024 * 1024
MAX_TRUTH_BYTES = 200 * 1024 * 1024
#: The leak check looks for truth texts of at least this length (shorter texts match too much by chance).
MIN_LEAK_CHARS = 12

ENTRY_RE = re.compile(r"^[a-z0-9][a-z0-9.-]{0,47}(__[a-z0-9][a-z0-9.-]{0,47})?$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
MEMBER_RE = re.compile(r"^[0-9a-f]{16}(#\d{1,6})?\.jsonl$")


class PRError(SubmissionError):
    """The pull request or its files break a rule. The message is safe to publish (it holds no truth)."""


# ---------------------------------------------------------------------------
# Folder and file rules
# ---------------------------------------------------------------------------


def check_entry(track: str, entry: str) -> None:
    if track not in TR.TRACKS:
        raise PRError(f"unknown track {track!r}; tracks: {', '.join(sorted(TR.TRACKS))}")
    if not ENTRY_RE.match(entry):
        raise PRError(f"entry folder name {entry!r} must match {ENTRY_RE.pattern} (for example 'my-decoder__my-policy')")


def check_changed_files(changes: Iterable[tuple[str, str]]) -> tuple[str, str]:
    """Check the files a pull request changes: ``(status, path)`` pairs. Returns ``(track, entry)``.

    Every path must be an allowed file of one folder ``benchmark/submissions/<track>/<entry>/``, and every
    status must be an addition or a change. A pull request that also changes code, or two entries, is refused.
    """
    folders: set[tuple[str, str]] = set()
    bad: list[str] = []
    n = 0
    for status, path in changes:
        n += 1
        st = status.strip().lower()[:1]
        parts = path.split("/")
        ok = (len(parts) == 5 and "/".join(parts[:2]) == SUBMISSIONS_DIR and parts[4] in PR_FILES
              and st in ("a", "m"))
        if not ok:
            bad.append(f"{status} {path}")
            continue
        folders.add((parts[2], parts[3]))
    if bad:
        raise PRError(f"a submission pull request may only add or change {', '.join(sorted(PR_FILES))} in one "
                      f"folder {SUBMISSIONS_DIR}/<track>/<entry>/; not allowed: {bad[:5]}")
    if n == 0 or not folders:
        raise PRError("the pull request changes no submission file")
    if len(folders) != 1:
        raise PRError(f"one entry per pull request; this one changes {len(folders)} entry folders")
    track, entry = folders.pop()
    check_entry(track, entry)
    return track, entry


def parse_name_status(text: str) -> list[tuple[str, str]]:
    """Parse ``git diff --name-status --no-renames`` output."""
    out = []
    for line in text.splitlines():
        if line.strip():
            st, _, path = line.partition("\t")
            out.append((st, path.strip()))
    return out


def _check_pr_file(name: str, data: bytes) -> None:
    if len(data) > PR_FILES[name]:
        raise PRError(f"{name} is {len(data)} bytes; the limit is {PR_FILES[name]}")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise PRError(f"{name} is not UTF-8 text") from None
    if name.endswith(".json"):
        try:
            json.loads(text)
        except json.JSONDecodeError as e:
            raise PRError(f"{name} is not valid JSON (line {e.lineno})") from None


def _check_url(url: Any) -> str:
    if not isinstance(url, str) or len(url) > 2048:
        raise PRError("every output needs a 'url' string (at most 2048 characters)")
    u = urllib.parse.urlsplit(url)
    host = (u.hostname or "").lower()
    if u.scheme != "https" or not host or "@" in u.netloc or u.port not in (None, 443):
        raise PRError(f"output URL {url!r} must be a plain https:// URL (no user name, no other port)")
    if host == "localhost" or host.endswith(".local") or re.match(r"^[0-9.]+$", host) or ":" in host:
        raise PRError(f"output URL {url!r} must use a public host name, not an address")
    return url


def parse_pointer(data: bytes | str | dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Validate ``outputs.json``. Returns ``{output file name: {"url", "sha256", "bytes"}}``."""
    d = json.loads(data) if isinstance(data, (bytes, str)) else data
    if not isinstance(d, dict) or d.get("schema") != POINTER_SCHEMA:
        raise PRError(f"outputs.json must have \"schema\": \"{POINTER_SCHEMA}\"")
    extra = [k for k in d if k not in ("schema", "files", "notes")]
    if extra:
        raise PRError(f"outputs.json: keys {extra} are not allowed (allowed: schema, files, notes)")
    files = d.get("files")
    if not isinstance(files, dict) or not files:
        raise PRError("outputs.json: 'files' must be a non-empty object")
    unknown = [k for k in files if k not in OUTPUT_FILES]
    if unknown:
        raise PRError(f"outputs.json: unknown output file(s) {unknown}; allowed: {list(OUTPUT_FILES)}")
    for part, (jl, zp) in OUTPUT_PARTS.items():
        if jl in files and zp in files:
            raise PRError(f"outputs.json: give {jl} or {zp}, not both")
    if not any(n in files for n in OUTPUT_PARTS["real"]):
        raise PRError("outputs.json must name units.jsonl or streams.zip")
    out: dict[str, dict[str, Any]] = {}
    total = 0
    for name, f in files.items():
        if not isinstance(f, dict) or set(f) - {"url", "sha256", "bytes"}:
            raise PRError(f"outputs.json: {name} must be {{\"url\", \"sha256\", \"bytes\"}}")
        sha, size = f.get("sha256"), f.get("bytes")
        if not isinstance(sha, str) or not SHA_RE.match(sha):
            raise PRError(f"outputs.json: {name} needs 'sha256' as 64 lower-case hex characters")
        if not isinstance(size, int) or isinstance(size, bool) or not 0 < size <= MAX_OUTPUT_BYTES:
            raise PRError(f"outputs.json: {name} needs 'bytes' between 1 and {MAX_OUTPUT_BYTES}")
        total += size
        out[name] = {"url": _check_url(f.get("url")), "sha256": sha, "bytes": size}
    if total > MAX_TOTAL_BYTES:
        raise PRError(f"the outputs are {total} bytes together; the limit is {MAX_TOTAL_BYTES}")
    return out


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def verify_output(path: Path, spec: dict[str, Any], name: str) -> None:
    if not path.is_file() or path.is_symlink():
        raise PRError(f"output {name} is missing")
    size = path.stat().st_size
    if size != spec["bytes"]:
        raise PRError(f"output {name} has {size} bytes; outputs.json says {spec['bytes']}")
    if sha256_file(path) != spec["sha256"]:
        raise PRError(f"output {name}: the SHA-256 is not the one in outputs.json")


# ---------------------------------------------------------------------------
# Download (validation job only: it holds no secret)
# ---------------------------------------------------------------------------


class _HttpsOnlyRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001
        _check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _default_opener() -> Callable[[str], Any]:
    op = urllib.request.build_opener(_HttpsOnlyRedirect)

    def open_url(url: str) -> Any:
        return op.open(urllib.request.Request(url, headers={"User-Agent": USER_AGENT}), timeout=120)

    return open_url


def download_outputs(pointer: dict[str, dict[str, Any]], dest: Path,
                     opener: Callable[[str], Any] | None = None) -> None:
    """Download every output to ``dest/<name>``, with the size limit, and check its SHA-256."""
    opener = opener or _default_opener()
    for name, spec in pointer.items():
        p = dest / name
        p.parent.mkdir(parents=True, exist_ok=True)
        got = 0
        try:
            with opener(spec["url"]) as r, open(p, "wb") as f:
                while True:
                    b = r.read(1 << 20)
                    if not b:
                        break
                    got += len(b)
                    if got > spec["bytes"]:
                        raise PRError(f"output {name} is larger than the {spec['bytes']} bytes in outputs.json")
                    f.write(b)
        except PRError:
            raise
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise PRError(f"cannot download output {name}: {type(e).__name__}") from None
        verify_output(p, spec, name)


# ---------------------------------------------------------------------------
# Assemble a scorer folder from the checked files (data only, no code is run)
# ---------------------------------------------------------------------------


def safe_extract_streams(zip_path: Path, dest: Path) -> int:
    """Extract a zip of NTS stream files. Only flat ``<unit key>.jsonl`` members; size and count limits."""
    try:
        zf = zipfile.ZipFile(zip_path)
    except zipfile.BadZipFile:
        raise PRError(f"{zip_path.name} is not a valid zip file") from None
    with zf:
        infos = zf.infolist()
        if len(infos) > MAX_ZIP_MEMBERS:
            raise PRError(f"{zip_path.name} has {len(infos)} members; the limit is {MAX_ZIP_MEMBERS}")
        names: set[str] = set()
        total = 0
        for i in infos:
            mode = (i.external_attr >> 16) & 0o170000
            if i.is_dir() or not MEMBER_RE.match(i.filename) or mode not in (0, 0o100000):
                raise PRError(f"{zip_path.name}: member {i.filename[:80]!r} is not allowed (only flat "
                              "'<unit key>.jsonl' files)")
            if i.filename in names:
                raise PRError(f"{zip_path.name}: member {i.filename} is in the zip twice")
            names.add(i.filename)
            total += i.file_size
            if i.file_size > MAX_ZIP_MEMBER_BYTES or total > MAX_TOTAL_BYTES:
                raise PRError(f"{zip_path.name}: the members are too large (limits {MAX_ZIP_MEMBER_BYTES} per "
                              f"member, {MAX_TOTAL_BYTES} in total)")
        dest.mkdir(parents=True, exist_ok=False)
        for i in infos:
            with zf.open(i) as src, open(dest / i.filename, "wb") as out:
                b = src.read(MAX_ZIP_MEMBER_BYTES + 1)
                if len(b) > MAX_ZIP_MEMBER_BYTES:
                    raise PRError(f"{zip_path.name}: member {i.filename} is larger than its header says")
                out.write(b)
    return len(infos)


def assemble(entry: str, pr_files: dict[str, bytes], pointer: dict[str, dict[str, Any]], outputs_dir: Path,
             work: Path) -> Path:
    """Build the scorer folder ``work/<entry>`` from the checked pull request files and outputs."""
    folder = work / entry
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    for name in ("submission.json", "training_data.json"):
        if name in pr_files:
            (folder / name).write_bytes(pr_files[name])
    for name, spec in pointer.items():
        src = outputs_dir / name
        verify_output(src, spec, name)
        if name.endswith(".jsonl"):
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, folder / name)
        else:
            sub = folder / ("streams" if name == "streams.zip" else name[: -len(".zip")])
            sub.parent.mkdir(parents=True, exist_ok=True)
            safe_extract_streams(src, sub)
    return folder


def build_submission(track: str, entry: str, pr_files: dict[str, bytes], outputs_dir: Path, work: Path, *,
                     split: dict[str, Any] | None = None) -> tuple[Path, dict[str, Any]]:
    """Check the pull request files, assemble the folder, run the format check. Returns ``(folder, report)``."""
    check_entry(track, entry)
    for name in REQUIRED_PR_FILES:
        if name not in pr_files:
            raise PRError(f"{name} is missing in {SUBMISSIONS_DIR}/{track}/{entry}/")
    for name, data in pr_files.items():
        if name not in PR_FILES:
            raise PRError(f"{name} is not an allowed file of a submission folder")
        _check_pr_file(name, data)
    man = json.loads(pr_files["submission.json"])
    tf = (man.get("training_data") or {}).get("file") if isinstance(man.get("training_data"), dict) else None
    if tf is not None and tf != "training_data.json":
        raise PRError("submission.json training_data.file must be \"training_data.json\" in a pull request")
    if tf is not None and "training_data.json" not in pr_files:
        raise PRError("submission.json names training_data.json, but the file is missing")
    pointer = parse_pointer(pr_files["outputs.json"])
    folder = assemble(entry, pr_files, pointer, outputs_dir, work)
    try:
        rep = SC.check_submission(track, folder, split)
    except (SubmissionError, ValueError, KeyError, TypeError) as e:
        raise PRError(f"format check failed: {e}") from None
    rep["entry"] = entry
    rep["outputs"] = pointer
    return folder, rep


def read_folder_files(folder: Path) -> dict[str, bytes]:
    """The allowed files of a submission folder on disk (no symlinks, no other files)."""
    if not folder.is_dir() or folder.is_symlink():
        raise PRError(f"{folder} is not a folder")
    out: dict[str, bytes] = {}
    for p in sorted(folder.iterdir()):
        if p.name not in PR_FILES or p.is_symlink() or not p.is_file():
            raise PRError(f"{p.name} is not allowed in a submission folder (allowed: {', '.join(sorted(PR_FILES))})")
        if p.stat().st_size > PR_FILES[p.name]:
            raise PRError(f"{p.name} is larger than {PR_FILES[p.name]} bytes")
        out[p.name] = p.read_bytes()
    return out


# ---------------------------------------------------------------------------
# Validation job: prepare the artifact
# ---------------------------------------------------------------------------


def prepare(repo_root: Path, changes: list[tuple[str, str]], out: Path, *, pr: int, head_sha: str,
            opener: Callable[[str], Any] | None = None, outputs_dir: Path | None = None,
            split: dict[str, Any] | None = None) -> dict[str, Any]:
    """Check one pull request in its checkout and write the artifact folder ``out``.

    ``out/pr.json`` (number, head commit, track, entry), ``out/outputs/<name>`` (the downloaded outputs) and
    ``out/check.json`` (the format check). The scoring job checks all of it again.
    """
    track, entry = check_changed_files(changes)
    folder = repo_root / SUBMISSIONS_DIR / track / entry
    files = read_folder_files(folder)
    for name in REQUIRED_PR_FILES:
        if name not in files:
            raise PRError(f"{name} is missing in {SUBMISSIONS_DIR}/{track}/{entry}/")
    _check_pr_file("outputs.json", files["outputs.json"])
    pointer = parse_pointer(files["outputs.json"])
    out.mkdir(parents=True, exist_ok=True)
    odir = out / "outputs"
    if outputs_dir is None:
        download_outputs(pointer, odir, opener)
    else:
        for name, spec in pointer.items():
            (odir / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(outputs_dir / name, odir / name)
            verify_output(odir / name, spec, name)
    with tempfile.TemporaryDirectory() as tmp:
        _, rep = build_submission(track, entry, files, odir, Path(tmp), split=split)
    info = {"schema": PR_INFO_SCHEMA, "pr": int(pr), "head_sha": head_sha, "track": track, "entry": entry,
            "research_only": TR.get_track(track).research_only}
    (out / "pr.json").write_text(json.dumps(info, indent=1) + "\n", encoding="utf-8")
    (out / "check.json").write_text(json.dumps(_jsonable(rep), indent=1) + "\n", encoding="utf-8")
    return {**info, "check": rep}


# ---------------------------------------------------------------------------
# Scoring job: gate (GitHub API, default-branch code only)
# ---------------------------------------------------------------------------


class GitHub:
    """A minimal read client for the GitHub REST API (urllib; token from the environment)."""

    def __init__(self, token: str | None, api: str = "https://api.github.com",
                 opener: Callable[[urllib.request.Request], Any] | None = None) -> None:
        self.token, self.api = token, api.rstrip("/")
        self._open = opener or (lambda req: urllib.request.urlopen(req, timeout=60))

    def _get(self, path: str, accept: str = "application/vnd.github+json", limit: int = 8 * 1024 * 1024) -> bytes:
        h = {"Accept": accept, "User-Agent": USER_AGENT, "X-GitHub-Api-Version": "2022-11-28"}
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        with self._open(urllib.request.Request(self.api + path, headers=h)) as r:
            b = r.read(limit + 1)
        if len(b) > limit:
            raise PRError("a GitHub API answer is larger than the limit")
        return b

    def pull(self, repo: str, n: int) -> dict[str, Any]:
        return json.loads(self._get(f"/repos/{repo}/pulls/{n}"))

    def pull_files(self, repo: str, n: int) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for page in range(1, 31):
            got = json.loads(self._get(f"/repos/{repo}/pulls/{n}/files?per_page=100&page={page}"))
            out.extend(got)
            if len(got) < 100:
                break
        return out

    def file(self, repo: str, path: str, ref: str, limit: int) -> bytes | None:
        """A file at a commit, or None if it does not exist. Symlinks and folders are refused."""
        q = urllib.parse.quote(path)
        try:
            d = json.loads(self._get(f"/repos/{repo}/contents/{q}?ref={ref}", limit=4 * limit + 4096))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            raise
        if not isinstance(d, dict) or d.get("type") != "file" or d.get("encoding") != "base64":
            raise PRError(f"{path} is not a plain file")
        b = base64.b64decode(d.get("content", ""))
        if len(b) > limit:
            raise PRError(f"{Path(path).name} is larger than {limit} bytes")
        return b


@dataclass
class GateResult:
    go: bool
    reason: str
    pr: int | None = None
    track: str | None = None
    entry: str | None = None
    folder: Path | None = None
    #: True if the reason goes to the pull request as a comment (only for a labelled, verified pull request).
    comment: bool = False


def gate(artifact: Path, work: Path, gh: GitHub, *, repo: str, run_head_sha: str, label: str = SCORE_LABEL,
         split: dict[str, Any] | None = None) -> GateResult:
    """Decide if the scoring job may score. Every artifact value is untrusted and checked against GitHub."""
    try:
        raw = (artifact / "pr.json").read_bytes()
        if len(raw) > 4096:
            raise ValueError
        info = json.loads(raw)
        n = info["pr"]
        if not isinstance(n, int) or isinstance(n, bool) or n <= 0:
            raise ValueError
    except (OSError, ValueError, KeyError, TypeError):
        return GateResult(False, "the validation artifact has no valid pull request number")
    try:
        pr = gh.pull(repo, n)
    except (urllib.error.URLError, OSError, ValueError) as e:
        return GateResult(False, f"cannot read pull request #{n}: {type(e).__name__}", n)
    head = pr.get("head") or {}
    if head.get("sha") != run_head_sha:
        return GateResult(False, f"pull request #{n} has a newer head than the validated commit; wait for its run", n)
    if pr.get("state") != "open":
        return GateResult(False, f"pull request #{n} is not open", n)
    labels = {(lb or {}).get("name") for lb in pr.get("labels") or []}
    if label not in labels:
        return GateResult(False, f"pull request #{n} is valid; scoring waits for a maintainer to add the label "
                                 f"'{label}'", n)
    try:
        changes = [(f.get("status", "?"), f.get("filename", "")) for f in gh.pull_files(repo, n)]
        track, entry = check_changed_files(changes)
        head_repo = (head.get("repo") or {}).get("full_name") or repo
        base = f"{SUBMISSIONS_DIR}/{track}/{entry}/"
        files: dict[str, bytes] = {}
        for name, lim in PR_FILES.items():
            b = gh.file(head_repo, base + name, run_head_sha, lim)
            if b is not None:
                files[name] = b
        if TR.get_track(track).research_only:
            return GateResult(False, f"{track} is a research-only track: CI does not score it. A maintainer scores "
                                     "it on a local copy of the data", n, track, entry, comment=True)
        folder, rep = build_submission(track, entry, files, artifact / "outputs", work / "submission", split=split)
        (work / "outputs.json").write_text(json.dumps(rep["outputs"], indent=1) + "\n", encoding="utf-8")
    except PRError as e:
        return GateResult(False, f"refused: {e}", n, comment=True)
    except (urllib.error.URLError, OSError, ValueError) as e:
        return GateResult(False, f"cannot read the pull request files: {type(e).__name__}", n, comment=True)
    return GateResult(True, "checked", n, track, entry, folder, comment=True)


# ---------------------------------------------------------------------------
# Truth store
# ---------------------------------------------------------------------------


def truth_store_path(track: str) -> str:
    return TRUTH_STORE_PATH.format(track=track)


def fetch_truth(track: str, dest: Path, *, repo: str, token: str, ref: str = "main",
                gh: GitHub | None = None) -> Path:
    """Copy the truth file of ``track`` from the private store repository to ``dest``. Prints nothing secret."""
    if track not in TR.TRACKS or TR.get_track(track).research_only:
        raise PRError("no truth store file for this track")
    gh = gh or GitHub(token)
    q = urllib.parse.quote(truth_store_path(track))
    try:
        b = gh._get(f"/repos/{repo}/contents/{q}?ref={urllib.parse.quote(ref)}", accept="application/vnd.github.raw+json",
                    limit=MAX_TRUTH_BYTES)
    except urllib.error.HTTPError as e:
        raise PRError(f"the truth store gave HTTP {e.code} for the truth file of {track}") from None
    except (urllib.error.URLError, OSError) as e:
        raise PRError(f"cannot reach the truth store: {type(e).__name__}") from None
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(b)
    return dest


def local_truth(store: Path, track: str) -> Path:
    p = store / truth_store_path(track)
    if not p.is_file():
        raise PRError(f"the local truth store has no {truth_store_path(track)}")
    return p


# ---------------------------------------------------------------------------
# Score, leak check, comment
# ---------------------------------------------------------------------------


def _jsonable(o: Any) -> Any:
    from fidetype.benchmark.scoring import to_jsonable

    if isinstance(o, Path):
        return str(o)
    if isinstance(o, dict):
        return {k: _jsonable(v) for k, v in to_jsonable(o).items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    return to_jsonable(o)


def leak_findings(blob: str, truth: dict[str, dict[str, Any]], track: str) -> list[str]:
    """Unit keys whose truth text (or a hash of it) appears in ``blob``. Empty means: no leak found."""
    from fidetype.benchmark import overlap as OV
    from fidetype.benchmark.registry import normalize

    low = " ".join(blob.lower().split())
    norm = SC.SCORE_SPECS[track].normalizer
    found = []
    for key, r in truth.items():
        hit = False
        for field in ("text", "payload"):
            t = r.get(field)
            if isinstance(t, str):
                n = " ".join(t.lower().split())
                if len(n) >= MIN_LEAK_CHARS and n in low:
                    hit = True
        t = r.get("text")
        if isinstance(t, str) and t:
            nt = normalize(t, norm)
            if hashlib.sha256(nt.encode("utf-8")).hexdigest()[:12] in low or OV.text_hash(track, t) in low:
                hit = True
        if hit:
            found.append(key)
    return found


def _fence(text: str) -> str:
    return "```text\n" + text.replace("```", "'''") + "\n```"


def render_comment(*, track: str | None, entry: str | None, pr: int | None, head_sha: str | None,
                   card_text: str | None = None, status: str | None = None, reason: str | None = None,
                   run_url: str | None = None) -> str:
    lines = [COMMENT_MARKER, "### Benchmark score", ""]
    if track and entry:
        lines.append(f"Entry `{track}/{entry}`" + (f" at commit `{head_sha[:12]}`" if head_sha else "") + ".")
    if card_text is not None:
        lines += ["", f"Status: **{status}**", "", _fence(card_text), "",
                  "The score card JSON is in the workflow run artifact `benchmark-score-card`. It holds no text. "
                  "A maintainer adds it to `benchmark/results/v0.2/` when the entry is accepted."]
    else:
        lines += ["", "Not scored. " + _fence(reason or "no reason given")]
    if run_url:
        lines += ["", f"Workflow run: {run_url}"]
    return "\n".join(lines) + "\n"


def score_pr(track: str, entry: str, folder: Path, truth_file: Path, out_dir: Path, *, pr: int | None = None,
             head_sha: str | None = None, run_url: str | None = None, B: int = 2000,
             split: dict[str, Any] | None = None, pointer: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    """Score the assembled folder against the truth file. Writes ``card/<track>__<entry>.json``,
    ``card/<track>__<entry>.txt``, ``comment.md`` and ``result.json`` in ``out_dir``.

    Nothing that holds truth text is written. If :func:`leak_findings` finds truth text in the card or the
    comment, the card is not written and the comment gives only a generic message.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    truth: dict[str, dict[str, Any]] = {}
    try:
        truth = SC.read_truth(truth_file, track, split)
        res = SC.score(track, folder, truth, B=B, split=split)
        if pointer is not None:
            pointer = parse_pointer({"schema": POINTER_SCHEMA, "files": pointer})
        else:
            # Older local callers stored the original submission pointer beside the assembled folder.
            local_pointer = folder.parent.parent / "pr" / "outputs.json"
            if local_pointer.is_file():
                pointer = parse_pointer(local_pointer.read_bytes())
        card = _jsonable(res)
        card["sources"] = [entry]
        card["submission"] = {"via": "pull request", "pr": pr, "head_sha": head_sha,
                              **({"outputs": pointer} if pointer else {})}
        text = SC.score_card_text(res)
        status = card["status"]
    except Exception as e:  # noqa: BLE001 - the message is checked for truth text below
        msg = f"the scorer refused the submission: {e}" if isinstance(e, SubmissionError) \
            else f"the scorer failed ({type(e).__name__})"
        if leak_findings(msg, truth, track):
            msg = "the scorer refused the submission (the message is withheld because it may hold truth text)"
        comment = render_comment(track=track, entry=entry, pr=pr, head_sha=head_sha, reason=msg, run_url=run_url)
        (out_dir / "comment.md").write_text(comment, encoding="utf-8")
        r = {"scored": False, "status": "refused", "reason": msg}
        (out_dir / "result.json").write_text(json.dumps(r) + "\n", encoding="utf-8")
        return r
    card_json = json.dumps(card, indent=1, ensure_ascii=False) + "\n"
    comment = render_comment(track=track, entry=entry, pr=pr, head_sha=head_sha, card_text=text, status=status,
                             run_url=run_url)
    leaks = leak_findings(card_json + "\n" + text + "\n" + comment, truth, track)
    if leaks:
        msg = (f"the leak check found truth text of {len(leaks)} unit(s) in the score card; nothing is published. "
               "A maintainer must look at the scorer")
        comment = render_comment(track=track, entry=entry, pr=pr, head_sha=head_sha, reason=msg, run_url=run_url)
        (out_dir / "comment.md").write_text(comment, encoding="utf-8")
        r = {"scored": False, "status": "leak check failed", "reason": msg, "n_leaks": len(leaks)}
        (out_dir / "result.json").write_text(json.dumps(r) + "\n", encoding="utf-8")
        return r
    cdir = out_dir / "card"
    cdir.mkdir(exist_ok=True)
    (cdir / f"{track}__{entry}.json").write_text(card_json, encoding="utf-8")
    (cdir / f"{track}__{entry}.txt").write_text(text + "\n", encoding="utf-8")
    (out_dir / "comment.md").write_text(comment, encoding="utf-8")
    r = {"scored": True, "status": status, "card": f"{track}__{entry}.json"}
    (out_dir / "result.json").write_text(json.dumps(r) + "\n", encoding="utf-8")
    return r


# ---------------------------------------------------------------------------
# Local test mode and self-test
# ---------------------------------------------------------------------------


def run_local(folder: Path, truth_store: Path, out_dir: Path, *, outputs_dir: Path | None = None,
              split: dict[str, Any] | None = None, B: int = 2000,
              opener: Callable[[str], Any] | None = None) -> dict[str, Any]:
    """The CI checks and the scorer on your disk: ``folder`` is ``.../<track>/<entry>``, the truth store a folder
    with the layout of the private store. ``outputs_dir`` holds the output files (else they are downloaded)."""
    folder = folder.resolve()
    track, entry = folder.parent.name, folder.name
    files = read_folder_files(folder)
    pointer = parse_pointer(files.get("outputs.json", b"{}"))
    work = out_dir / "work"
    odir = work / "outputs"
    if outputs_dir is None:
        download_outputs(pointer, odir, opener)
    else:
        odir = outputs_dir
    pdir = work / "pr"
    pdir.mkdir(parents=True, exist_ok=True)
    for name, b in files.items():
        (pdir / name).write_bytes(b)
    sub, rep = build_submission(track, entry, files, odir, work / "submission", split=split)
    if TR.get_track(track).research_only:
        raise PRError(f"{track} is research-only: CI does not score it (score it with `python -m fidetype.benchmark "
                      "score`)")
    return score_pr(track, entry, sub, local_truth(truth_store, track), out_dir, split=split, B=B,
                    pointer=rep["outputs"])


#: Synthetic text of the self-test: clearly fake, never a dataset sentence.
_FAKE_TEXT = "hello world"


def _fake_kt_data(root: Path, n_runs: int = 10) -> Path:
    """A synthetic KT-sEMG folder (same layout as the scorer tests): fake key logs, no signal."""
    root.mkdir(parents=True)
    for r in range(1, n_runs + 1):
        t0 = 1_600_000_000.0 + r * 10_000
        (root / f"run{r}_ts.txt").write_text(f"2020-09-{r:02d} 10:00:00.000", encoding="ascii")
        lines, t = [], t0 + 5
        for burst in range(3):
            for ch in _FAKE_TEXT[: 6 + burst]:
                lines.append(f"{ch} {t:.6f}")
                t += 0.3
            t += 5.0
        (root / f"run{r}_keys.txt").write_bytes(("\n".join(lines) + "\n").encode("latin-1"))
        (root / f"run{r}.csv").write_text("Time\tc1\n0\t1\n", encoding="ascii")
    return root


def make_fake_case(root: Path, *, streams: bool = False) -> dict[str, Any]:
    """A fake dataset, its split, a fake truth store and a sample submission (folder + outputs) under ``root``."""
    track = "kt-semg"
    data = _fake_kt_data(root / "fake-data")
    split = TR.make_split(track, TR.local_units(track, data))
    rows = SC.build_truth(track, data, split=split)
    store = root / "truth-store"
    SC.write_truth(store / truth_store_path(track), track, rows)
    odir = root / "outputs"
    odir.mkdir()
    real, null = [], []
    for k, r in enumerate(rows):
        ok = k % 2 == 0
        hyp = r["text"] if ok else " ".join(["KeyX"] * len(r["text"].split()))
        real.append(SC.unit_row(r["unit"], [hyp, r["text"]], [-0.1, -2.0], action="commit" if ok else "offer",
                                latency_s=0.2))
        null.append(SC.unit_row(r["unit"], ["KeyQ KeyQ"], [-9.0], action="abstain"))
    if streams:
        zp = odir / "streams.zip"
        with zipfile.ZipFile(zp, "w") as zf:
            for row in real:
                zf.writestr(f"{row['unit']}.jsonl", _stream_text(row))
        names = {"streams.zip": zp}
    else:
        SC.write_units(odir / "units.jsonl", real, track=track)
        names = {"units.jsonl": odir / "units.jsonl"}
    SC.write_units(odir / "controls" / "shuffled.jsonl", null, track=track, kind="shuffled")
    SC.write_units(odir / "controls" / "zeros.jsonl", null, track=track, kind="zeros")
    names.update({"controls/shuffled.jsonl": odir / "controls" / "shuffled.jsonl",
                  "controls/zeros.jsonl": odir / "controls" / "zeros.jsonl"})
    pointer = {"schema": POINTER_SCHEMA, "files": {
        n: {"url": f"https://example.org/fake/{n}", "sha256": sha256_file(p), "bytes": p.stat().st_size}
        for n, p in names.items()}}
    entry = "selftest__half"
    folder = root / "repo" / SUBMISSIONS_DIR / track / entry
    folder.mkdir(parents=True)
    man = SC.manifest_dict(track, decoder={"name": "selftest", "weights_licence": "MIT"}, policy={"name": "half"},
                           regime="cross-session", controls={"shuffled": "fake", "zeros": "fake"})
    (folder / "submission.json").write_text(json.dumps(man, indent=1) + "\n", encoding="utf-8")
    (folder / "outputs.json").write_text(json.dumps(pointer, indent=1) + "\n", encoding="utf-8")
    return {"track": track, "entry": entry, "folder": folder, "repo": root / "repo", "store": store,
            "outputs": odir, "split": split, "rows": rows, "pointer": pointer}


def _stream_text(row: dict[str, Any]) -> str:
    """A minimal NTS stream for one unit row (written with the v0.1 trial writer)."""
    import numpy as np

    from fidetype.adapters import kt_semg as K
    from fidetype.benchmark.submission import write_trial

    texts = [x["text"] for x in row["nbest"]]
    codes = texts[0].split()
    lp = np.full((len(codes), len(K.KEY_VOCAB)), -5.0)
    for i, c in enumerate(codes):
        lp[i, K.KEY_VOCAB.index(c)] = 0.0
    st = K.keypress_stream(lp, np.arange(len(codes)) * 0.3)
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "s.jsonl"
        write_trial(p, st, texts, [x.get("score", 0.0) for x in row["nbest"]], action=row.get("action", "commit"))
        return p.read_text(encoding="utf-8")


def selftest(root: Path | None = None, *, B: int = 200) -> dict[str, Any]:
    """End to end on fake data: prepare (validation job), gate-like re-check, score with the fake truth store."""
    tmp = None
    if root is None:
        tmp = tempfile.TemporaryDirectory()
        root = Path(tmp.name)
    try:
        case = make_fake_case(root)
        track, entry = case["track"], case["entry"]
        changes = [("A", f"{SUBMISSIONS_DIR}/{track}/{entry}/submission.json"),
                   ("A", f"{SUBMISSIONS_DIR}/{track}/{entry}/outputs.json")]
        art = root / "artifact"
        prepare(case["repo"], changes, art, pr=1, head_sha="0" * 40, outputs_dir=case["outputs"], split=case["split"])
        res = run_local(case["folder"], case["store"], root / "out", outputs_dir=art / "outputs", split=case["split"],
                        B=B)
        comment = (root / "out" / "comment.md").read_text(encoding="utf-8")
        truth = {r["unit"]: r for r in case["rows"]}
        res["leaks_in_comment"] = len(leak_findings(comment, truth, track))
        return res
    finally:
        if tmp is not None:
            tmp.cleanup()


# ---------------------------------------------------------------------------
# Command line (used by the two workflows)
# ---------------------------------------------------------------------------


def _set_output(**kw: Any) -> None:
    p = os.environ.get("GITHUB_OUTPUT")
    if p:
        with open(p, "a", encoding="utf-8") as f:
            for k, v in kw.items():
                f.write(f"{k}={'' if v is None else v}\n")


def _summary(text: str) -> None:
    p = os.environ.get("GITHUB_STEP_SUMMARY")
    if p:
        with open(p, "a", encoding="utf-8") as f:
            f.write(text + "\n")


def _load_split(path: str | None) -> dict[str, Any] | None:
    return json.loads(Path(path).read_text(encoding="utf-8")) if path else None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m fidetype.benchmark.pr", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare", help="validation job: check the PR folder, download outputs, write the artifact")
    p.add_argument("--changed", required=True, help="file with `git diff --name-status --no-renames` output")
    p.add_argument("--out", required=True)
    p.add_argument("--pr", type=int, required=True)
    p.add_argument("--head-sha", required=True)
    p.add_argument("--repo-root", default=".")
    p = sub.add_parser("gate", help="scoring job: check the PR again against GitHub, assemble the folder")
    p.add_argument("--artifact", required=True)
    p.add_argument("--work", required=True)
    p.add_argument("--repo", required=True)
    p.add_argument("--run-head-sha", required=True)
    p = sub.add_parser("fetch-truth", help="scoring job: copy one truth file from the private store "
                                           "(env FIDETYPE_TRUTH_TOKEN, FIDETYPE_TRUTH_REPO)")
    p.add_argument("--track", required=True)
    p.add_argument("--out", required=True)
    p = sub.add_parser("score", help="scoring job: score the assembled folder, write card + comment")
    for a in ("--track", "--entry", "--folder", "--truth", "--out-dir"):
        p.add_argument(a, required=True)
    p.add_argument("--pr", type=int)
    p.add_argument("--head-sha")
    p.add_argument("--run-url")
    p.add_argument("--pointer", help="the checked outputs pointer (written by gate)")
    p.add_argument("--B", type=int, default=2000)
    p = sub.add_parser("local", help="local test mode: the CI checks and the scorer on your disk")
    p.add_argument("folder", help="benchmark/submissions/<track>/<entry>")
    p.add_argument("--truth-store", required=True, help="folder with the layout of the private store")
    p.add_argument("--outputs-dir", help="local output files (else they are downloaded from outputs.json)")
    p.add_argument("--split", help="split file to use instead of the committed one (tests)")
    p.add_argument("--out-dir", default="pr-score")
    p.add_argument("--B", type=int, default=2000)
    p = sub.add_parser("selftest", help="end to end on a fake dataset and a fake truth store")
    p.add_argument("--B", type=int, default=200)
    a = ap.parse_args(argv)

    if a.cmd == "prepare":
        try:
            changes = parse_name_status(Path(a.changed).read_text(encoding="utf-8"))
            r = prepare(Path(a.repo_root), changes, Path(a.out), pr=a.pr, head_sha=a.head_sha)
        except PRError as e:
            print(f"::error::submission refused: {e}")
            _summary(f"Submission refused: {e}")
            return 2
        c = r["check"]
        msg = (f"Submission {r['track']}/{r['entry']} is valid ({c['format']}, {c['n_rows']} rows, controls "
               f"complete: {c['controls_complete']}). Scoring needs a maintainer label '{SCORE_LABEL}'.")
        print(msg)
        _summary(msg)
        return 0
    if a.cmd == "gate":
        g = gate(Path(a.artifact), Path(a.work), GitHub(os.environ.get("GH_TOKEN")), repo=a.repo,
                 run_head_sha=a.run_head_sha)
        print(("go: " if g.go else "no go: ") + g.reason)
        _summary(("Scoring: " if g.go else "Not scored: ") + g.reason)
        _set_output(go=str(g.go).lower(), pr=g.pr, track=g.track, entry=g.entry,
                    folder=g.folder, comment=str(g.comment).lower())
        if not g.go and g.comment:
            out = Path(a.work) / "out"
            out.mkdir(parents=True, exist_ok=True)
            (out / "comment.md").write_text(render_comment(track=g.track, entry=g.entry, pr=g.pr,
                                                           head_sha=a.run_head_sha, reason=g.reason,
                                                           run_url=_run_url()), encoding="utf-8")
        return 0
    if a.cmd == "fetch-truth":
        tok, repo = os.environ.get("FIDETYPE_TRUTH_TOKEN", ""), os.environ.get("FIDETYPE_TRUTH_REPO", "")
        if not tok or not repo:
            print("::notice::the truth store is not set up (no FIDETYPE_TRUTH_TOKEN or FIDETYPE_TRUTH_REPO secret)")
            return 3
        try:
            fetch_truth(a.track, Path(a.out), repo=repo, token=tok)
        except PRError as e:
            print(f"::error::{e}")
            return 2
        print(f"truth file of {a.track} fetched")
        return 0
    if a.cmd == "score":
        r = score_pr(a.track, a.entry, Path(a.folder), Path(a.truth), Path(a.out_dir), pr=a.pr, head_sha=a.head_sha,
                     run_url=a.run_url, B=a.B,
                     pointer=json.loads(Path(a.pointer).read_text(encoding="utf-8")) if a.pointer else None)
        print(f"result: {r['status']}" + ("" if r["scored"] else f" ({r['reason']})"))
        _summary(f"Score: {r['status']}")
        _set_output(scored=str(r["scored"]).lower())
        return 0 if r["status"] != "leak check failed" else 3
    if a.cmd == "local":
        try:
            r = run_local(Path(a.folder), Path(a.truth_store), Path(a.out_dir),
                          outputs_dir=Path(a.outputs_dir) if a.outputs_dir else None, split=_load_split(a.split), B=a.B)
        except PRError as e:
            print(f"refused: {e}")
            return 2
        print(f"result: {r['status']}" + ("" if r["scored"] else f" ({r['reason']})"))
        print(f"comment: {Path(a.out_dir) / 'comment.md'}")
        return 0 if r["scored"] else 2
    if a.cmd == "selftest":
        r = selftest(B=a.B)
        ok = r["scored"] and r["leaks_in_comment"] == 0
        print(f"selftest: {'ok' if ok else 'FAILED'} ({r['status']})")
        return 0 if ok else 1
    return 2  # pragma: no cover


def _run_url() -> str | None:
    s, r, i = (os.environ.get(k) for k in ("GITHUB_SERVER_URL", "GITHUB_REPOSITORY", "GITHUB_RUN_ID"))
    return f"{s}/{r}/actions/runs/{i}" if s and r and i else None


if __name__ == "__main__":
    sys.exit(main())
