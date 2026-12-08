"""Read only the local Codex daemon's loaded-thread, turn and pending-input state."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import subprocess
from contextlib import asynccontextmanager

from websockets.client import ClientProtocol
from websockets.frames import Frame, Opcode
from websockets.http11 import Response
from websockets.uri import parse_uri


class DirectInputDenied(RuntimeError):
    """The daemon refused delivery under the worker's input policy."""


class MissingOwnerInput(ValueError):
    """A verified native control observation without an owner authorization anchor."""

    def __init__(self, thread, parent, phase, goal):
        super().__init__("missing owner input anchor")
        self.thread, self.parent, self.phase, self.goal = thread, parent, phase, goal


@asynccontextmanager
async def proxy():
    # The managed binary proxies exactly one local socket. Never bootstrap or resume.
    exe = Path(os.environ["USERPROFILE"]) / ".codex/packages/app-server-daemon/current/bin/codex.exe"
    proc = await asyncio.create_subprocess_exec(
        str(exe), "app-server", "proxy", stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    ws = ClientProtocol(parse_uri("ws://localhost/"), max_size=4 << 20)

    async def flush():
        for data in ws.data_to_send():
            proc.stdin.write(data)
        await proc.stdin.drain()

    async def frames():
        while data := await proc.stdout.read(65536):
            ws.receive_data(data)
            await flush()
            for event in ws.events_received():
                yield event
        raise ConnectionError("local proxy closed")

    stream = frames()
    seq = 0

    async def rpc(method, **params):
        nonlocal seq
        seq += 1
        ws.send_text(json.dumps(dict(method=method, id=seq, params=params)).encode())
        await flush()
        payload = bytearray()
        async for event in stream:
            if not isinstance(event, Frame) or event.opcode not in (Opcode.TEXT, Opcode.CONT):
                continue
            payload.extend(event.data)
            if event.fin:
                message = json.loads(payload)
                payload.clear()
                if message.get("id") == seq:
                    if "error" in message:
                        if message["error"].get("message") == "direct app-server input is not allowed for multi-agent v2 sub-agents":
                            raise DirectInputDenied(method)
                        raise RuntimeError(f"{method} unavailable")
                    return message["result"]

    try:
        # The caller sets a deadline for the whole tick.
        ws.send_request(ws.connect())
        await flush()
        response = await anext(stream)
        if not isinstance(response, Response) or response.status_code != 101:
            raise ConnectionError("local WebSocket upgrade failed")
        await rpc("initialize", clientInfo={"name": "fidetype_followup", "version": "1"},
                  capabilities={"experimentalApi": True})
        ws.send_text(b'{"method":"initialized"}')
        await flush()
        yield rpc
    finally:
        if proc.returncode is None:
            proc.kill()
        await proc.wait()


async def snapshot(rpc, thread, repo, *, owner=False, verify_input=False):
    cursor = None
    for _ in range(32):
        page = await rpc("thread/loaded/list", cursor=cursor, limit=100)
        if thread in page["data"]:
            break
        cursor = page["nextCursor"]
        if not cursor:
            return None
    else:
        raise ValueError("loaded list incomplete")
    info = (await rpc("thread/read", threadId=thread, includeTurns=False))["thread"]
    if info["id"] != thread or Path(info["cwd"]).resolve() != repo:
        raise ValueError("wrong checkout or thread")
    turn = (await rpc("thread/turns/list", threadId=thread, limit=1, sortDirection="desc",
                      itemsView="summary"))["data"][0]
    queued = await rpc("thread/queue/list", threadId=thread, limit=1)
    goal = (await rpc("thread/goal/get", threadId=thread))["goal"]
    mark = hashlib.sha256()
    inputs = []
    client_ids = []
    if owner or verify_input:
        # Summary items can change when an active turn completes. Page the actual
        # turn items and retain only user-message fingerprints, including steering.
        count = 0
        cursor = None
        for _ in range(128):
            page = await rpc("thread/items/list", threadId=thread, turnId=turn["id"], limit=50,
                             cursor=cursor, sortDirection="asc",
                             deferOutput={"commandExecution": True, "mcpToolCall": True})
            for row in page["data"]:
                item = row["item"]
                if item["type"] == "userMessage":
                    mark.update(json.dumps([item["id"], item["content"]], sort_keys=True).encode())
                    if verify_input:
                        content = item["content"]
                        inputs.append(content[0]["text"] if len(content)==1 and content[0]["type"]=="text" else None)
                        client_ids.append(item.get("clientId"))
                    count += 1
            cursor = page["nextCursor"]
            if not cursor:
                break
        else:
            raise ValueError("turn item list incomplete")
        if owner and not count:
            raise MissingOwnerInput(thread, info.get("parentThreadId"), turn["status"], goal and goal["status"])
    final = None
    if not owner and turn["status"] == "completed":
        for item in reversed(turn["items"]):
            if item["type"] == "agentMessage" and item.get("phase") in (None, "final_answer"):
                try:
                    final = json.loads(item["text"])
                except ValueError:
                    pass
                break
    return dict(anchor=turn["id"] + "/" + mark.hexdigest(), turn=turn["id"],
                phase=turn["status"], status=info["status"]["type"], flags=info["status"].get("activeFlags", []),
                parent=info.get("parentThreadId"), direct=info.get("canAcceptDirectInput"),
                queued=bool(queued["data"]),
                goal=goal and goal["status"], final=final, inputs=inputs, client_ids=client_ids)

