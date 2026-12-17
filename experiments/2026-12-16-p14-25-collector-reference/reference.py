"""P14-25. Default to read-only inspection. Never rebuild profiles or decode inputs."""

import argparse
import _thread
from collections import Counter
import json
from math import sqrt
import os
from pathlib import Path
import sys
import tempfile
import threading
from unittest.mock import patch

from fidetype.collector import bench
from fidetype.collector.exporters import committed_text
from fidetype.utils.power import keep_awake


HERE = Path(__file__).resolve().parent
P308 = HERE.parent / "2026-11-17-p3-08-b2t25-collector-replay/results"
P1421 = HERE.parent / "2026-11-17-p14-21-edit8-rows/results/p14-21.json"
WORK = "implant-speech-websocket"
SEG = "max_frames = 4000\n"
MODELS = ("m4-13", "m4-12")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def lines(path):
    with path.open("rb") as stream:
        return [json.loads(line) for line in stream]


def selected(cache, events):
    # P3-08 inserted keys in session/index order. Verify each selected hypothesis.
    keys = list(cache)
    hypotheses = [e for e in events if e["type"] == "hypothesis"]
    require(len(keys) == 701 and len(hypotheses) == 120, "unexpected trial inventory")
    picked = [keys[round(i * 700 / 119)] for i in range(120)]
    for key, event in zip(picked, hypotheses, strict=True):
        require(event["is_final"] and event["nbest"] == cache[key], "hypothesis mismatch")
        require(sum(v == cache[key] for v in cache.values()) == 1, "ambiguous mapping")
    return picked


def inputs(root, edit, model):
    folder = root / f"r6-e{edit}" / "p3-08-collector-replay" / model
    work = folder / "run" / WORK
    profile = folder / "profile.json"
    require(profile.read_bytes() == (work / "profile.json").read_bytes(), "profile mismatch")
    require(read(profile)["guard"]["sheet"] == read(folder / "guard-sheet.json"), "sheet mismatch")
    expected = bench.config_toml("implant-speech", "websocket", "input.nts.jsonl", "", None, SEG)
    require((work / "collector.toml").read_text(encoding="utf-8") == expected, "collector config drift")
    events = lines(work / "input.nts.jsonl")
    require(events[0]["source"] == "p3-08/" + model and events[-1]["type"] == "end", "wrong stream")
    require(Counter(e["type"] for e in events) == dict(header=1, frame=26394, hypothesis=120,
                                                       segment_end=120, end=1), "incomplete input")
    step = segments = 0
    for event in events:
        if event["type"] == "frame":
            require(abs(event["t"] - (step * 0.08 + segments * 0.5)) < 1e-6, "frame timing")
            step += 1
        elif event["type"] == "segment_end":
            segments += 1
    return profile, events, selected(read(folder / "nbest-val_eval.json"), events)


def labels(keys, truth):
    result = []
    for key in keys:
        session, part, index, lookahead = key.split("|")
        require(part == "val_eval" and lookahead == "L0" and index.isdecimal(), "unexpected key")
        result.append(" ".join(truth[session][part][int(index)].split()))
    return result


def verify(work, report, truth=None):
    require(report["stop_reason"] == "max_streams" and not report["producer_errors"], "incomplete replay")
    require(report["decisions"] == report["segments"] == 120 and report["frames"] == 26394, "counts")
    out = work / "out"
    require((work / "input.nts.jsonl").read_bytes() == (out / "streams/bench.nts.jsonl").read_bytes(),
            "stream capture mismatch")
    rows = lines(out / "decisions.jsonl")
    require([r["utterance"] for r in rows] == list(range(120)), "decision sequence")
    require(Counter(r["action"] for r in rows) == report["actions"], "action totals")
    commits = [r for r in rows if committed_text(r) is not None]
    require(report["typed_only_commits"] and report["typed"] == report["committed"] == len(commits)
            and [t["decision"] for t in lines(out / "typed.jsonl")] == commits, "typed output")
    if truth is not None:
        require(len(truth) == 120, "missing labels")
        wrong = sum(committed_text(r).strip() != truth[r["utterance"]] for r in commits)
        require(wrong == report["wrong_commits"], "wrong count mismatch")


def cached(root, model, truth=None):
    profile, _, keys = inputs(root, 8, model)
    work = profile.parent / "run" / WORK
    report = read(work / "report.json")
    summary = read(root / "r6-e8/results" / f"{model}-summary.json")
    require(all(summary[k] == report[k] for k in ("actions", "wrong_commits", "decisions", "stop_reason",
                                                   "frames", "typed", "committed", "conformance"))
            and summary["latency_ms"] == report["latency_ms"]["stages"], "summary mismatch")
    verify(work, report, None if truth is None else labels(keys, truth))
    return summary


