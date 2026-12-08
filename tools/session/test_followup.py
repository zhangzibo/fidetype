"""Normal CLI parser and persistent DB, with an in-memory app-server transport."""
import asyncio
from contextlib import asynccontextmanager
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
from uuid import uuid4
from unittest.mock import patch

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parent))
import followup as F


@pytest.fixture(autouse=True)
def brief_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(F, "BRIEFS", tmp_path)


class Host:
    def __init__(self, tmp):
        self.path = tmp / "queue.sqlite"
        self.plan = tmp / "plan.json"
        self.plan.write_text(json.dumps([
            dict(id="review-source", after=None, gate="freeze", brief="Review the scoped dispatcher code.",
                 read=["tools/session/followup.py"],write=[]),
            dict(id="review-tests", after="review-source",gate="dependency",brief="Review scoped test coverage.",
                 read=["tools/session/test_followup.py"],write=[])]))
        self.owner, self.worker = str(uuid4()), str(uuid4())
        self.main = dict(status="active",phase="inProgress",anchor="a",parent=None,queued=False,goal=None,flags=[])
        self.seat = dict(status="idle",phase="completed",turn=str(uuid4()),parent=self.owner,
                         queued=False,goal=None,final=None,flags=[],direct=True,inputs=[],client_ids=[])
        self.starts = []
        self.lose_ack = False
        self.queue = []
        self.race = False
        self.deny_add = False
        self.consume_at = None
        self.native_client = None

    def consume(self, item):
        self.queue.remove(item)
        self.seat.update(inputs=[item["input"][0]["text"]],client_ids=[self.native_client or item["clientUserMessageId"]],
                         status="active",phase="inProgress",turn=str(uuid4()))
        self.starts.append(item["id"])

    async def read(self,rpc,thread,repo,owner=False,verify_input=False):
        assert thread == (self.owner if owner else self.worker)
        return dict(self.main if owner else self.seat)

    @asynccontextmanager
    async def connect(self):
        async def rpc(method, **params):
            assert params["threadId"] == self.worker
            if method == "turn/interrupt":
                assert params["turnId"] == self.seat["turn"]
                self.seat.update(status="idle",phase="interrupted")
                return {}
            if method=="thread/queue/add":
                if self.deny_add:
                    raise F.DirectInputDenied(method)
                assert set(params)=={"threadId","clientUserMessageId","input"}
                item = dict(id=str(uuid4()),**params)
                self.queue.append(item)
                if self.consume_at == "add":
                    self.consume(item)
                return {"queuedSubmission":item}
            if method=="thread/queue/list":
                return {"data":self.queue,"nextCursor":None}
            if method=="thread/queue/delete":
                self.queue=[i for i in self.queue if i["id"] != params["queuedSubmissionId"]]
                return {"deleted":True}
            assert method=="thread/queue/start" and set(params)=={"threadId","queuedSubmissionId"}
            if self.race or self.seat["status"]!="idle":
                raise ValueError("thread already has an active or pending turn")
            item,=self.queue
            assert item["id"]==params["queuedSubmissionId"]
            self.consume(item)
            if self.consume_at == "before-start":
                raise RuntimeError("queued submission unavailable")
            if self.lose_ack:
                raise ConnectionError("lost reply")
            return {"turn":{"id":self.seat["turn"],"rootTurnId":self.seat["turn"],"status":"inProgress"}}
        yield rpc

    def cli(self,*args,actor=None):
        db = F.database(self.path)
        try:
            with patch.dict(os.environ, CODEX_THREAD_ID=actor or self.owner):
                asyncio.run(F.dispatch(F.parser().parse_args(args),db,self.connect,self.read))
        finally:
            db.close()

    def arm(self):
        self.cli("reserve","--owner",self.owner,"--worker",self.worker)
        self.cli("arm","--plan",str(self.plan))
        self.accept()

    def accept(self):
        self.seat.update(status="active",phase="inProgress",turn=str(uuid4()))
        self.cli("accept",actor=self.worker)
        self.seat.update(status="idle",phase="completed")

    def begin(self,job):
        db=F.database(self.path)
        claim=db.execute("SELECT claim FROM jobs WHERE id=?",(job,)).fetchone()[0]
        db.close()
        self.cli("begin","--job",job,"--claim",claim,actor=self.worker)

    def ready(self):
        digest = hashlib.sha256((F.HERE/"followup.py").read_bytes()).hexdigest()
        self.cli("ready","--job","review-source","--sha256",digest)

    def rows(self):
        return self.records("SELECT id,state FROM jobs ORDER BY rowid")

    def records(self, query):
        db = F.database(self.path)
        try:
            return [tuple(r) for r in db.execute(query)]
        finally:
            db.close()


