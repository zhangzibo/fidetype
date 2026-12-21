# Linux IBus engine bridge

An application can opt into sending final Collector text commits to its own focused editor through an existing IBus engine. The host supplies a trusted decision stream, a user-authorized session and an independent check of its editor field. The bridge connects engine signals and calls `IBus.Engine.commit_text` synchronously. It does not select an engine, change focus, request surrounding text, synthesize keys or queue text. [IBus engine API](https://github.com/ibus/ibus/blob/main/src/ibusengine.h)

## Attach in an engine host

Place `engine_bridge.py` and [fidetype_field_audit.py](fidetype_field_audit.py) together on the host's Python path. Linux runtime dependencies are Fidetype, PyGObject and the IBus 1.0 typelib with the `has-focus-id` construction property. On the engine's GLib dispatch thread, attach once to an engine constructed with `has_focus_id=True`, before enable or focus events. Let IBus deliver the real signals. [IBus focus and content signals](https://github.com/ibus/ibus/blob/main/src/ibusengine.c)

```python
from engine_bridge import attach

bridge = attach(engine)

# In the host's synchronous user opt-in handler for its current editor:
deliver = bridge.bind(
    context=editor.ibus_context_path,
    stream=trusted_stream_id,
    session=fresh_decision_session,
    field_is_plain=editor.is_focused_ordinary_text_field,
    read_field_content=editor.read_current_ibus_content,
)

# From the trusted Collector pipeline on the same thread:
deliver(ordered_items)  # (stream_id, event) pairs, including non-commits

# On user opt-out, engine disconnect or host shutdown:
bridge.close()
```

The editor method is host code. Given the IBus context path, it must positively identify the same focused field, current authorization and ordinary non-sensitive text input on each insertion. Return false for unknown fields. A missing positive answer revokes the binding. Obtain the context from the consenting editor. A path or session copied from an incoming event cannot establish authorization. Use only a source the host has already authenticated and passed through its guard and applicable licence checks.

Binding requires an enabled engine and identified client focus. Client names starting with `fake` are ineligible. Only free-form purpose with zero hints permits insertion. An explicit content notification for the current focus takes precedence. Password, PIN, private hints and unknown values withhold output.

IBus can suppress an unchanged purpose/hints notification across focus changes. For that case, the optional host method `read_field_content(context)` reads the currently focused widget and returns its actual `(IBus.InputPurpose, IBus.InputHints)` tuple, or `None` when uncertain. The bridge calls it at binding and at each attempted insertion until focus or content changes. The host must verify the supplied context owns that widget and must never substitute a cached pair or default values. Without either source of current content evidence the bridge withholds output. [IBus proxy content cache](https://github.com/ibus/ibus/blob/1.5.32/bus/engineproxy.c#L1219-L1239)

A focus change, reset, disable, content update, destroy or close invalidates earlier delivery callbacks. Authorize a fresh session on the current field. Deliver directly on the engine thread. Cross-thread calls and nested deliveries are dropped without queuing.

The bridge uses the Collector's ordered callback mode, currently named `windows-tsf` in `OsTextExporter`. In that mode the exporter calls `on_type` with the authorized extent and consumes sequence and utterance identities before insertion. This path uses no Windows runtime. An empty separator preserves exactly the committed extent. There is no standalone Linux TOML backend. [Collector implementation](../../src/fidetype/collector/exporters.py)

## Private field audit

Submit a list or tuple of plain JSON decisions to protect the whole batch. The bridge copies it before consulting the editor, so a callback cannot expand a later prefix or turn a hold into an insertion. A live iterator submits one decision per yield. The bridge finishes that decision before requesting another. An unreadable submission revokes the binding.

Call `deliver.audit_snapshot()` on the engine thread while the binding is active. Each immutable entry pairs `stream` and the exact `typed` argument with the full NTS decision in `decision_json` (UTF-8 bytes). The `decision` property decodes a detached copy. Treat snapshots as sensitive, including withheld candidates. Discard copies after inspection. Revocation or rebinding clears the bridge's copy. Stale and off-thread calls return an empty tuple.

The bridge reserves an entry immediately before calling the host. Explicit boolean replies give `accepted` or `failed`. IBus gives no insertion acknowledgement, so its status remains `uncertain`. An exception also leaves that status and propagates. Replays cannot repeat the attempt. A hold produces no entry.

Each binding allows 128 attempts and 1 MiB total of UTF-8 decisions, stream IDs and typed text. An unrecordable decision or exhausted budget raises `RuntimeError` before insertion. Stop delivery and obtain fresh authorization. The bridge writes no audit files and sends no telemetry.

## Verification

Run `python -I -B -m pytest -q sdk/linux-ibus/test_engine_bridge.py` with the CPU environment. The suite uses the real exporter, generated decision vectors and synthetic IBus objects.

The [isolated native check](native-test.md) compares each received prefix with its audit entry and checks revocation. A client that cannot supply fresh content or a reliable editor-side field check must remain disabled.
