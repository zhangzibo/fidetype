"""Generated interop on the ordinary CLI and a client compiled from the public schemas."""

from contextlib import contextmanager
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

import fidetype
import grpc
from google.protobuf.empty_pb2 import Empty


HERE = Path(__file__).resolve().parent


class ReplayTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = Path(cls.tmp.name)
        cls.stubs = cls.root / "stubs"
        subprocess.run([sys.executable, "-IB", HERE / "generate.py", cls.stubs], check=True, timeout=20)
        sys.path.insert(0, str(cls.stubs))
        cls.addClassCleanup(sys.path.remove, str(cls.stubs))
        cls.cli = [sys.executable, "-IB", HERE / "replay.py", "--stubs", cls.stubs]

    @contextmanager
    def server(self, *args):
        log = self.root / "server.log"
        with log.open("wb") as out:
            proc = subprocess.Popen([*self.cli, "serve", *args], cwd=self.root, stdout=out)
            try:
                deadline = time.monotonic() + 10
                while proc.poll() is None and time.monotonic() < deadline:
                    lines = log.read_bytes().splitlines()
                    if lines:
                        address = lines[0].decode("ascii")
                        self.assertTrue(address.startswith("127.0.0.1:"))
                        yield address
                        return
                    time.sleep(0.02)
                self.fail("replay server failed to start")
            finally:
                proc.terminate()
                proc.wait(timeout=5)

    def test_sdk_npz_to_generated_client(self):
        from neuraltextstream.v1 import core_pb2
        from replay_pb2_grpc import ReplayStub

        recording = self.root / "generated.npz"
        stream = fidetype.make_stream([[float("-inf"), 0.0], [0.0, float("-inf")]], vocab=["_", "a"],
                                      frame_times=[0.25, 0.5], frame_period=0.25, blank_id=0,
                                      latency=0.0, meta={"generated": True}, source="fixture")
        fidetype.write_stream(stream, recording)
        expected = list(fidetype.open_stream(recording))
        with self.server("--npz", recording) as address, grpc.insecure_channel(address) as channel:
            for _ in range(2):
                received = list(ReplayStub(channel).Subscribe(Empty(), timeout=8))
                self.assertEqual([e.WhichOneof("body") for e in received], [r["type"] for r in expected])
                h = received[0].header
                self.assertEqual((list(h.vocab), h.vocab_type, h.source, h.frame_period),
                                 (expected[0]["vocab"], core_pb2.VOCAB_TYPE_CHAR, "fixture", 0.25))
                self.assertTrue(h.HasField("blank_id") and h.HasField("latency"))
                self.assertEqual((h.blank_id, h.latency), (0, 0.0))
                self.assertIs(h.meta["generated"], True)
                for msg, row in zip(received[1:-1], expected[1:-1], strict=True):
                    self.assertEqual(msg.frame.t, row["t"])
                    self.assertEqual(list(msg.frame.log_probs), [float("-inf") if x is None else x
                                                               for x in row["log_probs"]])
            inspected = subprocess.run([*self.cli, "inspect", "--port", address.split(":")[1]],
                                       capture_output=True, text=True, check=True, timeout=10)
            self.assertEqual(inspected.stdout.splitlines(), ["header", "frame", "frame", "end"])

    def test_generated_native_events_and_failed_call(self):
        from neuraltextstream.v1.core_pb2 import VOCAB_TYPE_OTHER
        from neuraltextstream.v1.event_pb2 import Event
        from replay_pb2_grpc import ReplayStub

        start = Event()
        start.header.spec_version = "1.0"
        start.header.vocab_type = VOCAB_TYPE_OTHER
        extension = Event()
        extension.unknown.type = "example.generated"
        extension.unknown.body.update({"flags": [True, False]})
        finish = Event()
        finish.end.SetInParent()
        events = [start, extension, finish]
        paths = [self.root / f"{i}.pb" for i in range(len(events))]
        for event, path in zip(events, paths, strict=True):
            path.write_bytes(event.SerializeToString())
        with self.server("--events", *paths) as address, grpc.insecure_channel(address) as channel:
            stub = ReplayStub(channel)
            self.assertEqual(list(stub.Subscribe(Empty(), timeout=5)), events)
            paths[1].write_bytes(b"invalid")
            call = stub.Subscribe(Empty(), timeout=5)
            self.assertEqual(next(call), start)
            with self.assertRaises(grpc.RpcError) as caught:
                list(call)
            self.assertEqual(caught.exception.code(), grpc.StatusCode.FAILED_PRECONDITION)
            paths[1].write_bytes(extension.SerializeToString())
            self.assertEqual(list(stub.Subscribe(Empty(), timeout=5)), events)

    def test_optional_header_and_unrepresentable_vocab(self):
        from replay_pb2_grpc import ReplayStub

        path = self.root / "no-blank.npz"
        stream = fidetype.make_stream([[0.0]], vocab=["key"], vocab_type="key", blank_id=None)
        fidetype.write_stream(stream, path)
        with self.server("--npz", path) as address, grpc.insecure_channel(address) as channel:
            stub = ReplayStub(channel)
            header = list(stub.Subscribe(Empty(), timeout=5))[0].header
            self.assertFalse(header.HasField("blank_id"))
            self.assertFalse(header.HasField("latency"))
            stream.version = "1.1"
            stream.vocab_type = "future-vocabulary"
            fidetype.write_stream(stream, path)
            with self.assertRaises(grpc.RpcError) as caught:
                next(stub.Subscribe(Empty(), timeout=5))
            self.assertEqual(caught.exception.code(), grpc.StatusCode.FAILED_PRECONDITION)


if __name__ == "__main__":
    unittest.main()
