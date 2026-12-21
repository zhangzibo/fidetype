"""Generated Collector decisions for process-owned TSF targets on Windows."""
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import json
import os
from pathlib import Path
import struct
import subprocess
import sys

import pytest

from fidetype.collector import Collector, parse
from fidetype.collector.exporters import OsTextExporter


SDK = Path(__file__).resolve().parents[1] / "sdk/windows-tsf"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def event(unit, seq, **changes):
    return dict({"type": "trust_decision", "seq": seq, "utterance": unit, "session": "fixture",
                 "action": "COMMIT", "is_final": True, "shown": ["generated"]}, **changes)


def test_closed_and_off_thread_callbacks_cannot_insert(monkeypatch):
    consumer = load("document_consumer", SDK / "document.py")
    calls = []
    monkeypatch.setattr(consumer, "insert_at_selection", lambda *a, **kw: calls.append(a))
    with consumer.DocumentConsumer() as sink:
        with ThreadPoolExecutor(max_workers=1) as pool:
            with pytest.raises(PermissionError):
                pool.submit(sink.deliver, [("in", event(0, 0))], 1, 2).result()
        sink.deliver([("in", event(0, 0))], 1, 2)
    with pytest.raises(PermissionError):
        sink.replay([json.dumps(event(1, 1))], 1, 2)
    assert calls == [(1, 2, "generated")]


@pytest.mark.parametrize("denial", [False, None, 1, "error", "blur"])
def test_field_revocation_is_permanent(monkeypatch, denial):
    consumer = load("document_consumer", SDK / "document.py")
    monkeypatch.setattr(consumer, "insert_at_selection", lambda *a, **kw: pytest.fail("unexpected write"))
    allowed = True

    def eligible(context):
        assert context == 123
        if allowed == "error":
            raise RuntimeError("field unavailable")
        if allowed == "blur":
            sink.deactivate()
            return True
        return allowed

    def records():
        nonlocal allowed
        allowed = denial
        yield json.dumps(event(0, 0))

    with consumer.DocumentConsumer(field_is_eligible=eligible) as sink:
        with pytest.raises(RuntimeError if denial == "error" else PermissionError):
            sink.replay(records(), 123, 2)
        allowed = True
        with pytest.raises(PermissionError):
            sink.deliver([("in", event(1, 1))], 123, 3)
        assert sink.exporter.stats()["typed"] == 0


def test_tsf_filter_and_error_retry():
    calls = []
    def insert(text, ev):
        calls.append(text)
        if text == " try":
            raise RuntimeError("ambiguous result")
    sink = OsTextExporter("document", lambda _: None, backend="windows-tsf", on_type=insert)
    rows = [event(0, 0, is_final=False), event(0, 1, action="ABSTAIN"), event(0, 2),
            event(1, 3, shown=["a hidden tail"], n_words_committed=1, complete=False),
            event(1, 4), event(2, 5, n_words_committed=False), event(3, 6, shown=[" "]),
            event(4, 7, profile="control"), event(5, 8, shown=["try"])]
    with pytest.raises(RuntimeError, match="ambiguous"):
        sink.deliver([("test", row) for row in rows])
    sink.deliver([("test", row) for row in rows])
    assert calls == ["a", " try"]
    assert sink.stats()["typed"] == 1
    sink.deliver([("test", event(0, 0, session="other", shown=["two  spaces"]))])
    assert calls[-1] == " two  spaces"


