"""Run a local MCP client, firewall proxy and in-memory tool server over stdio."""
from __future__ import annotations

import argparse
from contextlib import asynccontextmanager
from datetime import timedelta
import json
from pathlib import Path
import sys

import anyio
import mcp
from mcp.client.stdio import stdio_client
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server

from fidetype.ghost.contract import StateEvent
from fidetype.ghost.io.firewall import WINDOW
from fidetype.ghost.io.mcp_proxy import TIERS, make_proxy, tools, valid_call


# Host-owned replay tape. Each entry applies only to this exact preview in order.
# Name, proposed argument, error probability, abstention, quality.
TAPE = (
    ("find", "blue", .04, False, "good"),
    ("find", "red", .88, False, "good"),
    ("draft", "one", .04, False, "good"),
    ("draft", "two", .32, False, "good"),
    ("draft", "three", .03, False, "good"),
    ("publish", "one", .02, False, "good"),
    ("publish", "two", .91, False, "good"),
    ("draft", "one", .50, True, "bad"),
    ("publish", "one", .02, True, "good"),
)


class ReplayHost:
    def __init__(self, replay):
        self.remaining = iter(TAPE if replay else ())
        self.pending = None
        self.now = 0.

    def preview(self, name, argument):
        self.pending = next(self.remaining, None)
        if self.pending and self.pending[:2] != (name, argument):
            # An unexpected preview invalidates the rest of the scripted run.
            self.pending = None
            self.remaining = iter(())
            return False
        return True

    def read_event(self, call_id, start):
        row, self.pending = self.pending, None
        if row is None:
            return None
        _, _, probability, abstain, quality = row
        self.now = start + WINDOW + .01
        return StateEvent("error", probability, abstain, "none", ("eeg",), start, start + WINDOW,
                          self.now, "scripted", "0",
                          {"call_id": call_id, "marker": "ai_action", "quality": quality})


def fake_backend():
    server = Server("ghost-local-fake-tools")
    count = 0

    @server.list_tools()
    async def list_tools():
        return tools()

    @server.call_tool()
    async def invoke(name, arguments):
        nonlocal count
        if not valid_call(name, arguments):
            raise ValueError("invalid fake tool call")
        count += 1
        return {"invocation": count}

    return server


@asynccontextmanager
async def client(mode):
    # The child uses the same interpreter and SDK, including isolated pip targets.
    # Both the script and dependency location come from the trusted host process.
    script = str(Path(__file__).resolve())
    args = [script, mode]
    sdk = Path(mcp.__file__).resolve().parents[1]
    if not sdk.is_relative_to(sys.prefix):
        # Windows SDK dependencies register DLL paths via site files.
        bootstrap = ("import runpy,site,sys; sys.path.insert(0,sys.argv.pop(1)); "
                     "site.addsitedir(sys.path[0]); runpy.run_path(sys.argv.pop(1),run_name='__main__')")
        args = ["-c", bootstrap, str(sdk), *args]
    params = mcp.StdioServerParameters(
        command=sys.executable,
        args=["-I", "-B", *args],
        env={"CUDA_VISIBLE_DEVICES": "-1", "HIP_VISIBLE_DEVICES": "-1",
             "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"},
    )
    async with stdio_client(params) as streams:
        async with mcp.ClientSession(*streams, read_timeout_seconds=timedelta(seconds=30)) as session:
            await session.initialize()
            yield session


async def serve(server):
    async with stdio_server() as streams:
        await server.run(*streams, server.create_initialization_options())


async def demo():
    # Used only by the client for scoring, never sent to either server.
    expected = ("blue", "blue", "one", "one", "one", "one", "one", "one", "one")
    log = []
    invoked = wrong = 0
    async with client("--serve-replay") as session:
        if {t.name for t in (await session.list_tools()).tools} != set(TIERS):
            raise RuntimeError("unexpected proxy tools")
        for (name, argument, *_), answer in zip(TAPE, expected, strict=True):
            result = await session.call_tool(name, {"argument": argument})
            payload = result.structuredContent or {}
            decision = payload.get("decision")
            if decision not in ("do", "confirm", "block") or result.isError != (decision != "do"):
                raise RuntimeError("missing firewall decision")
            mistake = argument != answer
            if decision == "do":
                invoked += 1
                wrong += mistake
            if payload.get("invocation") != (invoked if decision == "do" else None):
                raise RuntimeError("unexpected backend receipt")
            log.append({"tier": TIERS[name], "decision": decision, "planted_mistake": mistake})
    return {"mode": "scripted, local, no real actions", "previews": len(log),
            "invoked": invoked, "planted": sum(row["planted_mistake"] for row in log),
            "wrong_invocations": wrong, "decisions": log}


async def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--demo", action="store_true", help="replay nine calls with an MCP client")
    modes.add_argument("--serve", action="store_true", help="stdio proxy without a signal")
    modes.add_argument("--serve-replay", action="store_true", help="stdio proxy with scripted events")
    modes.add_argument("--backend", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.demo:
        print(json.dumps(await demo(), indent=2))
    elif args.backend:
        await serve(fake_backend())
    else:
        host = ReplayHost(args.serve_replay)
        async with client("--backend") as backend:
            await serve(make_proxy(backend, host.preview, host.read_event, clock=lambda: host.now))


if __name__ == "__main__":
    anyio.run(main)
