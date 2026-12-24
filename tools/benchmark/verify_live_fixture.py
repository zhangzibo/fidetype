"""Read a fresh fixture receipt on main. See live-fixture.md. No approval or dispatch."""

import importlib.util
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "src")]
import verify_scoring_receipt as receipt  # noqa: E402

public = receipt.fixture
require = public.require
# These versions require a successful gate, private fetch and leak_findings
# on JSON + rendered text + comment before uploading a card. Review any change.
VALIDATOR = "64551f09b57899c68c816dade1bb6438dae7abea9cb8123e45b35624f4e82f84"
WORKFLOW = "a3a02c4299eab767c65d0118023d261d420b6ebc9259c1d6a27ade91037eefb1"
SCORER = "d5f40c46d8ac7008c0a6b8b502b11b4b4e62d1ea22440496695ac2ecc88ef13c"
BRANCH = r"checks/kt-scoring-[0-9]{8}-[1-9][0-9]{0,5}"
SHA = r"[0-9a-f]{40}"
CHECKOUT = "Run actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1"
# Runner headers from the pinned workflow (job 154961383988). A folded
# command appears on one line. A literal block shows only its first line.
SHELL_STEPS = (
    ('Run uv run python -m fidetype.benchmark.pr gate --artifact "$RUNNER_TEMP/untrusted" '
     '--work "$RUNNER_TEMP/work" --repo "$REPO" --run-head-sha "$RUN_HEAD_SHA"', ["go: checked"]),
    ("Run case \"$TRACK\" in ''|*[!a-z0-9-]*) echo \"::error::bad track name\"; exit 1;; esac",
     ["truth file of kt-semg fetched"]),
    ('Run uv run python -m fidetype.benchmark.pr score --track "$TRACK" --entry "$ENTRY" --folder "$FOLDER" '
     '--truth "$RUNNER_TEMP/truth/truth.jsonl" --out-dir "$RUNNER_TEMP/work/out" '
     '--pointer "$RUNNER_TEMP/work/outputs.json" --pr "$PR_NUMBER" --head-sha "$RUN_HEAD_SHA" --run-url "$RUN_URL"',
     ["result: scored: controls failed"]),
    ('Run rm -rf "$RUNNER_TEMP/truth"', []),
)


def live_fixture(number):
    # The old helpers read PR-specific module constants. Give this invocation
    # its own instance. Never change the authorized PR in the approval CLI.
    spec = importlib.util.spec_from_file_location("_live_fixture", HERE / "check_fixture_pr.py")
    f = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(f)
    f.Refused, f.FILES = public.Refused, public.FILES
    f.api = lambda route, *, pages=False, binary=False: public.api(route, pages=pages, binary=binary)
    f.PR, f.PULL, f.ISSUE = number, f"pulls/{number}", f"issues/{number}"
    p = f.api(f.PULL)
    f.BRANCH, f.HEAD = p["head"]["ref"], p["head"]["sha"]
    require(re.fullmatch(BRANCH, f.BRANCH) and re.fullmatch(SHA, f.HEAD) and f.HEAD != public.HEAD,
            "unexpected fixture branch or head")
    return f


def step_messages(rows, step, header):
    """Bind every row to the job, action and time window, including the group header."""
    messages = []
    for row in rows:
        match = re.fullmatch(r"score\t([^\t]+)\t(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.\d+)?Z (.*)", row)
        require(match and match[1] in (step["name"], "UNKNOWN STEP")
                and public.chronological(step["started_at"], match[2] + "Z", step["completed_at"]),
                "unexpected scoring log location")
        messages.append(match[3])
    require(messages and messages[0] == "##[group]" + header, "unexpected scoring command")
    return messages


def score_log(run, job, steps, validation, artifact):
    """Bind the actual download to one validation, even if two ran for this head."""
    cmd = ["gh", "run", "view", str(run["id"]), "--job", str(job["id"]), "--log",
           "--repo", f"github.com/{public.REPO}"]
    raw = subprocess.run(cmd, capture_output=True, check=True, timeout=60).stdout
    # gh can retain a per-step UTF-8 BOM after the job and step columns.
    # Normalize once for both parsers. Never repair a label, command or digest.
    raw = re.sub(rb"(?m)^(score\t[^\t\r\n]+\t)\xef\xbb\xbf"
                 rb"(?=\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z )", rb"\1", raw)
    require(b"\xef\xbb\xbf" not in raw, "unexpected log byte order mark")
    checkout_step, *steps = steps
    lines = receipt.download_lines(raw, steps[0])
    policy = "digest-mismatch: error"
    require(lines.count(policy) == 1 and lines.index(policy) < lines.index("##[endgroup]"),
            "missing digest enforcement")
    lines.remove(policy)
    aid, digest = artifact["id"], artifact["digest"]
    markers = ("##[group]", "name:", "run-id:", "##[endgroup]", "- ", "Downloading artifact '", "Total of ")
    require([s for s in lines if s.startswith(markers) or re.search(r"digest|checksum|sha-?256|##\[error\]", s, re.I)]
            == [f"##[group]{receipt.DOWNLOAD}", "name: benchmark-submission", f"run-id: {validation}",
                "##[endgroup]", f"- benchmark-submission (ID: {aid}, Size: {artifact['size_in_bytes']}, "
                f"Expected Digest: {digest})", f"Downloading artifact '{aid}' from '{public.REPO}'",
                "SHA256 digest of downloaded artifact is " + digest.removeprefix("sha256:"),
                "Total of 1 artifact(s) downloaded"], "wrong validation or download receipt")

    # The scorer checks out main by name. Verify the commit it actually used,
    # which can advance after workflow_run. gh sometimes prints UNKNOWN STEP.
    rows = raw.decode("utf-8-sig").splitlines()
    starts = [i for i, row in enumerate(rows) if " ##[group]Run " in row]
    download, = [i for i in starts if rows[i].endswith(" ##[group]" + receipt.DOWNLOAD)]
    start, = [i for i in starts if rows[i].endswith(" ##[group]" + CHECKOUT)]
    end = starts[starts.index(start) + 1]
    require(end <= download, "wrong scorer checkout order")
    checkout, = [s for s in step_messages(rows[start:end], checkout_step, CHECKOUT) if re.fullmatch(SHA, s)]
    public.content("src/fidetype/benchmark/pr.py", checkout, SCORER)
    # The four shell steps between download and upload emit only these
    # messages. Ignore the runner's grouped shell script and environment.
    i = starts.index(download)
    step_messages([rows[starts[i + 5]]], steps[5], receipt.UPLOAD)
    for offset, (header, outputs) in enumerate(SHELL_STEPS, 1):
        section = rows[starts[i + offset]:starts[i + offset + 1]]
        messages = step_messages(section, steps[offset], header)
        end, = [n for n, message in enumerate(messages) if message == "##[endgroup]"]
        require(messages[end + 1:] == outputs, "unexpected private-stage output")