def test_private_audit_precedes_insert_and_clears(monkeypatch, tmp_path):
    consumer = load("document_consumer", SDK / "document.py")
    monkeypatch.chdir(tmp_path)
    row = event(0, 0, shown=["leaf hidden", "alternative"], n_words_committed=1,
                complete=False, input={"extra": [{"score": 0.875}]})
    original = json.loads(json.dumps(row))
    next_row = event(1, 1, shown=["oak \U0001f333"])
    calls = []

    def insert(ctx, cookie, text, *, before_insert):
        before_insert()
        entry = sink.audit_snapshot()[-1]
        assert entry.status == "uncertain" and entry.typed == text
        assert entry.decision == (original if not calls else next_row)
        with pytest.raises(RuntimeError, match="reentrant"):
            sink.deliver([("in", event(9, 9))], ctx, cookie)
        row["shown"].clear()
        row["input"]["extra"][0]["score"] = 0
        calls.append(text)

    monkeypatch.setattr(consumer, "insert_at_selection", insert)
    with consumer.DocumentConsumer(separator=" | ") as sink:
        sink.deliver([("private-stream", row)], 1, 2)
        sink.replay(map(json.dumps, [original, next_row, next_row]), 1, 3)
        assert calls == ["leaf", " | oak \U0001f333"]
        snapshot = sink.audit_snapshot()
        assert isinstance(snapshot, tuple)
        assert [entry.stream for entry in snapshot] == ["private-stream", "decisions"]
        assert [entry.typed for entry in snapshot] == calls
        assert [entry.decision for entry in snapshot] == [original, next_row]
        assert all(entry.status == "accepted" for entry in snapshot)
        snapshot[0].decision["input"]["extra"].clear()
        assert json.loads(sink.audit_snapshot()[0].decision_json) == original
        with pytest.raises(AttributeError):
            snapshot[0].typed = "changed"
        with pytest.raises(TypeError):
            snapshot[0].decision_json[0] = 0
        for sensitive in ("leaf", "hidden", "alternative", "private-stream", "oak", "fixture"):
            assert sensitive not in repr(snapshot) + str(snapshot[0]) + repr(sink)
        assert "leaf" not in repr(sink.exporter.stats())
        with ThreadPoolExecutor(max_workers=1) as pool:
            assert pool.submit(sink.audit_snapshot).result() == ()
        assert sink.audit_snapshot() == snapshot
        with consumer.DocumentConsumer() as other:
            assert other.audit_snapshot() == ()
    assert sink.audit_snapshot() == ()
    assert not sink._audit and sink._audit_bytes == 0
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("route", ["deliver", "replay"])
@pytest.mark.parametrize("container", [list, tuple])
@pytest.mark.parametrize("mutator, tracked_route", [
    ("eligibility", False), ("insertion", False),
    ("eligibility", True), ("tracker", True), ("insertion", True),
])
def test_whole_batch_frozen_before_host_calls(monkeypatch, tmp_path, route, container, mutator, tracked_route):
    consumer = load("document_consumer", SDK / "document.py")
    path = tmp_path / "explicit.jsonl"
    rows = [event(i, i, shown=[f"item{i} withheld"], n_words_committed=1,
                  input={"marker": [i]}) for i in range(2)]
    originals = json.loads(json.dumps(rows))
    lines = container(bytearray(json.dumps(row), "utf-8") for row in rows)
    items = container(("in", row) for row in rows)
    writes = []
    tracked = []

    def expand():
        for i, row in enumerate(rows):
            row["n_words_committed"] = 2
            row["input"]["marker"].clear()
            lines[i][:] = json.dumps(row).encode()

    def eligible(ctx):
        if mutator == "eligibility" and items:
            expand()
            if tracked_route and container is list:
                items.clear()
                lines.clear()
        return True

    class Tracker:
        def Push(self, line):
            if mutator == "tracker":
                expand()
            tracked.append(json.loads(line))
            self.ForwardableText = tracked[-1]["shown"][0]
            return self

    def insert(ctx, cookie, text, *, before_insert):
        before_insert()
        if mutator == "insertion":
            expand()
        writes.append(text)

    monkeypatch.setattr(consumer, "insert_at_selection", insert)
    with consumer.DocumentConsumer(field_is_eligible=eligible, audit_path=path,
                                   decision_tracker=Tracker() if tracked_route else None) as sink:
        if route == "deliver":
            sink.deliver(items, 1, 2)
        else:
            sink.replay(lines, 1, 2)
        assert rows[1]["n_words_committed"] == 2
        assert writes == ["item0", " item1"]
        assert tracked == (originals if tracked_route else [])
        assert [entry.decision for entry in sink.audit_snapshot()] == originals
        assert [entry.typed for entry in sink.audit_snapshot()] == writes
    assert [json.loads(line)["decision"] for line in path.read_text().splitlines()] == originals


