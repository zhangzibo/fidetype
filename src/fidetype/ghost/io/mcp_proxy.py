"""A local MCP boundary for the scripted, non-actuating tool host."""
from __future__ import annotations

from functools import partial
import json
from time import monotonic
from types import MappingProxyType

from fidetype.ghost.io.firewall import Firewall


TIERS = MappingProxyType({"find": "safe", "draft": "undoable", "publish": "irreversible"})


def tools():
    """Publish only host-defined names and schemas, regardless of backend discovery."""
    from mcp.types import Tool  # type: ignore[import-not-found]

    return [Tool(name=name, description="Simulate a local " + name + " action.",
                 inputSchema={"type": "object", "properties": {"argument": {"type": "string"}},
                              "required": ["argument"], "additionalProperties": False})
            for name in TIERS]


def valid_call(name, arguments):
    return (type(name) is str and name in TIERS and type(arguments) is dict
            and arguments.keys() == {"argument"} and type(arguments["argument"]) is str)


def make_proxy(backend, preview, read_event, *, clock=monotonic, confirm=None):
    """Build a stdio server for an initialized, trusted local MCP session.

    The synchronous host callbacks have Firewall's signatures. They run in
    a worker thread. Only a tool called by Firewall can reach the backend.
    Pass confirm=terminal_confirm from operator_prompt to opt in on a
    dedicated host console. The client has no approval endpoint or token.
    """
    import anyio  # type: ignore[import-not-found]
    from mcp.server.lowlevel import Server  # type: ignore[import-not-found]
    from mcp.types import CallToolResult, TextContent  # type: ignore[import-not-found]

    server = Server("ghost-local-proxy")

    async def forward(name, argument):
        with anyio.fail_after(5):
            result = await backend.call_tool(name, {"argument": argument})
        receipt = result.structuredContent
        if (result.isError or not isinstance(receipt, dict)
                or type(receipt.get("invocation")) is not int or receipt["invocation"] < 1):
            raise RuntimeError("missing invocation receipt")
        return receipt["invocation"]

    def dispatch(name, argument):
        # Keep Firewall's single-flight lock held through the actual MCP reply.
        return anyio.from_thread.run(forward, name, argument)

    gate = Firewall({name: (tier, partial(dispatch, name)) for name, tier in TIERS.items()},
                    preview, read_event, clock=clock, confirm=confirm)

    @server.list_tools()
    async def list_tools():
        return tools()

    def reply(decision, invocation=None, *, confirmed=False):
        success = decision == "do" or (decision == "confirm" and confirmed is True)
        payload = {"decision": decision, "invocation": invocation if success else None}
        return CallToolResult(content=[TextContent(type="text", text=json.dumps(payload))],
                              structuredContent=payload, isError=not success)

    # Validate explicitly so validation errors cannot echo arguments. No request
    # metadata or unrecognized fields reach the host, event provider or backend.
    @server.call_tool(validate_input=False)
    async def call_tool(name, arguments):
        if not valid_call(name, arguments):
            return reply("block")
        try:
            result = await anyio.to_thread.run_sync(gate.call, name, arguments["argument"])
        except Exception:
            # A failed transport can lose a receipt after invocation. Never retry.
            return reply("unknown")
        return reply(result.decision, result.value, confirmed=result.confirmed)

    return server
