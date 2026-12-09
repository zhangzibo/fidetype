"""Benchmark submission by pull request (fidetype.benchmark.pr), on a fake dataset and a fake truth store only."""

from __future__ import annotations

import dataclasses
import io
import json
import subprocess
import zipfile
from pathlib import Path

import pytest

from fidetype.benchmark import pr as PR
from fidetype.benchmark import scorecard as SC

ROOT = Path(__file__).resolve().parents[1]
SHA = "a" * 40


@pytest.fixture()
def case(tmp_path):
    return PR.make_fake_case(tmp_path / "case")


def _changes(c, names=("submission.json", "outputs.json"), status="A"):
    return [(status, f"{PR.SUBMISSIONS_DIR}/{c['track']}/{c['entry']}/{n}") for n in names]


class FakeGitHub(PR.GitHub):
    """Answers like the GitHub API for one pull request whose head holds the case folder."""

    def __init__(self, c, *, labels=(PR.SCORE_LABEL,), head=SHA, state="open", extra_files=()):
        super().__init__(None)
        self.c, self.labels, self.head, self.state, self.extra = c, labels, head, state, list(extra_files)

    def pull(self, repo, n):
        return {"state": self.state, "head": {"sha": self.head, "repo": {"full_name": "someone/fork"}},
                "labels": [{"name": x} for x in self.labels]}

    def pull_files(self, repo, n):
        return [{"status": "added", "filename": p} for _, p in _changes(self.c)] + \
               [{"status": "added", "filename": p} for p in self.extra]

    def file(self, repo, path, ref, limit):
        assert ref == self.head and repo == "someone/fork"
        p = self.c["repo"] / path
        return p.read_bytes() if p.is_file() else None


def _artifact(c, tmp_path, pr=7):
    art = tmp_path / "artifact"
    PR.prepare(c["repo"], _changes(c), art, pr=pr, head_sha=SHA, outputs_dir=c["outputs"], split=c["split"])
    return art


# ---------------------------------------------------------------------------


def test_selftest_end_to_end(tmp_path):
    r = PR.selftest(tmp_path / "st", B=100)
    assert r["scored"] and r["status"] == "scored" and r["leaks_in_comment"] == 0
    card = json.loads((tmp_path / "st" / "out" / "card" / "kt-semg__selftest__half.json").read_text(encoding="utf-8"))
    assert card["schema"] == SC.RESULT_SCHEMA_V02 and card["submission"]["via"] == "pull request"
    assert set(card["submission"]["outputs"]) == {"units.jsonl", "controls/shuffled.jsonl", "controls/zeros.jsonl"}
    assert card["sources"] == ["selftest__half"]
    assert PR.COMMENT_MARKER in (tmp_path / "st" / "out" / "comment.md").read_text(encoding="utf-8")


def test_selftest_cli():
    assert PR.main(["selftest", "--B", "50"]) == 0


def test_streams_zip_submission(tmp_path):
    c = PR.make_fake_case(tmp_path / "c", streams=True)
    r = PR.run_local(c["folder"], c["store"], tmp_path / "out", outputs_dir=c["outputs"], split=c["split"], B=50)
    assert r["scored"]
    card = json.loads((tmp_path / "out" / "card" / "kt-semg__selftest__half.json").read_text(encoding="utf-8"))
    assert card["check"]["format"] == "nts-streams" and card["conformance"]["n_files"] == len(c["rows"])


def test_changed_file_rules(case):
    assert PR.check_changed_files(_changes(case)) == ("kt-semg", "selftest__half")
    assert PR.check_changed_files(_changes(case, ("outputs.json",), "M")) == ("kt-semg", "selftest__half")
    bad = [
        _changes(case) + [("M", "src/fidetype/benchmark/scorecard.py")],                 # code change
        _changes(case) + [("A", f"{PR.SUBMISSIONS_DIR}/kt-semg/other/submission.json")],  # two entries
        _changes(case, ("submission.json",), "D"),                                       # deletion
        _changes(case, ("units.jsonl",)),                                                # decoded text in git
        _changes(case, ("run.py",)),                                                     # code in the folder
        [("A", f"{PR.SUBMISSIONS_DIR}/no-such-track/x/submission.json")],
        [("A", f"{PR.SUBMISSIONS_DIR}/kt-semg/Bad Name/submission.json")],
        [("A", f"{PR.SUBMISSIONS_DIR}/kt-semg/a/b/submission.json")],
        [],
    ]
    for ch in bad:
        with pytest.raises(PR.PRError):
            PR.check_changed_files(ch)
    assert PR.parse_name_status("A\tx/y\nM\tz\n") == [("A", "x/y"), ("M", "z")]


def _ptr(**files):
    base = {"url": "https://example.org/u.jsonl", "sha256": "0" * 64, "bytes": 10}
    return {"schema": PR.POINTER_SCHEMA, "files": {k: {**base, **v} for k, v in files.items()}}


