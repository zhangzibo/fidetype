"""Read-only check of the ten completed commit-guard ledgers against their final checkpoints.

Run with a trusted, offline copy of the completed job directory. Only aggregate counts go to stdout.
"""

import argparse
import json
import pickletools
import re
import zipfile
from collections import deque
from pathlib import Path

from fidetype.trust.provenance import read_entries, verify


HERE = Path(__file__).resolve().parent


def checkpoint_anchor(path: Path) -> dict:
    """Read the literal final anchor from the runner's protocol-2 torch.save layout without unpickling it."""
    with zipfile.ZipFile(path) as archive:
        members = [m for m in archive.namelist() if m.endswith("/data.pkl")]
        if len(members) != 1:
            raise ValueError("missing or ambiguous state metadata")
        with archive.open(members[0]) as stream:
            # cg.py writes a top-level dictionary, with the anchor as its last key. Ignore memo writes.
            # Keep just the suffix. No GLOBAL, REDUCE, BUILD or tensor storage is loaded or executed.
            ops = ((op.name, arg) for op, arg, _ in pickletools.genops(stream) if op.name not in ("BINPUT", "LONG_BINPUT"))
            if [next(ops, None) for _ in range(3)] != [("PROTO", 2), ("EMPTY_DICT", None), ("MARK", None)]:
                raise ValueError("unsupported state format")
            tail = list(deque(ops, maxlen=12))
            if stream.read(1):
                raise ValueError("unexpected trailing data")
    # Refuse other serializations instead of searching checkpoint contents for a hash-like string.
    match tail:
        case [("BINUNICODE", "anchor"), ("EMPTY_DICT", None), ("MARK", None),
              ("BINUNICODE", "ledger_id"), ("BINUNICODE", ledger_id),
              ("BINUNICODE", "seq"), ("BININT1" | "BININT2" | "BININT", seq),
              ("BINUNICODE", "hash"), ("BINUNICODE", digest),
              ("SETITEMS", None), ("SETITEMS", None), ("STOP", None)]:
            if ledger_id and seq >= 0 and re.fullmatch(r"[0-9a-f]{64}", digest):
                return {"ledger_id": ledger_id, "seq": seq, "hash": digest}
    raise ValueError("unsupported or missing final anchor")


def audit_run(run: Path, sessions: list[str]) -> int:
    result = json.loads((run / "result.json").read_bytes())
    final = f"ckpt-{len(sessions):03d}"
    if (result["run"] != run.name or result["sessions"] != sessions
            or (run / "LATEST").read_text(encoding="utf-8").strip() != final):
        raise ValueError("run result or checkpoint does not match the completed sessions")
    anchor = checkpoint_anchor(run / final / "state.pt")
    entries = read_entries(run / "ledger.jsonl")
    verified = verify(entries, expected_head=anchor)
    if (not verified.ok or verified.head_seq != anchor["seq"]
            or entries[0]["body"]["ledger_id"] != anchor["ledger_id"]):
        raise ValueError("ledger failed anchored verification")
    return verified.n_entries


def audit(out: Path) -> dict:
    if not (out / "DONE").is_file():
        raise ValueError("completed job required")
    planned = json.loads((HERE / "config.json").read_bytes())["runs"]
    report = json.loads((out / "summary.json").read_bytes())
    if report["status"] != "done" or sorted(report["runs_done"]) != sorted(planned) or report["runs_not_run"]:
        raise ValueError("complete run inventory required")
    sessions = [f"S{n:02d}" for n in range(9, 45)]  # plan section 6, every arm and seed
    verified = entries = 0
    for name in planned:
        try:
            entries += audit_run(out / "runs" / name, sessions)
        except (OSError, EOFError, AttributeError, KeyError, IndexError, TypeError, ValueError, zipfile.BadZipFile):
            continue  # No file paths, verifier diagnostics or ledger fields in public output.
        verified += 1
    return {"runs": len(planned), "verified": verified, "failed": len(planned) - verified, "verified_entries": entries}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("completed_job", type=Path)
    args = parser.parse_args(argv)
    try:
        result = audit(args.completed_job)
    except (OSError, KeyError, ValueError, TypeError):
        print(json.dumps({"error": "completed job inventory unavailable or invalid"}))
        return 1
    print(json.dumps(result))
    return int(result["failed"] != 0)


if __name__ == "__main__":
    raise SystemExit(main())
