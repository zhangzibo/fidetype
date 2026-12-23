"""Generated public API, job log and archive responses. No GitHub access."""

import base64
from hashlib import sha256
import importlib.util
import io
import json
from pathlib import Path
import runpy
import subprocess
import sys
from types import SimpleNamespace
import zipfile

import pytest

from fidetype.benchmark import pr, scorecard

spec = importlib.util.spec_from_file_location("receipt", Path(__file__).with_name("verify_scoring_receipt.py"))
receipt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(receipt)
f = receipt.fixture
COMMENTS = "issues/3/comments?per_page=100"
DIFF = "pulls/3/files?per_page=100"
STAMP = "2026-12-17T12:00:00Z"
PREFIX = f"score\t{receipt.DOWNLOAD}\t{STAMP} "
UNKNOWN = "score\tUNKNOWN STEP\t2026-12-17T12:00:00.1234567Z "


@pytest.fixture
def gh(monkeypatch):
    repo = dict(id=7, full_name="zhangzibo/fidetype")
    link = dict(number=3, head=dict(ref=f.BRANCH, sha=f.HEAD, repo=repo), base=dict(ref="main", repo=repo))
    pull = dict(link, state="closed", merged=False, draft=False, changed_files=2)
    success = dict(status="completed", conclusion="success")
    data = {"pulls/3": pull}

    def workflow(number, name, event, branch, sha):
        run = dict(success, id=number, name=name, event=event, path=f".github/workflows/{name}.yml",
                   repository=repo, head_repository=repo, head_sha=sha, head_branch=branch,
                   run_attempt=1, pull_requests=[], created_at=STAMP, updated_at=STAMP)
        data[f"actions/runs/{number}"] = run
        return run

    initial = workflow(50237077793, "benchmark-submission", "pull_request", f.BRANCH, f.HEAD)
    scoring = workflow(50243479278, "benchmark-score", "workflow_run", "main", receipt.MAIN)

    def job(run, number, name, *steps):
        return dict(success, name=name, run_id=run["id"], id=number, head_sha=run["head_sha"],
                    run_attempt=1, head_branch=run["head_branch"], workflow_name=run["name"],
                    started_at=STAMP, completed_at=STAMP,
                    steps=[dict(success, name=s, number=i, started_at=STAMP, completed_at=STAMP)
                           for i, s in enumerate(steps, 1)])

    upload = "Run actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9"
    validate = job(initial, 42, "validate", "Check the submission and download its outputs", upload)
    score = job(scoring, 154961383988, "score", receipt.DOWNLOAD, receipt.GATE, "Fetch the truth file",
                "Score", "Delete the truth file", upload, upload)
    report = job(scoring, 43, "report", receipt.DOWNLOAD, "Post the result and remove the label")
    for run, jobs in [(initial, [validate]), (scoring, [score, report])]:
        data[f"actions/runs/{run['id']}/attempts/1/jobs?per_page=100"] = dict(total_count=len(jobs), jobs=jobs)

    def artifact(run, name, number, size, digest):
        ref = dict(id=run["id"], head_branch=run["head_branch"], head_sha=run["head_sha"], repository_id=7)
        obj = dict(workflow_run=ref, id=number, name=name, expired=False, size_in_bytes=size, digest=digest)
        listing = data.setdefault(f"actions/runs/{run['id']}/artifacts?per_page=100", dict(artifacts=[]))
        listing["artifacts"].append(obj)
        listing["total_count"] = len(listing["artifacts"])
        return obj

    digest = "sha256:" + "e" * 64
    submission = artifact(initial, "benchmark-submission", 17202502492, 7318, digest)
    log = [PREFIX + line for line in (
        "##[group]" + receipt.DOWNLOAD, "with:", "  name: benchmark-submission",
        "  run-id: 50237077793", "  digest-mismatch: error", "env: payload-sentinel", "##[endgroup]",
        f"- benchmark-submission (ID: 17202502492, Size: 7318, Expected Digest: {digest})",
        "Downloading artifact '17202502492' from 'zhangzibo/fidetype'",
        "SHA256 digest of downloaded artifact is " + digest.removeprefix("sha256:"),
        "Total of 1 artifact(s) downloaded",
    )]

    def content(path, ref, payload):
        data[f"contents/{path}?ref={ref}"] = dict(
            path=path, type="file", encoding="base64", content=base64.b64encode(payload).decode())
        return sha256(payload).hexdigest()

    pointer = {"units.jsonl": dict(url=f"https://raw.githubusercontent.com/{f.REPO}/{f.OUTPUT_REF}/units.jsonl",
                                   sha256=content("units.jsonl", f.OUTPUT_REF, b"synthetic"))}
    files = {f"{f.FOLDER}/submission.json": b"{}", f"{f.FOLDER}/outputs.json": json.dumps({"files": pointer}).encode()}
    monkeypatch.setattr(f, "FILES", {k: content(k, f.HEAD, v) for k, v in files.items()})
    data[DIFF] = [[dict(filename=k, status="added") for k in files]]
    monkeypatch.setattr(scorecard.TR, "get_track", lambda _: SimpleNamespace(scored_set="a", scored_split="b"))
    monkeypatch.setattr(scorecard.TR, "load_split", lambda track: dict(
        track=track, entries=[dict(h=str(i), u="a", s="b") for i in range(172)]))
    card = dict(schema="fidetype.benchmark.result/0.2", track="kt-semg", status="scored: controls failed",
                submission=dict(via="pull request", pr=3, head_sha=f.HEAD, outputs=pointer),
                entry_id="kt-semg/pipeline-check/abstain", sources=["pipeline-check__abstain"], n_trials=172,
                coverage=dict(n_covered=172, n_scored_units=172, partial=False),
                controls=dict(passed=False, shuffled=dict(status="fail"), zeros=dict(status="fail"),
                              null_commit=dict(status="pass", commit_rate_zeros=0)),
                metrics=dict(commit_rate=dict(value=0), wrong_commit_rate=dict(value=0)))
    text = scorecard.score_card_text(card)
    body = pr.render_comment(track="kt-semg", entry="pipeline-check__abstain", pr=3, head_sha=f.HEAD,
                             card_text=text, status=card["status"], run_url=receipt.URL)
    comment = dict(id=7835237656, body=body, user=dict(login="github-actions[bot]", type="Bot"),
                   html_url=f"https://github.com/{f.REPO}/pull/3#issuecomment-7835237656",
                   created_at=STAMP, updated_at=STAMP)
    data[COMMENTS] = [[comment]]

    def publish(number, name, files):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            for filename, value in files.items():
                z.writestr(filename, value)
        raw = buf.getvalue()
        data[f"actions/artifacts/{number}/zip"] = raw
        return artifact(scoring, name, number, len(raw), "sha256:" + sha256(raw).hexdigest())

    stem = "kt-semg__pipeline-check__abstain"
    archive = publish(71, "benchmark-score-card", {stem + ".json": json.dumps(card), stem + ".txt": text + "\n"})
    publish(72, "benchmark-score-comment", {"comment.md": body})
    calls = []

    def run(cmd, **kwargs):
        calls.append(cmd)
        assert kwargs["capture_output"] and kwargs["check"] and kwargs.get("input") is None
        if cmd[:2] == ["gh", "run"]:
            assert cmd == ["gh", "run", "view", "50243479278", "--job", "154961383988", "--log",
                           "--repo", "github.com/zhangzibo/fidetype"]
            return SimpleNamespace(stdout="\r\n".join(log).encode())
        assert cmd[:4] == ["gh", "api", "--hostname", "github.com"]
        route = cmd[4].removeprefix(f"repos/{f.REPO}/")
        assert cmd[5:] == (["--paginate", "--slurp"] if route in (COMMENTS, DIFF) else [])
        result = data[route]
        return SimpleNamespace(stdout=result if isinstance(result, bytes) else json.dumps(result).encode())

    monkeypatch.setattr(subprocess, "run", run)
    return SimpleNamespace(data=data, calls=calls, pull=pull, link=link, initial=initial, scoring=scoring,
                           validate=validate, score=score, report=report, submission=submission, archive=archive,
                           log=log, body=body, comment=comment)


