"""Check the current epoch of a stopped, interrupted collector copy.

Supply the cumulative pair count at epoch entry from an independent checkpoint
for resumed epochs. Never infer it from potentially incomplete logs. Only the
saved prefix receives credit. This cannot prove liveness, WS agreement, process
continuity or shutdown gates, and never resumes or modifies the run.
"""

import argparse
import json
import math
from pathlib import Path
import runpy

schedule_for_checkpoint = runpy.run_path(
    str(Path(__file__).with_name("inspect_run.py"))
)["schedule_for_checkpoint"]


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate evidence field")
    return obj


def records(path, required, allowance):
    """Yield full records and mark a possible final torn append as None."""
    if not path.exists() and not required:
        return
    count = 0
    with path.open("rb") as stream:
        for line in stream:
            count += 1
            if count > required + allowance:
                raise ValueError("unexpected trailing evidence")
            if not line.endswith(b"\n"):
                if count <= required:
                    raise ValueError("torn checkpointed record")
                yield None
                return
            row = json.loads(line, object_pairs_hook=unique)
            if row is None:
                raise ValueError("null evidence row")
            yield row
    if count < required:
        raise ValueError("short checkpointed log")


def audit(root, epoch_start=None):
    checkpoint = root / "state.json"
    snapshot = checkpoint.read_bytes()
    state = json.loads(snapshot, object_pairs_hook=unique)
    total = schedule_for_checkpoint(state)
    epoch, completed = state["epoch"], state["completed"]
    if state["status"] not in ("running", "paused"):
        raise ValueError("expected interrupted or paused checkpoint")
    if epoch == 1 and epoch_start is None:
        epoch_start = 0
    if (type(epoch_start) is not int or not 0 <= epoch_start <= completed
            or (epoch == 1 and epoch_start != 0)):
        raise ValueError("need a verified cumulative count at epoch entry")
    work = root / f"epoch-{epoch}"
    saved = completed - epoch_start
    stride, ws, lsl = (6, 90, 180) if state["mode"] == "registered" else (1, 2, 3)
    # A resumed epoch inherits old counters until its first pair is saved.
    if saved or epoch == 1:
        last = max(0, saved - 1)
        if (state["source_resumes"] != last // ws or state["client_resumes"] != last // ws
                or state.get("lsl_resumes", 0) != last // lsl):
            raise ValueError("checkpoint reconnect counts disagree with schedule")

    pending = state["status"] == "running" and completed < total
    extra = 0
    torn = False
    decisions = records(work / "decisions.jsonl", 2 * saved, 2 if pending else 0)
    for index, row in enumerate(decisions):
        if row is None:
            torn = True
            break
        local, transport = divmod(index, 2)
        if (not isinstance(row, dict) or row.get("type") != "trust_decision"
                or row.get("is_final") is not True or row.get("action") != "COMMIT"
                or "ws_seq" in row or row.get("session") != ("ws/synthetic", "lsl/synthetic")[transport]
                or row.get("shown") != [chr(97 + (epoch_start + local) % 26)]
                or any(type(row.get(k)) is not int or row[k] != local for k in ("seq", "utterance"))):
            raise ValueError(f"unexpected decision at record {index + 1}")
        extra += local >= saved

    samples = len(range(0, saved, stride))
    allow_sample = extra == 2 and saved % stride == 0
    previous = -1
    missing = 0
    extra_sample = False
    for index, row in enumerate(records(work / "rss.jsonl", samples, int(allow_sample))):
        if row is None:
            torn = True
            break
        if not isinstance(row, list) or len(row) != 2:
            raise ValueError("invalid RSS record")
        elapsed, value = row
        if (type(elapsed) not in (int, float) or not math.isfinite(elapsed)
                or elapsed < 0 or elapsed < previous):
            raise ValueError("invalid RSS measurement order")
        previous = elapsed
        if value is not None and (type(value) not in (int, float)
                                  or not math.isfinite(value) or value <= 0):
            raise ValueError("invalid RSS value")
        if index < samples:
            missing += value is None
        else:
            extra_sample = True
    if checkpoint.read_bytes() != snapshot:
        raise ValueError("checkpoint changed during inspection")
    return dict(epoch=epoch, epoch_start=epoch_start, saved_pairs_in_epoch=saved,
                remaining_pairs=total - completed, saved_rss_rows=samples, unavailable_rss=missing,
                unsaved_decisions=extra, unsaved_rss=extra_sample, torn_append=torn,
                scope="current epoch file evidence only, no uninterrupted pass or resume clearance")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--epoch-start", type=int)
    args = parser.parse_args()
    try:
        print(json.dumps(audit(args.root, args.epoch_start), indent=2))
    except (OSError, ValueError, KeyError, TypeError, OverflowError) as error:
        parser.error(str(error) if type(error) is ValueError else "unreadable or invalid evidence")
