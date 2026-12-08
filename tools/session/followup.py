"""One scheduler tick for an explicitly reserved CPU worker. No publisher or scheduler setup."""
import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
from uuid import UUID, uuid4

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BRIEFS = HERE / "briefs"
sys.path.insert(0, str(HERE))
from followup_proxy import DirectInputDenied, MissingOwnerInput, proxy, snapshot

def caller():
    """The foreground host supplies this. Scheduled ticks use the stored binding."""
    return str(UUID(os.environ["CODEX_THREAD_ID"]))


def database(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=15)
    db.row_factory = sqlite3.Row
    db.executescript("""
        CREATE TABLE IF NOT EXISTS seat(id INTEGER PRIMARY KEY CHECK(id=1), owner, worker,
            anchor, last_turn, paused INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, spec TEXT, anchor, state, hashes, turn, claim);
        CREATE TABLE IF NOT EXISTS consent(owner TEXT, worker TEXT, anchor TEXT, worker_turn TEXT);
        CREATE TABLE IF NOT EXISTS leases(claim TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS input_hold(id INTEGER PRIMARY KEY CHECK(id=1));
    """)
    for table, column, definition in (("jobs", "receipt_sha256", "TEXT"),
                                      ("input_hold", "usage_limited", "INTEGER DEFAULT 0")):
        if column not in {r["name"] for r in db.execute(f"PRAGMA table_info({table})")}:
            with db:
                db.execute("BEGIN IMMEDIATE")
                if column not in {r["name"] for r in db.execute(f"PRAGMA table_info({table})")}:
                    db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
    return db


def file_path(value):
    p = Path(value)
    if (not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_.\-/]+", value)
            or not p.parts or p.parts[0] not in ("experiments", "src", "tests", "docs", "wiki", "tools")
            or any(not re.fullmatch(r"[A-Za-z0-9][\w.\-]*", s) for s in p.parts)
            or p.suffix not in (".md", ".json", ".py", ".js", ".ts", ".rs")):
        raise ValueError("expected repository-relative source file")
    path = ROOT / p
    if path.resolve() != path:
        raise ValueError("redirected source path")
    return path


def hashes(spec):
    result = {}
    for name in spec["read"]:
        with file_path(name).open("rb") as file:
            data = file.read((8 << 20) + 1)
        if len(data) > 8 << 20:
            raise ValueError("input exceeds size limit")
        result[name] = hashlib.sha256(data).hexdigest()
    return result


def arm(db, seat, plan, producer=None):
    if not isinstance(plan, list) or not 1 <= len(plan) <= 8:
        raise ValueError("arm 1 to 8 scoped jobs")
    ids = set()
    for spec in plan:
        if set(spec) != {"id","after","gate","brief","read","write"}:
            raise ValueError("invalid brief fields")
        job = spec["id"]
        if not re.fullmatch(r"[a-z][a-z0-9-]{2,79}",job) or job in ids:
            raise ValueError("invalid job id")
        if spec["after"] is not None and spec["after"] not in ids:
            raise ValueError("dependency must precede job in this plan")
        if spec["gate"] not in ("freeze","dependency") or (spec["gate"]=="dependency" and not spec["after"]):
            raise ValueError("job requires a freeze or dependency")
        if not isinstance(spec["brief"],str) or not 12 <= len(spec["brief"].strip()) <= 2000:
            raise ValueError("expected one bounded CPU brief")
        for key in ("read","write"):
            if not isinstance(spec[key],list) or len(spec[key]) > 12:
                raise ValueError("invalid scope")
            for value in spec[key]:
                file_path(value)
        if not spec["read"]:
            raise ValueError("missing scoped inputs")
        ids.add(job)
        if producer and spec["gate"] == "freeze":
            spec = {**spec, "producer": producer}
        # A cancelled, never-claimed ticket can be explicitly armed under new input.
        db.execute("DELETE FROM jobs WHERE id=? AND state='cancelled' AND claim IS NULL", (job,))
        db.execute("INSERT INTO jobs(id,spec,anchor,state) VALUES(?,?,?,'waiting')",
                   (job,json.dumps(spec),seat["anchor"]))


def invalidate(db):
    db.execute("UPDATE seat SET paused=1")
    db.execute("UPDATE jobs SET state='cancelled' WHERE state IN ('waiting','ready')")


def owner_ok(view, anchor):
    return (view is not None and view["parent"] is None and view["anchor"] == anchor
            and not view["queued"] and view["phase"] in ("inProgress","completed")
            and view["goal"] not in ("paused","blocked","usageLimited","budgetLimited"))