@pytest.mark.parametrize("associated", [True, False])
def test_pinned_report_repeatable(gh, capsys, associated):
    if associated:
        gh.initial["pull_requests"] = [gh.link]
    assert receipt.main([]) == receipt.main([]) == 0
    assert not any("labels" in str(cmd) or "17202502492/zip" in str(cmd) for cmd in gh.calls)
    output = capsys.readouterr()
    assert not output.err and "payload-sentinel" not in output.out and gh.body not in output.out


@pytest.mark.parametrize("change", [
    lambda g: g.pull.update(state="open"),
    lambda g: g.pull["head"].update(sha="x"),
    lambda g: g.initial.update(id=50244119278),
    lambda g: g.initial.update(pull_requests=[dict(g.link, number=4)]),
    lambda g: g.initial.pop("pull_requests"),
    lambda g: g.initial.update(head_sha="x"),
    lambda g: g.scoring.update(id=50247612491),
    lambda g: g.scoring.update(head_sha="a" * 40),
    lambda g: g.scoring.update(path="other.yml"),
    lambda g: g.scoring.update(run_attempt=2),
    lambda g: g.score.update(id=1),
    lambda g: g.score["steps"][0].update(conclusion="skipped"),
    lambda g: g.score["steps"][3].update(conclusion="skipped"),
    lambda g: g.score["steps"][4].update(conclusion="skipped"),
    lambda g: g.report.update(conclusion="skipped"),
    lambda g: g.submission.update(id=1),
    lambda g: g.submission["workflow_run"].update(id=50244119278),
    lambda g: g.submission.update(digest="sha256:" + "f"*64),
    lambda g: g.archive.update(expired=True),
    lambda g: g.data.update({"actions/artifacts/72/zip": b"payload-sentinel"}),
    lambda g: g.data.update({COMMENTS: [[]]}),
    lambda g: g.comment.update(id=1),
    lambda g: g.comment["user"].update(login="other"),
    lambda g: g.comment.update(body=g.body.replace("50243479278", "50247612491")),
    lambda g: g.comment.update(body="payload-sentinel" + g.body),
    lambda g: g.log.clear(),
    lambda g: g.log.append(PREFIX + "  run-id: 50244119278"),
])
def test_refusal(gh, change, capsys):
    change(gh)
    assert receipt.main([]) == 2
    output = capsys.readouterr()
    assert not output.out and "payload-sentinel" not in output.err and gh.body not in output.err