@pytest.mark.parametrize("route", ["deliver", "replay"])
@pytest.mark.parametrize("limit", ["rows", "bytes"])
@pytest.mark.parametrize("container", [list, tuple, None])
def test_bounded_batch_rejected_before_tracking_or_insertion(monkeypatch, route, limit, container):
    consumer = load("document_consumer", SDK / "document.py")

    def forbidden(*args, **kwargs):
        pytest.fail("host called for an oversized batch")

    class Tracker:
        Push = forbidden

    monkeypatch.setattr(consumer, "insert_at_selection", forbidden)
    eligible = forbidden if container else lambda ctx: True
    with consumer.DocumentConsumer(field_is_eligible=eligible, decision_tracker=Tracker()) as sink:
        sink._MAX_BATCH_ROWS = 2
        sink._MAX_BATCH_BYTES = 8192

        def records():
            for index in range(3):
                row = event(index, index)
                if limit == "bytes" and index == 1:
                    row["input"] = {"nested": ["x" * 8192]}
                yield ("in", row) if route == "deliver" else json.dumps(row)
                if container is None and limit == "bytes" and index == 1:
                    pytest.fail("read past byte limit")
            if container is None:
                pytest.fail("read past row limit")

        batch = container(records()) if container else records()
        with pytest.raises(BufferError, match="batch"):
            getattr(sink, route)(batch, 1, 2)
        assert sink.audit_snapshot() == () and sink.exporter.stats()["typed"] == 0


@pytest.mark.parametrize("route", ["deliver", "replay"])
def test_live_source_cannot_restore_lost_consent(monkeypatch, route):
    consumer = load("document_consumer", SDK / "document.py")
    allowed = True
    yielded = []
    tracked = []
    writes = []

    def records():
        nonlocal allowed
        for i, allowed in enumerate((True, False, True)):
            yielded.append(i)
            row = event(i, i)
            yield ("in", row) if route == "deliver" else json.dumps(row)

    class Tracker:
        ForwardableText = "generated"

        def Push(self, line):
            tracked.append(line)
            return self

    monkeypatch.setattr(consumer, "insert_at_selection", lambda *args, **kwargs: writes.append(args))
    with consumer.DocumentConsumer(field_is_eligible=lambda ctx: allowed, decision_tracker=Tracker()) as sink:
        with pytest.raises(PermissionError):
            getattr(sink, route)(records(), 1, 2)
        assert yielded == [0, 1]
        allowed = True
        with pytest.raises(PermissionError):
            sink.deliver([("in", event(3, 3))], 1, 2)
        assert not tracked and not writes
        assert sink.audit_snapshot() == () and sink.exporter.stats()["typed"] == 0


