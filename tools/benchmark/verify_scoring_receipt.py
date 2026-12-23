r"""Read the archived public PR 3 receipt with gh, without approval or dispatch.

From the repository root run
  .venv\Scripts\python.exe -I -B tools/benchmark/verify_scoring_receipt.py

Exit 2 if evidence is inconsistent or unavailable, including expired archives.
This verifies historical delivery. It cannot repeat the private leak check.
"""

from datetime import datetime
from pathlib import Path
import re
import subprocess
import sys

if __package__:
    from . import check_fixture_pr as fixture
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import check_fixture_pr as fixture


# Pinned history in wiki/progress/benchmark-pr3.md. The later green workflow
# for the same head skipped publication. Never search for the latest success.
SCORE = 50243479278
SCORE_JOB = 154961383988
MAIN = "7641e08289abc88845ba2b45aae4fd8d6d16d466"
SUBMISSION = 17202502492
COMMENT = 7835237656
URL = f"https://github.com/{fixture.REPO}/actions/runs/{SCORE}"
DOWNLOAD = "Run actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333"
UPLOAD = "Run actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9"
GATE = "Gate (check the pull request again)"
require = fixture.require


def check_link(link, repo_id):
    require(link["number"] == fixture.PR and link["base"]["ref"] == "main"
            and link["head"]["ref"] == fixture.BRANCH and link["head"]["sha"] == fixture.HEAD
            and link["base"]["repo"]["id"] == link["head"]["repo"]["id"] == repo_id,
            "unexpected pull request association")


def history():
    pull = fixture.api(fixture.PULL)
    repo_id = pull["base"]["repo"]["id"]
    check_link(pull, repo_id)
    require(type(repo_id) is int and repo_id > 0 and pull["state"] == "closed"
            and pull["merged"] is False and pull["draft"] is False and pull["changed_files"] == 2
            and pull["head"]["repo"]["full_name"] == pull["base"]["repo"]["full_name"] == fixture.REPO,
            "unexpected closed fixture")
    validation = fixture.api(fixture.VALIDATION)
    scoring = fixture.api(f"actions/runs/{SCORE}")
    for run, number, event, name, branch, sha in (
        (validation, fixture.RUN, "pull_request", "benchmark-submission", fixture.BRANCH, fixture.HEAD),
        (scoring, SCORE, "workflow_run", "benchmark-score", "main", MAIN),
    ):
        require(run["id"] == number and run["event"] == event and run["run_attempt"] == 1
                and run["name"] == name and run["path"] == f".github/workflows/{name}.yml"
                and run["head_branch"] == branch and run["head_sha"] == sha
                and run["repository"]["full_name"] == run["head_repository"]["full_name"] == fixture.REPO
                and run["repository"]["id"] == run["head_repository"]["id"] == repo_id
                and run["status"] == "completed" and run["conclusion"] == "success",
                "unexpected workflow run")
    # GitHub can clear this list after closure. Accept only the explicit empty
    # list or the exact association, with the same pinned history in both cases.
    links = validation["pull_requests"]
    require(isinstance(links, list) and len(links) <= 1, "ambiguous association")
    for link in links:
        check_link(link, repo_id)
    artifact = fixture.artifacts(validation, {"benchmark-submission"})["benchmark-submission"]
    require(artifact["id"] == SUBMISSION and artifact["size_in_bytes"] == 7318
            and re.fullmatch(r"sha256:[0-9a-f]{64}", artifact["digest"]), "unexpected submission")
    return validation, scoring, artifact


def checked_job(run, jobs, name, expected):
    """Bind the required actions to one successful job, in workflow order."""
    successful = fixture.successful(jobs, run["id"], name)
    job = next(j for j in jobs if j["name"] == name)
    require(type(job["id"]) is int and job["id"] > 0 and job["head_sha"] == run["head_sha"]
            and job.get("run_attempt", 1) == 1
            and job.get("head_branch", run["head_branch"]) == run["head_branch"]
            and job.get("workflow_name", run["name"]) == run["name"], "inconsistent job identity")
    steps = [s for s in job["steps"] if s["name"] in expected
             or s["name"].startswith(("Run actions/download-artifact@", "Run actions/upload-artifact@"))]
    require([s["name"] for s in steps] == expected and all(s in successful for s in steps),
            "missing, skipped or misplaced workflow step")
    numbers = [s["number"] for s in steps]
    require(all(type(n) is int and n > 0 for n in numbers) and numbers == sorted(set(numbers)),
            "inconsistent step numbers")
    times = [s[k] for s in steps for k in ("started_at", "completed_at")]
    require(fixture.chronological(run["created_at"], job["started_at"], *times,
                                  job["completed_at"], run["updated_at"]), "inconsistent step times")
    return job, steps