@pytest.mark.parametrize("change", [
    lambda g: g.validate.update(head_sha=receipt.MAIN),
    lambda g: g.report.update(head_sha=f.HEAD),
    lambda g: g.report.update(id=g.score["id"]),
    lambda g: g.validate.update(id=g.report["id"]),
    lambda g: g.report.update(id=True),
    lambda g: g.validate.update(run_attempt=2),
    lambda g: g.report.update(head_branch="other"),
    lambda g: g.validate["steps"].reverse(),
    lambda g: g.report["steps"].reverse(),
    lambda g: g.report["steps"][0].update(number=3),
    lambda g: g.report["steps"][0].update(completed_at="2026-12-17T12:00:01Z"),
    lambda g: g.score.update(completed_at="2026-12-17T12:00:01Z"),
    lambda g: g.score["steps"].insert(3, g.score["steps"].pop()),
])
def test_job_identity_and_step_order(gh, change):
    change(gh)
    assert receipt.main([]) == 2


def test_report_cannot_start_before_score_finishes(gh):
    later = "2026-12-17T12:00:02Z"
    gh.scoring["updated_at"] = gh.score["completed_at"] = gh.report["completed_at"] = later
    assert receipt.main([]) == 2


def test_report_cannot_post_while_downloading(gh):
    later = "2026-12-17T12:00:02Z"
    gh.scoring["updated_at"] = gh.report["completed_at"] = later
    gh.report["steps"][0]["completed_at"] = later
    assert receipt.main([]) == 2


@pytest.mark.parametrize("index", [0, 2, 3, 4, 6, 7, 8, 9, 10])
def test_marker_in_another_step_cannot_repair_mismatch(gh, index):
    correct = gh.log[index]
    gh.log[index] = correct + "0"
    gh.log.append(correct.replace(PREFIX, f"score\tScore\t{STAMP} "))
    assert receipt.main([]) == 2


