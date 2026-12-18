"""In-memory gh responses. Never invoke an installed GitHub client."""
import base64
from copy import deepcopy
import hashlib
import io
import importlib.util
import json
from pathlib import Path
import runpy
import subprocess
from types import SimpleNamespace
import zipfile

import pytest

spec = importlib.util.spec_from_file_location("check_fixture_pr", Path(__file__).with_name("check_fixture_pr.py"))
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)
ARGS = ["--pr", "3", "--head", "22ca68f0cf7b7fb81c5f8242ebc6699f22d02e9a", "--run", "50237077793"]
APPROVE = ARGS + ["--approve"]
JOBS = "actions/runs/50237077793/attempts/1/jobs?per_page=100"
EVENTS = "issues/3/events?per_page=100"
COMMENTS = "issues/3/comments?per_page=100"
DIFF = "pulls/3/files?per_page=100"


@pytest.fixture(scope="module")
def public_fixture(tmp_path_factory):
    from fidetype.benchmark import scorecard as sc

    rehearsal = runpy.run_path(str(Path(__file__).with_name("pr_rehearsal.py")))
    root = tmp_path_factory.mktemp("public")
    split = sc.TR.load_split("kt-semg")
    assert split["digest"] == rehearsal["SPLIT"] and len(sc.scored_entries(split)) == 172
    pointer = rehearsal["fixture"](root, split)
    for name, item in pointer.items():
        item["url"] = f"https://raw.githubusercontent.com/{cli.REPO}/{cli.OUTPUT_REF}/{name}"
    folder = root / cli.FOLDER
    data = (folder / "outputs.json").read_bytes().replace(
        b"https://example.invalid/", f"https://raw.githubusercontent.com/{cli.REPO}/{cli.OUTPUT_REF}/".encode())
    (folder / "outputs.json").write_bytes(data)
    assert json.loads(data)["files"] == pointer
    for name, digest in cli.FILES.items():
        assert hashlib.sha256((root / name).read_bytes()).hexdigest() == digest
    return root, split, pointer


@pytest.fixture(scope="module")
def generated_report(public_fixture):
    from fidetype.benchmark import pr, scorecard as sc

    root, split, pointer = public_fixture
    # Public unit hashes cannot authenticate invented answers. Replace only the
    # answer reader and keep scoring, controls, formatting and leak checks real.
    dummy = {key: {"text": "KeyA KeyB KeyC KeyD KeyE"} for key in sc.scored_entries(split)}
    out = root / "generated"
    folder = root / "outputs"
    (folder / "submission.json").write_bytes((root / cli.FOLDER / "submission.json").read_bytes())
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(sc, "read_truth", lambda *_: dummy)
        result = pr.score_pr("kt-semg", "pipeline-check__abstain", folder, root / "unused", out,
                             pr=3, head_sha=cli.HEAD, split=split, pointer=pointer, B=20,
                             run_url=f"https://github.com/{cli.REPO}/actions/runs/{cli.RUN + 2}")
    assert result["scored"], result["status"]
    path = out / "card" / result["card"]
    card = json.loads(path.read_text(encoding="utf-8"))
    text = path.with_suffix(".txt").read_text(encoding="utf-8")
    assert text == sc.score_card_text(card) + "\n"
    return card, text, (out / "comment.md").read_text(encoding="utf-8")