def record_owner_control(db, parent, phase, goal):
    if parent is not None or phase in ("interrupted", "failed") or goal in ("paused", "blocked", "budgetLimited"):
        invalidate(db)
    elif goal == "usageLimited":
        db.execute("INSERT OR REPLACE INTO input_hold(id,usage_limited) VALUES(1,1)")
    else:
        return False
    return True


def record_owner_state(db, view, anchor):
    if view is None:
        return
    if not record_owner_control(db, view["parent"], view["phase"], view["goal"]) and not owner_ok(view, anchor):
        db.execute("INSERT OR IGNORE INTO input_hold(id) VALUES(1)")


def evidence_matches(job):
    try:
        return hashes(json.loads(job["spec"])) == json.loads(job["hashes"])
    except (OSError, ValueError):
        return False


def available(view):
    return (view["status"], view["phase"]) in (("active","inProgress"),("idle","completed")) and not view["flags"]


def worker_ok(view, seat):
    return (view is not None and seat["worker"] != seat["owner"] and view["parent"] == seat["owner"]
            and view["direct"] is True and not view["queued"] and view["goal"] in (None,"complete"))


def check_receipt(view, job):
    receipt = view["final"]
    if (view["phase"] == "completed" and isinstance(receipt,dict) and receipt.get("job")==job
            and receipt.get("verdict") in ("pass","fail","blocked")
            and isinstance(receipt.get("summary"),str) and receipt["summary"].strip()):
        return receipt["verdict"]
    return None


def prompt(spec, fingerprints, claim):
    return ("One explicitly queued CPU worker assignment. The job ID is " + spec["id"] + ".\n"
            "Refuse a turn containing any manual input or another brief. Before work, and again before any "
            "write or test, use the inherited worker shell to run .\\.venv\\Scripts\\python.exe -I -B "
            "tools/session/followup.py begin --job " + spec["id"] + " --claim " + claim +
            ". Continue only on exit zero. Do not set CODEX_THREAD_ID. Return only JSON with job, verdict "
            "(pass, fail or blocked) and a nonempty summary.\n"
            "Complete this brief once and return its receipt in this worker thread. No messages to the owner "
            "or other agents. No delegation, publishing, Git writes, external services, credential access, "
            "training, GPU or raw participant data. Keep approvals and sandbox settings. Use only generated "
            "inputs for any tests, HIP_VISIBLE_DEVICES=-1, CUDA_VISIBLE_DEVICES=-1, OMP_NUM_THREADS=1, "
            "and the project CPU Python with -I -B. Read the shared handbook. Check the frozen file digests "
            "before using them. Write only the named files. Leave edits unstaged. A new instruction, pause, "
            "changed evidence or unmet dependency stops this assignment. An unavailable prerequisite yields "
            "blocked. Report pass only for a fulfilled brief, including a negative scientific result "
            "when accurately reported. Include concrete evidence in summary.\n"
            + json.dumps({"brief":spec["brief"], "read_sha256":fingerprints, "write":spec["write"]}))