async def automatic_owner_view(owner, repo, goal):
    async def replies(method, **params):
        return {
            "thread/loaded/list": {"data": [owner], "nextCursor": None},
            "thread/read": {"thread": {"id": owner, "cwd": str(repo), "status": {"type": "active"}}},
            "thread/turns/list": {"data": [{"id": "automatic", "status": "completed"}]},
            "thread/queue/list": {"data": []},
            "thread/goal/get": {"goal": {"status": goal}},
            "thread/items/list": {"data": [], "nextCursor": None},
        }[method]
    return await F.snapshot(replies, owner, repo, owner=True)


def test_after_yield_and_successor(tmp_path):
    h = Host(tmp_path)
    h.arm()
    h.cli("tick")
    assert not h.starts
    h.ready()
    h.cli("tick")
    h.cli("tick")
    assert len(h.starts)==1
    h.begin("review-source")
    h.main.update(status="idle",phase="completed")
    h.seat.update(status="idle",phase="completed",final=dict(job="review-source",verdict="pass",summary="checked"))
    h.cli("tick")
    h.cli("tick")
    assert len(h.starts)==2
    h.begin("review-tests")
    h.seat.update(status="idle",phase="completed",final=dict(job="wrong-id",verdict="pass",summary="checked"))
    h.cli("tick")
    h.cli("tick")
    assert h.rows()==[("review-source","pass"),("review-tests","blocked")]
    assert len(h.starts)==2


@pytest.mark.parametrize("change", ["owner-input","queued","pause","foreign-worker","wrong-parent"])
def test_cancellation_before_dispatch(tmp_path, change):
    h = Host(tmp_path)
    h.arm()
    h.ready()
    if change=="owner-input":
        h.main["anchor"]="steer-in-same-turn"
    elif change=="queued":
        h.main["queued"]=True
    elif change=="pause":
        h.cli("pause")
    elif change=="foreign-worker":
        h.seat["turn"]=str(uuid4())
    else:
        h.seat["parent"]=None
    h.cli("tick")
    assert not h.starts
    if change in ("owner-input","queued"):
        assert h.rows()==[("review-source","ready"),("review-tests","waiting")]
        h.main["queued"]=False
        h.cli("tick")
        assert not h.starts
        h.cli("renew")
        h.cli("tick")
        assert len(h.starts)==1
    else:
        assert all(s=="cancelled" for _,s in h.rows())


def test_lost_ack_is_never_replayed(tmp_path):
    h = Host(tmp_path)
    h.arm()
    h.ready()
    h.lose_ack=True
    with pytest.raises(ConnectionError):
        h.cli("tick")
    h.cli("tick")
    assert len(h.starts)==1 and h.rows()[0][1]=="claimed"


@pytest.mark.parametrize("when", ["add","before-start"])
def test_native_auto_consumption(tmp_path,when):
    h = Host(tmp_path)
    h.arm()
    h.ready()
    h.consume_at=when
    h.cli("tick")
    h.begin("review-source")
    h.seat.update(status="idle",phase="completed",final=dict(job="review-source",verdict="pass",summary="checked"))
    h.cli("tick")
    assert h.rows()==[("review-source","pass"),("review-tests","waiting")]
    assert len(h.starts)==1


