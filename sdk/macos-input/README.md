# macOS input method bridge

An application-owned InputMethodKit host can send a final Collector text decision to one consenting editor field. The optional Python adapter calls the active client's PyObjC selector `insertText_replacementRange_` synchronously. It uses the current selection range, with both members set to `NSNotFound`. [IMKTextInput protocol, page 8](https://leopard-adc.pepas.com/documentation/Cocoa/Reference/IMKTextInput_Protocol/IMKTextInput_Protocol.pdf#page=8)

## Host integration

For an application-owned editor, see the [controller and opt-in widget adapter](controller.md#widget-adapter).
The lower-level bridge contract follows.

Make `imk_bridge.py` available to the input method process alongside Fidetype and the host's PyObjC Foundation and InputMethodKit bindings. Construct one bridge on the main thread for the active input target. Keep it across focus changes. The following calls belong in separate host callbacks.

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

The adapter uses the ordered callback mode of `OsTextExporter` (named `windows-tsf` in the shared exporter) with an empty separator. The exporter consumes sequence and finalized utterance identities before the native call and supplies only the committed text extent. An ambiguous native error propagates to the host. Retrying the same event cannot insert it twice on the binding. The adapter configures no text log and uses no clipboard, global keyboard events or background delivery. [Collector implementation](../../src/fidetype/collector/exporters.py)

## Verification scope

Run `python -I -B -m pytest -q -p no:cacheprovider sdk/macos-input/test_imk_bridge.py` in the CPU environment. The tests use generated decisions, the real Collector exporter, a synthetic Foundation range and a recording client.

### Opt-in macOS editor check

On macOS with PyObjC Foundation and AppKit available, run this from the checkout in a fresh process.

```sh
FIDETYPE_TEST_MACOS_EDITOR=1 python -I -B -m pytest -q -rs -p no:cacheprovider sdk/macos-input/test_native_editor.py
```

The test gives the bridge a disposable `NSTextView` with no window. It checks that a commit replaces only the selection and that a fresh commit through the old callback leaves the text unchanged after deactivation. The test uses no system input method and requests no system focus change.

The test skips outside macOS or without opt-in. A skip gives no native evidence. A pass covers direct insertion in this process. InputMethodKit callbacks, real focus transitions, secure fields, disconnects and deployment still need separate verification.
