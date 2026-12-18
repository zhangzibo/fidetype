r"""Inspect the single authorized public benchmark PR with authenticated gh.

From the repository root, run
  .venv\Scripts\python.exe -I -B tools/benchmark/check_fixture_pr.py --pr 3 --head 22ca68f0cf7b7fb81c5f8242ebc6699f22d02e9a --run 50237077793

Only after a ready result, repeat with --approve once. Then omit --approve
to check for the bot report. Exit 2 means pending or refused. A label starts
another validation. A workflow conclusion alone cannot certify a score or
absence of leaks. Inspect the hosted evidence separately.

Keep the PR branch fixed. GitHub label writes have no head-SHA precondition.
Use one operator. A failed write may have reached GitHub, so the local receipt
is retained even on timeout. Never retry a write automatically.
"""
import argparse
import base64
from datetime import datetime
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import zipfile

REPO = "zhangzibo/fidetype"
PR = 3
HEAD = "22ca68f0cf7b7fb81c5f8242ebc6699f22d02e9a"
BRANCH = "checks/kt-scoring-20261217"
RUN = 50237077793
LABEL = "benchmark: score"
ENTRY = "kt-semg/pipeline-check__abstain"
FOLDER = f"benchmark/submissions/{ENTRY}"
PULL = f"pulls/{PR}"
ISSUE = f"issues/{PR}"
VALIDATION = f"actions/runs/{RUN}"
FILES = {
    f"{FOLDER}/outputs.json": "f2326e82573c1676cea40c20701f882a4e9c44b01728d3eec60712d60c50ab41",
    f"{FOLDER}/submission.json": "650841522842dc07faaba20c5c0ca6dce5518cf4746e66492af5002485aefbb0",
}
OUTPUT_REF = "dab12d8e96fe6a56112f6217b6c19f1bff0de0be"


class Refused(Exception):
    pass


def require(ok, reason):
    if not ok:
        raise Refused(reason)


def api(route, *, pages=False, approve=False, binary=False):
    cmd = ["gh", "api", "--hostname", "github.com", f"repos/{REPO}/{route}"]
    if pages:
        cmd += ["--paginate", "--slurp"]
    body = None
    if approve:
        require(route == f"{ISSUE}/labels", "unexpected write")
        cmd += ["--method", "POST", "--input", "-"]
        body = json.dumps({"labels": [LABEL]}).encode()
    data = subprocess.run(cmd, input=body, capture_output=True, check=True, timeout=45)
    if binary:
        return data.stdout
    result = json.loads(data.stdout)
    if pages:
        require(isinstance(result, list) and result and all(isinstance(p, list) for p in result),
                "incomplete paginated response")
        return [row for page in result for row in page]
    return result


def pull():
    p = api(PULL)
    require(p["number"] == PR and p["state"] == "open" and p["draft"] is False
            and p["merged"] is False and p["changed_files"] == 2
            and p["base"]["repo"]["full_name"] == p["head"]["repo"]["full_name"] == REPO
            and p["base"]["ref"] == "main" and p["head"]["sha"] == HEAD and p["head"]["ref"] == BRANCH,
            "unexpected PR, repository, state, head, base or file count")
    return p


def content(path, ref, digest):
    obj = api(f"contents/{path}?ref={ref}")
    require(obj["path"] == path and obj["type"] == "file" and obj["encoding"] == "base64",
            "unexpected fixture file")
    data = base64.b64decode(obj["content"].replace("\n", ""), validate=True)
    require(hashlib.sha256(data).hexdigest() == digest, "fixture bytes differ")
    return data