def test_auto_consumption_requires_native_client_id(tmp_path):
    h = Host(tmp_path)
    h.arm()
    h.ready()
    h.consume_at="add"
    h.native_client=str(uuid4())
    with pytest.raises(ValueError,match="could not be confirmed"):
        h.cli("tick")
    h.cli("tick")
    with pytest.raises(ValueError,match="no matching worker lease"):
        h.begin("review-source")
    assert len(h.starts)==1 and h.rows()[0][1]=="claimed"


def test_snapshot_reads_native_user_message_client_id():
    worker, claim, turn, message = (str(uuid4()) for _ in range(4))
    async def rpc(method, **params):
        replies = {
            "thread/loaded/list": {"data":[worker],"nextCursor":None},
            "thread/read": {"thread":{"id":worker,"cwd":str(F.ROOT),"status":{"type":"idle"},
                                      "canAcceptDirectInput":True}},
            "thread/turns/list": {"data":[{"id":turn,"rootTurnId":turn,"status":"completed","items":[]}]},
            "thread/queue/list": {"data":[],"nextCursor":None},
            "thread/goal/get": {"goal":None},
            "thread/items/list": {"data":[{"item":{"type":"userMessage","id":message,"clientId":claim,
                                                  "content":[{"type":"text","text":"brief"}]}}],"nextCursor":None},
        }
        return replies[method]
    worker_view=asyncio.run(F.snapshot(rpc,worker,F.ROOT,verify_input=True))
    assert worker_view["turn"]==turn and worker_view["inputs"]==["brief"]
    assert worker_view["client_ids"]==[claim]


def test_owner_reconciles_only_matching_terminal_block(tmp_path):
    h = Host(tmp_path)
    h.arm()
    h.ready()
    h.lose_ack=True
    with pytest.raises(ConnectionError):
        h.cli("tick")
    receipt=dict(job="review-source",verdict="pass",summary="lease refused")
    h.seat.update(status="idle",phase="completed",final=receipt)
    with pytest.raises(ValueError,match="blocked receipt"):
        h.cli("reconcile","--job","review-source")
    receipt["verdict"]="blocked"
    with pytest.raises(ValueError,match="foreground owner"):
        h.cli("reconcile","--job","review-source",actor=h.worker)
    h.cli("reconcile","--job","review-source")
    h.cli("tick")
    assert h.rows()==[("review-source","blocked"),("review-tests","cancelled")]
    db=F.database(h.path)
    try:
        row=db.execute("SELECT turn,receipt_sha256,claim FROM jobs WHERE id='review-source'").fetchone()
        assert row["turn"]==h.seat["turn"] and row["claim"]==h.seat["client_ids"][0]
        assert row["receipt_sha256"]==hashlib.sha256(json.dumps(receipt,sort_keys=True).encode()).hexdigest()
        assert not db.execute("SELECT * FROM leases").fetchone()
    finally:
        db.close()
    assert len(h.starts)==1


def test_pause_interrupts_only_our_turn(tmp_path):
    h = Host(tmp_path)
    h.arm()
    h.ready()
    h.cli("tick")
    h.cli("pause")
    assert h.seat["phase"]=="interrupted"
    assert all(s=="cancelled" for _,s in h.rows())
    with pytest.raises(ValueError):
        h.cli("renew")


def test_owner_status_preserves_running_and_holds_successor(tmp_path):
    h = Host(tmp_path)
    h.arm()
    h.ready()
    h.cli("tick")
    h.main["anchor"]="new-owner-status-question"
    h.cli("tick")
    h.begin("review-source")
    h.seat.update(status="idle",phase="completed",final=dict(job="review-source",verdict="pass",summary="checked"))
    h.cli("tick")
    h.cli("tick")
    assert h.rows()==[("review-source","pass"),("review-tests","waiting")]
    with pytest.raises(ValueError):
        h.cli("renew",actor=h.worker)
    assert len(h.starts)==1
    h.cli("renew")
    h.cli("tick")
    assert len(h.starts)==2


