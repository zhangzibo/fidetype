"""Generated GH CLI traffic only. Reuse the historical in-memory receipt."""
import base64
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import subprocess
import sys
from types import SimpleNamespace
import zipfile

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_live_fixture as live  # noqa: E402
from test_verify_scoring_receipt import COMMENTS, DIFF, STAMP, UNKNOWN, gh  # noqa: E402,F401

HEAD = "b" * 40
MAIN = "c" * 40
CHECKOUT = "d" * 40
BRANCH = "checks/kt-scoring-20261223-1"
ARGS = ["41", "801", "900"]
ROOT = Path(__file__).resolve().parents[2]


def shell_headers():
    # Reconstruct the runner's public group names independently from the workflow.
    workflow = (ROOT / ".github/workflows/benchmark-score.yml").read_text(encoding="utf-8")
    gate, score = re.findall(r"^        run: >-\n((?:          .+\n)+)", workflow, re.M)
    fetch = workflow.split("- name: Fetch the truth file\n")[1].split("        run: |\n")[1].splitlines()[0]
    cleanup = workflow.split("- name: Delete the truth file\n")[1].split("        run: ")[1].splitlines()[0]
    return ["##[group]Run " + " ".join(s.strip() for s in cmd.splitlines())
            for cmd in (gate, fetch, score, cleanup)]


@pytest.fixture
def fresh(gh, monkeypatch):
    g = gh
    f = live.public
    data = g.data
    g.pull.update(state="open", created_at=STAMP, labels=[], number=41)
    g.link.update(number=41)
    g.link["head"].update(sha=HEAD, ref=BRANCH)
    g.initial.update(pull_requests=[g.link])
    for run, jobs, number, branch, sha in (
        (g.initial, [g.validate], 801, BRANCH, HEAD), (g.scoring, [g.score, g.report], 900, "main", MAIN)
    ):
        old = run["id"]
        run.update(id=number, head_sha=sha, head_branch=branch)
        for job in jobs:
            job.update(run_id=number, head_sha=sha, head_branch=branch)
        for path in list(data):
            if path.startswith(f"actions/runs/{old}"):
                data[path.replace(str(old), str(number))] = data.pop(path)
        for a in data[f"actions/runs/{number}/artifacts?per_page=100"]["artifacts"]:
            a["workflow_run"].update(id=number, head_sha=sha, head_branch=branch)
    data["pulls/41"] = data.pop("pulls/3")
    g.diff = data[DIFF][0]
    data["pulls/41/files?per_page=100"] = data.pop(DIFF)
    data["issues/41/comments?per_page=100"] = data.pop(COMMENTS)
    g.events = [dict(event=event, label=dict(name=f.LABEL), created_at=STAMP,
                     actor=dict(login="github-actions[bot]" if event == "unlabeled" else "operator"))
                for event in ("labeled", "unlabeled")]
    data["issues/41/events?per_page=100"] = [g.events]
    for path in f.FILES:
        data[f"contents/{path}?ref={HEAD}"] = data.pop(f"contents/{path}?ref={f.HEAD}")
    for path, ref in [(g.initial["path"], HEAD), (g.scoring["path"], MAIN), ("src/fidetype/benchmark/pr.py", CHECKOUT)]:
        raw = (ROOT / path).read_bytes().replace(b"\r\n", b"\n")
        data[f"contents/{path}?ref={ref}"] = dict(path=path, type="file", encoding="base64",
                                                   content=base64.b64encode(raw).decode())
    g.log[:] = [UNKNOWN + "##[group]" + live.CHECKOUT, UNKNOWN + CHECKOUT] + [
        s.replace("50237077793", "801") for s in g.log
    ]
    for header, msg in zip(shell_headers(), (
        "go: checked", "truth file of kt-semg fetched", "result: scored: controls failed", ""
    ), strict=True):
        g.log.extend([UNKNOWN + header, UNKNOWN + "##[endgroup]"])
        if msg:
            g.log.append(UNKNOWN + msg)
    g.log.append(UNKNOWN + "##[group]" + live.receipt.UPLOAD)
    steps = g.score["steps"]
    steps.insert(0, dict(steps[0], name=live.CHECKOUT))
    for i, step in enumerate(steps, 1):
        step["number"] = i
    old = "  decisions: commit / offer / withhold counts not in this card"
    new = "  decisions: commit 0 (0.0%), offer 0 (0.0%), withhold 172 (100.0%) of 172 units"

    def update(text):
        return text.replace(f.HEAD[:12], HEAD[:12]).replace("50243479278", "900").replace(old, new)

    g.comment.update(body=update(g.body), html_url=g.comment["html_url"].replace("/pull/3#", "/pull/41#"))
    for artifact in data["actions/runs/900/artifacts?per_page=100"]["artifacts"]:
        path = f"actions/artifacts/{artifact['id']}/zip"
        buf = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(data[path])) as src, zipfile.ZipFile(buf, "w") as dest:
            for name in src.namelist():
                text = src.read(name).decode()
                if name.endswith(".json"):
                    card = json.loads(text)
                    card["submission"].update(pr=41, head_sha=HEAD)
                    card["decisions"] = dict(n_units=172, commit=0, offer=0, withhold=172)
                    dest.writestr(name, json.dumps(card))
                else:
                    dest.writestr(name, update(text))
        data[path] = buf.getvalue()
        artifact.update(digest="sha256:" + sha256(data[path]).hexdigest(), size_in_bytes=len(data[path]))

    def read(cmd, **kwargs):
        g.calls.append(cmd)
        assert kwargs["capture_output"] and kwargs["check"] and kwargs.get("input") is None
        if cmd[:2] == ["gh", "run"]:
            assert cmd == ["gh", "run", "view", "900", "--job", str(g.score["id"]), "--log",
                           "--repo", "github.com/" + f.REPO]
            return SimpleNamespace(stdout="\n".join(g.log).encode())
        assert cmd[:4] == ["gh", "api", "--hostname", "github.com"]
        assert cmd[5:] in ([], ["--paginate", "--slurp"])
        result = data[cmd[4].removeprefix(f"repos/{f.REPO}/")]
        return SimpleNamespace(stdout=result if isinstance(result, bytes) else json.dumps(result).encode())

    monkeypatch.setattr(subprocess, "run", read)
    return g