@pytest.mark.parametrize("route", ["deliver", "replay"])
@pytest.mark.parametrize("failure", ["iter", "next", "rows", "bytes", "invalid", "tracker", "editor"])
@pytest.mark.parametrize("denial", [False, "error"])
def test_live_failure_rechecks_consent_and_preserves_error(monkeypatch, route, failure, denial):
    consumer = load("document_consumer", SDK / "document.py")
    allowed = True
    tracked, writes = [], []
    original_error = OSError("source or host failed")

    def eligible(ctx):
        if allowed == "error":
            raise RuntimeError("eligibility unavailable")
        return allowed

    def item(index):
        row = event(index, index)
        return ("in", row) if route == "deliver" else json.dumps(row)

    class Source:
        def __iter__(self):
            nonlocal allowed
            if failure == "iter":
                allowed = denial
                raise original_error
            return self.rows()

        def rows(self):
            nonlocal allowed
            yield item(1)
            if failure in ("tracker", "editor"):
                return
            if failure == "rows":
                for i in range(2, 1025):
                    yield item(i)
            allowed = denial
            if failure == "next":
                raise original_error
            if failure == "invalid":
                yield ("in", None) if route == "deliver" else None
            elif failure == "bytes":
                large = event(2, 2, extra="x" * 8192)
                yield ("in", large) if route == "deliver" else json.dumps(large)
            else:
                yield item(1025)

    class Tracker:
        ForwardableText = "generated"

        def Push(self, line):
            nonlocal allowed
            tracked.append(json.loads(line)["seq"])
            if failure == "tracker" and tracked[-1] == 1:
                allowed = denial
                raise original_error
            return self

    def insert(ctx, cookie, text, *, before_insert):
        nonlocal allowed
        before_insert()
        if failure == "editor" and writes:
            allowed = denial
            raise original_error
        writes.append(text)

    monkeypatch.setattr(consumer, "insert_at_selection", insert)
    with consumer.DocumentConsumer(field_is_eligible=eligible, decision_tracker=Tracker()) as sink:
        send = getattr(sink, route)
        send([item(0)], 1, 2)
        assert len(sink.audit_snapshot()) == 1
        if failure == "bytes":
            sink._MAX_BATCH_BYTES = 8192
        expected = {"invalid": ValueError, "rows": BufferError, "bytes": BufferError}.get(failure, OSError)
        with pytest.raises(expected) as exc:
            send(Source(), 1, 2)
        if expected is OSError:
            assert exc.value is original_error
        assert sink.audit_snapshot() == () and not sink._audit and sink._audit_bytes == 0
        allowed = True
        with pytest.raises(PermissionError):
            send([item(1026)], 1, 2)
        assert tracked == ([0, 1] if failure in ("tracker", "editor") else [0])
        assert writes == ["generated"] and sink.exporter.stats()["typed"] == 1


@pytest.mark.parametrize("route", ["deliver", "replay"])
def test_eligible_live_overflow_can_retry_in_ordered_batches(monkeypatch, route):
    consumer = load("document_consumer", SDK / "document.py")
    writes = []

    def insert(ctx, cookie, text, *, before_insert):
        before_insert()
        writes.append(text)

    def item(i):
        row = event(i, i, action="COMMIT" if i in (0, 1025) else "OFFER")
        return ("in", row) if route == "deliver" else json.dumps(row)

    monkeypatch.setattr(consumer, "insert_at_selection", insert)
    with consumer.DocumentConsumer(field_is_eligible=lambda ctx: True) as sink:
        send = getattr(sink, route)
        send([item(0)], 1, 2)
        previous = sink.audit_snapshot()
        with pytest.raises(BufferError, match="batch"):
            send(map(item, range(1, 1026)), 1, 2)
        assert sink.audit_snapshot() == previous and writes == ["generated"]
        send(map(item, range(1, 1025)), 1, 2)
        send([item(1025)], 1, 2)
        assert [entry.decision["seq"] for entry in sink.audit_snapshot()] == [0, 1025]
        assert writes == ["generated", " generated"]
        assert sink.exporter.stats()["not_committed"] == 1024


@pytest.mark.parametrize("route", ["deliver", "replay"])
@pytest.mark.parametrize("deny", ["entry", "iterator", "exhaustion"])
def test_live_consent_boundaries(monkeypatch, route, deny):
    consumer = load("document_consumer", SDK / "document.py")
    allowed = deny != "entry"
    calls = []

    class Live(list):
        def __iter__(self):
            nonlocal allowed
            calls.append("iter")
            allowed = deny != "iterator"
            return self.records()

        def records(self):
            nonlocal allowed
            calls.append("next")
            allowed = True
            row = event(0, 0)
            yield ("in", row) if route == "deliver" else json.dumps(row)
            allowed = False

    def forbidden(*args, **kwargs):
        pytest.fail("unexpected insertion")

    monkeypatch.setattr(consumer, "insert_at_selection", forbidden)
    with consumer.DocumentConsumer(field_is_eligible=lambda ctx: allowed) as sink:
        with pytest.raises(PermissionError):
            getattr(sink, route)(Live(), 1, 2)
        assert calls == {"entry": [], "iterator": ["iter"], "exhaustion": ["iter", "next"]}[deny]
        assert sink.audit_snapshot() == ()