def receipt_jobs(validation, scoring, comment):
    validate, _ = checked_job(validation, fixture.jobs_for(validation["id"]), "validate",
                              ["Check the submission and download its outputs", UPLOAD])
    jobs = fixture.jobs_for(scoring["id"])
    score, steps = checked_job(scoring, jobs, "score", [
        DOWNLOAD, GATE, "Fetch the truth file", "Score", "Delete the truth file", UPLOAD, UPLOAD,
    ])
    report, (_, post) = checked_job(scoring, jobs, "report", [DOWNLOAD, "Post the result and remove the label"])
    require(score["id"] == SCORE_JOB and len({validate["id"], score["id"], report["id"]}) == 3,
            "wrong or reused job ID")
    require(fixture.chronological(validate["completed_at"], score["started_at"],
                                  score["completed_at"], report["started_at"]), "inconsistent job order")
    require(fixture.chronological(post["started_at"], comment["created_at"], post["completed_at"]),
            "comment outside the checked report step")
    return steps[0]


def download_lines(raw, step):
    """Match a single action section even when gh labels every row UNKNOWN STEP."""
    start = datetime.fromisoformat(step["started_at"])
    stop = datetime.fromisoformat(step["completed_at"])
    active = False
    lines = []
    for row in raw.decode("utf-8-sig").splitlines():
        match = re.fullmatch(
            r"score\t([^\t]+)\t(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.\d+)?Z (.*)", row)
        if not match:
            active = False
            continue
        label, stamp, text = match.groups()
        if text.lstrip().startswith("##[group]"):
            active = text == f"##[group]{DOWNLOAD}"
            require(not (active and lines), "duplicate download section")
        if not active:
            continue
        # The API step times have second resolution. The next group also
        # bounds the action when a later step starts in the same second.
        require(label in (DOWNLOAD, "UNKNOWN STEP")
                and start <= datetime.fromisoformat(stamp + "Z") <= stop,
                "download outside the verified step")
        lines.append(text.strip())
    return lines


def download_receipt(artifact, step):
    # gh prefixes each line with job, step and UTC time. Do not match IDs
    # echoed elsewhere in the log, even in the same job.
    cmd = ["gh", "run", "view", str(SCORE), "--job", str(SCORE_JOB), "--log",
           "--repo", f"github.com/{fixture.REPO}"]
    raw = subprocess.run(cmd, capture_output=True, check=True, timeout=60).stdout
    lines = download_lines(raw, step)
    # The enforcement setting belongs in the action inputs. Require both
    # the expected and computed digest, rejecting any extra digest messages.
    policy = "digest-mismatch: error"
    require(lines.count(policy) == 1 and "##[endgroup]" in lines
            and lines.index(policy) < lines.index("##[endgroup]"), "unexpected digest policy")
    lines.remove(policy)
    markers = ("##[group]", "name:", "run-id:", "##[endgroup]", "- ", "Downloading artifact '", "Total of ")
    evidence = [line for line in lines if line.startswith(markers)
                or re.search(r"digest|checksum|sha-?256|##\[error\]", line, re.I)]
    require(evidence == [
        f"##[group]{DOWNLOAD}",
        "name: benchmark-submission",
        f"run-id: {fixture.RUN}",
        "##[endgroup]",
        f"- benchmark-submission (ID: {SUBMISSION}, Size: {artifact['size_in_bytes']}, "
        f"Expected Digest: {artifact['digest']})",
        f"Downloading artifact '{SUBMISSION}' from '{fixture.REPO}'",
        "SHA256 digest of downloaded artifact is " + artifact["digest"].removeprefix("sha256:"),
        "Total of 1 artifact(s) downloaded",
    ], "download receipt mismatch")


def verify():
    validation, scoring, artifact = history()
    comments = fixture.api(f"{fixture.ISSUE}/comments?per_page=100", pages=True)
    matches = [c for c in comments if c["id"] == COMMENT]
    require(len(matches) == 1 and matches[0]["user"]["login"] == "github-actions[bot]"
            and matches[0]["user"]["type"] == "Bot"
            and matches[0]["html_url"] == f"https://github.com/{fixture.REPO}/pull/{fixture.PR}#issuecomment-{COMMENT}"
            and matches[0]["body"].rstrip("\r\n").endswith("\nWorkflow run: " + URL),
            "missing or mismatched bot report")
    download_receipt(artifact, receipt_jobs(validation, scoring, matches[0]))
    fixture.score_evidence(scoring, matches[0], fixture.fixture(), URL)


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if args:
        print("This historical check accepts no arguments.", file=sys.stderr)
        return 2
    try:
        verify()
    except fixture.Refused as exc:
        # Only fixed check descriptions, never the underlying gh exception.
        print(f"Receipt refused: {exc}", file=sys.stderr)
        return 2
    except Exception:
        # API, archive and decoding exceptions may include response text.
        print("Receipt unavailable or malformed.", file=sys.stderr)
        return 2
    print("Verified the historical PR 3 scoring receipt. The fixture failed both signal controls as expected.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