def test_pointer_rules():
    ok = PR.parse_pointer(json.dumps(_ptr(**{"units.jsonl": {}})))
    assert ok["units.jsonl"]["bytes"] == 10
    bad = [
        _ptr(**{"units.jsonl": {"url": "http://example.org/u"}}),
        _ptr(**{"units.jsonl": {"url": "https://user:pw@example.org/u"}}),
        _ptr(**{"units.jsonl": {"url": "https://127.0.0.1/u"}}),
        _ptr(**{"units.jsonl": {"url": "https://localhost/u"}}),
        _ptr(**{"units.jsonl": {"url": "https://example.org:8443/u"}}),
        _ptr(**{"units.jsonl": {"url": "file:///etc/passwd"}}),
        _ptr(**{"units.jsonl": {"sha256": "XYZ"}}),
        _ptr(**{"units.jsonl": {"bytes": PR.MAX_OUTPUT_BYTES + 1}}),
        _ptr(**{"units.jsonl": {}, "streams.zip": {}}),
        _ptr(**{"controls/zeros.jsonl": {}}),
        _ptr(**{"truth.jsonl": {}}),
        {**_ptr(**{"units.jsonl": {}}), "schema": "other"},
        {**_ptr(**{"units.jsonl": {}}), "run": "python x.py"},
    ]
    for d in bad:
        with pytest.raises(PR.PRError):
            PR.parse_pointer(d)


def _zip(tmp_path, members):
    p = tmp_path / "s.zip"
    with zipfile.ZipFile(p, "w") as zf:
        for name, data in members:
            zf.writestr(name, data)
    return p


@pytest.mark.parametrize("name", ["../0123456789abcdef.jsonl", "sub/0123456789abcdef.jsonl", "run.py",
                                  "0123456789abcdef.npz", "/0123456789abcdef.jsonl"])
def test_zip_members_refused(tmp_path, name):
    with pytest.raises(PR.PRError):
        PR.safe_extract_streams(_zip(tmp_path, [(name, "{}")]), tmp_path / "out")
    assert not (tmp_path / "out").exists() or not any((tmp_path / "out").iterdir())


def test_zip_size_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(PR, "MAX_ZIP_MEMBER_BYTES", 10)
    with pytest.raises(PR.PRError):
        PR.safe_extract_streams(_zip(tmp_path, [("0123456789abcdef.jsonl", "x" * 11)]), tmp_path / "out")
    assert PR.safe_extract_streams(_zip(tmp_path, [("0123456789abcdef.jsonl", "x" * 5)]), tmp_path / "ok") == 1


def test_changed_output_is_refused(case, tmp_path):
    (case["outputs"] / "units.jsonl").write_text("{}\n", encoding="utf-8")
    with pytest.raises(PR.PRError, match="bytes|SHA-256"):
        PR.prepare(case["repo"], _changes(case), tmp_path / "a", pr=1, head_sha=SHA, outputs_dir=case["outputs"],
                   split=case["split"])


def test_download_checks_size_and_hash(case, tmp_path):
    pointer = PR.parse_pointer(json.loads((case["folder"] / "outputs.json").read_text(encoding="utf-8")))
    data = {n: (case["outputs"] / n).read_bytes() for n in pointer}
    by_url = {s["url"]: data[n] for n, s in pointer.items()}
    PR.download_outputs(pointer, tmp_path / "d", opener=lambda url: io.BytesIO(by_url[url]))
    assert (tmp_path / "d" / "units.jsonl").read_bytes() == data["units.jsonl"]
    with pytest.raises(PR.PRError, match="larger"):
        PR.download_outputs(pointer, tmp_path / "e", opener=lambda url: io.BytesIO(by_url[url] + b"x"))


def test_extra_file_in_folder_is_refused(case, tmp_path):
    (case["folder"] / "units.jsonl").write_text("{}", encoding="utf-8")
    with pytest.raises(PR.PRError, match="not allowed"):
        PR.prepare(case["repo"], _changes(case), tmp_path / "a", pr=1, head_sha=SHA, outputs_dir=case["outputs"],
                   split=case["split"])


# ---------------------------------------------------------------------------
# Gate of the scoring job
# ---------------------------------------------------------------------------