def test_usage_hold_keeps_consent_and_requires_anchored_owner_renewal(tmp_path, monkeypatch):
    h = Host(tmp_path)
    h.arm()
    h.ready()
    jobs = h.records("SELECT * FROM jobs")
    consent = h.records("SELECT * FROM consent")
    h.main["goal"] = "usageLimited"
    with pytest.raises(ValueError, match="usage hold"):
        h.cli("renew")  # first observation may come from a foreground command that fails
    h.cli("tick")
    assert h.records("SELECT usage_limited FROM input_hold") == [(1,)]
    assert h.records("SELECT paused FROM seat") == [(0,)]
    assert h.records("SELECT * FROM jobs") == jobs
    for goal in (None, "complete"):
        h.main["goal"] = goal
        with pytest.raises(ValueError, match="usage hold"):
            h.cli("renew")
    h.main["goal"] = "active"
    h.cli("tick")
    assert not h.queue and not h.starts

    # The active native goal may first continue in a turn without a user message.
    async def anchorless(rpc, thread, repo, **kwargs):
        return await automatic_owner_view(thread, repo, "active")

    with monkeypatch.context() as m:
        m.setattr(h, "read", anchorless)
        for cmd in ("tick", "renew"):
            with pytest.raises(ValueError, match="missing owner input anchor"):
                h.cli(cmd)
    h.main["anchor"] = "new-user-message"
    h.cli("tick")
    with pytest.raises(ValueError, match="owning foreground"):
        h.cli("renew", actor=h.worker)
    h.main["queued"] = True
    with pytest.raises(ValueError):
        h.cli("renew")
    h.main["queued"] = False
    assert h.records("SELECT * FROM consent") == consent
    assert h.records("SELECT * FROM jobs") == jobs
    h.cli("renew")
    assert h.records("SELECT * FROM consent") == consent
    assert h.records("SELECT DISTINCT anchor FROM jobs") == [("new-user-message",)]
    h.cli("tick")
    h.cli("tick")
    h.begin("review-source")
    assert len(h.starts) == 1


@pytest.mark.parametrize("observed_at", [1, 2, 3, 4])
def test_first_usage_limit_in_anchorless_owner_turn(tmp_path, monkeypatch, observed_at):
    h = Host(tmp_path)
    h.arm()
    h.ready()
    consent = h.records("SELECT * FROM consent")
    original = h.read
    reads = 0
    automatic_goal = "usageLimited"

    async def read(rpc, thread, repo, *, owner=False, **kwargs):
        nonlocal reads
        if owner:
            reads += 1
            if reads >= observed_at:
                return await automatic_owner_view(thread, repo, automatic_goal)
        return await original(rpc, thread, repo, owner=owner, **kwargs)

    with monkeypatch.context() as m:
        m.setattr(h, "read", read)
        with pytest.raises(ValueError, match="missing owner input anchor"):
            h.cli("tick")
        automatic_goal = "active"
        with pytest.raises(ValueError, match="missing owner input anchor"):
            h.cli("renew")
    assert h.records("SELECT * FROM input_hold") == [(1, 1)]
    assert h.records("SELECT paused,anchor FROM seat") == [(0, "a")]
    assert h.records("SELECT * FROM consent") == consent
    assert not h.queue and not h.starts
    h.main.update(anchor="actual-owner-message", goal="complete")
    with pytest.raises(ValueError, match="usage hold"):
        h.cli("renew")
    h.main["goal"] = "active"
    h.cli("tick")
    assert not h.starts
    if observed_at == 4:
        assert h.rows()[0][1] == "claimed"  # add already acknowledged, never replay it
        with pytest.raises(ValueError, match="uncertain"):
            h.cli("renew")
    else:
        assert h.records("SELECT state,claim FROM jobs ORDER BY rowid") == [("ready", None), ("waiting", None)]
        h.cli("renew")
        h.cli("tick")
        assert len(h.starts) == 1
    assert h.records("SELECT * FROM consent") == consent