def test_preparation_guards_reentry_and_freezes_reused_record(monkeypatch):
    consumer = load("document_consumer", SDK / "document.py")
    calls = []

    def insert(ctx, cookie, text, *, before_insert):
        before_insert()
        calls.append(text)

    def records():
        with pytest.raises(RuntimeError, match="reentrant"):
            sink.replay([json.dumps(event(0, 0))], 9, 9)
        row = event(0, 0, shown=["only withheld"], n_words_committed=1)
        yield "in", row
        row.update(event(1, 1, shown=["next"]))
        yield "in", row

    monkeypatch.setattr(consumer, "insert_at_selection", insert)
    with consumer.DocumentConsumer() as sink:
        sink.deliver(records(), 1, 2)
        assert calls == ["only", " next"]
        assert [e.decision["seq"] for e in sink.audit_snapshot()] == [0, 1]


def test_tracker_mutation_and_veto_do_not_change_audit(monkeypatch, tmp_path):
    consumer = load("document_consumer", SDK / "document.py")
    path = tmp_path / "explicit.jsonl"
    row = event(1, 1, shown=["kept hidden"], n_words_committed=1)
    original = json.loads(json.dumps(row))

    class Tracker:
        def Push(self, line):
            data = json.loads(line)
            self.ForwardableText = data["shown"][0] if data["seq"] else None
            if data["seq"] == 1:
                row["shown"][0] = "replacement"
            return self

    def insert(ctx, cookie, text, *, before_insert):
        before_insert()
        assert text == "kept"
        row["seq"] = 90

    monkeypatch.setattr(consumer, "insert_at_selection", insert)
    with consumer.DocumentConsumer(decision_tracker=Tracker(), audit_path=path) as sink:
        sink.deliver([("in", event(0, 0)), ("in", row)], 1, 2)
        sink.replay([json.dumps(original)], 1, 2)
        assert len(sink.audit_snapshot()) == sink.exporter.stats()["typed"] == 1
        assert sink.audit_snapshot()[0].decision == original
    assert json.loads(path.read_text(encoding="utf-8")) == {"typed": "kept", "decision": original}


@pytest.mark.parametrize("failure", ["rows", "bytes", "unavailable", "lossy", "nonfinite", "nul"])
def test_audit_failure_blocks_insert(monkeypatch, failure):
    consumer = load("document_consumer", SDK / "document.py")
    calls = []

    def insert(ctx, cookie, text, *, before_insert):
        before_insert()
        calls.append(text)

    class Unavailable(list):
        def append(self, entry):
            raise MemoryError("audit unavailable")

    monkeypatch.setattr(consumer, "insert_at_selection", insert)
    with consumer.DocumentConsumer() as sink:
        sink.deliver([("in", event(0, 0))], 1, 2)
        previous = list(sink._audit)
        row = event(1, 1, shown=["ok hidden"], n_words_committed=1)
        error = BufferError
        if failure == "rows":
            sink._MAX_AUDIT_ROWS = 1
        elif failure == "bytes":
            sink._MAX_AUDIT_BYTES = sink._audit_bytes + 256
            row["extra"] = "x" * 256
        elif failure == "unavailable":
            sink._audit = Unavailable(previous)
            error = MemoryError
        elif failure == "nul":
            row["shown"] = ["partial\x00insertion"]
            error = ValueError
        else:
            row["extra"] = {1: "changed key"} if failure == "lossy" else float("nan")
            error = ValueError
        with pytest.raises(error):
            sink.deliver([("in", row)], 1, 2)
        sink.deliver([("in", event(1, 2))], 1, 2)
        assert sink._audit == previous
        assert calls == ["generated"] and sink.exporter.stats()["typed"] == 1