async def run_command(args, db, rpc, read):
    async def view(thread, owner=False):
        try:
            return await read(rpc,thread,ROOT,owner=owner)
        except MissingOwnerInput as exc:
            if owner and seat and exc.thread == seat["owner"]:
                record_owner_control(db, exc.parent, exc.phase, exc.goal)
            raise

    def matching_input(worker, expected, claim):
        return (worker_ok(worker,seat) and worker["inputs"] == [expected]
                and worker["client_ids"] == [claim])

    cmd = args.command
    if cmd == "probe":
        item = await view(args.thread)
        if item:
            print(item["status"], "direct-input", item["direct"])
        else:
            print("not loaded")
        return
    seat = db.execute("SELECT * FROM seat").fetchone()
    if cmd == "reserve":
        if caller() != args.owner or args.owner == args.worker:
            raise ValueError("reserve from the owning foreground thread")
        main, worker = await view(args.owner,True), await view(args.worker)
        binding = dict(owner=args.owner,worker=args.worker)
        if worker and worker["direct"] is not True:
            raise ValueError("reserved child lacks confirmed native direct-input capability")
        if (not main or not owner_ok(main,main["anchor"]) or not available(main)
                or not worker_ok(worker,binding) or worker["status"]!="idle" or worker["phase"]!="completed"):
            raise ValueError("reservation requires available owner and idle direct child")
        if seat and ((not seat["paused"] and db.execute("SELECT 1 FROM consent").fetchone()) or
                     db.execute("SELECT 1 FROM jobs WHERE state IN ('claimed','sent')").fetchone()):
            raise ValueError("existing reservation requires reconciliation")
        invalidate(db)
        db.execute("DELETE FROM input_hold")
        db.execute("DELETE FROM consent")
        db.execute("INSERT INTO consent VALUES(?,?,?,NULL)",(args.owner,args.worker,main["anchor"]))
        db.execute("INSERT OR REPLACE INTO seat VALUES(1,?,?,?,?,0)",
                   (args.owner,args.worker,main["anchor"],worker["turn"]))
        return
    if not seat:
        if cmd in ("tick","status","pause"):
            return
        raise ValueError("reserve a worker first")
    if cmd == "status":
        held = db.execute("SELECT 1 FROM input_hold").fetchone()
        print("paused" if seat["paused"] else "awaiting-renew" if held else "reserved",seat["worker"])
        print("consent:", "both" if db.execute("SELECT 1 FROM consent WHERE worker_turn IS NOT NULL").fetchone()
              else "pending")
        for row in db.execute("SELECT id,state,turn FROM jobs ORDER BY rowid"):
            print(row["id"],row["state"],row["turn"] or "-")
        return
    if cmd == "pause":
        invalidate(db)
        db.commit()  # the durable stop also applies if the proxy is unavailable
    if cmd == "reconcile":
        if caller() != seat["owner"]:
            raise ValueError("only the foreground owner can reconcile a claim")
        job = db.execute("SELECT * FROM jobs WHERE id=? AND state='claimed' AND turn IS NULL",
                         (args.job,)).fetchone()
        if not job or db.execute("SELECT 1 FROM leases WHERE claim=?", (job["claim"],)).fetchone():
            raise ValueError("expected an unadmitted spent claim")
        worker = await read(rpc,seat["worker"],ROOT,verify_input=True)
        expected = prompt(json.loads(job["spec"]),json.loads(job["hashes"]),job["claim"])
        if (not matching_input(worker,expected,job["claim"]) or not available(worker)
                or worker["phase"] != "completed" or worker["turn"] == seat["last_turn"]
                or check_receipt(worker,args.job) != "blocked"):
            raise ValueError("expected the matching terminal blocked receipt")
        digest = hashlib.sha256(json.dumps(worker["final"],sort_keys=True).encode()).hexdigest()
        db.execute("UPDATE jobs SET state='blocked',turn=?,receipt_sha256=? WHERE id=?",
                   (worker["turn"],digest,args.job))
        db.execute("UPDATE seat SET last_turn=?", (worker["turn"],))
        invalidate(db)
        return
    if cmd == "retire":
        if caller() != seat["owner"]:
            raise ValueError("only the foreground owner can retire a claim")
        # Operator has reconciled an interrupted run or a lost acknowledgement.
        # Its original claim stays spent even after a new reservation.
        worker = await view(seat["worker"])
        if not seat["paused"] or not worker_ok(worker,seat) or worker["status"] != "idle":
            raise ValueError("pause and verify the reserved worker is idle first")
        changed = db.execute("UPDATE jobs SET state='retired' WHERE id=? AND state IN ('claimed','sent')",
                             (args.job,)).rowcount
        if not changed:
            raise ValueError("no ambiguous claim to retire")
        return
    if cmd == "tick" and not db.execute(
            "SELECT 1 FROM jobs WHERE state IN ('waiting','ready','sent','claimed')").fetchone():
        return
    consent = db.execute("SELECT * FROM consent WHERE owner=? AND worker=?",
                         (seat["owner"],seat["worker"])).fetchone()
    if not consent and cmd != "pause":
        if cmd == "tick":
            invalidate(db)
            return
        raise ValueError("fresh owner reservation required")
    if cmd in ("arm","renew") and caller() != seat["owner"]:
        raise ValueError("use the owning foreground thread")
    running = db.execute("SELECT * FROM jobs WHERE state IN ('sent','claimed')").fetchone()
    main = await view(seat["owner"],True)
    if main is None and cmd != "pause":
        if cmd == "tick":
            return
        raise ValueError("owner unavailable")
    record_owner_state(db, main, seat["anchor"])
    if cmd == "pause" or db.execute("SELECT paused FROM seat").fetchone()[0]:
        invalidate(db)
        db.commit()
        if running and running["turn"]:
            worker = await view(seat["worker"])
            if worker and worker["parent"]==seat["owner"] and worker["turn"]==running["turn"]:
                if worker["phase"] == "inProgress":
                    await rpc("turn/interrupt",threadId=seat["worker"],turnId=running["turn"])
                db.execute("UPDATE jobs SET state='cancelled' WHERE id=?", (running["id"],))
        if cmd not in ("tick","pause"):
            raise ValueError("stale or paused reservation")
        return
    held = db.execute("SELECT usage_limited FROM input_hold").fetchone()
    if held and held["usage_limited"] and cmd != "tick" and main["goal"] != "active":
        db.commit()  # retain the observed limit even if this foreground command refuses
        raise ValueError("usage hold requires an active owner goal and foreground renewal")
    if cmd == "renew":
        worker = await view(seat["worker"])
        expected = running["turn"] if running else seat["last_turn"]
        if (not owner_ok(main,main["anchor"]) or not available(main) or not worker_ok(worker,seat)
                or not available(worker) or worker["turn"] != expected
                or (not running and worker["status"] != "idle" and worker["turn"] != consent["worker_turn"])):
            raise ValueError("cannot renew while control or delivery is uncertain")
        db.execute("UPDATE seat SET anchor=?", (main["anchor"],))
        db.execute("UPDATE jobs SET anchor=? WHERE state IN ('waiting','ready')", (main["anchor"],))
        db.execute("DELETE FROM input_hold")
        return
    if held and (cmd not in ("begin","tick") or (cmd == "begin" and held["usage_limited"])):
        db.commit()
        raise ValueError("foreground renewal required")
    if cmd == "arm":
        if args.producer:
            producer = await view(args.producer)
            if args.producer==seat["worker"] or not producer or producer["parent"]!=seat["owner"]:
                raise ValueError("freeze producer must be a separate loaded child")
        arm(db,seat,args.plan,args.producer)
        return
    if cmd == "accept":
        if caller()!=seat["worker"] or consent["worker_turn"]:
            raise ValueError("consent must come once from the reserved worker")
        child = await view(seat["worker"])
        if not worker_ok(child,seat) or child["phase"]!="inProgress":
            raise ValueError("worker must accept in its own foreground turn")
        db.execute("UPDATE consent SET worker_turn=?", (child["turn"],))
        db.execute("UPDATE seat SET last_turn=?", (child["turn"],))
        return
    if cmd == "ready":
        row = db.execute("SELECT * FROM jobs WHERE id=? AND anchor=?", (args.job,seat["anchor"])).fetchone()
        if not row or row["state"] not in ("waiting","ready"):
            raise ValueError("no matching freeze ticket")
        spec = json.loads(row["spec"])
        actor = caller()
        if actor != seat["owner"]:
            if actor != spec.get("producer") or actor == seat["worker"]:
                raise ValueError("unauthorized freeze receipt")
            producer = await view(actor)
            if not producer or producer["parent"]!=seat["owner"]:
                raise ValueError("producer binding unavailable")
        fp = hashes(spec)
        if spec["gate"]!="freeze" or fp[spec["read"][0]]!=args.sha256:
            raise ValueError("author freeze digest mismatch")
        raw = json.dumps(fp)
        if row["hashes"] and row["hashes"] != raw:
            raise ValueError("freeze receipt already sealed")
        db.execute("UPDATE jobs SET state='ready',hashes=? WHERE id=?",(raw,args.job))
        return
    if not consent["worker_turn"]:
        if cmd=="tick":
            return
        raise ValueError("reserved worker must consent")
    if cmd=="begin":
        if (caller()!=seat["worker"] or not running or running["id"]!=args.job
                or running["claim"]!=args.claim or running["state"]!="sent"):
            raise ValueError("no matching worker lease")
        worker = await read(rpc,seat["worker"],ROOT,verify_input=True)
        expected = prompt(json.loads(running["spec"]),json.loads(running["hashes"]),running["claim"])
        if (not matching_input(worker,expected,running["claim"]) or worker["phase"]!="inProgress"
                or worker["turn"]!=running["turn"] or not available(main) or not available(worker)):
            raise ValueError("mixed or stale worker turn")
        if not evidence_matches(running):
            invalidate(db)
            db.commit()
            raise ValueError("sealed evidence changed")
        db.execute("INSERT OR IGNORE INTO leases VALUES(?)", (args.claim,))
        return
    worker = await view(seat["worker"])
    if worker is None:
        return
    if not worker_ok(worker,seat):
        invalidate(db)
        return
    if running:
        if not running["turn"]:
            return  # crash or lost ACK: never resubmit this job
        if worker["turn"] != running["turn"]:
            invalidate(db)
            return
        if worker["phase"] == "inProgress":
            return
        worker = await read(rpc,seat["worker"],ROOT,verify_input=True)
        expected = prompt(json.loads(running["spec"]),json.loads(running["hashes"]),running["claim"])
        admitted = db.execute("SELECT 1 FROM leases WHERE claim=?", (running["claim"],)).fetchone()
        state = (check_receipt(worker,running["id"]) or "blocked" if admitted and evidence_matches(running)
                 and matching_input(worker,expected,running["claim"]) and worker["turn"] == running["turn"] else "blocked")
        digest = hashlib.sha256(json.dumps(worker["final"],sort_keys=True).encode()).hexdigest()
        db.execute("UPDATE jobs SET state=?,receipt_sha256=? WHERE id=?",(state,digest,running["id"]))
        db.execute("UPDATE seat SET last_turn=?",(worker["turn"],))
        if state!="pass":
            invalidate(db)
        return
    if worker["turn"]==consent["worker_turn"] and worker["phase"]=="inProgress":
        return
    if worker["turn"] != seat["last_turn"] or worker["status"]!="idle" or worker["phase"]!="completed":
        invalidate(db)
        return
    if held or not available(main):
        return
    for row in db.execute("SELECT * FROM jobs WHERE anchor=? AND state IN ('waiting','ready') ORDER BY rowid",
                          (seat["anchor"],)):
        spec = json.loads(row["spec"])
        if spec["after"] and not db.execute("SELECT 1 FROM jobs WHERE id=? AND state='pass'",
                                            (spec["after"],)).fetchone():
            continue
        if spec["gate"]=="freeze" and row["state"]!="ready":
            continue
        fp = hashes(spec)
        if row["hashes"] and json.loads(row["hashes"])!=fp:
            invalidate(db)
            return
        current = await view(seat["owner"],True)
        if not owner_ok(current,seat["anchor"]):
            record_owner_state(db, current, seat["anchor"])
            return
        if not available(current):
            return
        claim = str(uuid4())
        db.execute("UPDATE jobs SET state='claimed',claim=?,hashes=? WHERE id=?", (claim,json.dumps(fp),row["id"]))
        db.commit()  # durable before the one side-effecting RPC
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT paused FROM seat").fetchone()[0]:
            db.execute("UPDATE jobs SET state='cancelled' WHERE id=?", (row["id"],))
            return
        worker = await view(seat["worker"])
        try:
            main = await view(seat["owner"],True)
        except MissingOwnerInput:
            # This dispatcher still holds the write lock and has not submitted this claim.
            db.execute("UPDATE jobs SET state=CASE WHEN (SELECT paused FROM seat) THEN 'cancelled' ELSE ? END,"
                       "claim=NULL WHERE id=?", (row["state"],row["id"]))
            raise
        if not worker_ok(worker,seat) or worker["status"] != "idle" or worker["turn"] != seat["last_turn"]:
            db.execute("UPDATE jobs SET state='cancelled' WHERE id=?", (row["id"],))
            invalidate(db)
            return
        if not owner_ok(main,seat["anchor"]) or not available(main) or db.execute("SELECT 1 FROM input_hold").fetchone():
            # No RPC has submitted this claim yet.
            db.execute("UPDATE jobs SET state=?,claim=NULL WHERE id=?", (row["state"],row["id"]))
            record_owner_state(db, main, seat["anchor"])
            return
        expected = prompt(spec,fp,claim)
        try:
            queued = await rpc("thread/queue/add",threadId=seat["worker"],clientUserMessageId=claim,
                               input=[{"type":"text","text":expected}])
        except DirectInputDenied:
            db.execute("UPDATE jobs SET state='blocked-direct-input' WHERE id=?", (row["id"],))
            invalidate(db)
            return
        item = queued["queuedSubmission"]
        if item["clientUserMessageId"] != claim:
            raise ValueError("unexpected queue receipt")
        try:
            current = await view(seat["owner"],True)
            pending = await rpc("thread/queue/list",threadId=seat["worker"],limit=2)
            if (not owner_ok(current,seat["anchor"]) or not available(current) or pending.get("nextCursor")
                    or any(entry["id"] != item["id"] or entry["clientUserMessageId"] != claim
                           for entry in pending["data"]) or len(pending["data"]) > 1):
                record_owner_state(db, current, seat["anchor"])
                db.commit()  # preserve the hold even if cleanup is ambiguous
                raise ValueError("changed input before idle-only start")
            turn = None
            if pending["data"]:
                try:
                    result = await rpc("thread/queue/start",threadId=seat["worker"],queuedSubmissionId=item["id"])
                    turn = str(UUID(result["turn"]["id"]))
                except DirectInputDenied:
                    raise
                except RuntimeError:
                    # The daemon can consume this item between list and start.
                    pass
            if turn is None:
                # queue/add can deliver directly. Never send a second input. Bind
                # only the new native turn carrying our exact client ID and brief.
                for attempt in range(4):
                    worker = await read(rpc,seat["worker"],ROOT,verify_input=True)
                    if (matching_input(worker,expected,claim) and available(worker)
                            and worker["turn"] != seat["last_turn"]):
                        turn = str(UUID(worker["turn"]))
                        break
                    if attempt < 3:
                        await asyncio.sleep(0.1)
                current = await view(seat["owner"],True)
                if turn is None or not owner_ok(current,seat["anchor"]) or not available(current):
                    record_owner_state(db,current,seat["anchor"])
                    db.commit()
                    raise ValueError("queued delivery could not be confirmed")
        except Exception as exc:
            # Delete only our identified item. An ambiguous delivery cannot pass begin.
            if isinstance(exc, MissingOwnerInput):
                db.commit()  # retain the native control even if queue cleanup fails
            await rpc("thread/queue/delete",threadId=seat["worker"],queuedSubmissionId=item["id"])
            raise
        db.execute("UPDATE jobs SET state='sent',turn=? WHERE id=?", (turn,row["id"]))
        return


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    uid = lambda value: str(UUID(value))
    sub.add_parser("probe").add_argument("--thread",type=uid,required=True)
    reserve = sub.add_parser("reserve")
    reserve.add_argument("--owner",type=uid,required=True)
    reserve.add_argument("--worker",type=uid,required=True)
    arm_cmd = sub.add_parser("arm")
    arm_cmd.add_argument("--plan",type=Path,required=True)
    arm_cmd.add_argument("--producer",type=uid,help="authorized direct child for author freeze receipts")
    begin = sub.add_parser("begin")
    begin.add_argument("--job",required=True)
    begin.add_argument("--claim",type=uid,required=True)
    ready = sub.add_parser("ready")
    ready.add_argument("--job",required=True)
    ready.add_argument("--sha256",required=True,type=str.lower)
    sub.add_parser("retire").add_argument("--job",required=True)
    sub.add_parser("reconcile").add_argument("--job",required=True)
    for cmd in ("tick","status","pause","accept","renew"):
        sub.add_parser(cmd)
    return p


