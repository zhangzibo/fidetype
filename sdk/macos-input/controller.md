# Connect the Collector bridge to an InputMethodKit controller

An application-owned input method can opt into the controller when its editor can identify the exact focused widget, its editing policy and the user's current consent. The host needs PyObjC Foundation and InputMethodKit, Fidetype, the controller and bridge, and the [shared audit helper](README.md#host-integration).

During main-thread host setup, load the class once with `from controller import controller_class` and `Controller = controller_class()`. For an existing bundle-configured IMK server, use `FidetypeInputController` as its `InputMethodServerControllerClass` and load the class before the server resolves that name. A host using the explicit controller-class initializer can supply `Controller` directly. IMK creates the instance for each input session. [Apple server initialization](https://developer.apple.com/documentation/inputmethodkit/imkserver)

The native selectors are `activateServer:`, `deactivateServer:` and the zero-argument `inputControllerWillClose`. Activation records the controller's `client()`. Activation of another controller revokes the previous field. Deactivation and close invalidate every delivery callback for the field. Activation alone gives no permission to insert. [Apple state callbacks](https://developer.apple.com/documentation/inputmethodkit/imkstatesetting) · [Apple controller and client](https://developer.apple.com/documentation/inputmethodkit/imkinputcontroller)

## Widget adapter

Place `widget_host.py` beside `controller.py` and `imk_bridge.py`. Create one
`WidgetHost` per controller. Run these callbacks on the main thread. The editor
owns the focus record and consent. Clear consent and allocate a fresh `object()`
as the visit on every focus transition, including a return to the same widget.
Keep that object stable until blur. Capture the visit when the focus event occurs.

```python
from widget_host import WidgetHost, WidgetState

def read_state():
    field = editor.current_field_snapshot()
    if field is None:
        return None
    return WidgetState(
        client=field.client, widget=field.widget, visit=field.visit,
        ordinary_text=field.ordinary_text, editable=field.editable,
        secure=field.secure, sensitive=field.sensitive, consent=field.consent,
    )

host = WidgetHost(controller, read_state)

# On focus, capture this token in the callbacks for this visit.
token = host.focused(event.visit)

# Only after explicit consent for this visit and source authorization.
if token is not None:
    deliver = host.opt_in(token, stream=source_id, session=fresh_session)

# On policy changes, recheck immediately.
host.changed(token)

# On blur, opt-out, field replacement or disconnect, discard the callback.
host.revoke(token)
```

`current_field_snapshot()` is an editor hook. Read the live focused widget,
client, visit and flags together without pumping events. Use stable object
identities and exact booleans. Mark password fields secure. Return `None` if
the editor cannot establish eligibility. A missing snapshot or a read error
revokes delivery. Never derive these values from Collector events.

Keep each callback tied to its captured token. A late blur must carry the
old token. On a rejected focus or binding, leave delivery disabled. After
revocation require fresh focus and opt-in. Pass ordered pairs to `deliver(items)`
as described below. Checks run during binding, during iteration and around
selector lookup. They cannot detect a transition that the editor hides between
reads. Leave this adapter off if the editor cannot report every transition.

## Direct controller callbacks

Use the framework-created controller in these separate main-thread callbacks:

1. On each observed widget focus, call `focus = controller.field_focused(client)`. Associate that opaque token with the exact widget in the editor. A field move within the same client also needs a fresh token.
2. After explicit opt-in, call `deliver = controller.bind_field(focus, stream=source_id, session=fresh_session, field_is_eligible=editor.check_field_and_consent)`. Authenticate the guarded source, check the applicable licence and use a fresh session across controllers and restarts.
3. Have the eligibility callback accept `(client, focus)` and return exactly `True` only while the same widget owns focus, accepts ordinary editable text and retains consent. The callback can run before and after native selector lookup for a single insertion. Deny secure, sensitive, read-only and unknown fields. If the editor cannot observe these properties and focus transitions, leave the binding disabled.
4. Pass ordered Collector pairs to `deliver(items)` on the main thread, including provisional and non-commit decisions. The bridge uses the real exporter to select the final committed extent and suppress repeated delivery.
5. On editor blur, opt-out, disconnect, or loss of field eligibility, immediately call `controller.field_blurred(focus)` with the token captured for that widget and discard its token and callback. The host must observe same-client field changes independently of IMK server activation. Framework deactivation and close revoke the current field unconditionally. A failed selector lookup requires a fresh binding. A failure during insertion can mean the client already accepted the text. Preserve the exporter's consumed event identity.

## Verification

The generated tests exercise the native selector names on a fake framework with the reviewed bridge, real Collector exporter and an in-memory recording client. Run `python -I -B -m pytest -q -p no:cacheprovider sdk/macos-input/test_controller.py` from the checkout. Native PyObjC class registration, real callback ordering, field observation and insertion into a macOS editor still require platform verification.