def test_existing_input_hold_survives_database_upgrade(tmp_path):
    h = Host(tmp_path)
    h.arm()
    h.ready()
    consent = h.records("SELECT * FROM consent")
    db = sqlite3.connect(h.path)
    try:
        with db:
            db.execute("DROP TABLE input_hold")
            db.execute("CREATE TABLE input_hold(id INTEGER PRIMARY KEY CHECK(id=1))")
            db.execute("INSERT INTO input_hold VALUES(1)")
    finally:
        db.close()
    h.cli("tick")
    assert not h.starts and h.records("SELECT * FROM input_hold") == [(1, 0)]
    assert h.records("SELECT * FROM consent") == consent
    h.cli("renew")  # an ordinary input hold can still renew for an owner without a native goal
    h.cli("tick")
    assert len(h.starts) == 1


@pytest.mark.parametrize("stop", ["pause", "budgetLimited", "blocked", "interrupted"])
def test_usage_hold_cannot_restore_a_hard_stop(tmp_path, stop):
    h = Host(tmp_path)
    h.arm()
    h.ready()
    h.main["goal"] = "usageLimited"
    h.cli("tick")
    if stop == "pause":
        h.cli("pause")
    elif stop == "interrupted":
        h.main["phase"] = stop
    else:
        h.main["goal"] = stop
    h.cli("tick")
    h.main.update(goal="active", phase="inProgress")
    with pytest.raises(ValueError, match="paused"):
        h.cli("renew")
    h.cli("tick")
    assert h.records("SELECT paused FROM seat") == [(1,)]
    assert all(state == "cancelled" for _, state in h.rows()) and not h.starts


def test_usage_hold_does_not_replay_a_spent_claim(tmp_path):
    h = Host(tmp_path)
    h.arm()
    h.ready()
    h.lose_ack = True
    with pytest.raises(ConnectionError):
        h.cli("tick")
    claimed = h.records("SELECT id,state,claim,turn FROM jobs")
    h.main["goal"] = "usageLimited"
    h.cli("tick")
    h.main["goal"] = "active"
    with pytest.raises(ValueError, match="delivery is uncertain"):
        h.cli("renew")
    h.cli("tick")
    assert h.records("SELECT id,state,claim,turn FROM jobs") == claimed
    assert len(h.starts) == 1 and not h.queue


@pytest.mark.parametrize("limited_at", [2, 3, 4])
def test_usage_limit_at_dispatch_rechecks(tmp_path, monkeypatch, limited_at):
    h = Host(tmp_path)
    h.arm()
    h.ready()
    read = h.read
    owner_reads = 0

    async def limit_at_recheck(rpc, thread, repo, *, owner=False, **kwargs):
        nonlocal owner_reads
        if owner:
            owner_reads += 1
            if owner_reads == limited_at:
                h.main["goal"] = "usageLimited"
        return await read(rpc, thread, repo, owner=owner, **kwargs)

    monkeypatch.setattr(h, "read", limit_at_recheck)
    if limited_at == 4:  # add acknowledged; the durable claim stays spent
        with pytest.raises(ValueError, match="before idle-only start"):
            h.cli("tick")
        assert h.rows()[0][1] == "claimed"
    else:
        h.cli("tick")
        assert h.records("SELECT state,claim FROM jobs ORDER BY rowid") == [("ready", None), ("waiting", None)]
    assert h.records("SELECT usage_limited FROM input_hold") == [(1,)]
    h.cli("tick")
    assert not h.queue and not h.starts