def test_ambiguous_insert_is_unconfirmed_and_never_retried(monkeypatch, tmp_path):
    consumer = load("document_consumer", SDK / "document.py")
    path = tmp_path / "explicit.jsonl"
    calls = []

    def insert(ctx, cookie, text, *, before_insert):
        before_insert()
        calls.append(text)
        raise OSError("ambiguous result")

    monkeypatch.setattr(consumer, "insert_at_selection", insert)
    with consumer.DocumentConsumer(audit_path=path) as sink:
        with pytest.raises(OSError, match="ambiguous"):
            sink.replay([json.dumps(event(0, 0))], 1, 2)
        sink.deliver([("in", event(0, 0)), ("in", event(0, 1))], 1, 2)
        assert calls == ["generated"] and sink.exporter.stats()["typed"] == 0
        entry, = sink.audit_snapshot()
        assert entry.status == "uncertain" and entry.decision == event(0, 0)
    assert not sink._audit and path.read_bytes() == b""


@pytest.mark.parametrize("when", ["lookup", "consent", "insert", "other-thread"])
def test_reentrant_revocation_clears_pending_audit(monkeypatch, when):
    consumer = load("document_consumer", SDK / "document.py")
    calls = []

    def eligible(ctx):
        if when == "consent" and sink.audit_snapshot():
            sink.deactivate()
        return True

    def insert(ctx, cookie, text, *, before_insert):
        entry, = sink.audit_snapshot()
        assert entry.status == "uncertain"
        if when == "lookup":
            sink.deactivate()
        if when == "other-thread":
            with ThreadPoolExecutor(max_workers=1) as pool:
                pool.submit(sink.deactivate).result(timeout=5)
        before_insert()
        calls.append(text)
        sink.deactivate()

    monkeypatch.setattr(consumer, "insert_at_selection", insert)
    with consumer.DocumentConsumer(field_is_eligible=eligible) as sink:
        if when == "insert":
            sink.deliver([("in", event(0, 0))], 1, 2)
        else:
            with pytest.raises(PermissionError):
                sink.deliver([("in", event(0, 0))], 1, 2)
        assert calls == (["generated"] if when == "insert" else [])
        assert sink.audit_snapshot() == ()
        assert not sink._audit and sink._audit_bytes == 0
        with pytest.raises(PermissionError):
            sink.deliver([("in", event(1, 1))], 1, 2)


@pytest.mark.skipif(sys.platform != "win32" or struct.calcsize("P") != 8,
                    reason="requires Windows x64 TSF and the windowless x64 test store")
def test_collector_log_to_system_tsf(tmp_path):
    # Other application tests may have chosen a different COM apartment.
    subprocess.run([sys.executable, "-B", "-I", __file__, str(tmp_path)], check=True, timeout=30)


@pytest.mark.skipif(sys.platform != "win32" or struct.calcsize("P") != 8, reason="Windows x64 TSF")
def test_system_tsf_to_hidden_win32_edit():
    # Isolate the STA, thread manager and message-only EDIT from the pytest process.
    subprocess.run([sys.executable, "-I", "-B", __file__, "--owned-edit"], check=True, timeout=30)


