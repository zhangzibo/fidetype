# Check event fields across transports

Use the same generated input to check a JSON Lines file, a Python queue,
local gRPC replay, WebSocket and Lab Streaming Layer (LSL). The tests
compare events before a trust policy processes them. They use temporary
files and loopback connections and need no device or recording.

## Run the comparison

From the repository root, use a Python 3.12 environment with the project
and its optional transport dependencies. LSL also needs a working
[native library](lsl.md).

```sh
python -m pip install -e ".[grpc,ws,lsl]" pytest grpcio-tools==1.85.1
python -I -B -m pytest -q -rs -p no:cacheprovider tests/test_transport_binding_conformance.py
```

Expect **12 passed, no skips** for coverage of all five paths. Check the
skip reasons when optional dependencies are missing. The gRPC tests
generate Python bindings in a temporary directory. The LSL tests start
a separate process with machine-local discovery. Use only generated
content because other local processes can see the loopback traffic.

## What the tests compare

Each input has a Unicode vocabulary, a blank token at index zero, zero
lookahead and nested metadata. A quality event with value zero separates
two dense frames. A trial boundary shares the later frame's time and
carries a reason. An explicit end closes the stream.

| Path | What to check |
| --- | --- |
| [JSON Lines](../spec/nts-1.0-rc5.md#81-files) | The reader preserves event order, fields and the distinction between zero and a null log probability. |
| [In-process queue](inprocess.md) | The bounded queue preserves the same events. An invalid frame raises a writer error, clears pending events and gives the reader `StreamLost`. |
| [gRPC replay](../sdk/grpc/README.md) | The collector maps binary negative infinity to JSON null and preserves explicit zero fields. An extension posing as a typed quality event cuts the subscription without releasing the end. |
| [WebSocket](../spec/nts-1.0-rc5.md#83-websocket-binding-nts-ws01-proposed-stable) | The sender sets `ws_seq` and `ws_t_sent`. The receiver checks the sequence and adds `ws_t_recv`. A batch with a sequence hole closes with code 1007 and delivers no part of that batch. |
| [LSL](../spec/nts-1.0-rc5.md#82-lsl-binding-nts-lsl01-proposed-stable) | JSON frames on the marker stream carry both the LSL timestamp and the original time in `t_source`. A heartbeat and a malformed marker are counted separately. Neither interrupts the following quality event. |

The comparison checks the transport fields before removing them and
restores each LSL frame's source time. It then compares every event with
the generated input. The invalid variant gives two tokens probability
one in the same frame. Delivery can succeed even though the probabilities
sum to two. For each path that delivers the bad frame, the receiving
side runs the [Core validator](conformance.md) and checks that normalization
fails. The queue rejects the frame during the send.

## Draft scope

[NTS 1.0 RC5, section 8](../spec/nts-1.0-rc5.md#8-transport-bindings)
proposes file, LSL and JSON WebSocket bindings for Stable status. These
tests cover JSON Lines and the LSL marker route. They make no claim
about legacy NPZ files or numeric LSL channels.

[Section 8.4](../spec/nts-1.0-rc5.md#84-bindings-not-in-10) excludes
the in-process API, gRPC, Arrow/Parquet, shared memory and BLE. The
queue and gRPC checks describe experimental Python behavior. Adopting
a binding requires a [spec proposal and maintainer review](../GOVERNANCE.md#4-spec-changes-feps)
under the [change process](../spec/nts-1.0-rc5.md#116-change-process-and-fep-lifecycle).