def test_gate_go_and_score(case, tmp_path, monkeypatch):
    art = _artifact(case, tmp_path)
    work = tmp_path / "work"
    g = PR.gate(art, work, FakeGitHub(case), repo="owner/repo", run_head_sha=SHA, split=case["split"])
    assert g.go and (g.pr, g.track, g.entry) == (7, "kt-semg", "selftest__half")
    monkeypatch.setattr(PR.TR, "load_split", lambda track: case["split"])
    out = work / "out"
    assert PR.main(["score", "--track", g.track, "--entry", g.entry, "--folder", str(g.folder),
                    "--truth", str(PR.local_truth(case["store"], g.track)), "--out-dir", str(out),
                    "--pointer", str(work / "outputs.json"), "--pr", str(g.pr), "--head-sha", SHA,
                    "--B", "50"]) == 0
    r = json.loads((out / "result.json").read_text(encoding="utf-8"))
    assert r["scored"] and r["status"] == "scored"
    card = json.loads((out / "card" / r["card"]).read_text(encoding="utf-8"))
    assert card["submission"] == {"via": "pull request", "pr": 7, "head_sha": SHA,
                                  "outputs": case["pointer"]["files"]}


def test_gate_no_label_no_comment(case, tmp_path):
    g = PR.gate(_artifact(case, tmp_path), tmp_path / "w", FakeGitHub(case, labels=()), repo="o/r",
                run_head_sha=SHA, split=case["split"])
    assert not g.go and not g.comment and "label" in g.reason


def test_gate_head_moved_or_closed(case, tmp_path):
    art = _artifact(case, tmp_path)
    g = PR.gate(art, tmp_path / "w", FakeGitHub(case, head="b" * 40), repo="o/r", run_head_sha=SHA)
    assert not g.go and not g.comment
    g = PR.gate(art, tmp_path / "w", FakeGitHub(case, state="closed"), repo="o/r", run_head_sha=SHA)
    assert not g.go and not g.comment


def test_gate_refuses_code_change(case, tmp_path):
    art = _artifact(case, tmp_path)
    g = PR.gate(art, tmp_path / "w", FakeGitHub(case, extra_files=[".github/workflows/benchmark-score.yml"]),
                repo="o/r", run_head_sha=SHA, split=case["split"])
    assert not g.go and g.comment and "refused" in g.reason


def test_gate_does_not_trust_the_artifact(case, tmp_path):
    """A changed output in the artifact (the validation job is under PR control) fails the SHA-256 check."""
    art = _artifact(case, tmp_path)
    p = art / "outputs" / "units.jsonl"
    p.write_bytes(p.read_bytes().replace(b"KeyX", b"KeyY"))
    g = PR.gate(art, tmp_path / "w", FakeGitHub(case), repo="o/r", run_head_sha=SHA, split=case["split"])
    assert not g.go and "SHA-256" in g.reason
    (art / "pr.json").write_text('{"pr": "7; rm -rf /"}', encoding="utf-8")
    g = PR.gate(art, tmp_path / "w", FakeGitHub(case), repo="o/r", run_head_sha=SHA)
    assert not g.go and g.pr is None


def test_gate_research_only_track(case, tmp_path, monkeypatch):
    from fidetype.benchmark import tracks as TR

    art = _artifact(case, tmp_path)
    real = TR.get_track

    monkeypatch.setattr(TR, "get_track", lambda s: dataclasses.replace(real(s), research_only=True) if s == "kt-semg" else real(s))
    g = PR.gate(art, tmp_path / "w", FakeGitHub(case), repo="o/r", run_head_sha=SHA, split=case["split"])
    assert not g.go and g.comment and "research-only" in g.reason
    with pytest.raises(PR.PRError):
        PR.fetch_truth("kt-semg", tmp_path / "t.jsonl", repo="o/private", token="x")


# ---------------------------------------------------------------------------
# Truth store and leak check
# ---------------------------------------------------------------------------


def test_fetch_truth_reads_one_file(tmp_path, monkeypatch):
    seen = []

    def opener(req, timeout):
        seen.append((req.full_url, req.get_header("Authorization")))
        return io.BytesIO(b"truth bytes")

    monkeypatch.setattr(PR.urllib.request, "urlopen", opener)
    monkeypatch.setenv("FIDETYPE_TRUTH_TOKEN", "dummy")
    monkeypatch.setenv("FIDETYPE_TRUTH_REPO", "example/store")
    monkeypatch.setenv("FIDETYPE_TRUTH_REF", "stale-branch")
    dest = tmp_path / "t" / "truth.jsonl"
    assert PR.main(["fetch-truth", "--track", "kt-semg", "--out", str(dest)]) == 0
    assert dest.read_bytes() == b"truth bytes"
    url = "https://api.github.com/repos/example/store/contents/v0.2/kt-semg/truth.jsonl"
    assert seen == [(url + "?ref=main", "Bearer dummy")]

    # Direct Python callers can still request a specific historical ref explicitly.
    PR.fetch_truth("kt-semg", dest, repo="example/store", token="dummy", ref="archived")
    assert seen[-1] == (url + "?ref=archived", "Bearer dummy")