def fixture():
    rows = api(f"{PULL}/files?per_page=100", pages=True)
    require(len(rows) == 2 and {r["filename"] for r in rows} == set(FILES)
            and all(r["status"] == "added" for r in rows), "unexpected PR diff")
    files = {path: content(path, HEAD, digest) for path, digest in FILES.items()}
    # Only read paths and digests from the byte-pinned public pointer above.
    pointer = json.loads(files[f"{FOLDER}/outputs.json"])["files"]
    for name, item in pointer.items():
        require(item["url"] == f"https://raw.githubusercontent.com/{REPO}/{OUTPUT_REF}/{name}",
                "unexpected output location")
        content(name, OUTPUT_REF, item["sha256"])
    return pointer


def validation(p, number=RUN):
    r = api(f"actions/runs/{number}")
    require(r["id"] == number and r["event"] == "pull_request" and r["head_sha"] == HEAD
            and r["head_branch"] == BRANCH
            and r["repository"]["full_name"] == r["head_repository"]["full_name"] == REPO
            and r["path"] == ".github/workflows/benchmark-submission.yml"
            and r["name"] == "benchmark-submission" and r["run_attempt"] == 1
            and len(r["pull_requests"]) == 1, "wrong validation run or association")
    link = r["pull_requests"][0]
    require(link["number"] == PR and link["head"]["sha"] == HEAD and link["head"]["ref"] == BRANCH
            and link["base"]["ref"] == "main"
            and link["base"]["repo"]["id"] == link["head"]["repo"]["id"]
            == p["base"]["repo"]["id"] == p["head"]["repo"]["id"], "wrong linked PR")
    require(r["status"] == "completed" and r["conclusion"] == "success",
            "validation pending or unsuccessful")
    return r


def jobs_for(number):
    result = api(f"actions/runs/{number}/attempts/1/jobs?per_page=100")
    require(result["total_count"] == len(result["jobs"]), "incomplete job list")
    return result["jobs"]


def successful(jobs, number, name):
    matches = [j for j in jobs if j["name"] == name]
    require(len(matches) == 1 and matches[0]["run_id"] == number and matches[0]["status"] == "completed"
            and matches[0]["conclusion"] == "success", f"{name} job did not succeed")
    return [s for s in matches[0]["steps"] if s["conclusion"] == "success" and s["status"] == "completed"]


def job_check(number=RUN):
    steps = {s["name"] for s in successful(jobs_for(number), number, "validate")}
    require("Check the submission and download its outputs" in steps
            and any(s.startswith("Run actions/upload-artifact@") for s in steps),
            "missing preparation or artifact upload")


def artifacts(run, names):
    result = api(f"actions/runs/{run['id']}/artifacts?per_page=100")
    rows = result["artifacts"]
    require(result["total_count"] == len(rows) == len(names) and {a["name"] for a in rows} == names,
            "missing or ambiguous workflow artifacts")
    for a in rows:
        link = a["workflow_run"]
        require(a["expired"] is False and a["size_in_bytes"] > 0 and link["id"] == run["id"]
                and link["head_sha"] == run["head_sha"] and link["head_branch"] == run["head_branch"]
                and link["repository_id"] == run["repository"]["id"], "invalid artifact association")
    return {a["name"]: a for a in rows}


def published_files(artifact, expected):
    """Read only the two public report archives in memory. Never extract or print them."""
    require(type(artifact["id"]) is int and artifact["size_in_bytes"] <= 2_000_000, "invalid archive metadata")
    data = api(f"actions/artifacts/{artifact['id']}/zip", binary=True)
    require(len(data) == artifact["size_in_bytes"]
            and artifact["digest"] == "sha256:" + hashlib.sha256(data).hexdigest(), "archive digest mismatch")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        require(sorted(archive.namelist()) == sorted(expected)
                and all(0 < f.file_size <= 2_000_000 and f.compress_type in (0, 8)
                        for f in archive.infolist()), "unexpected report files")
        return {name: archive.read(name).decode("utf-8") for name in expected}


def chronological(*timestamps):
    # GitHub reports UTC to the second. Adjacent events can share a timestamp.
    times = [datetime.strptime(t, "%Y-%m-%dT%H:%M:%SZ") for t in timestamps]
    return times == sorted(times)


