"""Receive plain-text P3Speller selections from BCI2000 DestinationAddress over UDP."""

import argparse
import math
import socket
import sys
import time
from pathlib import Path

from fidetype import __version__
from fidetype.writer import StreamWriter, stream_meta


ADAPTER_INFO = {
    "id": "bci2000-speller", "kind": "decoder-output", "signal": "eeg", "status": "experimental",
    "target": "BCI2000 P3SpellerTask DestinationAddress", "support": "synthetic-only", "transport": ["udp"],
    "licence": "Adapter Apache-2.0. BCI2000 runs separately under its GPL licence.",
    "docs": "docs/toolkit-inputs.md#bci2000", "tests": ["tests/test_toolkit_inputs.py"],
    "real_data_evidence": [], "test_covers": "Generated P3Speller_Output datagrams over IPv4 loopback.",
    "frame_clock": "UDP selections produce hypotheses and segment ends. There are no logit frames to check.",
    "limits": "Plain text selections only. No native BCI2000 or device validation. UDP can lose or reorder selections.",
}


def selection(packet: bytes) -> str | None:
    """One literal Enter field. Ignore speller commands and unsupported datagrams."""
    prefix = b"P3Speller_Output "
    if not packet.startswith(prefix) or not packet.endswith(b"\r\n"):
        return None
    try:
        text = packet[len(prefix):-2].decode("utf-8")
    except UnicodeDecodeError:
        return None
    if not text or not text.isprintable() or "<" in text or ">" in text:
        return None
    return text


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="new NTS JSON Lines file")
    parser.add_argument("--port", type=int, default=3582)
    parser.add_argument("--decoder-version", required=True, help="version of the sending speller")
    parser.add_argument("--duration", type=float, help="seconds to listen (default: until Ctrl+C)")
    parser.add_argument("--max-selections", type=int, help="stop after this many plain-text selections")
    args = parser.parse_args(argv)
    if not 0 <= args.port <= 65535:
        parser.error("UDP port must be in 0..65535")
    if args.duration is not None and (not math.isfinite(args.duration) or args.duration <= 0):
        parser.error("duration must be positive and finite")
    if args.max_selections is not None and args.max_selections < 1:
        parser.error("max-selections must be positive")
    meta = stream_meta(modality="eeg", language="und", decoder_name="BCI2000 P3SpellerTask",
                       decoder_version=args.decoder_version,
                       adapter_name="bci2000-speller", adapter_version=__version__, stream_id="auto")
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("127.0.0.1", args.port))
        sock.settimeout(.2)
        with args.out.open("x", encoding="utf-8") as out, StreamWriter(
            out, vocab=[], blank_id=None, source="BCI2000 P3Speller", meta=meta
        ) as writer:
            print(f"Listening on 127.0.0.1:{sock.getsockname()[1]}", file=sys.stderr, flush=True)
            start = time.monotonic()
            accepted = 0
            try:
                while args.duration is None or time.monotonic() - start < args.duration:
                    try:
                        packet, _ = sock.recvfrom(65535)
                    except socket.timeout:
                        continue
                    text = selection(packet)
                    if text is not None:
                        writer.hypothesis([text], is_final=True, score_semantics="none")
                        writer.segment_end(unit="utterance")
                        accepted += 1
                        if accepted == args.max_selections:
                            break
            except KeyboardInterrupt:
                pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