def test_fetch_truth_cli_skips_without_secret(monkeypatch, tmp_path):
    monkeypatch.delenv("FIDETYPE_TRUTH_TOKEN", raising=False)
    monkeypatch.delenv("FIDETYPE_TRUTH_REPO", raising=False)
    assert PR.main(["fetch-truth", "--track", "kt-semg", "--out", str(tmp_path / "t.jsonl")]) == 3
    assert not (tmp_path / "t.jsonl").exists()


def test_leak_check_blocks_publication(case, tmp_path, monkeypatch):
    truth = {r["unit"]: r for r in case["rows"]}
    long_row = max(case["rows"], key=lambda r: len(r["text"]))
    found = PR.leak_findings(f"card: {long_row['text'].upper()}", truth, "kt-semg")
    assert long_row["unit"] in found and all(truth[k]["text"] in long_row["text"] for k in found)
    assert PR.leak_findings("CER 0.5, eWPM 3.1", truth, "kt-semg") == []
    real = SC.score_card_text
    monkeypatch.setattr(SC, "score_card_text", lambda res: real(res) + "\n" + long_row["text"])
    r = PR.run_local(case["folder"], case["store"], tmp_path / "out", outputs_dir=case["outputs"],
                     split=case["split"], B=20)
    assert not r["scored"] and r["status"] == "leak check failed"
    assert not (tmp_path / "out" / "card").exists()
    assert long_row["text"] not in (tmp_path / "out" / "comment.md").read_text(encoding="utf-8")


def test_refusal_after_truth_hides_truth_text(case, tmp_path, monkeypatch):
    long_row = max(case["rows"], key=lambda r: len(r["text"]))

    def boom(*a, **k):
        raise SC.SubmissionError(f"bad unit, truth was {long_row['text']}")

    monkeypatch.setattr(SC, "score", boom)
    r = PR.run_local(case["folder"], case["store"], tmp_path / "out", outputs_dir=case["outputs"],
                     split=case["split"], B=20)
    assert not r["scored"] and long_row["text"] not in r["reason"]
    assert long_row["text"] not in (tmp_path / "out" / "comment.md").read_text(encoding="utf-8")


def test_comment_escapes_fences():
    c = PR.render_comment(track="kt-semg", entry="a", pr=1, head_sha=SHA, reason="x ``` @someone")
    assert c.count("```") == 2


# ---------------------------------------------------------------------------
# Repository rules: no truth in git; the workflows keep the secret away from PR code
# ---------------------------------------------------------------------------


def _tracked_files():
    try:
        out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True, timeout=60).stdout
    except (OSError, subprocess.SubprocessError):
        pytest.skip("git is not available")
    return [ROOT / p for p in out.decode("utf-8").split("\0") if p]


def test_no_truth_file_is_committed():
    """No tracked JSON / JSONL file is a truth file, and the submissions folder holds no output or truth file."""
    for p in _tracked_files():
        rel = p.relative_to(ROOT).as_posix()
        if rel.startswith(PR.SUBMISSIONS_DIR + "/") and p.name != "README.md":
            assert p.name in PR.PR_FILES, rel
        if p.suffix not in (".json", ".jsonl") or not p.is_file():
            continue
        with open(p, "rb") as f:
            head = f.read(400)
        assert SC.TRUTH_SCHEMA.encode() not in head, f"{rel} looks like a truth file"


def _wf(name):
    """The workflow file without its comment lines."""
    p = ROOT / ".github" / "workflows" / name
    return "\n".join(ln for ln in p.read_text(encoding="utf-8").splitlines() if not ln.lstrip().startswith("#"))


def test_workflow_secret_path_is_safe():
    val, score = _wf("benchmark-submission.yml"), _wf("benchmark-score.yml")
    # The validation workflow runs PR code: it never sees a secret and never gets a write token.
    assert "secrets." not in val and "pull_request_target" not in val and "write" not in val
    # The scoring workflow runs from the default branch only, never on a PR event, never checks out PR code.
    assert "workflow_run:" in score and "pull_request_target" not in score
    assert "pull_request:" not in score.split("jobs:")[0]
    checkout = score.split("actions/checkout")[1].split("\n      - ")[0]
    assert "ref: ${{ github.event.repository.default_branch }}" in checkout and "persist-credentials: false" in checkout
    assert "head.ref" not in score and "head_branch" not in score
    # The truth token is in the env of the truth fetch step only.
    assert score.count("secrets.FIDETYPE_TRUTH_TOKEN") == 2  # job flag (is it set?) + the fetch step
    fetch = score.split("name: Fetch the truth file")[1].split("\n      - ")[0]
    assert "secrets.FIDETYPE_TRUTH_TOKEN" in fetch and "secrets.FIDETYPE_TRUTH_REPO" in fetch
    # The read-only deploy key (the other way to read the store) follows the same rule.
    assert score.count("secrets.FIDETYPE_TRUTH_DEPLOY_KEY") == 2
    assert "secrets.FIDETYPE_TRUTH_DEPLOY_KEY" in fetch
