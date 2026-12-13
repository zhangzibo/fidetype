# In-process Python transport (experimental)

Use `fidetype.inprocess.InProcessStream` when one producer and one consumer run
in different threads of the same Python process. Send NTS input events as JSON
objects with string keys at every depth. This also applies to extension fields
and objects inside arrays. Each n-best score must fit a finite floating-point
number. The consumer receives independent dictionaries in
send order, in the same form as `fidetype.open_stream` yields for a JSONL file.

```python
from concurrent.futures import ThreadPoolExecutor
from fidetype.inprocess import InProcessStream

stream = InProcessStream(capacity=1)

def produce():
    with stream.writer() as writer:
        writer.send({"type": "header", "spec_version": "1.0", "vocab_type": "char",
                     "vocab": ["", "x"], "blank_id": 0})
        writer.send({"type": "frame", "t": 0, "log_probs": [None, 0]})

with ThreadPoolExecutor(max_workers=1) as pool:
    producer = pool.submit(produce)
    with stream.reader() as reader:
        kinds = [event["type"] for event in reader]
    producer.result()
assert kinds == ["header", "frame", "end"]
```

On successful exit, the writer context sends `end` if the producer has
not already sent it.
A new header before end starts a fresh frame clock and ID scope. Normal
boundaries pass through to the consumer. To apply a trust policy, pass each
event to `TrustLayer.push` in order, including the end.

A producer exception, an invalid event, explicit `cancel()`, or early exit
from the reader context discards queued input and wakes waiting threads.
The reader raises `StreamLost` on loss. A consumer maintaining a trust layer
must call `layer.abort_utterance()` for the affected session on loss or early
exit. Previously delivered decisions still stand. Use the endpoint contexts
so that an abandoned reader or failed producer releases its peer.

The defaults allow 64 queued events, 1 MiB of encoded JSON per event and
65,536 distinct hypothesis and intent IDs combined per header. The byte limit
applies to queue admission. Encoding an event can temporarily use more memory,
including for an event the writer rejects. A full queue
blocks the producer. An invalid or oversized event raises `ValueError` at the
writer and cuts the stream. These checks reuse SDK format and ordering rules.
The channel has no persistence, reconnect or cross-process delivery. Private
local correction events belong in the application's dedicated local sink.