@pytest.fixture
def gh(monkeypatch, tmp_path, public_fixture):
    repo = dict(id=7, full_name="zhangzibo/fidetype")
    link = dict(number=3, head=dict(sha=ARGS[3], repo=repo.copy(), ref="checks/kt-scoring-20261217"),
                base=dict(ref="main", sha="a" * 40, repo=repo.copy()))
    pull = dict(**deepcopy(link), state="open", draft=False, merged=False, changed_files=2, labels=[])
    run = dict(id=50237077793, event="pull_request", head_branch=cli.BRANCH, head_sha=ARGS[3], repository=repo.copy(),
               head_repository=repo.copy(), path=".github/workflows/benchmark-submission.yml",
               name="benchmark-submission", run_attempt=1, pull_requests=[link],
               status="completed", conclusion="success")
    steps = [dict(name=name, status="completed", conclusion="success") for name in
             ("Check the submission and download its outputs", "Run actions/upload-artifact@abc")]
    job = dict(name="validate", run_id=run["id"], status="completed", conclusion="success", steps=steps)
    responses = {"pulls/3": pull, cli.VALIDATION: run, JOBS: dict(total_count=1, jobs=[job]),
                 DIFF: [[dict(filename=k, status="added") for k in cli.FILES]], EVENTS: [[]], COMMENTS: [[]]}
    root, _, pointer = public_fixture
    def add(path, ref, data):
        responses[f"contents/{path}?ref={ref}"] = dict(
            path=path, type="file", encoding="base64", content=base64.encodebytes(data).decode())

    for name in pointer:
        add(name, cli.OUTPUT_REF, (root / "outputs" / name).read_bytes())
    for path in cli.FILES:
        add(path, cli.HEAD, (root / path).read_bytes())
    fake = SimpleNamespace(data=responses, pull=pull, run=run, job=job, calls=[], writes=[], timeout=False)

    def invoke(cmd, *, input, **kwargs):
        assert cmd[:4] == ["gh", "api", "--hostname", "github.com"]
        prefix = "repos/zhangzibo/fidetype/"
        assert cmd[4].startswith(prefix)
        route = cmd[4][len(prefix):]
        fake.calls.append(route)
        if input is not None:
            assert cmd[5:] == ["--method", "POST", "--input", "-"]
            assert route == "issues/3/labels" and json.loads(input) == {"labels": ["benchmark: score"]}
            fake.writes.append(route)
            if fake.timeout:
                raise subprocess.TimeoutExpired(cmd, 45)
            result = [{"name": "benchmark: score"}]
        else:
            assert cmd[5:] == (["--paginate", "--slurp"] if route in (DIFF, EVENTS, COMMENTS) else [])
            result = responses[route]
            if callable(result):
                result = result()
        return SimpleNamespace(stdout=result if isinstance(result, bytes) else json.dumps(result).encode())

    monkeypatch.setattr(subprocess, "run", invoke)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    return fake


def test_read_then_one_shot(gh):
    assert cli.main(ARGS) == 0 and not gh.writes
    assert cli.main(APPROVE) == 0
    assert gh.calls[-3:] == [cli.VALIDATION, "pulls/3", "issues/3/labels"]
    assert cli.main(APPROVE) == 2
    assert len(gh.writes) == 1


def test_ambiguous_write_is_not_retried(gh):
    gh.timeout = True
    assert cli.main(APPROVE) == cli.main(APPROVE) == 2
    assert len(gh.writes) == 1


@pytest.mark.parametrize("args", [[], ARGS[:-2], ["--pr", "4", *ARGS[2:]], ARGS[:-1]+["42"],
                                 [*ARGS[:3], "a"*40, *ARGS[4:]], ARGS+["--app"]])
def test_fixed_identity(gh, args):
    with pytest.raises(SystemExit):
        cli.main(args)
    assert not gh.calls


@pytest.mark.parametrize("change", [
    lambda g: g.run.update(status="queued", conclusion=None),
    lambda g: g.run.update(conclusion="failure"),
    lambda g: g.run.update(head_sha="other"),
    lambda g: g.run.update(id=1),
    lambda g: g.run.update(run_attempt=2),
    lambda g: g.run.update(event="push"),
    lambda g: g.pull["head"].update(ref="other"),
    lambda g: g.run.update(head_branch="other"),
    lambda g: g.run["pull_requests"][0]["head"].update(ref="other"),
    lambda g: g.run.update(path="other"),
    lambda g: g.run["repository"].update(full_name="other/project"),
    lambda g: g.run.update(pull_requests=[]),
    lambda g: g.run["pull_requests"][0].update(number=4),
    lambda g: g.run["pull_requests"][0]["head"]["repo"].update(id=8),
    lambda g: g.pull["head"]["repo"].update(full_name="fork/project"),
    lambda g: g.pull["base"].update(ref="other"),
    lambda g: g.pull.update(state="closed"),
    lambda g: g.pull.update(changed_files=3),
    lambda g: g.pull.update(labels=[dict(name="benchmark: score")]),
    lambda g: g.job.update(conclusion="skipped"),
    lambda g: g.job["steps"][0].update(conclusion="skipped"),
    lambda g: g.job["steps"].pop(),
    lambda g: g.data[DIFF].append([dict(filename="extra", status="added")]),
    lambda g: g.data[DIFF][0][0].update(status="modified"),
    lambda g: g.data[DIFF][0][1].update(filename="substitute"),
    lambda g: g.data[EVENTS].append([dict(event="unlabeled", label=dict(name="benchmark: score"))]),
    lambda g: g.data[f"contents/units.jsonl?ref={cli.OUTPUT_REF}"].update(content="AAAA"),
    lambda g: g.data[f"contents/{cli.FOLDER}/submission.json?ref={cli.HEAD}"].update(content="AAAA"),
    lambda g: g.data[f"contents/{cli.FOLDER}/outputs.json?ref={cli.HEAD}"].update(content="AAAA"),
])
def test_refuse(gh, change):
    change(gh)
    assert cli.main(APPROVE) == 2 and not gh.writes


