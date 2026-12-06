"""Check a saved recalibration against held-out typing-page feedback, entirely offline."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from fidetype.trust import load
from fidetype.trust.update_hooks import TrustGuardUpdater, same_decoder
from fidetype.typing_ui.feedback import export_calibration, label_for, read_records
from fidetype.typing_ui.feedback_join import make_lookup, stream_source


class ReplayError(ValueError):
    """An input problem that can be reported without printing any user text."""


def _final_stream(path: Path):
    source = stream_source(path, final_only=True)
    if source.notes or not source.hyps or any(not h.nbest or not h.stream_id for h in source.hyps):
        raise ReplayError("Each input stream needs one header with a stream ID and scored final hypotheses.")
    return source


def _replay_records(feedback: Path):
    for record in read_records(feedback, strict=True):
        shown = record["shown"]
        expected = label_for(record["decision"]["kind"], record["action"], committed=shown.get("committed"),
                             choices=shown.get("choices", []), text=record["final_text"], choice=record.get("choice"))
        label = record.get("label")
        if not isinstance(label, dict) or any(key not in label or label[key] != value
                                              for key, value in expected.items()):
            raise ReplayError("A feedback label disagrees with the recorded page action.")
        # The exporter prefers prompted truth. An uncertain link leaves only the user's own action.
        if record.get("check") and record["check"].get("link") != "sure":
            del record["check"]
        yield record


def replay(feedback: Path, *, stream: Path, null_stream: Path, champion: Path, candidate: Path) -> dict:
    """Run one update check on fresh in-memory guards. The caller supplies a complete held-out block."""
    live, proposed = load(champion), load(candidate)
    if any(g.input_kind != "nbest" or g.commit_score is not None or g.offer_gates for g in (live, proposed)):
        raise ReplayError("Replay supports n-best sentence guards with a calibrated probability threshold "
                          "and no additional offer gate.")
    if not same_decoder(live, proposed) or live.language != proposed.language:
        raise ReplayError("The two guards must use the same decoder and language.")
    if (live.alpha, live.delta) != (proposed.alpha, proposed.delta):
        raise ReplayError("The two guards must use the same risk and confidence levels.")
    if live.config_id == proposed.config_id:
        raise ReplayError("The candidate must be a separate calibration.")
    source, null = _final_stream(stream), _final_stream(null_stream)
    if source.hyps[0].stream_id == null.hyps[0].stream_id:
        raise ReplayError("The check and null controls need separate streams.")
    if not {h.sha for h in source.hyps}.isdisjoint(h.sha for h in null.hyps):
        raise ReplayError("The check and null streams share a final hypothesis record.")
    lookup = make_lookup(source)
    rows = export_calibration(_replay_records(feedback), include_unknown=True)
    inputs, truths, rejected = [], [], []
    check_ids = set()
    for row in rows:
        if row["ref"]["config_id"] != live.config_id:
            raise ReplayError("A page decision does not identify the supplied champion.")
        x = lookup.decision_input(row)
        if x is None:
            raise ReplayError("Could not match a page decision: " + lookup.refused[-1]["reason"])
        match = lookup.joined[-1]
        if match["key"] != "hash" or row["ref"]["input"].get("stream_id") != source.hyps[0].stream_id:
            raise ReplayError("Each decision needs the original stream ID and hypothesis hash.")
        if match["where"] in check_ids:
            raise ReplayError("Two page entries refer to the same final hypothesis.")
        check_ids.add(match["where"])
        inputs.append(x)
        truths.append(row["text"])
        negative = (row["action"] == "deleted" and row["kind"] == "full"
                    and row["feedback_wrong"] == 1 and row["committed_text"])
        rejected.append([row["committed_text"]] if negative else None)
    if len(inputs) != len(source.hyps):
        raise ReplayError("The feedback does not cover every final hypothesis in the check stream.")

    updater = TrustGuardUpdater(live)
    if len(inputs) < updater.loop.n_check:
        raise ReplayError(f"The held-out block needs at least {updater.loop.n_check} decisions.")
    outcome = updater.propose(proposed, inputs, truths, check_rejected=rejected, kind="recalibration",
                              check_ids=[m["where"] for m in lookup.joined], null_inputs=[h.nbest for h in null.hyps])
    record = outcome.record
    return {"accepted": outcome.accepted, "reasons": list(outcome.reasons), "decisions": record.n_check,
            "known_text": sum(t is not None for t in truths),
            "rejection_only": sum(t is None and bool(r) for t, r in zip(truths, rejected)),
            "feasible": record.feasible, "block_commits": record.n_block_commits}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("feedback", type=Path, help="file from the typing page's --save-feedback")
    parser.add_argument("--stream", required=True, type=Path, help="original held-out n-best stream")
    parser.add_argument("--null-stream", required=True, type=Path, help="same decoder on separate null input")
    parser.add_argument("--champion", required=True, type=Path, help="saved guard used by the page")
    parser.add_argument("--candidate", required=True, type=Path, help="saved candidate for the same decoder")
    args = parser.parse_args(argv)
    try:
        result = replay(**vars(args))
    except ReplayError as exc:
        parser.exit(2, f"{exc}\n")
    except (ValueError, OSError, KeyError, TypeError):
        parser.exit(2, "Could not load or evaluate the supplied guard and stream files.\n")
    print(json.dumps(result, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