def test_usage_hold_preserves_admitted_lease_and_collects_receipt(tmp_path):
    h = Host(tmp_path)
    h.arm()
    h.ready()
    h.cli("tick")
    h.begin("review-source")
    leases = h.records("SELECT * FROM leases")
    h.main["goal"] = "usageLimited"
    h.cli("tick")
    assert h.seat["phase"] == "inProgress"
    with pytest.raises(ValueError, match="usage hold"):
        h.begin("review-source")
    h.seat.update(status="idle", phase="completed", final=dict(job="review-source", verdict="pass", summary="ok"))
    h.cli("tick")
    assert h.rows() == [("review-source", "pass"), ("review-tests", "waiting")]
    h.main.update(goal="active", anchor="owner-followup")
    h.cli("tick")
    assert len(h.starts) == 1 and h.records("SELECT * FROM leases") == leases
    h.cli("renew")
    h.cli("tick")
    assert len(h.starts) == 2


@pytest.mark.parametrize("change", ["begin-change","terminal-missing"])
def test_sealed_inputs_rechecked(tmp_path,monkeypatch,change):
    h = Host(tmp_path)
    source = tmp_path/"generated.py"
    source.write_text("# frozen")
    original_path = F.file_path
    monkeypatch.setattr(F,"file_path",lambda name: source if name=="tools/session/followup.py" else original_path(name))
    h.arm()
    h.cli("ready","--job","review-source","--sha256",hashlib.sha256(source.read_bytes()).hexdigest())
    h.cli("tick")
    h.begin("review-source")
    if change=="begin-change":
        source.write_text("# changed")
        with pytest.raises(ValueError,match="sealed evidence"):
            h.begin("review-source")
        source.write_text("# frozen")
    else:
        source.rename(tmp_path/"moved.py")
    h.seat.update(status="idle",phase="completed",final=dict(job="review-source",verdict="pass",summary="checked"))
    h.cli("tick")
    h.cli("tick")
    assert h.rows()[0][1] in ("blocked","cancelled") and len(h.starts)==1
    assert h.rows()[1][1]=="cancelled"


def test_direct_input_required(tmp_path):
    h = Host(tmp_path)
    h.seat["direct"]=False
    with pytest.raises(ValueError,match="direct-input capability"):
        h.arm()
    h.seat["direct"]=True
    h.arm()
    h.ready()
    h.deny_add=True
    h.cli("tick")
    h.cli("tick")
    assert not h.starts and h.rows()==[("review-source","blocked-direct-input"),("review-tests","cancelled")]


def test_owner_identity_is_never_a_worker(tmp_path):
    h = Host(tmp_path)
    with pytest.raises(ValueError):
        h.cli("reserve","--owner",h.owner,"--worker",h.owner)
    assert not h.starts

def test_foreground_identity_and_two_party_consent(tmp_path):
    h = Host(tmp_path)
    stranger = str(uuid4())
    with pytest.raises(ValueError):
        h.cli("reserve","--owner",h.owner,"--worker",h.worker,actor=stranger)
    h.cli("reserve","--owner",h.owner,"--worker",h.worker)
    with pytest.raises(ValueError):
        h.cli("arm","--plan",str(h.plan),actor=stranger)
    h.cli("arm","--plan",str(h.plan))
    h.ready()
    h.cli("tick")
    assert not h.starts
    with pytest.raises(ValueError):
        h.cli("accept",actor=stranger)
    h.accept()
    h.cli("tick")
    assert len(h.starts)==1


def test_host_became_busy_at_queue_start(tmp_path):
    h = Host(tmp_path)
    h.arm()
    h.ready()
    h.race=True
    with pytest.raises(ValueError,match="active or pending"):
        h.cli("tick")
    h.cli("tick")
    assert not h.starts and not h.queue and h.rows()[0][1]=="claimed"


def test_mixed_worker_input_blocks_work_and_successor(tmp_path):
    h = Host(tmp_path)
    h.arm()
    h.ready()
    h.cli("tick")
    h.seat["inputs"].append("manual request")
    with pytest.raises(ValueError,match="mixed or stale"):
        h.begin("review-source")
    h.seat.update(status="idle",phase="completed",final=dict(job="review-source",verdict="pass",summary="text"))
    h.cli("tick")
    assert h.rows()==[("review-source","blocked"),("review-tests","cancelled")]

