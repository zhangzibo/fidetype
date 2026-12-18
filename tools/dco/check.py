"""Read GitHub PR metadata only. No author fields or message text in output."""

import http.client
import json
import os
import re
import sys


def require(condition):
    if not condition:
        raise ValueError("incomplete or inconsistent PR metadata")


def signed(commit):
    """Require a complete, single-line author sign-off in the last trailer block."""
    author = commit["author"]
    name, address = author["name"], author["email"]
    require(isinstance(name, str) and name and name.strip() == name
            and not re.search(r"[<>\x00-\x1f\x7f]", name))
    require(isinstance(address, str) and re.fullmatch(r"[^<>\s@\x00]+@[^<>\s@\x00]+", address))
    message = commit["message"]
    require(isinstance(message, str) and "\x00" not in message and not commit.get("truncated"))
    lines = message.replace("\r\n", "\n").rstrip(" \t\n").split("\n")
    start = len(lines)
    while start and lines[start - 1].strip(" \t"):
        start -= 1
    if start < 2 or not any(line.strip() for line in lines[:start - 1]):
        return False

    expected = f"{name} <{address}>"
    trailers = []
    for line in lines[start:]:
        if line.startswith((" ", "\t")) and trailers:
            # Continuations are part of the preceding value. A folded or
            # annotated identity is not the exact author sign-off.
            trailers[-1] = False
            continue
        field = re.fullmatch(r"([A-Za-z0-9-]+):[ \t]*(.*)", line)
        if not field:
            return False
        trailers.append(field[1].lower() == "signed-off-by" and field[2].rstrip(" \t") == expected)
    return any(trailers)


def sha(value):
    require(isinstance(value, str) and re.fullmatch("[0-9a-f]{40}", value))
    return value


def membership(get, base, head, count):
    # One immutable comparison, without pagination. Both endpoints cap the
    # supported range at 250 here. Only the commit IDs are needed from it.
    comparison = get(f"/compare/{base}...{head}")
    rows = comparison["commits"]
    require(comparison["base_commit"]["sha"] == base and not comparison.get("truncated")
            and type(comparison["total_commits"]) is int and comparison["total_commits"] == count
            and type(comparison["ahead_by"]) is int and comparison["ahead_by"] == count
            and isinstance(rows, list) and len(rows) == count)
    expected = {sha(row["sha"]) for row in rows if not row.get("truncated")}
    require(len(expected) == count and head in expected and base not in expected)
    return expected


def check(get, number, base, head, count):
    """Bind all pages to one event. GitHub's PR commits endpoint caps at 250."""
    require(type(number) is int and number > 0 and type(count) is int and 1 <= count <= 250)
    sha(base)
    sha(head)
    route = f"/pulls/{number}"

    def snapshot():
        pr = get(route)
        require(pr["number"] == number and pr["base"]["ref"] == "main"
                and pr["base"]["sha"] == base and pr["head"]["sha"] == head
                and type(pr["commits"]) is int and pr["commits"] == count and not pr.get("truncated"))

    snapshot()
    expected = membership(get, base, head, count)
    seen = set()
    missing = 0
    for offset in range(0, count, 100):
        rows = get(f"{route}/commits?per_page=100&page={offset // 100 + 1}")
        require(isinstance(rows, list) and len(rows) == min(100, count - offset))
        for row in rows:
            key = sha(row["sha"])
            require(key not in seen and not row.get("truncated"))
            seen.add(key)
            if not signed(row["commit"]):
                missing += 1
    # Snapshots alone cannot catch a temporary force push between pages.
    require(seen == expected)
    snapshot()
    return missing


def get(route):
    repo = os.environ["GITHUB_REPOSITORY"]
    require(re.fullmatch(r"[\w.-]+/[\w.-]+", repo, re.ASCII))
    connection = http.client.HTTPSConnection("api.github.com", timeout=20)
    try:
        connection.request("GET", f"/repos/{repo}{route}", headers={
            "Authorization": "Bearer " + os.environ["GH_TOKEN"],
            "User-Agent": "fidetype-dco",
            "Accept": "application/vnd.github+json",
        })
        response = connection.getresponse()
        require(response.status == 200)
        data = response.read(16_000_001)
        length = response.getheader("Content-Length")
        require(len(data) <= 16_000_000 and (length is None or int(length) == len(data)))
        return json.loads(data)
    finally:
        connection.close()


def main():
    try:
        count = int(os.environ["PR_COUNT"])
        missing = check(get, int(os.environ["PR_NUMBER"]), os.environ["PR_BASE"],
                        os.environ["PR_HEAD"], count)
    except Exception:
        print("DCO failed. Could not verify the complete commit list for this PR revision.")
        return 1
    if missing:
        print(f"DCO failed. {missing} of {count} commits lack a matching author sign-off. "
              "See CONTRIBUTING.md section 9.")
        return 1
    print(f"DCO passed for all {count} commits.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