@pytest.mark.parametrize("initial", [True, False])
def test_downloaded_validation_can_precede_or_follow_label(fresh, initial, capsys):
    if initial:
        fresh.pull["created_at"] = fresh.initial["created_at"] = "2026-12-17T11:59:58Z"
        fresh.initial["updated_at"] = fresh.validate["completed_at"] = "2026-12-17T11:59:59Z"
        fresh.validate["started_at"] = fresh.initial["created_at"]
        for step in fresh.validate["steps"]:
            step.update(started_at=fresh.validate["completed_at"], completed_at=fresh.validate["completed_at"])
    else:
        fresh.pull["created_at"] = fresh.events[0]["created_at"] = "2026-12-17T11:59:59Z"
    assert live.main(ARGS) == 0
    assert live.public.PR == 3 and live.public.HEAD != HEAD
    assert not any("/labels" in str(c) or "17202502492/zip" in str(c) for c in fresh.calls)
    assert "validation 801, artifact 17202502492" in capsys.readouterr().out


def timestamp_bom(row):
    job, label, line = row.split("\t", 2)
    return f"{job}\t{label}\t\ufeff{line}"


@pytest.mark.parametrize("mode", ["plain", "download", "headers", "all"])
def test_named_job_steps(fresh, mode):
    headers = [live.CHECKOUT, live.receipt.DOWNLOAD, *[s.removeprefix("##[group]") for s in shell_headers()],
               live.receipt.UPLOAD]
    names = dict(zip(headers, [s["name"] for s in fresh.score["steps"][:7]], strict=True))
    for i, row in enumerate(fresh.log):
        if " ##[group]Run " in row:
            label = names[row.split(" ##[group]")[1]]
        row = row.replace("\tUNKNOWN STEP\t", f"\t{label}\t")
        if (mode == "all" or (mode == "headers" and " ##[group]Run " in row)
                or (mode == "download" and row.endswith("##[group]" + live.receipt.DOWNLOAD))):
            row = timestamp_bom(row)
        fresh.log[i] = row
    assert live.main(ARGS) == 0


def test_unknown_steps_with_timestamp_bom(fresh):
    fresh.log[:] = [timestamp_bom(row) for row in fresh.log]
    assert live.main(ARGS) == 0


@pytest.mark.parametrize(("marker", "change"), [
    ("##[group]Run actions/download", timestamp_bom),
    ("##[group]Run actions/checkout", timestamp_bom),
    ("truth file of kt-semg fetched", timestamp_bom),
    ("##[group]Run case", lambda row: row.replace("Run case", "Run unrelated")),
    ("##[group]Run case", lambda row: row.replace("UNKNOWN STEP", "Other action")),
    ("go: checked", lambda row: row.replace("12:00:00", "12:00:01")),
    ("result: scored", lambda row: row.replace("scored", "sco\ufeffred")),
    ("run-id:", lambda row: row.replace("801", "8\ufeff01")),
    ("digest-mismatch:", lambda row: row.replace("error", "warn")),
    ("Expected Digest:", lambda row: row.replace("sha256:", "sha256:\ufeff")),
    ("Total of 1", lambda row: row.replace("2026-", "20\ufeff26-")),
])
def test_bom_does_not_hide_malformed_evidence(fresh, marker, change, capsys):
    fresh.log[:] = [timestamp_bom(row) for row in fresh.log]
    index, = [i for i, row in enumerate(fresh.log) if marker in row]
    fresh.log[index] = change(fresh.log[index])
    assert live.main(ARGS) == 2
    output = capsys.readouterr()
    assert not output.out and "payload-sentinel" not in output.err


