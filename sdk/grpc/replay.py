"""Serve canonical NTS protobuf events over a loopback gRPC channel."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
import sys

import grpc


@contextmanager
def serve(event_source, port=0):
    """Call event_source() per subscription. Yield the bound loopback port."""
    import replay_pb2_grpc

    class Replay(replay_pb2_grpc.ReplayServicer):
        def Subscribe(self, request, context):
            it = iter(event_source())
            try:
                while context.is_active():
                    try:
                        event = next(it)
                    except StopIteration:
                        return
                    yield event
            except (OSError, ValueError):
                context.abort(grpc.StatusCode.FAILED_PRECONDITION, "source recording could not be replayed")
            finally:
                close = getattr(it, "close", None)
                if close is not None:
                    close()

    with ThreadPoolExecutor(max_workers=4) as pool:
        server = grpc.server(pool, options=(("grpc.so_reuseport", 0),))
        replay_pb2_grpc.add_ReplayServicer_to_server(Replay(), server)
        address = server.add_insecure_port(f"127.0.0.1:{port}")
        server.start()
        try:
            yield address
        finally:
            server.stop(0).wait()


def from_files(paths):
    from google.protobuf.message import DecodeError
    from neuraltextstream.v1.event_pb2 import Event

    for path in paths:
        with path.open("rb") as source:
            # Default gRPC receive limit, also enforced here before allocating the entire file.
            data = source.read(4 * 1024 * 1024 + 1)
        if len(data) > 4 * 1024 * 1024:
            raise ValueError("event exceeds the replay message limit")
        try:
            event = Event.FromString(data)
        except DecodeError as exc:
            raise ValueError("invalid protobuf event") from exc
        if event.WhichOneof("body") is None:
            raise ValueError("file contains no supported Event body")
        yield event


def from_npz(path):
    """Send the header, dense frames and end exposed by the Python SDK's NPZ reader."""
    from fidetype import open_stream
    from google.protobuf.json_format import MessageToDict
    from neuraltextstream.v1 import core_pb2, options_pb2
    from neuraltextstream.v1.event_pb2 import Event

    vocab_types = {v.GetOptions().Extensions[options_pb2.json_value]: v.number
                   for v in core_pb2.VocabType.DESCRIPTOR.values if v.GetOptions().HasExtension(options_pb2.json_value)}
    for row in open_stream(path):
        event = Event()
        if row["type"] == "header":
            header = event.header
            vocab_type = row["vocab_type"]
            if vocab_type not in vocab_types:
                raise ValueError("unsupported protobuf vocabulary type")
            header.vocab_type = vocab_types[vocab_type]
            header.spec_version = row["spec_version"]
            header.source = row["source"]
            header.vocab.extend(row["vocab"])
            for field in ("blank_id", "frame_period", "latency"):
                if row.get(field) is not None:
                    setattr(header, field, row[field])
            header.meta.update(row["meta"])
            header.meta.SetInParent()
            if MessageToDict(header.meta) != row["meta"]:
                raise ValueError("metadata cannot round-trip through protobuf Struct")
        elif row["type"] == "frame":
            event.frame.t = row["t"]
            event.frame.log_probs.extend(float("-inf") if n is None else n for n in row["log_probs"])
        elif row["type"] == "end":
            event.end.SetInParent()
        else:
            raise ValueError("unexpected NPZ event")
        yield event


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stubs", type=Path, required=True, help="local output of generate.py")
    commands = parser.add_subparsers(dest="command", required=True)
    sender = commands.add_parser("serve", help="serve an SDK recording or serialized protobuf Events")
    inputs = sender.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--events", type=Path, nargs="+", help="serialized protobuf Event files in order")
    inputs.add_argument("--npz", type=Path, help="an NTS frame recording readable by fidetype.open_stream")
    sender.add_argument("--port", type=int, default=0)
    receiver = commands.add_parser("inspect", help="print event kinds from a fresh local subscription")
    receiver.add_argument("--port", type=int, required=True)
    receiver.add_argument("--timeout", type=float, default=10, help="RPC deadline in seconds")
    args = parser.parse_args()
    sys.path.insert(0, str(args.stubs.resolve()))
    if not 0 <= args.port <= 65535 or (args.command == "inspect" and args.port == 0):
        parser.error("invalid port")
    if args.command == "serve":
        from threading import Event

        if args.npz is not None and args.npz.suffix.lower() != ".npz":
            parser.error("--npz requires an NTS .npz file")
        def source():
            return from_npz(args.npz) if args.npz is not None else from_files(args.events)

        with serve(source, args.port) as port:
            print(f"127.0.0.1:{port}", flush=True)
            try:
                Event().wait()
            except KeyboardInterrupt:
                pass
    else:
        import replay_pb2_grpc
        from google.protobuf.empty_pb2 import Empty

        with grpc.insecure_channel(f"127.0.0.1:{args.port}") as channel:
            for event in replay_pb2_grpc.ReplayStub(channel).Subscribe(Empty(), timeout=args.timeout):
                print(event.WhichOneof("body"))


if __name__ == "__main__":
    main()
