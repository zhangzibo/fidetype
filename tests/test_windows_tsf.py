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
            allowed = False
            with pytest.raises(PermissionError):
                replay([event(6, 7)])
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