def test_changed_during_check(gh):
    late = deepcopy(gh.pull)
    late["head"]["ref"] = "changed"
    gh.data["pulls/3"] = iter([gh.pull, late]).__next__
    assert cli.main(APPROVE) == 2 and not gh.writes


@pytest.fixture
def scored(gh, generated_report):
    def stamp(n):
        return f"2026-12-17T00:00:{n:02d}Z"

    def publish(run, names):
        link = dict(id=run["id"], head_branch=run["head_branch"], head_sha=run["head_sha"], repository_id=7)
        rows = [dict(name=n, expired=False, size_in_bytes=500, workflow_run=link.copy()) for n in names]
        gh.data[f"actions/runs/{run['id']}/artifacts?per_page=100"] = dict(total_count=len(rows), artifacts=rows)
        return rows

    def job(name, steps):
        return dict(name=name, run_id=score_id, status="completed", conclusion="success",
                    steps=[dict(name=n, status="completed", conclusion="success",
                                started_at=stamp(8), completed_at=stamp(10)) for n in steps])

    follow_id, score_id = cli.RUN + 1, cli.RUN + 2
    gh.run.update(created_at=stamp(0), updated_at=stamp(1))
    gh.data[EVENTS] = [[dict(event="labeled", label=dict(name=cli.LABEL), created_at=stamp(2), actor=dict(id=5))]]
    gh.follow = dict(deepcopy(gh.run), id=follow_id, created_at=stamp(3), updated_at=stamp(4), actor=dict(id=5))
    gh.data[f"actions/runs/{follow_id}"] = gh.follow
    gh.listing = dict(total_count=2, workflow_runs=[gh.follow, gh.run])
    gh.data["actions/workflows/benchmark-submission.yml/runs?event=pull_request"
            f"&head_sha={cli.HEAD}&per_page=100"] = gh.listing
    gh.data[JOBS.replace(str(cli.RUN), str(follow_id))] = dict(total_count=1, jobs=[dict(gh.job, run_id=follow_id)])
    gh.source = publish(gh.follow, ["benchmark-submission"])
    gh.score = dict(id=score_id, repository=gh.run["repository"], event="workflow_run",
                    head_branch="main", head_sha="b"*40, created_at=stamp(6), updated_at=stamp(11), run_attempt=1,
                    path=".github/workflows/benchmark-score.yml", status="completed", conclusion="success")
    gh.data[f"actions/runs/{score_id}"] = gh.score
    gh.jobs = [job("score", ["Gate (check the pull request again)", "Fetch the truth file", "Score",
                             "Run actions/upload-artifact@abc", "Run actions/upload-artifact@abc"]),
               job("report", ["Run actions/download-artifact@abc", "Post the result and remove the label"])]
    gh.data[JOBS.replace(str(cli.RUN), str(score_id))] = dict(total_count=2, jobs=gh.jobs)
    gh.artifacts = publish(gh.score, ["benchmark-score-card", "benchmark-score-comment"])
    gh.card, text, body = deepcopy(generated_report)

    def archive(i, files):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            for name, contents in files.items():
                z.writestr(name, contents)
        data = buf.getvalue()
        gh.artifacts[i].update(id=i+100, size_in_bytes=len(data), digest="sha256:"+hashlib.sha256(data).hexdigest())
        gh.data[f"actions/artifacts/{i+100}/zip"] = data

    def publish_card(**changes):
        gh.card["submission"].update(changes)
        archive(0, {"kt-semg__pipeline-check__abstain.json": json.dumps(gh.card),
                    "kt-semg__pipeline-check__abstain.txt": text})

    gh.publish_card = publish_card
    gh.archive = archive
    publish_card()
    archive(1, {"comment.md": body})
    gh.comment = dict(user=dict(login="github-actions[bot]", type="Bot"), body=body,
                      created_at=stamp(9), updated_at=stamp(9))
    gh.data[COMMENTS] = [[gh.comment]]
    return gh


