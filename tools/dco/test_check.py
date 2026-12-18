"""Generated commit metadata only. No network or Git operations."""

import importlib.util
from pathlib import Path
from unittest.mock import Mock

import pytest


spec = importlib.util.spec_from_file_location("dco", Path(__file__).with_name("check.py"))
dco = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dco)
BASE = "f" * 40
NAME = "Generated Fixture"
ADDRESS = "fixture" + chr(64) + "example.invalid"
SIGN = f"Signed-off-by: {NAME} <{ADDRESS}>"


def commit(message):
    return {"author": {"name": NAME, "email": ADDRESS}, "message": message}


@pytest.mark.parametrize("tail", [
    SIGN, "Reviewed-by: fixture\n" + SIGN, SIGN + "\nOther: marker\n continued",
    SIGN.lower().replace(NAME.lower(), NAME) + "\r\n", "Signed-off-by: other\n" + SIGN,
])
def test_final_trailers(tail):
    assert dco.signed(commit("Subject\r\n\r\nBody\r\n\r\n" + tail))


@pytest.mark.parametrize("message", [
    SIGN, "Subject\n" + SIGN, "Subject\n\n" + SIGN + "\n\nBody",
    "Subject\n\n" + SIGN + "\nmore text", "Subject\n\n" + SIGN + "\n extra",
    "Subject\n\n> " + SIGN, "Subject\n\n    " + SIGN, "Subject\n\n" + SIGN + " extra",
    "Subject\n\n" + SIGN.replace(NAME, "Other"), "Subject\n\n" + SIGN.replace("fixture", "other"),
    "Subject\n\n" + SIGN.replace("Signed-off", "Co-authored"),
    "Subject\n\n" + SIGN + "\n\nOther: marker",
])
def test_non_author_or_not_a_trailer(message):
    assert not dco.signed(commit(message))


def fixture(count):
    rows = [{"sha": f"{i:040x}", "commit": commit("Subject\n\n" + SIGN)} for i in range(1, count + 1)]
    event = (7, BASE, rows[-1]["sha"], count)
    pr = {"number": 7, "base": {"sha": BASE, "ref": "main"}, "head": {"sha": event[2]}, "commits": count}
    comparison = {"base_commit": {"sha": BASE}, "ahead_by": count, "total_commits": count,
                  "commits": [{"sha": row["sha"]} for row in rows]}
    calls = []

    def read(route):
        calls.append(route)
        if route == "/pulls/7":
            return pr
        if route == f"/compare/{BASE}...{event[2]}":
            return comparison
        assert route.startswith("/pulls/7/commits?per_page=100&page=")
        offset = (int(route.split("=")[-1]) - 1) * 100
        return rows[offset:offset + 100]

    return read, event, rows, pr, calls


def test_all_pages_and_merge_commit_checked():
    get, event, rows, _, calls = fixture(250)
    rows[0]["commit"]["message"] = "Missing"
    rows[100]["parents"] = [{}, {}]
    rows[100]["commit"]["message"] = "Merge"
    rows[-1]["commit"]["message"] = "Missing"
    assert dco.check(get, *event) == 3
    assert len(calls) == 6 and calls[0] == calls[-1] == "/pulls/7"


def test_mixed_revision_with_matching_snapshots_and_head():
    get, event, rows, _, calls = fixture(101)
    rows[0]["commit"]["message"] = "Unsigned original"
    assert dco.check(get, *event) == 1
    calls.clear()

    def mixed(route):
        response = get(route)
        if route.endswith("&page=1"):
            # Another revision substitutes a signed commit for the unsigned
            # one. The second page and both snapshots retain the event head.
            return [{"sha": "a" * 40, "commit": commit("Other\n\n" + SIGN)}, *response[1:]]
        return response

    with pytest.raises(ValueError):
        dco.check(mixed, *event)
    assert any(route.endswith("&page=2") for route in calls)


@pytest.mark.parametrize("problem", ["base", "short", "duplicate", "ahead", "total", "truncated"])
def test_invalid_comparison(problem):
    get, event, _, _, _ = fixture(101)

    def read(route):
        response = get(route)
        if route.startswith("/compare/"):
            if problem == "base":
                response["base_commit"]["sha"] = "e" * 40
            elif problem == "short":
                response["commits"].pop()
            elif problem == "duplicate":
                response["commits"][0] = response["commits"][1]
            elif problem == "ahead":
                response["ahead_by"] = 251
            elif problem == "total":
                response["total_commits"] = 251
            else:
                response["truncated"] = True
        return response

    with pytest.raises(ValueError):
        dco.check(read, *event)


@pytest.mark.parametrize("count", [0, -1, True, 251])
def test_reject_unsupported_counts(count):
    with pytest.raises(ValueError):
        dco.check(lambda _: pytest.fail("unexpected request"), 7, BASE, BASE, count)


@pytest.mark.parametrize("problem", [
    "short", "extra", "duplicate", "head", "base", "count", "truncated", "author", "changed",
])
def test_fail_closed(problem):
    get, event, rows, pr, calls = fixture(101)
    if problem == "short":
        rows.pop()
    elif problem == "extra":
        rows.append(rows[0])
    elif problem == "duplicate":
        rows[1]["sha"] = rows[0]["sha"]
    elif problem == "head":
        rows[-1]["sha"] = BASE
    elif problem == "base":
        pr["base"]["sha"] = event[2]
    elif problem == "count":
        pr["commits"] += 1
    elif problem == "truncated":
        rows[-1]["commit"]["truncated"] = True
    elif problem == "author":
        rows[0]["commit"]["author"]["email"] = None

    def read(route):
        if problem == "changed" and len(calls) == 4:
            pr["head"]["sha"] = BASE
        return get(route)

    with pytest.raises(ValueError):
        dco.check(read, *event)


@pytest.mark.parametrize("mode", ["pass", "missing", "error"])
def test_entry_point_redacts(monkeypatch, capsys, mode):
    get, event, rows, _, _ = fixture(1)
    for key, value in zip(("PR_NUMBER", "PR_BASE", "PR_HEAD", "PR_COUNT"), event):
        monkeypatch.setenv(key, str(value))
    if mode == "missing":
        rows[0]["commit"]["message"] = NAME + ADDRESS

    def read(route):
        if mode == "error":
            raise OSError(NAME + ADDRESS)
        return get(route)

    monkeypatch.setattr(dco, "get", read)
    assert dco.main() == (0 if mode == "pass" else 1)
    out, err = capsys.readouterr()
    assert out.startswith("DCO ") and not err and NAME not in out and ADDRESS not in out


@pytest.mark.parametrize("status,length", [(200, "2"), (200, "3"), (206, "2"), (302, "2")])
def test_get_only_complete_responses(monkeypatch, status, length):
    connection = Mock()
    response = connection.getresponse.return_value
    response.status = status
    response.read.return_value = b"[]"
    response.getheader.return_value = length
    monkeypatch.setattr(dco.http.client, "HTTPSConnection", lambda *a, **kw: connection)
    monkeypatch.setenv("GITHUB_REPOSITORY", "sample/project")
    monkeypatch.setenv("GH_TOKEN", "generated")
    if status == 200 and length == "2":
        assert dco.get("/pulls/7") == []
    else:
        with pytest.raises(ValueError):
            dco.get("/pulls/7")
    assert connection.request.call_args.args == ("GET", "/repos/sample/project/pulls/7")
    connection.close.assert_called_once()