def preflight(root):
    checks = read(P1421)["details"]
    for model in MODELS:
        prep = checks["R6/" + model]["prep_check_ref"]
        folder = root / "r6-e12/p3-08-collector-replay" / model
        for name in ("nbest-val_eval.json", "nbest-val_select.json", "nbest-null-shuffled.json"):
            record = prep[name]
            require(record["same_keys"] and record["n"] == record["n_equal_lists"] == len(read(folder / name)),
                    "historical prep check failed")
        sheet = read(folder / "guard-sheet.json")
        for key in ("config_id", "commit_threshold"):
            require(prep["guard_sheet"][key] == [sheet[key]] * 2, "reference guard mismatch")
        require(prep["guard_sheet"]["controls_passed"] == [[True, True]] * 2
                and [c["passed"] for c in sheet["controls"]] == [True, True], "guard controls")
        cached(root, model)  # completeness only, no comparison before the reference passes
    return inputs(root, 12, "m4-13")


def monitor(scratch, finished):
    """A single scratch STOP ends this attempt. Only aggregate progress leaves scratch."""
    decisions = scratch / WORK / "out/decisions.jsonl"
    elapsed = 0
    while not finished.wait(5):
        if (scratch / "STOP").exists():
            _thread.interrupt_main()
            return
        elapsed += 5
        if elapsed % 120 == 0:
            try:
                with decisions.open("rb") as f:
                    count = sum(1 for _ in f)
            except OSError:
                count = "pending"
            print(f"elapsed_s={elapsed} decisions={count}", file=sys.stderr, flush=True)


def replay(scratch, profile, events, texts, seconds):
    with keep_awake() as held:
        require(held, "Windows keep-awake unavailable")
        print(f"keep_awake=on scratch={scratch.name}", file=sys.stderr, flush=True)
        finished = threading.Event()
        observer = threading.Thread(target=monitor, args=(scratch, finished), daemon=True)
        observer.start()
        try:
            with patch.dict(os.environ, {"NO_PROXY": "*", "no_proxy": "*"}):
                return bench.run("implant-speech", "websocket", scratch, profile_file=profile, events=events,
                                 texts=texts, seg_toml=SEG, timeout_s=seconds + 300).report
        finally:
            finished.set()
            observer.join()


def compare(old, new):
    result = {}
    for name in ("commit_rate", "wrong_commit_rate", "error_among_commits"):
        rates = []
        for row in (old, new):
            commits = row["actions"].get("COMMIT", 0)
            n = commits if name == "error_among_commits" else 120
            k = commits if name == "commit_rate" else row["wrong_commits"]
            rates.append(k / n if n else None)
        if None in rates:
            result[name] = {"rates": rates, "effect": None}
            continue
        n = old["actions"]["COMMIT"] if name == "error_among_commits" else 120
        p, q = rates
        z = 1.959963984540054
        half = z * sqrt(n * p * (1 - p) + z * z / 4) / (n + z * z)
        result[name] = {"rates": rates, "half_width": half, "effect": abs(p - q) >= half - 1e-12}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-with-authorized-labels", action="store_true",
                        help="Only after separate approval for derived texts.json and the long reference replay")
    args = parser.parse_args()
    require(all(os.environ.get(k) == v for k, v in
                [("HIP_VISIBLE_DEVICES", "-1"), ("CUDA_VISIBLE_DEVICES", "-1"), ("OMP_NUM_THREADS", "1")]),
            "CPU masks required")
    derived = (Path(os.getenv("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser() / "derived").resolve()
    root = derived / "p14-21"
    profile, events, keys = preflight(root)
    if not args.run_with_authorized_labels:
        print("Reference input and both edit-8 captures complete. No labels read or replay run.")
        return
    truth = read(derived / "m4-01-02-lookahead/texts.json")
    texts = labels(keys, truth)
    parent = Path(tempfile.gettempdir()).resolve()
    require(not any(parent.is_relative_to(p) for p in (HERE.parents[1], derived)), "unsafe scratch root")
    with tempfile.TemporaryDirectory(dir=parent, prefix="p14-25-") as tmp:
        scratch = Path(tmp)
        report = replay(scratch, profile, events, texts, 2171.5)
        print(json.dumps({k: report[k] for k in ("stop_reason", "decisions", "actions", "wrong_commits", "wall_s")}),
              file=sys.stderr, flush=True)
        verify(scratch / WORK, report, texts)
        require(report["actions"] == {"COMMIT": 16, "OFFER": 104} and report["wrong_commits"] == 3,
                "reference did not reproduce, no comparison")
        result = {"reference": {k: report[k] for k in ("actions", "wrong_commits", "wall_s")},
                  "reference_added_p95_ms": report["latency_ms"]["stages"]["added"]["p95"]}
        for model in MODELS:
            old = read(P308 / f"{model}-summary.json")
            new = cached(root, model, truth)
            result[model] = {"metrics": compare(old, new), "edit8_actions": new["actions"],
                             "edit8_wrong": new["wrong_commits"],
                             "added_p95_ms": [r["latency_ms"]["added"]["p95"] for r in (old, new)]}
    print(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    main()
