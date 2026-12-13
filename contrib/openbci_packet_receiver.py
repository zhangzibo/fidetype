"""Replay OpenBCI GUI packet continuity through a collector pipeline."""

import argparse
import math
import sys
from collections import Counter
from contextlib import ExitStack
from decimal import Decimal, InvalidOperation
from pathlib import Path
from tempfile import TemporaryDirectory

from fidetype.adapters.openbci_gui import open_source
from fidetype.collector.exporters import StdoutExporter
from fidetype.collector.processors import ValidateProcessor
from fidetype.collector.receivers import Receiver, status
from fidetype.collector.service import Pipeline


def check_packet_stride(path):
    """Verify the adapter can infer the stride declared by this finite recording."""
    strides = {"Cyton": 1, "OpenBCI_GUI$BoardCytonSerial": 1,
               "Cyton+Daisy": 2, "OpenBCI_GUI$BoardCytonSerialDaisy": 2}
    board = None
    columns = None
    previous = None
    differences = Counter()
    with Path(path).open(encoding="utf-8", errors="replace") as recording:
        for line in recording:
            if line.startswith("%"):
                key, _, value = line.partition("=")
                if key.strip("% ").strip() == "Board":
                    if board is not None:
                        raise ValueError("duplicate board declaration")
                    board = value.strip()
                continue
            if not line.strip():
                continue
            fields = [field.strip() for field in line.split(",")]
            if columns is None:
                columns = fields
                if columns.count("Sample Index") != 1:
                    raise ValueError("expected one Sample Index column")
                index = columns.index("Sample Index")
                continue
            if len(fields) != len(columns):
                raise ValueError("incomplete sample")
            try:
                counter = Decimal(fields[index])
            except InvalidOperation:
                raise ValueError("invalid packet counter") from None
            if not counter.is_finite() or not 0 <= counter <= 255 or counter != int(counter):
                raise ValueError("invalid packet counter")
            current = int(counter)
            if previous is None and "Timestamp" in columns:
                if not math.isfinite(float(fields[columns.index("Timestamp")])):
                    raise ValueError("invalid initial timestamp")
            if previous is not None:
                differences[(current - previous) % 256] += 1
            previous = current
    stride = strides.get(board)
    if stride is None or previous is None:
        raise ValueError("expected samples from a recognized Cyton board")
    if differences and any(count >= differences[stride] for step, count in differences.items() if step != stride):
        raise ValueError("observed stride is ambiguous or conflicts with the declared board")


class OpenBCIPacketReceiver(Receiver):
    """One quality observation per source chunk, using the adapter's Cyton packet-loss count."""

    type = "openbci_packets"

    def __init__(self, path):
        super().__init__("packets", lambda message: print(message, file=sys.stderr))
        self.path = path
        self.source = None
        self.header_pending = True
        self.first_time = None

    def start(self):
        check_packet_stride(self.path)
        self.source = open_source(self.path, speed=0, chunk_s=0.1, on_drop="gap")
        if not self.source.info["meta"]["openbci.sample_index_checked"]:
            raise ValueError("a Cyton recording with a checked Sample Index is required")
        self.source.start()
        self.counts["streams"] += 1

    def poll(self, timeout):
        if self.done:
            return []
        if self.header_pending:
            self.header_pending = False
            self.counts["items"] += 1
            return [(self.name, {"type": "header", "spec_version": "1.0", "source": "openbci-packet-replay",
                                 "vocab": [], "vocab_type": "other", "blank_id": None,
                                 "meta": {"contrib.quality_measure": "received_sample_fraction"}})]
        chunk = self.source.poll(timeout)
        if chunk is None:
            self.done = True
            self.counts["ended_streams"] += 1
            self.counts["items"] += 1
            return [(self.name, {"type": "end"}), status(self.name, "closed")]
        received = len(chunk.times)
        if not received:
            return []
        if self.first_time is None:
            self.first_time = float(chunk.times[0])
        t = float(chunk.times[-1]) - self.first_time
        if not math.isfinite(t) or t < 0:
            raise ValueError("invalid recording time")
        missing = int(chunk.gap["missing_frames"]) if chunk.gap else 0
        items = [status(self.name, "gap", "sample index jump")] if missing else []
        items.append((self.name, {"type": "signal_quality", "t": t, "unit": "index",
                                  "value": received / (received + missing),
                                  "contrib.received_samples": received, "contrib.missing_samples": missing}))
        self.counts["items"] += 1
        return items

    def finish(self):
        if self.done or self.source is None:
            return []
        self.done = True
        return [status(self.name, "lost", "replay stopped before end")]

    def stop(self):
        self.done = True
        if self.source is not None:
            self.source.close()
            self.source = None


def replay(path):
    receiver = OpenBCIPacketReceiver(path)
    validator = ValidateProcessor("validate", receiver.log)
    sink = StdoutExporter("quality", receiver.log, types=["header", "signal_quality", "end"])
    pipeline = Pipeline("replay", [receiver], [validator], [sink])
    with ExitStack() as cleanup:
        cleanup.callback(receiver.stop)
        receiver.start()
        cleanup.callback(sink.stop)
        sink.start()
        try:
            while not pipeline.done:
                pipeline.step(0)
        finally:
            pipeline.finish()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--recording", type=Path, help="local OpenBCI GUI v5+ Cyton text file")
    inputs.add_argument("--demo", action="store_true", help="replay six generated samples with one missing packet")
    args = parser.parse_args()
    try:
        if args.demo:
            with TemporaryDirectory() as temp:
                path = Path(temp) / "generated.txt"
                path.write_text("%Board = Cyton\n%Sample Rate = 20 Hz\nSample Index, EXG Channel 0\n"
                                + "".join(f"{i}, 0\n" for i in (0, 1, 2, 4, 5, 6)), encoding="utf-8")
                replay(path)
        else:
            replay(args.recording)
    except (OSError, ValueError, OverflowError):
        parser.exit(1, "Cannot replay this recording. Check the file format, Cyton packet indices and clock.\n")


if __name__ == "__main__":
    main()
