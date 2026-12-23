# Try the local MCP firewall

Run these commands from a checkout with Fidetype installed in an isolated
Python environment. The demo uses the official Model Context Protocol
(MCP) Python SDK. It needs no account, model, camera or headset.

```sh
python -m pip install "mcp==1.26.0"
python -I -B tools/ghost/mcp_proxy.py --demo
```

The client starts a local proxy. The proxy opens a separate MCP session
with an in-memory tool server. Both connections use standard input and
output. No network listener starts. The fake tools only increment a
counter, including the tool named `publish`.

## Read the decision log

The JSON summary matches the [local firewall demo](ghost-firewall.md).
Each preview has a tier, a decision and a planted-mistake flag. The log
omits arguments, tool results, call IDs and error scores.

| Scripted previews | Do | Confirm | Block |
| --- | ---: | ---: | ---: |
| 5 correct | 2 | 2 | 1 |
| 4 planted mistakes | 1 | 1 | 2 |
| 9 total | 3 | 3 | 3 |

The client checks a numbered receipt for each invocation. One wrong draft
gets through. These scripted results test routing and give no evidence of
detector accuracy or safety for real tools.

## Run without a signal

Configure a local MCP client to launch the following command from the
checkout. Use the Python executable from the environment above.

```sh
python -I -B tools/ghost/mcp_proxy.py --serve
```

The client can list tools and call one with a single string field, for
example `{"argument":"blue"}`. The host fixes the tiers.

| Tool | Tier | Without evidence |
| --- | --- | --- |
| `find` | Safe | Confirm |
| `draft` | Undoable | Confirm |
| `publish` | Irreversible | Block |

With the default settings only `do` forwards the previewed call. A confirmation request holds it.
There is no approval or retry tool. Holds and blocks return an MCP error
result with a structured decision and a null invocation. An `unknown`
outcome means the backend may have acted before the receipt failed.
The proxy does not retry it.

A trusted host can opt into [independent approval](ghost-firewall.md#try-independent-approval) with `make_proxy(..., confirm=terminal_confirm)`. A confirmed invocation has `decision="confirm"`, a positive invocation receipt and `isError=false`. A hold keeps a null receipt and `isError=true`. The client cannot supply the callback, challenge, code or approval. Never use a console the agent can access. The scripted demo leaves approval disabled.

## Keep evidence on the host

The demo selects `--serve-replay` at process startup. This mode uses
generated events on a virtual clock. A different tool or argument from
the next scripted preview invalidates the remaining script. Extra
argument fields are rejected. Request metadata cannot set risk, supply
an event or select a replay mode.

For local tests, `fidetype.ghost.io.mcp_proxy.make_proxy` takes a trusted
MCP backend session, a synchronous preview callback, an event provider
and a shared clock. Follow the [host callback rules](ghost-firewall.md#connect-a-local-host).
The firewall checks the event against the pending call ID and the
800 ms preview window. Missing evidence, bad quality or abstention
keeps the call on hold or blocks it. Callbacks run in a worker thread.
Bound their wait and keep them outside the agent's control.

Give the client access only to the proxy. Keep the host, command line
and backend private. The prototype provides no process sandbox. Use
generated inputs with the local fake tools only.