def labeled_validation(p, events, initial):
    labels = [e for e in events if e["event"] == "labeled" and e["label"]["name"] == LABEL]
    require(len(labels) == 1, "need exactly one score label event")
    event = labels[0]
    result = api("actions/workflows/benchmark-submission.yml/runs?event=pull_request"
                 f"&head_sha={HEAD}&per_page=100")
    runs = result["workflow_runs"]
    require(result["total_count"] == len(runs) == 2 and sum(r["id"] == RUN for r in runs) == 1,
            "missing or ambiguous follow-up validation")
    number = next(r["id"] for r in runs if r["id"] != RUN)
    require(type(number) is int and number > RUN, "invalid follow-up run")
    follow = validation(p, number)
    require(chronological(initial["created_at"], initial["updated_at"], event["created_at"],
                          follow["created_at"], follow["updated_at"])
            and follow["actor"]["id"] == event["actor"]["id"], "validation does not match label event")
    job_check(number)
    artifacts(follow, {"benchmark-submission"})
    return follow


def score_evidence(run, comment, pointer, url):
    from fidetype.benchmark.pr import render_comment
    from fidetype.benchmark.scorecard import TR, score_card_text, scored_entries

    number = run["id"]
    jobs = jobs_for(number)
    score = successful(jobs, number, "score")
    report_steps = successful(jobs, number, "report")
    names = [s["name"] for s in score]
    required = ["Gate (check the pull request again)", "Fetch the truth file", "Score"]
    require([n for n in names if n in required] == required
            and sum(n.startswith("Run actions/upload-artifact@") for n in names) == 2,
            "missing gate, fetch, score or publication")
    posts = [s for s in report_steps if s["name"] == "Post the result and remove the label"]
    require(len(posts) == 1 and chronological(run["created_at"], posts[0]["started_at"],
                                             comment["created_at"], posts[0]["completed_at"], run["updated_at"])
            and comment["updated_at"] == comment["created_at"]
            and any(s["name"].startswith("Run actions/download-artifact@") for s in report_steps),
            "report does not match the posting step")
    linked = artifacts(run, {"benchmark-score-card", "benchmark-score-comment"})
    stem = "kt-semg__pipeline-check__abstain"
    files = published_files(linked["benchmark-score-card"], [stem + ".json", stem + ".txt"])
    card = json.loads(files[stem + ".json"])
    require(card["schema"] == "fidetype.benchmark.result/0.2" and card["track"] == "kt-semg"
            and card["status"] == "scored: controls failed"
            and card["submission"] == {"via": "pull request", "pr": PR, "head_sha": HEAD, "outputs": pointer},
            "score card is not for this PR, head and fixture")
    # The first JSONL line is a schema header, not a scored unit.
    units = len(scored_entries(TR.load_split("kt-semg")))
    controls = card["controls"]
    coverage = card["coverage"]
    require(card["entry_id"] == "kt-semg/pipeline-check/abstain" and card["sources"] == ["pipeline-check__abstain"]
            and card["n_trials"] == coverage["n_covered"] == coverage["n_scored_units"] == units == 172
            and coverage["partial"] is False and controls["passed"] is False
            and all(controls[k]["status"] == "fail" for k in ("shuffled", "zeros"))
            and controls["null_commit"]["status"] == "pass" and controls["null_commit"]["commit_rate_zeros"] == 0
            and all(card["metrics"][k]["value"] == 0 for k in ("commit_rate", "wrong_commit_rate")),
            "inconsistent constant-abstention result")
    text = score_card_text(card)
    require(files[stem + ".txt"] == text + "\n", "score text differs from JSON result")
    expected = render_comment(track="kt-semg", entry="pipeline-check__abstain", pr=PR, head_sha=HEAD,
                              card_text=text, status=card["status"], run_url=url)
    posted = published_files(linked["benchmark-score-comment"], ["comment.md"])["comment.md"]
    require(text.strip() and posted == expected
            and comment["body"].replace("\r\n", "\n").rstrip("\n") == expected.rstrip("\n"),
            "bot report differs from the published evidence")