async def dispatch(args, db, connect=proxy, read=snapshot):
    if args.command == "probe":
        async with asyncio.timeout(30), connect() as rpc:
            await run_command(args, None, rpc, read)
        return
    if args.command == "arm":
        if str(args.plan) == "-":
            raw = sys.stdin.buffer.read(32769)
        else:
            path = args.plan.resolve(strict=True)
            if path.parent != BRIEFS or path.suffix != ".json":
                raise ValueError("use a plan in tools/session/briefs or pass JSON on stdin")
            with path.open("rb") as file:
                raw = file.read(32769)
        if len(raw) > 32768:
            raise ValueError("brief list exceeds size limit")
        args.plan = json.loads(raw.decode("utf-8-sig"))
    if args.command == "pause":
        with db:
            invalidate(db)
    with db:
        db.execute("BEGIN IMMEDIATE")
        if args.command == "status" or (args.command=="tick" and not db.execute(
                "SELECT 1 FROM jobs WHERE state IN ('waiting','ready','sent','claimed')").fetchone()):
            await run_command(args,db,None,read)
            return
        async with asyncio.timeout(30), connect() as rpc:
            try:
                await run_command(args,db,rpc,read)
            except MissingOwnerInput:
                db.commit()  # the failed snapshot can still carry a verified native stop or usage limit
                raise


if __name__ == "__main__":
    args = parser().parse_args()
    key = hashlib.sha256(os.fsencode(str(ROOT))).hexdigest()[:24]
    db = None
    try:
        if args.command != "probe":
            db = database(Path(os.environ["LOCALAPPDATA"])/"Fidetype/followups"/key/"worker.sqlite")
        asyncio.run(dispatch(args,db))
    except Exception as exc:
        print("Follow-up stopped:", type(exc).__name__, file=sys.stderr)
        sys.exit(1)
    finally:
        if db is not None:
            db.close()