def run_owned_edit():
    host = load("owned_store", SDK / "tests/owned_store.py")
    consumer = load("document_consumer", SDK / "document.py")
    initial = "\U0001f333[replace]!"
    suppressed = [event(0, 0, action="OFFER"), event(1, 1, is_final=False),
                  event(2, 2, action="ABSTAIN"), event(2, 3),
                  event(3, 4, n_words_committed="invalid")]
    prefix = event(4, 5, shown=["leaf hidden"], n_words_committed=1, complete=False)
    final = event(5, 6, shown=["oak \U0001f333"])
    observed = []
    snapshot = tuple
    original_insert = host.EditStore.insert

    def observe_insert(store, this, flags, *args):
        if not (flags & 2):  # Inspect the reservation before EM_REPLACESEL.
            observed.append(snapshot())
        return original_insert(store, this, flags, *args)

    host.EditStore.insert = observe_insert
    with host.edit_document(initial) as (store, edit):
        assert store.eligible() and store.read() == initial
        # The tree occupies two UTF-16 code units. Keep both surrounding delimiters.
        store.select(3, 10)
        assert store.selected() == (3, 10)

        def reject_invalid_cookie(ctx, cookie):
            with pytest.raises(OSError, match="HRESULT"):
                consumer.insert_at_selection(ctx, 0, "unlocked")

        edit(reject_invalid_cookie)
        assert store.read() == initial and store.writes == 0
        allowed = True
        with consumer.DocumentConsumer(field_is_eligible=lambda _: allowed and store.eligible()) as sink:
            snapshot = sink.audit_snapshot

            def replay(rows):
                edit(lambda ctx, cookie: sink.replay(map(json.dumps, rows), ctx, cookie))

            replay(suppressed)
            assert store.read() == initial and store.selected() == (3, 10)
            assert store.writes == 0
            replay([prefix, prefix])
            assert store.read() == "\U0001f333[leaf]!" and store.selected() == (7, 7)
            assert store.writes == 1
            edit(lambda ctx, cookie: sink.deliver([("in", final)], ctx, cookie))
            expected = "\U0001f333[leaf oak \U0001f333]!"
            assert store.read() == expected and store.selected() == (14, 14)
            replay([*suppressed, prefix, final])
            assert store.writes == sink.exporter.stats()["typed"] == 2
            assert store.read() == expected
            assert [len(rows) for rows in observed] == [1, 2]
            assert all(rows[-1].status == "uncertain" for rows in observed)
            assert [rows[-1].typed for rows in observed] == ["leaf", " oak \U0001f333"]
            assert [rows[-1].decision for rows in observed] == [prefix, final]
            assert [row.stream for row in snapshot()] == ["decisions", "in"]
            assert [row.status for row in snapshot()] == ["accepted", "accepted"]
            allowed = False
            with pytest.raises(PermissionError):
                replay([event(6, 7)])
            assert snapshot() == () and not sink._audit
            allowed = True
            with pytest.raises(PermissionError):
                replay([event(7, 8)])
            assert store.read() == expected and store.writes == 2
            assert store.eligible() and not store.writable


@pytest.mark.skipif(sys.platform != "win32" or struct.calcsize("P") != 8, reason="Windows x64 TSF")
def test_managed_tracker_to_owned_document(tmp_path):
    assembly = os.environ.get("FIDETYPE_TEST_CSHARP_ASSEMBLY")
    if not assembly:
        pytest.skip("set FIDETYPE_TEST_CSHARP_ASSEMBLY to the built C# tracking library")
    import clr

    clr.AddReference(str(Path(assembly).resolve()))
    from Fidetype import DecisionTracker

    host = load("owned_store", SDK / "tests/owned_store.py")
    consumer = load("document_consumer", SDK / "document.py")
    source, output = tmp_path / "generated.jsonl", tmp_path / "decisions.jsonl"

    def row(unit, seq, **changes):
        return event(unit, seq, **({"p_top1": 0.9, "score_semantics": "calibrated_prob"} | changes))

    prefix = row(2, 3, shown=["two\t\U0001f333"], complete=False, n_words_committed=2, n_words_top1=3)
    rows = [row(0, 0, is_final=False), row(0, 1, action="OFFER"), row(1, 2, p_top1=2),
            prefix, prefix, row(2, 4), row(3, 5, shown=["allowed hidden"], n_words_committed=1),
            row(4, 6, action="ABSTAIN"), row(4, 7), row(5, 8, shown=["last"]),
            row(6, 9, shown=["embedded\x00nul"])]  # C ABI substitutes U+FFFD; the texts differ
    source.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    config = {"receivers": {"in": {"type": "file", "paths": [str(source)]}},
              "exporters": {"out": {"type": "jsonl", "types": ["trust_decision"], "path": str(output)}},
              "pipelines": {"main": {"receivers": ["in"], "exporters": ["out"]}}}
    Collector(parse(config, base_dir=tmp_path), log=lambda _: None).run()
    assert [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()] == rows

    def write_in_sta():
        tracker = DecisionTracker()
        try:
            audit = tmp_path / "typed.jsonl"
            with host.document() as (store, edit), consumer.DocumentConsumer(
                decision_tracker=tracker, audit_path=audit
            ) as sink:
                with output.open(encoding="utf-8") as lines:
                    edit(lambda ctx, cookie: sink.replay(lines, ctx, cookie))
                # Replaying the same decisions through the direct entry keeps the same identities.
                edit(lambda ctx, cookie: sink.deliver([("in", r) for r in rows], ctx, cookie))
                edit(lambda ctx, cookie: sink.deliver([("in", row(7, 10, shown=["direct"]))], ctx, cookie))
                assert store.data.decode("utf-16-le") == "two\t\U0001f333 allowed last direct"
                assert sink.exporter.stats()["typed"] == 4
            written = [json.loads(line) for line in audit.read_text(encoding="utf-8").splitlines()]
            assert written[0]["decision"] == prefix
            assert written[1]["decision"] == rows[6] and written[1]["typed"] == " allowed"
            assert len(written) == 4
        finally:
            tracker.Dispose()

    with ThreadPoolExecutor(max_workers=1) as pool:
        pool.submit(write_in_sta).result()


