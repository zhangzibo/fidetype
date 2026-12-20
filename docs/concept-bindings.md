# Files, LSL and WebSocket

Use JSON Lines to record and replay a sequence of events. NPZ stores the frame core. Lab Streaming Layer (LSL) links live lab streams with clock correction. WebSocket carries events between a server and subscribers with sequencing and resume support.

**Example.** To replay an offer alongside its source frames, save the events in JSON Lines. For a live LSL stream lost halfway through an utterance, discard that utterance for final decisions and start with the header after reconnecting.

[Diagram: WebSocket input and output](../wiki/diagrams/index.html#s16)

## Related rules

[FIL-1](../spec/nts-1.0-rc5.md#81-files) requires NPZ to load with pickle disabled. [LSL-G2](../spec/nts-1.0-rc5.md#8-transport-bindings) defines the in-utterance loss and reconnect behavior.

## Next steps

[Connect an LSL source](lsl.md) or [read the WebSocket binding](../spec/feps/0004-nts-over-websocket.md). [All concept guides](concepts.md).
