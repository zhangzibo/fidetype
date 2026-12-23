# Local tool firewall prototype

Run the fake agent from a checkout with Fidetype installed.

```sh
python -I tools/ghost/firewall.py
```

The demo uses scripted error events, a virtual clock and in-memory tools.
It needs no device, account or network connection. Even the tool named
`publish` only appends a string to a local list.

For a comparison with a local language model, see the [advisory and enforced replay](ghost-agent-replay.md).

## Read the decision log

The JSON output includes a summary and one row per preview. Each row
contains the risk tier, decision and a generated mistake flag for scoring.
It omits tool names, arguments, results, call IDs, timestamps and signal
values. The wrapper itself does not print or save a log.

| Scripted previews | Do | Confirm | Block |
|---|---:|---:|---:|
| 5 correct | 2 | 2 | 1 |
| 4 planted mistakes | 1 | 1 | 2 |
| 9 total | 3 | 3 | 3 |

The missed mistake was a weak scripted error signal. Its probability of 0.03 fell below the undoable draft’s 0.10 confirmation threshold.
Confirmation holds the call. The demo never assumes a person corrected it.
These counts exercise the code and give no evidence of detector accuracy
or safety for live use.

## Connect a local host

Import `Firewall` from `fidetype.ghost.io.firewall`. The trusted host supplies
a registry of tool names mapped to `(risk, callable)`, a preview callback,
an event provider and a shared clock. Give the agent access only to
`call(name, argument)`. Both inputs must be plain strings. Keep the registry,
callbacks and tool implementations outside the agent's control.

1. The host previews the exact tool name and argument. Return `True` only
   when the preview is visible. The host must display the same meaning the
   tool gives the argument. The firewall blocks unknown tools and overlapping
   calls before preview.
2. The firewall creates a fresh call ID and reads the marker time. The
   trusted provider receives `read_event(call_id, t0)`. Collect the 800 ms
   EEG window from that marker. Use the same clock for all times. The
   default is `time.monotonic`. For LSL, pass its local clock instead.
3. Return a contract v1 error event with EEG as its only source. Set
   `provenance["call_id"]` to the supplied ID and use the `ai_action` marker.
   The [replay pipeline](../src/fidetype/ghost/io/pipeline.py) can carry the
   ID as provenance and supply the quality assessment. Return `None` on
   timeout. The synchronous host must bound its own wait.
4. The event must start at the marker and end at `t0 + 0.8`. Emission must
   follow window completion and cannot be in the future. This prototype
   allows at most 250 ms from window end to the dispatch check. A late
   emission cannot extend the deadline.

The [action gate](ghost-action-gate.md) routes a valid, good-quality event
using the registered tier. Failed previews, missing or mismatched events,
stale windows, missing or bad quality and abstentions require confirmation
for safe and undoable tools. They block irreversible tools.

By default, only `do` invokes the registered callable with the previewed string.
`Result.value` then contains its return value. A tool exception propagates
without a retry. There is no resume token. Every new attempt requires a new
preview and event, even for identical arguments.

The call ID correlates a response with a pending call. It cannot authenticate
an event producer. Use trusted local callbacks and independent permission
checks. This prototype cannot isolate untrusted code in the same process.

## Try independent approval

Run the example with generated evidence and an in-memory draft.

```sh
python -I -B tools/ghost/confirm_demo.py
```

The default holds the draft. To try an explicit approval on a trusted Windows desktop with classic Windows Console Host, run the following command.

```sh
python -I -B tools/ghost/confirm_demo.py --interactive
```

The example requests a dedicated foreground console. Review the tool, argument and risk. Type the displayed eight digits and press Enter within 30 seconds to approve. A mismatch, timeout, unsupported terminal or failure to display the full request prevents approval. The agent must have no access to that desktop or console. Do not use real credentials or sensitive text. A person who can see or control the desktop could approve the request.

The host can opt in by passing `confirm=terminal_confirm` from `fidetype.ghost.io.operator_prompt` to `Firewall` or the [MCP proxy](ghost-mcp.md). Use the default monotonic clock. Keep standard streams separate from the private console. The prompt handles short actions only. It displays escaped JSON and rejects oversized requests. Treat a held call as unresolved unless you receive a successful receipt.

A trusted custom callback receives a fresh `Challenge`. Only return `Approval(challenge, approved=True)` after independent approval of that exact request. Return `None` to decline. Bound the callback's wait. A valid approval keeps `decision="confirm"` and sets `confirmed=True`. The host invokes the tool once and returns its value. There is no approval endpoint for the agent.

Only a fresh, good-quality signal in the confirmation range can open the prompt. A block, failed preview, invalid signal, bad quality or abstention cannot open it. This example tests the software path. It provides no evidence that a muscle gesture can safely approve a call.
