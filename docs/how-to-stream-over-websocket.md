# Stream over WebSocket

Start two terminals in the repository root with Fidetype and its `ws` extra installed. In the first terminal, generate the demo streams and their matching trust configuration in a fresh directory.

```sh
fidetype demo --write-streams how-to-ws
```

Start the server in that terminal. It listens on the loopback address, applies the demo decoder and prints decisions as JSON Lines.

```sh
fidetype ws run --config how-to-ws/trust-config-demo.json --decoder demo --max-attempts 1
```

When the server reports that it is listening, send one generated stream from the second terminal.

```sh
fidetype ws replay-to-ws how-to-ws/demo-00-strong.jsonl --url ws://127.0.0.1:8765/nts --speed 0
```

The sender reports how many events and frames it sent. Look for a final `trust_decision` in the server terminal. Press Ctrl+C there when finished.

To receive decisions in another terminal, start `fidetype ws subscribe --url ws://127.0.0.1:8765/decisions` before replaying the stream. A browser client can subscribe to the same channel. [Browser subscriber example](../examples/ws-browser/index.html)
