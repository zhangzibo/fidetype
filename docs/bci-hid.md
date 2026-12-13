# Receive navigation switch reports in a Python application

An application can opt in to receive a pair of Apple BCI HID button reports and the original NTS trust decision in one synchronous callback. The exporter targets an application-owned navigation model with two safe actions, moving focus forward and backward. Both actions must only move focus in that model.

## Bind a local sink

After the user opts in, create one exporter on the application's delivery thread. Bind it to a trusted local Collector source, a fresh session, and the trust configuration and vocabulary the host has approved. Obtain these identifiers from host configuration. Matching identifiers in a decision cannot authenticate its sender.

```python
from fidetype.collector.bci_hid import BciHidExporter

received = []
switch = BciHidExporter(
    "navigation", log=lambda _: None,
    stream=trusted_source, session=fresh_session,
    config_id=approved_config, vocab_id=approved_vocabulary,
    sink=lambda reports, decision: received.append((reports, decision)),
)
try:
    for batch in trusted_batches:
        switch.deliver(batch)
finally:
    switch.stop()
```

Supply complete, ordered Collector batches of `(source, event)` pairs, including provisional decisions, other profiles and withholds. Use private, generated inputs for the in-memory example. The callback receives a separate copy of the complete decision, which can include private metadata. The exporter keeps only counters and ordering state for the binding. To apply the Collector licence gate, call `switch.refuse_research_only()` before delivery.

Stop the binding on opt-out, loss of the authorized destination or disconnection. Start a new binding with a fresh session for a later opt-in. An invalid or repeated sequence number revokes the binding. A callback exception also revokes it and propagates to the application because the sink may already have accepted the pair.

## Accepted decisions and report bytes

The bridge requires a final intent COMMIT with a safe risk class, an ordinary action role (the default), calibrated probability and a numeric threshold that the decision meets. Only the two intent IDs below are eligible. An offer, a confirmation, an undo or an irreversible action produces no switch reports. The host's trust layer remains responsible for calibration, risk classification and no-signal checks. See the intent decision and safety rules in [NTS sections 7.3.5 and 7.3.6](../spec/nts-1.0-rc4.md).

When the decision identifies the input score semantics, only probability inputs qualify. The trust decision itself must still report a calibrated probability. A supplied `set_size` must be an integer from 0 through 2^53 − 1. Optional signal-start, signal-end, decode and emission timestamps must be finite and in chronological order. Equal timestamps are valid. A final decision rejected by these checks still closes its unit.

| Local intent ID | Press report (hex) | Release report (hex) |
|---|---|---|
| `intent.next` | `02 02 00 00 00` | `02 00 00 00 00` |
| `intent.previous` | `02 04 00 00 00` | `02 00 00 00 00` |

The first byte identifies input report 2. The remaining four bytes hold the absolute state of 32 buttons. The example descriptor assigns zero-based indices 1 and 2 to next and previous. Each local pair starts and ends with all buttons up, so the sink must own this button state exclusively. [Apple BCI HID reference, button report and example descriptor](https://developer.apple.com/documentation/accessibility/brain-computer-interface-hid-reference-for-connecting-to-apple-platforms)

This Python integration requires an explicit callback. Verification covers generated decisions and an in-process sink. Native Switch Control delivery and hardware interoperability remain unverified.