def report(follow, pointer):
    # workflow_run uses main. Do not guess its identity from the most recent run.
    prefix = ("<!-- fidetype-benchmark-score -->\n### Benchmark score\n\n"
              f"Entry `{ENTRY}` at commit `{HEAD[:12]}`.\n\n")
    url = f"https://github.com/{REPO}/actions/runs/"
    for c in reversed(api(f"{ISSUE}/comments?per_page=100", pages=True)):
        if c["user"]["login"] != "github-actions[bot]" or c["user"]["type"] != "Bot":
            continue
        body = c["body"].replace("\r\n", "\n")
        if not body.startswith(prefix):
            continue
        match = re.search(r"\nWorkflow run: " + re.escape(url) + r"([0-9]+)\s*\Z", body)
        require(match, "report without a linked scoring run")
        number = int(match[1])
        run = api(f"actions/runs/{number}")
        require(run["id"] == number and run["repository"]["full_name"] == REPO
                and run["head_branch"] == "main" and run["run_attempt"] == 1
                and run["repository"]["id"] == follow["repository"]["id"]
                and chronological(follow["updated_at"], run["created_at"], c["created_at"])
                and run["event"] == "workflow_run" and run["path"] == ".github/workflows/benchmark-score.yml",
                "unexpected scoring run")
        print("Linked scoring run", url + str(number))
        require(body.startswith(prefix + "Status: **scored: controls failed**\n"), "unexpected card status")
        require(run["status"] == "completed" and run["conclusion"] == "success",
                "scoring run pending or unsuccessful")
        score_evidence(run, c, pointer, url + str(number))
        print("Follow-up validation", follow["id"], "and gate, fetch, score, report and artifact checks passed.")
        print("Bot reported failed controls as expected. Trigger ID and leak checks require separate review.")
        return
    raise Refused("no matching bot report yet")


def check(approve, receipt):
    p = pull()
    initial = validation(p)
    job_check()
    pointer = fixture()
    events = api(f"{ISSUE}/events?per_page=100", pages=True)
    used = any(e["event"] in ("labeled", "unlabeled") and e["label"]["name"].casefold() == LABEL
               for e in events)
    if used or receipt.exists() or any(t["name"].casefold() == LABEL for t in p["labels"]):
        require(not approve, "label already used or attempted")
        return report(labeled_validation(p, events, initial), pointer)
    require(p["labels"] == [], "expected an unlabelled PR")
    if not approve:
        print("Validation and public fixture verified. Ready for one explicit --approve.")
        return
    validation(p)
    latest = pull()
    require(latest["labels"] == [] and latest["base"]["sha"] == p["base"]["sha"]
            and latest["head"]["ref"] == p["head"]["ref"], "labels or branch changed")
    receipt.parent.mkdir(parents=True, exist_ok=True)
    receipt.touch(exist_ok=False)
    labels = api(f"{ISSUE}/labels", approve=True)
    require(any(t["name"] == LABEL for t in labels), "write unconfirmed, inspect read-only status")
    print("Score label requested once. Check again without --approve.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    for name, value in (("pr", PR), ("head", HEAD), ("run", RUN)):
        parser.add_argument("--" + name, required=True, choices=[str(value)])
    parser.add_argument("--approve", action="store_true", help="add the score label once")
    args = parser.parse_args(argv)
    try:
        check(args.approve, Path.home() / ".cache" / "fidetype" / f"pr-{PR}-{RUN}.attempt")
    except Refused as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, IndexError, TypeError, AttributeError,
            zipfile.BadZipFile, RuntimeError, ImportError):
        print("Check or write unconfirmed. Inspect read-only status before proceeding.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
