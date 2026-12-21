# Send Collector commits to a Windows text store

A Windows desktop application can insert committed text at the selection in its own Text Services Framework (TSF) document. The application must already host a TSF text store and explicitly attach the consumer. The default Collector exporter writes to memory or a local file.

## Configure the Collector

Add a decision log to an existing pipeline and choose a private local path. Retain every trust decision in order, including provisional decisions, offers and abstentions. These events let the consumer detect late or repeated commits. A stub's typed-output log omits those events and cannot serve as the input. The decision log contains the original alternatives and metadata.

```toml
[exporters.typing]
type = "jsonl"
types = ["trust_decision"]
path = "out/decisions.jsonl"
```

Add `"typing"` to the pipeline's `exporters` list. The existing exporter licence options apply. For example, `refuse_research_only = true` with `unknown_licence = "refuse"` drops decisions with research-only or unknown licences before writing the file.

## Attach the document consumer

Only decisions with nonnegative integer sequence and utterance numbers can type text. The consumer uses the embedded os_text exporter with an insertion callback for this particular document.

Make the repository's [document.py](../sdk/windows-tsf/document.py) available to the application's Windows Python runtime with Fidetype installed. It uses the Python standard library and the system TSF COM interfaces. Keep one consumer per document and source replay. In this example, the application opens its completed Collector log and schedules the callback on its document's owning STA thread. The host obtains the writable edit cookie in `ITfEditSession::DoEditSession`. The example's `edit_document` stands for that host callback. [Microsoft edit-session reference](https://learn.microsoft.com/en-us/windows/win32/api/msctf/nf-msctf-itfcontext-requesteditsession)

```python
from document import DocumentConsumer

with DocumentConsumer(separator=" ", field_is_eligible=editor.check_field_and_consent) as sink:
    with open("out/decisions.jsonl", encoding="utf-8") as records:
        def insert_records(context_address, write_cookie):
            sink.replay(records, context_address, write_cookie)

        edit_document(insert_records)  # run synchronously before closing the file
```

Here `editor.check_field_and_consent(context_address)` is a host callback. Return exactly `True` only while the original field owns focus, accepts ordinary editable text and has current consent. Reject password, sensitive and unknown fields. The consumer checks at batch entry and around native interface lookup for each insertion. Keep the check synchronous and free of side effects. Omitting the callback leaves field checks entirely to the host.

Create the consumer on the owning thread. Call `sink.deactivate()` immediately on blur, field change, opt-out or disconnect, even if focus may return before the next check. Deactivation, context manager exit and a failed field check permanently revoke delivery. Denial, stale callbacks and off-thread delivery raise `PermissionError`. A callback exception propagates. Discard queued work and use a fresh consumer and source session after renewed consent.

For live input, the host can queue small batches of Collector `(source, event)` pairs and call `sink.deliver(batch, context_address, write_cookie)` inside each writable edit session. Pass a live, borrowed `ITfContext*` address as a Python integer. The consumer releases the insertion interface and returned range on that thread. The host controls the document selection and caret. [Microsoft insertion reference](https://learn.microsoft.com/en-us/windows/win32/api/msctf/nf-msctf-itfinsertatselection-inserttextatselection)

The consumer acts on final text commits. It reads the original decision, clips a prefix to its committed word count and drops malformed counts. It tracks sequence and utterance within each session. Replaying the same records into the same consumer types each commit once. Use a source checkpoint if the application resumes an existing document in a new process. If the host reports an insertion error, delivery raises and consumes that event for this consumer's lifetime, because the document may already have changed. An optional `audit_path` records successful insertions with their source decisions. Use a different path from the input log.

On the owning thread, call `sink.audit_snapshot()` while the document is active. Each in-memory entry pairs the source stream and exact insertion with the full decision. The decision can include words the user never typed. Treat these records as private. Discard any copies on revocation. Deactivation clears the consumer's records. It cannot erase copies that the host saved separately.

For both replay and live delivery, split large inputs into ordered batches before calling the consumer. Each call accepts up to 1,024 items and 4 MiB of Python objects, including container overhead. Keep the same consumer across calls.

An attempt remains uncertain if the editor fails to acknowledge it. Check the document before trying another insertion. A full audit stops further insertions. The consumer allows up to 128 attempts and 1 MiB of combined UTF-8 payload per document.

The Windows x64 tests use a windowless text store and a hidden EDIT control owned by the application. They check selection replacement, Unicode, duplicate suppression and consent through the system TSF manager. Typing into another application requires a separately installed and activated Windows input service.

## Use a C# decision tracker in this host

A Windows application hosting Python and .NET can pass a fresh `Fidetype.DecisionTracker` to the same document consumer. The tracker sees the full ordered stream. Insertion requires its `ForwardableText` to match the original top candidate. The TSF consumer also checks sequence, finality and the committed word count. A refused final still closes its utterance. Typed-output audit rows retain the original decision.

Build the [C# binding](../sdk/csharp/README.md) and place its matching native library next to `Fidetype.dll`. The following example uses Python.NET in the application's Python environment. Set `assembly_path` to the full path of that trusted assembly. The host supplies the same synchronous `edit_document` callback as above.

```python
import clr
from document import DocumentConsumer

clr.AddReference(str(assembly_path))
from Fidetype import DecisionTracker

tracker = DecisionTracker()
try:
    with DocumentConsumer(decision_tracker=tracker) as sink:
        with open("out/decisions.jsonl", encoding="utf-8") as records:
            edit_document(lambda context, cookie: sink.replay(records, context, cookie))
finally:
    tracker.Dispose()
```

Keep the tracker and consumer together for the document's lifetime, including retries. Direct Collector items can use `sink.deliver(items, context, cookie)` inside the same callback. The host retains ownership of consent, document selection and the write cookie.

On Windows x64, run `python -m pytest -q tests/test_windows_tsf.py` from the repository root. To include the managed path, install Python.NET in the test environment and set `FIDETYPE_TEST_CSHARP_ASSEMBLY` to the built assembly's absolute path. That test sends generated input through the Collector, the real C# tracker and Windows TSF into a process-owned text store.
