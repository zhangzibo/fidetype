"""Run `python -B tools/typing/check_timing.py feedback.jsonl` with Fidetype installed.

Read one complete local typing UI JSONL file, never a managed feedback store.
Entry IDs within a page and revision IDs within an entry must start at zero
and have no gaps. The file cannot reveal a missing tail.
Each (page_session, entry) counts once at its highest revision. Edits must
preserve the decision and check. Count links as recorded, even when rounded
leads straddle the configured cutoff or the source was untrusted.

Lead is the recorded segment start minus prompt time. Pool signed values
from both link states, excluding nulls. Percentiles use nearest rank
(one-based ceil(p * n)), with null statistics for no measured leads.
This describes saved links only. It cannot verify hardware clocks or set a margin.
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from fidetype.typing_ui.feedback import ACTIONS, PROMPTED_TRUTH, RECORD_SCHEMA, label_for


def _require(ok: bool) -> None:
    if not ok:
        raise ValueError


def _object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj = dict(pairs)
    _require(len(obj) == len(pairs))
    return obj


def _digest(value: Any) -> bytes:
    # Reject nonfinite values anywhere and keep private strings out of the revision index.
    raw = json.dumps(value, sort_keys=True, allow_nan=False, ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).digest()


def _number(value: Any) -> bool:
    return type(value) in (float, int) and math.isfinite(value)


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _validate(row: dict[str, Any]) -> None:
    _require(row["schema"] == RECORD_SCHEMA and _text(row["page_session"]))
    for field in ("entry", "rev"):
        _require(type(row[field]) is int and row[field] >= 0)
    _require(_number(row["t"]) and isinstance(row["final_text"], str))
    d, shown = row["decision"], row["shown"]
    kind, action, choice = d["kind"], row["action"], row["choice"]
    commit = kind in ("full", "prefix")
    _require(commit or kind in ("offer", "abstain"))
    offers = ("OFFER", "OFFER_WORDS", "ASK")
    _require(d["action"] in ("ABSTAIN", "COMMIT", *offers))
    _require(not commit or d["action"] == "COMMIT")
    _require(kind != "offer" or d["action"] in offers)
    _require(_number(d["received"]) and isinstance(d["text_hidden"], bool))
    for field in ("t", "p_top1"):
        _require(d[field] is None or _number(d[field]))
    for field in ("seq", "n_words_committed", "n_words_top1"):
        _require(d[field] is None or (type(d[field]) is int and d[field] >= 0))
    for field in ("session", "utterance", "config_id"):
        _require(d[field] is None or type(d[field]) in (str, int))
    inp = d["input"]
    _require(inp is None or isinstance(inp, dict))
    start, end = (inp or {}).get("t_start"), (inp or {}).get("t_end")
    _require(start is None or _number(start))
    _require(end is None or _number(end))
    _require(start is None or end is None or start <= end)

    committed, choices = shown["committed"], shown["choices"]
    _require(committed is None or _text(committed))
    _require((committed is not None) == (commit and not d["text_hidden"]))
    for values in (choices, shown["guesses"]):
        _require(isinstance(values, list) and all(_text(x) for x in values))
    _require(bool(choices) == (kind == "offer" and not d["text_hidden"]))
    _require(action in ACTIONS and (action == "none") == (row["rev"] == 0))
    if action == "chose_offer":
        _require(type(choice) is int and 0 <= choice < len(choices))
        _require(row["final_text"] == choices[choice])
    else:
        _require(choice is None)
        if action in ("accepted", "corrected", "typed_myself"):
            _require(commit == (action != "typed_myself"))
        if action in ("corrected", "typed_myself"):
            _require(_text(row["final_text"]))
        else:
            _require(row["final_text"] == ("" if action == "deleted" else committed or ""))
    expected = label_for(kind, action, committed=committed, choices=choices, choice=choice, text=row["final_text"])
    _require(_digest(row["label"]) == _digest(expected))

    if "check" not in row:
        return
    check = row["check"]
    _require(_text(check["id"]) and _text(check["prompt"]))
    _require(check["source"] == PROMPTED_TRUTH and check["truth"] == " ".join(check["prompt"].split()))
    wrong = label_for(kind, "corrected", committed=committed, text=check["truth"])["wrong"]
    _require(check["truth_wrong"] is None or type(check["truth_wrong"]) is int)
    _require(check["truth_wrong"] == wrong)
    link, lead = check["link"], check["lead_s"]
    _require(link in ("sure", "uncertain"))
    if lead is None:
        _require(link == "uncertain")
    else:
        _require(start is not None and end is not None and _number(lead))
        # Arrival mapping rounds the legacy prompt to ms before testing eligibility.
        _require(lead >= (-0.0005 if link == "uncertain" else 0))
        # The session saves seconds to four decimal places. Never round an invalid input into range.
        _require(lead == round(lead, 4) and math.isfinite(lead * 1000))


def summarize(path: Path) -> dict[str, Any]:
    """Validate the full writer history before releasing any counts."""
    _require(path.suffix.lower() != ".ftfeedback" and not path.drive.startswith("\\\\") and path.is_file())
    decisions: dict[tuple[str, int], bytes] = {}
    revisions: dict[tuple[str, int], dict[int, bytes]] = {}
    checks: set[tuple[str, str]] = set()
    leads: list[float] = []
    sure = 0
    with path.open("r", encoding="utf-8") as lines:
        for line in lines:
            row = json.loads(line, object_pairs_hook=_object)
            digest = _digest(row)
            _validate(row)
            key = row["page_session"], row["entry"]
            history = revisions.setdefault(key, {})
            _require(history.setdefault(row["rev"], digest) == digest)
            fixed = _digest([row["decision"], row["shown"], row.get("check")])
            if key in decisions:
                _require(decisions[key] == fixed)
                continue
            # All revisions share the same timing, including the highest revision.
            decisions[key] = fixed
            if "check" in row:
                check = row["check"]
                identity = row["page_session"], check["id"]
                _require(identity not in checks)
                checks.add(identity)
                sure += int(check["link"] == "sure")
                if check["lead_s"] is not None:
                    leads.append(round(check["lead_s"] * 1000, 1))

    _require(bool(decisions) and all(max(h) + 1 == len(h) for h in revisions.values()))
    # n distinct nonnegative IDs below n cover 0..n-1, regardless of arrival order or the largest ID.
    counts = Counter(page for page, _ in decisions)
    _require(all(entry < counts[page] for page, entry in decisions))
    leads.sort()
    n = len(leads)
    return {
        "decisions": len(decisions), "checks": len(checks), "sure": sure, "uncertain": len(checks) - sure,
        "missing_lead": len(checks) - n,
        "lead_ms": {
            "min": leads[0] if n else None, "p50": leads[(50 * n - 1) // 100] if n else None,
            "p95": leads[(95 * n - 1) // 100] if n else None, "max": leads[-1] if n else None,
        },
    }


def main(args: list[str]) -> int:
    try:
        _require(len(args) == 1)
        report = json.dumps(summarize(Path(args[0])), allow_nan=False)
    except (OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError):
        # Even parser and OS exception messages can include private input.
        print("Invalid or unreadable feedback.", file=sys.stderr)
        return 2
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
