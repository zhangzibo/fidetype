"""Generate an MNE RawArray, decode it to NTS, then read the NTS with the collector."""

from __future__ import annotations

import argparse
from collections import Counter
from contextlib import closing
from pathlib import Path

import mne

import fidetype.trust as ft
from fidetype.adapters.mne_raw import MNERawSource
from fidetype.collector.receivers import FileReceiver
from fidetype.conformance import check_file
from fidetype.live.model import load_model, resolve_asset
from fidetype.live.runner import LiveDecoder, make_writer
from fidetype.live.synthetic import KEYPRESS, SEGMENT_END, SyntheticTypist


def generated_raw() -> mne.io.RawArray:
    typist = SyntheticTypist(seed=7)
    utterances = list(typist.utterances(2))
    names = [f"synthetic-{n}" for n in range(typist.channels)]
    info = mne.create_info(names, typist.sample_rate, "misc")
    raw = mne.io.RawArray(typist.render(utterances).T, info, first_samp=500, verbose=False)
    markers = [(t, KEYPRESS) for u in utterances for t in u.key_times]
    markers.extend((u.t_end, SEGMENT_END) for u in utterances)
    raw.set_annotations(mne.Annotations([t for t, _ in markers], 0, [m for _, m in markers]))
    return raw


def decode_raw(raw, out: Path, model_spec, guard_spec, *, channels=None,
               timing=None, segment_s=None, synthetic=False) -> dict[str, int]:
    source = MNERawSource(raw, channels=channels, chunk_samples=19)
    if synthetic:
        source.info["meta"]["fidetype.synthetic"] = True
    model = load_model(model_spec)
    guard = ft.load(resolve_asset(guard_spec, ".guard.json"))
    decoder = LiveDecoder(model, guard, source, timing=timing, segment_s=segment_s)
    with closing(make_writer(str(out), model, source.info, guard, "mne-raw", timing)) as writer:
        decoder.writer = writer
        stats = decoder.run()

    failures = check_file(out).failures("trust-ready")
    if failures:
        raise ValueError(f"NTS failed conformance: {failures}")
    receiver = FileReceiver("mne", [out], log=print)
    counts: Counter[str] = Counter()
    receiver.start()
    try:
        while not receiver.done:
            counts.update(event["type"] for _, event in receiver.poll(0))
    finally:
        receiver.stop()
    if (counts["header"], counts["frame"], counts["hypothesis"], counts["end"]) != (
        1, stats.frames, stats.decisions, 1
    ) or not stats.frames or not stats.decisions:
        raise ValueError("collector readback differs from the decoded stream")
    return {"frames": stats.frames, "decisions": stats.decisions, "end_records": counts["end"]}


def replay(out: Path) -> dict[str, int]:
    with generated_raw() as raw:
        return decode_raw(raw, out, "builtin:synthetic-keys", "builtin:synthetic-keys", synthetic=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="destination NTS JSON Lines file")
    parser.add_argument("--edf", type=Path, help="continuous EEG recording for fixed one-second segments")
    parser.add_argument("--model", help="live model card for the selected channels, units and rate")
    parser.add_argument("--guard", help="matching n-best guard configuration")
    parser.add_argument("--channel", action="append", help="channel name in model order (repeatable)")
    args = parser.parse_args()
    if args.edf:
        if not args.model or not args.guard:
            parser.error("--edf requires --model and --guard")
        if args.output.exists() or args.output.is_symlink():
            parser.error("choose a new output file for recorded EEG")
        with mne.io.read_raw_edf(args.edf, preload=False, verbose=False) as raw:
            result = decode_raw(raw, args.output, args.model, args.guard, channels=args.channel,
                                timing="fixed", segment_s=1.0)
    else:
        if args.model or args.guard or args.channel:
            parser.error("--model, --guard and --channel require --edf")
        result = replay(args.output)
    print(f"Read back {result['frames']} frames, {result['decisions']} hypotheses and one end record.")