@pytest.fixture
def unknown(gh):
    gh.log[:] = [line.replace(PREFIX, UNKNOWN) for line in gh.log]
    return gh


def test_unknown_step_with_adjacent_groups(unknown):
    unknown.log.insert(0, UNKNOWN + "##[group]Run uv sync")
    unknown.log.extend([UNKNOWN + "##[group]Run uv run python -m fidetype.benchmark.pr gate",
                        UNKNOWN + "  run-id: 50244119278"])
    assert receipt.main([]) == 0


def test_skipped_setup_and_digest_policy_are_not_failures(unknown):
    for step in unknown.score["steps"]:
        step["number"] += 5
    unknown.score["steps"].insert(0, dict(name="Truth store setup check", number=2,
                                          status="completed", conclusion="skipped"))
    assert receipt.main([]) == 0


@pytest.mark.parametrize("change", [
    lambda log: log.pop(4),
    lambda log: log.__setitem__(4, UNKNOWN + "  digest-mismatch: warn"),
    lambda log: log.insert(4, UNKNOWN + "  digest-mismatch: ignore"),
    lambda log: log.pop(9),
    lambda log: log.__setitem__(9, log[9].replace("e" * 64, "f" * 64)),
    lambda log: log.insert(9, log[9]),
    lambda log: log.insert(9, log[9].replace("e" * 64, "f" * 64)),
    lambda log: log.insert(9, UNKNOWN + "SHA256 DIGEST of downloaded artifact is " + "f" * 64),
])
def test_exact_digest_evidence_required(unknown, change):
    change(unknown.log)
    assert receipt.main([]) == 2


@pytest.mark.parametrize("warning", [
    "##[warning]Artifact digest mismatch for benchmark-submission",
    "##[warning]Artifact 17202502492 failed digest verification",
    "Artifact digest mismatch: computed another hash",
    "Artifact digest does not match expected digest",
])
def test_download_digest_warning_overrides_success_markers(unknown, warning, capsys):
    unknown.log.insert(-1, UNKNOWN + warning)
    assert receipt.main([]) == 2
    output = capsys.readouterr()
    assert not output.out and warning not in output.err


def test_script_entry_with_real_log_layout(unknown, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", [receipt.__file__])
    with pytest.raises(SystemExit) as exit_code:
        runpy.run_path(receipt.__file__, run_name="__main__")
    assert exit_code.value.code == 0
    assert "payload-sentinel" not in capsys.readouterr().out


def test_no_response_or_exception_text_on_gh_failure(unknown, monkeypatch, capsys):
    def fail(*args, **kwargs):
        raise subprocess.CalledProcessError(1, "payload-sentinel", stderr=b"payload-sentinel")

    monkeypatch.setattr(subprocess, "run", fail)
    assert receipt.main([]) == 2
    output = capsys.readouterr()
    assert not output.out and "payload-sentinel" not in output.err


@pytest.mark.parametrize("index", [0, 3, 7, 8, 9, 10])
def test_unknown_step_outside_download_time(unknown, index):
    unknown.log[index] = unknown.log[index].replace("12:00:00.", "12:00:01.")
    assert receipt.main([]) == 2


@pytest.mark.parametrize("change", [
    lambda log: log.insert(7, UNKNOWN + "##[group]Run another command"),
    lambda log: log.extend(log.copy()),
    lambda log: log.__setitem__(0, UNKNOWN + "##[group]Run actions/download-artifact@other"),
    lambda log: log.__setitem__(3, UNKNOWN + "  run-id: 50244119278"),
    lambda log: log.__setitem__(7, log[7].replace("17202502492", "17202502493")),
    lambda log: log.__setitem__(8, log[8].replace("17202502492", "17202502493")),
    lambda log: log.__setitem__(8, log[8].replace("score\t", "report\t")),
    lambda log: log.__setitem__(10, UNKNOWN + "Total of 2 artifact(s) downloaded"),
])
def test_unknown_step_injection_or_wrong_receipt(unknown, change):
    change(unknown.log)
    assert receipt.main([]) == 2


def test_no_write_mode(gh):
    assert receipt.main(["--approve"]) == 2 and not gh.calls
