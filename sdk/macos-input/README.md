# macOS input method bridge

An application-owned InputMethodKit host can send a final Collector text decision to one consenting editor field. The optional Python adapter calls the active client's PyObjC selector `insertText_replacementRange_` synchronously. It uses the current selection range, with both members set to `NSNotFound`. [IMKTextInput protocol, page 8](https://leopard-adc.pepas.com/documentation/Cocoa/Reference/IMKTextInput_Protocol/IMKTextInput_Protocol.pdf#page=8)

## Host integration

For an application-owned editor, see the [controller and opt-in widget adapter](controller.md#widget-adapter).
The lower-level bridge contract follows.

Install Fidetype and the host's PyObjC Foundation and InputMethodKit bindings. In a checkout, add only `sdk/macos-input` to the host's Python path. For a standalone bundle, place [fidetype_field_audit.py](../linux-ibus/fidetype_field_audit.py) beside `imk_bridge.py`. The helper uses only the Python library and requires no IBus installation. Construct one bridge on the main thread for the active input target. Keep it across focus changes. The following calls belong in separate host callbacks.

```python
from imk_bridge import InputBridge

bridge = InputBridge()

# On activation or field change, use the client from the native controller.
focus = bridge.activate(client)

# On explicit opt-in for this field and a fresh authenticated decision session:
deliver = bridge.bind(focus, stream=source_id, session=session_id,
                      field_is_eligible=editor.check_field_and_consent)

# On ordered Collector delivery on the same thread:
deliver(items)  # (source_id, decision) pairs

# On blur, opt-out, controller deactivation, disconnect or shutdown:
bridge.deactivate()
```

The host must observe field transitions inside the same client and invalidate the old focus immediately. Associate the returned token with the exact focused widget at activation. At bind and before each insertion, `check_field_and_consent(client, focus)` must independently confirm that widget still owns focus, permits ordinary editable text, and has current user consent. Return exactly `True` only on positive evidence. Reject password, secure, sensitive, read-only and unknown fields. If the host cannot observe these transitions or establish eligibility, leave delivery disabled. A client proxy or application identifier alone cannot identify a field.

Connect only a trusted, guarded decision source with the applicable licence checks. Supply fresh session IDs across activations and process restarts. Never obtain consent, the focus token, or source credentials from a decision. Send the ordered stream including provisional and non-commit decisions. Nested deliveries and off-thread deliveries are dropped synchronously.

The adapter uses the ordered callback mode of `OsTextExporter` (named `windows-tsf` in the shared exporter) with an empty separator. The exporter consumes sequence and finalized utterance identities before the native call and supplies only the committed text extent. An ambiguous native error propagates to the host. Retrying the same event cannot insert it twice on the binding. The adapter uses no clipboard, global keyboard events or background delivery. [Collector implementation](../../src/fidetype/collector/exporters.py)

## Private field audit

Submit a list or tuple of plain JSON decisions to protect the whole batch. The bridge copies it before consulting the editor, so a callback cannot expand a later prefix or turn a hold into an insertion. A live iterator submits one decision per yield. The widget adapter checks consent on entry, even for empty submissions, and again at each item. An unreadable submission or a failed selector lookup revokes the binding.

Call `deliver.audit_snapshot()` on the main thread while the binding is active, including with the widget adapter. Each immutable entry contains the source `stream`, the exact `typed` argument and the full NTS decision in `decision_json` (UTF-8 bytes). The `decision` property decodes a detached copy. Snapshots can include withheld candidates. Keep them private and discard them after inspection. Revocation or rebinding clears the bridge's copy. Stale and off-thread calls return an empty tuple.

The bridge reserves one entry per insertion attempt. A hold produces none. An explicit boolean reply gives `accepted` or `failed`. The native selector gives no insertion acknowledgement, so its status remains `uncertain`. An exception also leaves that status and propagates. Each binding allows 128 attempts and 1 MiB total of UTF-8 decisions, stream IDs and typed text. An unrecordable decision or exhausted budget raises `RuntimeError` before insertion. Stop delivery and obtain fresh authorization. No audit files or telemetry are produced.

## Verification scope

Run `python -I -B -m pytest -q -p no:cacheprovider sdk/macos-input/test_imk_bridge.py` in the CPU environment. The tests use generated decisions, the real Collector exporter, a synthetic Foundation range and a recording client.

### Opt-in macOS editor check

On macOS with PyObjC Foundation and AppKit available, run this from the checkout in a fresh process.

```sh
FIDETYPE_TEST_MACOS_EDITOR=1 python -I -B -m pytest -q -rs -p no:cacheprovider sdk/macos-input/test_native_editor.py
```

The test gives the bridge a disposable `NSTextView` with no window. It checks that a commit replaces only the selection and that a fresh commit through the old callback leaves the text unchanged after deactivation. The test uses no system input method and requests no system focus change.

The test skips outside macOS or without opt-in. A skip gives no native evidence. A pass covers direct insertion in this process. InputMethodKit callbacks, real focus transitions, secure fields, disconnects and deployment still need separate verification.
