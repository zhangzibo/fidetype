# Private local text corrections in Python

**Status:** Development. An application can use this optional SDK to record a person's explicit replacement for one complete text segment that the application delivered. The application owns a separate in-memory sink. Capture starts disabled. The private event format and consent requirements are defined in [Local text corrections](../spec/feps/0011-local-text-corrections.md).

Show the session, local destination, purpose and retention period to the person. Call `enable` only after they agree. Keep the returned grant inside the trusted application and show its scope while capture is active. In the synthetic example below, the user selected session memory for a one-minute review.

```python
from fidetype.local_corrections import LocalCorrections

feedback = LocalCorrections()
grant = feedback.enable(session="demo", destination="review dialog",
                        purpose="review local corrections", retention_seconds=60,
                        consent=True)
try:
    # Called after the editor confirms this exact insertion.
    decision = {"type": "trust_decision", "session": "demo", "action": "COMMIT",
                "spec_version": "1.0", "is_final": True, "complete": True,
                "p_top1": None, "score_semantics": "none", "shown": ["blue square"]}
    target = feedback.delivered(grant, "editor-receipt-1", decision, "blue square")
    if target is not None:
        segment = feedback.present(grant, target)  # display in the correction dialog
        # Only in the handler for the user's explicit Submit complete replacement action:
        feedback.submit(grant, target, "green square", confirmed=True)
finally:
    feedback.revoke(grant)  # also call on opt-out and session end
```

Use the editor's stable, session-local delivery receipt as the occurrence key. A replay of that receipt reuses the target. A separate insertion of the same words needs its own receipt. Call `delivered` only for a successful insertion belonging to the grant's session. The SDK checks the NTS decision format, commit extent and exact delivered text on every call, including replay. An omitted version uses the legacy 0.1 format. A return value of `None` means the delivery has no correction target. If the grant expires during target allocation or private record encoding, the call raises `CorrectionError` and purges the grant's stored data.

On both first delivery and replay, optional `set_size`, `seq` and `utterance` must be integers from 0 through 2⁵³ − 1. Any supplied signal-start, signal-end, decode and emission timestamps must be finite and in chronological order. Equal timestamps are valid.

Use `present` when the person opens the target. Ordinary edits, undo and cancellation must leave the submission handler untouched. A successful first submission returns `True`. An identical retry returns `False`. A conflicting replacement raises `CorrectionError` and preserves the original. Replacement strings preserve whitespace and Unicode and must occupy 1–4096 UTF-8 bytes.

For a private in-process handoff, `read(grant, target)` returns the UTF-8 JSON line, or `None` before submission. An authorized local writer can pass one line to `receive(grant, line)` on the sink that owns its binding. The standalone `encode_correction` and `decode_correction` helpers handle formatting only. An incoming target ID cannot grant access. Send ordinary NTS events exclusively through the ordinary transport.

Starting a new grant clears the previous scope, even when the session name stays the same. Expiry and revocation clear the SDK's bindings and replacements. The host must close the dialog and discard its own displayed values, returned bytes and pending copies on expiry, revocation or session end. Keep these values out of logs, telemetry, backups and crash reports. This SDK supports session memory only. It provides no persistence, synchronization or model fitting.