def test_report_is_read_only(scored, capsys):
    assert cli.main(ARGS) == 0
    out = capsys.readouterr().out
    assert "gate, fetch, score, report" in out and "172 units" not in out
    assert cli.main(APPROVE) == 2 and not scored.writes


@pytest.mark.parametrize("change", [
    lambda g: g.listing.update(total_count=3),
    lambda g: g.follow.update(head_branch="other"),
    lambda g: g.follow.update(head_sha="other"),
    lambda g: g.follow.update(actor=dict(id=6)),
    lambda g: g.follow.update(conclusion="failure"),
    lambda g: g.follow["pull_requests"][0].update(number=9),
    lambda g: g.source[0]["workflow_run"].update(id=cli.RUN),
    lambda g: g.score.update(head_branch=cli.BRANCH),
    lambda g: g.score.update(created_at=g.run["updated_at"]),
    lambda g: g.score.update(path="unrelated"),
    lambda g: g.score.update(conclusion="failure"),
    lambda g: g.comment["user"].update(type="User"),
    lambda g: g.comment.update(created_at=g.run["updated_at"]),
    lambda g: g.comment.update(body=g.comment["body"].replace(cli.HEAD[:12], "abcd")),
    lambda g: g.comment.update(body=g.comment["body"].replace("scored: controls failed", "example")),
    lambda g: g.comment.update(body=g.comment["body"].replace("pipeline-check__abstain", "wrong")),
    lambda g: g.jobs[0].update(conclusion="skipped"),
    lambda g: g.jobs[1].update(conclusion="skipped"),
    lambda g: g.jobs[1].update(run_id=cli.RUN),
    lambda g: g.jobs[0]["steps"][0].update(conclusion="skipped"),
    lambda g: g.jobs[0]["steps"][1].update(conclusion="skipped"),
    lambda g: g.jobs[0]["steps"][2].update(conclusion="skipped"),
    lambda g: g.jobs[1]["steps"][1].update(conclusion="skipped"),
    lambda g: g.artifacts.clear(),
    lambda g: g.artifacts[0].update(expired=True),
    lambda g: g.artifacts[1].update(name="unrelated"),
    lambda g: g.artifacts[0]["workflow_run"].update(id=cli.RUN),
    lambda g: g.artifacts[1]["workflow_run"].update(head_sha=cli.HEAD),
    lambda g: g.artifacts[0].update(digest="sha256:wrong"),
    lambda g: g.publish_card(head_sha=cli.HEAD[:12] + "0"*28),
    lambda g: g.publish_card(pr=4),
    lambda g: g.publish_card(outputs={}),
    lambda g: g.archive(1, {"comment.md": "different"}),
    lambda g: g.comment.update(body=g.comment["body"].replace("172 units", "edited")),
    lambda g: g.follow.update(created_at="2026-12-17T00:00:20Z"),
    lambda g: g.follow.update(updated_at="2026-12-17T00:00:07Z"),
    lambda g: g.follow.update(created_at="2026-12-17T00:00:03X"),
    lambda g: g.score.update(updated_at="2026-12-17T00:00:08Z"),
])
def test_unverified_report(scored, change):
    change(scored)
    assert cli.main(ARGS) == 2 and not scored.writes


@pytest.mark.parametrize("change", [
    lambda c: c.update(entry_id="kt-semg/other/other"),
    lambda c: c.update(sources=["other__other"]),
    lambda c: c.update(n_trials=0),
    lambda c: c.update(n_trials=173),
    lambda c: c.update(metrics={}),
    lambda c: c["controls"].update(passed=True),
    lambda c: c["coverage"].update(partial=True),
    lambda c: c["metrics"]["cer"].update(value=0.5),
])
def test_contradictory_card_with_valid_digest(scored, change):
    change(scored.card)
    scored.publish_card()  # Repack JSON while keeping the original text and matching bot report.
    assert cli.main(ARGS) == 2 and not scored.writes


def test_same_second_handoff(scored):
    scored.follow.update(created_at=scored.score["created_at"], updated_at=scored.score["created_at"])
    assert cli.main(ARGS) == 0 and not scored.writes