@pytest.mark.parametrize("index", [0, 1])
def test_misattributed_checkout_group_or_sha(fresh, index):
    fresh.log[index] = fresh.log[index].replace("\tUNKNOWN STEP\t", "\tRun unrelated/action\t")
    assert live.main(ARGS) == 2


@pytest.mark.parametrize("header", shell_headers())
@pytest.mark.parametrize("wrong_label", [False, True])
def test_wrong_private_step_with_correct_status(fresh, header, wrong_label):
    index = fresh.log.index(UNKNOWN + header)
    fresh.log[index] = (UNKNOWN.replace("UNKNOWN STEP", "Other step") + header if wrong_label
                        else UNKNOWN + "##[group]Run unrelated command")
    assert live.main(ARGS) == 2


@pytest.mark.parametrize("change", [
    lambda g: g.pull.update(state="closed"),
    lambda g: g.pull.update(labels=[dict(name=live.public.LABEL)]),
    lambda g: g.pull["head"].update(ref=live.public.BRANCH),
    lambda g: g.pull["head"].update(repo=dict(id=8, full_name="fork/other")),
    lambda g: g.pull["base"].update(ref="other"),
    lambda g: g.diff[0].update(status="modified"),
    lambda g: g.diff.pop(),
    lambda g: g.data[f"contents/{live.public.FOLDER}/outputs.json?ref={HEAD}"].update(content="e30="),
    lambda g: g.data[f"contents/units.jsonl?ref={live.public.OUTPUT_REF}"].update(content="e30="),
    lambda g: g.initial.update(head_sha=live.public.HEAD),
    lambda g: g.initial.update(pull_requests=[]),
    lambda g: g.initial.update(run_attempt=2),
    lambda g: g.initial.update(head_repository=dict(id=22, full_name=live.public.REPO)),
    lambda g: g.events.pop(),
    lambda g: g.events.append(g.events[0]),
    lambda g: g.validate.update(conclusion="skipped"),
    lambda g: g.scoring.update(head_branch="other"),
    lambda g: g.scoring.update(event="push"),
    lambda g: g.score["steps"][0].update(conclusion="skipped"),
    lambda g: g.score["steps"][1].update(conclusion="skipped"),
    lambda g: g.score["steps"][2].update(conclusion="skipped"),
    lambda g: g.score["steps"][3].update(conclusion="failure"),
    lambda g: g.score["steps"][4].update(conclusion="skipped"),
    lambda g: g.score["steps"][5].update(conclusion="skipped"),
    lambda g: g.report.update(conclusion="skipped"),
    lambda g: g.submission.update(id=11),
    lambda g: g.submission.update(digest="sha256:" + "f" * 64),
    lambda g: g.log.__setitem__(5, UNKNOWN + "run-id: 802"),
    lambda g: g.log.__setitem__(1, UNKNOWN + HEAD),
    lambda g: g.data[f"contents/src/fidetype/benchmark/pr.py?ref={CHECKOUT}"].update(content="e30="),
    lambda g: g.log.remove(UNKNOWN + "result: scored: controls failed"),
    lambda g: g.log.insert(-1, UNKNOWN + "payload-sentinel"),
    lambda g: g.data.pop("actions/artifacts/71/zip"),
    lambda g: g.data.update({"actions/artifacts/72/zip": b"payload-sentinel"}),
    lambda g: g.data.update({"issues/41/comments?per_page=100": [[]]}),
    lambda g: g.comment.update(body=g.comment["body"].replace("/runs/900", "/runs/901")),
    lambda g: g.comment["user"].update(type="User"),
    lambda g: g.comment.update(body=g.comment["body"].replace("withhold 172", "withhold 171")),
])
def test_missing_or_mismatched_evidence_is_a_private_failure(fresh, capsys, change):
    change(fresh)
    assert live.main(ARGS) == 2
    out = capsys.readouterr()
    assert not out.out and out.err and "payload-sentinel" not in out.err and fresh.body not in out.err


@pytest.mark.parametrize("args", [[], ["3", "801", "900"], ["41", "801", "801"], ["41", "--approve", "900"]])
def test_bad_inputs_never_call_gh(fresh, args):
    assert live.main(args) == 2 and not fresh.calls