def run_document(tmp_path):
    host = load("owned_store", SDK / "tests/owned_store.py")
    consumer = load("document_consumer", SDK / "document.py")
    source, output = tmp_path / "source.jsonl", tmp_path / "decisions.jsonl"
    with host.document() as (owned, edit):
        def check_batch(ctx, cookie):
            # The host withdraws consent as soon as the first insertion lands.
            def eligible(target):
                return target == ctx and not owned.data

            audit_path = tmp_path / "guarded.jsonl"
            with consumer.DocumentConsumer(field_is_eligible=eligible, audit_path=audit_path) as guarded:
                with pytest.raises(PermissionError):
                    guarded.deliver([("in", event(0, 0)), ("in", event(1, 1))], ctx, cookie)
                assert guarded.exporter.stats()["typed"] == 1
            assert len(audit_path.read_text(encoding="utf-8").splitlines()) == 1
            assert owned.data.decode("utf-16-le") == "generated"

        edit(check_batch)

    prefix = event(2, 2, shown=["seed private-tail"], n_words_committed=1, complete=False)
    rows = [event(0, 0, action="OFFER"), event(1, 1, is_final=False), prefix, prefix,
            event(3, 3, n_words_committed="invalid"), event(4, 10, action="ABSTAIN"),
            event(4, 9, shown=["stale"]), event(5, 11, shown=["tree \U0001f333"])]
    source.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    config = {"receivers": {"input": {"type": "file", "paths": [str(source)]}},
              "exporters": {"typing": {"type": "jsonl", "types": ["trust_decision"], "path": str(output)}},
              "pipelines": {"main": {"receivers": ["input"], "exporters": ["typing"]}}}
    Collector(parse(config, base_dir=tmp_path), log=lambda _: None).run()
    assert output.stat().st_size > 0
    assert [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()] == rows
    with host.document() as (direct_store, edit), consumer.DocumentConsumer() as direct:
        edit(lambda ctx, cookie: direct.deliver([("input", row) for row in rows], ctx, cookie))
        direct_text = direct_store.data.decode("utf-16-le")
    audit = tmp_path / "delivered.jsonl"
    with host.document() as (store, edit), consumer.DocumentConsumer(audit_path=audit) as sink:
        def invalid_cookie(context, cookie):
            with pytest.raises(OSError, match="HRESULT"):
                consumer.insert_at_selection(context, 0, "unlocked")
        edit(invalid_cookie)
        assert store.data == b""
        for _ in range(2):
            with output.open(encoding="utf-8") as lines:
                edit(lambda context, cookie: sink.replay(lines, context, cookie))
        assert store.data.decode("utf-16-le") == direct_text == "seed tree \U0001f333"
        assert sink.exporter.stats()["typed"] == 2
        with pytest.raises(ValueError, match="ordered"):
            edit(lambda ctx, cookie: sink.replay([json.dumps({"typed": "old", "decision": prefix})], ctx, cookie))
    records = [json.loads(line) for line in audit.read_text(encoding="utf-8").splitlines()]
    assert [r["typed"] for r in records] == ["seed", " tree \U0001f333"]
    assert records[0]["decision"] == prefix


if __name__ == "__main__":
    if sys.argv[1:] == ["--owned-edit"]:
        run_owned_edit()
    else:
        run_document(Path(sys.argv[1]))
