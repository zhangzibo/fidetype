"""Replay three local adapter exports through one Collector and open the typing page."""

from __future__ import annotations

import argparse
import json
import shutil
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from fidetype.adapters import b2t25, kt_semg, spanishbcbl_meg
from fidetype.collector.config import parse
from fidetype.collector.service import Collector
from fidetype.conformance.io import load_stream, write_jsonl
from fidetype.demo.live.keys import key_nbest
from fidetype.lm import ctc_prefix_beam_search
from fidetype.streams.spec import NeuralTextStream
from fidetype.trust.types import from_lm_hypotheses
from fidetype.writer import hypothesis_event


def check_adapter(stream, adapter, modality, vocab_type, vocab, blank):
    if (stream.meta.get("adapter.name") != adapter or stream.meta.get("device.modality") != modality
            or stream.vocab_type != vocab_type or stream.vocab != list(vocab) or stream.blank_id != blank):
        raise ValueError(f"expected a {modality} export from {adapter} with its native vocabulary")
    if not stream.n_frames:
        raise ValueError(f"empty {modality} segment")


def check_implant_trial(path):
    # A complete single-trial export from make_b2t25_published.py. In particular,
    # do not replay the benchmark action as a trust decision.
    with path.open(encoding="utf-8") as f:
        kinds = [json.loads(line)["type"] for line in f if line.strip()]
    if kinds[:1] != ["header"] or kinds[-2:] != ["hypothesis", "end"] or set(kinds[1:-2]) != {"frame"}:
        raise ValueError("implant input must contain one header, frames, one final hypothesis and end")
    trial = load_stream(path)
    check_adapter(trial.stream, b2t25.ADAPTER_NAME, "intracortical", "phoneme", b2t25.VOCAB, b2t25.BLANK_ID)
    hyp, = trial.events
    if hyp["is_final"] is not True:
        raise ValueError("implant input needs the decoder's final word hypothesis")


def decode_segment(path, device):
    stream = NeuralTextStream.from_npz(path)
    if device == "wrist":
        check_adapter(stream, kt_semg.ADAPTER_NAME, "emg", "key", kt_semg.KEY_VOCAB, None)
        candidates = key_nbest(stream).candidates
    else:
        check_adapter(stream, spanishbcbl_meg.ADAPTER_NAME, "meg", "char",
                      spanishbcbl_meg.VOCAB, spanishbcbl_meg.BLANK_ID)
        candidates = from_lm_hypotheses(ctc_prefix_beam_search(stream, n_best=8)).candidates
    items = [{"text": c.text, "score": c.score, "char_confidences": list(c.char_confidences),
              "logp_acoustic": c.logp_acoustic, "logp_lm": c.logp_lm} for c in candidates]
    hyp = hypothesis_event(items, id="final", is_final=True, t_start=stream.frame_times[0],
                           t_end=stream.frame_times[-1])
    return stream, hyp


def replay(implant, wrist, meg, trust, out):
    out = out.resolve()
    if out.is_relative_to(Path(__file__).resolve().parents[2]):
        raise ValueError("choose a new private output directory outside the repository")
    out.mkdir(parents=True, exist_ok=False)
    devices = {"implant": implant, "wrist": wrist, "meg": meg}
    decisions = out / "decisions.jsonl"
    with TemporaryDirectory(dir=out) as scratch:
        scratch = Path(scratch)
        receivers = {}
        for device, path in devices.items():
            nts = scratch / f"{device}.jsonl"
            if device == "implant":
                shutil.copyfile(path, nts)
                check_implant_trial(nts)
            else:
                stream, hyp = decode_segment(path, device)
                write_jsonl(stream, nts, events=[hyp])
            receivers[device] = {"type": "file", "paths": [str(nts)], "stream_id": "segment", "eof": "cut"}
        config = parse({
            "service": {"log": "quiet"},
            "receivers": receivers,
            "processors": {"check": {"type": "validate", "on_invalid": "cut"},
                           "trust": {"type": "trust", "config": str(trust.resolve()), "route": "hypothesis",
                                     "max_attempts": 1}},
            "exporters": {"log": {"type": "jsonl", "path": str(scratch / "decisions.jsonl")}},
            "pipelines": {"replay": {"receivers": list(devices), "processors": ["check", "trust"],
                                     "exporters": ["log"]}},
        })
        collector = Collector(config)
        collector.run()
        checks = collector.metrics()["pipelines"]["replay"]["processors"]["check"]
        if any(checks[k] for k in ("invalid_headers", "invalid_events", "invalid_decisions", "dropped_no_header")):
            raise ValueError("Collector validation failed during replay")
        log = scratch / "decisions.jsonl"
        events = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        sessions = Counter(e["session"] for e in events if e["type"] == "trust_decision" and e["is_final"])
        if sessions != Counter(f"{name}/segment" for name in devices):
            raise ValueError("expected one final Collector decision for each of the three sessions")
        log.rename(decisions)
    return decisions


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--implant", required=True, type=Path, help="B2T single-trial NTS JSONL with decoded words")
    parser.add_argument("--wrist", required=True, type=Path, help="KT-sEMG single-burst key frame NPZ")
    parser.add_argument("--meg", required=True, type=Path, help="SpanishBCBL single-segment character frame NPZ")
    parser.add_argument("--trust", required=True, type=Path, help="one frozen Collector trust configuration")
    parser.add_argument("--out", required=True, type=Path, help="new private directory outside the repository")
    parser.add_argument("--log-only", action="store_true", help="write the replay log and exit before opening the UI")
    args = parser.parse_args(argv)
    decisions = replay(args.implant, args.wrist, args.meg, args.trust, args.out)
    if args.log_only:
        return 0
    from fidetype.typing_ui.__main__ import main as ui

    return ui(["--decisions", str(decisions)])


if __name__ == "__main__":
    raise SystemExit(main())
