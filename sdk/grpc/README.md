# Local gRPC replay

Replay an NTS frame recording to a generated gRPC client on the same machine. Each subscription starts at the beginning. The server sends one canonical `neuraltextstream.v1.Event` per response in source order. The experimental service has its own namespace, `fidetype.experimental.replay.v0`. [Service definition](replay.proto) · [NTS protobuf data model](../../spec/proto/README.md)

## Try a generated recording

From the repository root, use a disposable Python environment with Fidetype installed. Generate the Python messages and service bindings into a scratch directory.

```shell
python -m pip install . grpcio-tools==1.85.1
python sdk/grpc/generate.py generated-stubs
python -c "import fidetype as f; f.write_stream(f.make_stream([[0., float('-inf')]], vocab=['_', 'a'], source='generated'), 'example.npz')"
python sdk/grpc/replay.py --stubs generated-stubs serve --npz example.npz --port 50051
```

In another terminal using the same environment, inspect the stream.

```shell
python sdk/grpc/replay.py --stubs generated-stubs inspect --port 50051
```

This example prints `header`, `frame` and `end`. Ctrl+C stops the server. Omit `--port` on the server to have the OS choose a port and print its address.

## Consume the protobuf values

```python
import sys
import grpc
from google.protobuf.empty_pb2 import Empty

sys.path.insert(0, "generated-stubs")
from replay_pb2_grpc import ReplayStub

with grpc.insecure_channel("127.0.0.1:50051") as channel:
    for event in ReplayStub(channel).Subscribe(Empty(), timeout=10):
        if event.WhichOneof("body") == "frame":
            print(event.frame.t, list(event.frame.log_probs))
```

`--npz` reads the dense frame recording through `fidetype.open_stream`. The header carries the SDK's vocabulary, source, metadata and available timing fields. Metadata numbers follow the SDK's JSON parsing rules, including conversion to binary64 outside the JSON safe-integer range. A missing blank index stays absent, index zero stays present, and a zero-probability token has binary log probability `-inf`. A vocabulary type outside the protobuf enum causes the RPC to fail.

Producers that already emit protobuf can pass an ordered list such as `serve --events header.pb hypothesis.pb end.pb`. Each file holds one serialized NTS `Event`. This route carries text, intent, control and extension envelopes without a JSON conversion. In Python, `serve(event_source)` in [replay.py](replay.py) also accepts a factory that returns a fresh iterator of typed events per subscription. Put the generated bindings on the import path first. Use finite or promptly yielding sources so disconnect and shutdown can finish.

## Detect an incomplete replay

Supply complete, valid NTS inputs and keep them stable during replay. For [JSON Lines files](../../docs/stream-compatibility.md), `fidetype.open_stream` ignores lines after the first `end`. A typed `ReplayStub.Subscribe` call can still deliver another message or raise `grpc.RpcError` after `end`.

To follow the [collector receiver](../../src/fidetype/collector/grpc_receiver.py), hold back `end` until iteration finishes successfully. Only then pass it to the trust layer to finalize the open segment. If the RPC fails, `end` is missing, or any message follows `end`, the collector reports `lost`. In a custom consumer using `fidetype.TrustLayer`, call [`layer.abort_utterance(session_id)`](../../src/fidetype/trust/streaming.py) on loss to discard the unfinished segment. A fresh subscription starts over.

The listener binds IPv4 loopback. Other processes on the host can subscribe. Use generated or otherwise shareable examples. The [Collector gRPC receiver](../../docs/collector.md#read-a-local-grpc-replay) subscribes to this service. This prototype has no client authentication, encryption or resume cursor. Remote use and a standard wire binding remain open. [Current RC transport status](../../spec/nts-1.0-rc4.md)

Run the focused loopback checks with `python -IB sdk/grpc/test_replay.py`.