def verify(number, validation, scoring):
    require(number > public.PR and validation != scoring, "use a fresh fixture and two distinct runs")
    f = live_fixture(number)
    p = f.pull()
    repo_id = p["base"]["repo"]["id"]
    require(type(repo_id) is int and repo_id > 0 and not p["labels"], "expected a fresh, reported fixture")
    v = f.validation(p, validation)
    pointer = f.fixture()
    f.content(v["path"], f.HEAD, VALIDATOR)
    run = f.api(f"actions/runs/{scoring}")
    require(run["id"] == scoring and run["event"] == "workflow_run" and run["run_attempt"] == 1
            and run["name"] == "benchmark-score" and run["path"] == ".github/workflows/benchmark-score.yml"
            and run["head_branch"] == "main" and re.fullmatch(SHA, run["head_sha"])
            and run["status"] == "completed" and run["conclusion"] == "success"
            and public.chronological(p["created_at"], v["created_at"], v["updated_at"], run["created_at"]),
            "unexpected scoring run or chronology")
    for r in (v, run):
        require(r["repository"]["full_name"] == r["head_repository"]["full_name"] == public.REPO
                and r["repository"]["id"] == r["head_repository"]["id"] == repo_id, "wrong repository")
    f.content(run["path"], run["head_sha"], WORKFLOW)
    artifact = f.artifacts(v, {"benchmark-submission"})["benchmark-submission"]
    require(type(artifact["id"]) is int and artifact["id"] > 0
            and re.fullmatch("sha256:[0-9a-f]{64}", artifact["digest"]), "invalid submission artifact")
    validate, _ = receipt.checked_job(v, f.jobs_for(validation), "validate",
                                      ["Check the submission and download its outputs", receipt.UPLOAD])
    jobs = f.jobs_for(scoring)
    score, steps = receipt.checked_job(run, jobs, "score", [
        CHECKOUT, receipt.DOWNLOAD, receipt.GATE, "Fetch the truth file", "Score", "Delete the truth file",
        receipt.UPLOAD, receipt.UPLOAD])
    report, (_, post) = receipt.checked_job(run, jobs, "report", [
        receipt.DOWNLOAD, "Post the result and remove the label"])
    require(len({validate["id"], score["id"], report["id"]}) == 3
            and public.chronological(validate["completed_at"], score["started_at"], score["completed_at"],
                                     report["started_at"]), "wrong job order")
    events = f.api(f"{f.ISSUE}/events?per_page=100", pages=True)
    labels = [e for e in events if e["event"] in ("labeled", "unlabeled") and e["label"]["name"] == f.LABEL]
    require([e["event"] for e in labels] == ["labeled", "unlabeled"]
            and labels[1]["actor"]["login"] == "github-actions[bot]"
            and public.chronological(p["created_at"], labels[0]["created_at"], steps[2]["completed_at"],
                                     post["started_at"], labels[1]["created_at"], post["completed_at"]),
            "missing one-time approval or removal")
    score_log(run, score, steps, validation, artifact)
    url = f"https://github.com/{f.REPO}/actions/runs/{scoring}"
    comments = f.api(f"{f.ISSUE}/comments?per_page=100", pages=True)
    comment, = [c for c in comments if c["user"]["login"] == "github-actions[bot]"
                and c["body"].startswith("<!-- fidetype-benchmark-score -->")]
    require(comment["user"]["type"] == "Bot" and type(comment["id"]) is int and comment["id"] > 0
            and comment["html_url"] == f"https://github.com/{f.REPO}/pull/{number}#issuecomment-{comment['id']}"
            and "  decisions: commit 0 (0.0%), offer 0 (0.0%), withhold 172 (100.0%) of 172 units"
            in comment["body"].splitlines(), "wrong report or decision counts")
    f.score_evidence(run, comment, pointer, url)
    require(not f.pull()["labels"], "PR changed during verification")
    print(f"Verified PR {number} at {f.HEAD}, validation {validation}, artifact {artifact['id']}, score {scoring}.")
    print("Gate, fetch, leak-checked score, cleanup and report passed. Both signal controls failed as expected.")


def main(args):
    try:
        require(len(args) == 3 and all(re.fullmatch("[1-9][0-9]{0,18}", s) for s in args),
                "expected PR, validation and scoring IDs")
        verify(*(int(s) for s in args))
    except public.Refused as exc:
        print(f"Receipt refused: {exc}", file=sys.stderr)
        return 2
    except Exception:
        # Do not echo log lines, comments, artifacts, API errors or input.
        print("Receipt incomplete, malformed or unavailable.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
