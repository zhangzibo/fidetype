# Local state event storage

**Personal use only, not for workplace or school emotion monitoring.**
See the [law and privacy table](ghost-law.md).

1. Install the Python package with the `sign` extra for cryptography.
   Choose a private local folder outside cloud sync and backups.
   Keep a strong, unique passphrase in your password manager.
2. Start with `Consent()`. No input is enabled. Before starting each
   sensor call `consent.require(signal)`. Ask for each signal separately.
   The vault checks every source of a combined event on write and read.
3. The detector converts a window in memory to a derived event.
   Keep text, identifiers and samples out of metadata. A local vault writes
   encrypted events. It sends no telemetry. It accepts no camera frames.
   Raw numeric EEG or EMG storage needs an additional per-source choice
   and an explicit call to `save_raw`.
4. To revoke a permission, stop capture and reopen with a smaller consent
   set. To remove all events and raw channels, close readers and call
   `vault.delete_all()` once. Discard the vault object.

```python
from getpass import getpass
from pathlib import Path
from fidetype.ghost.io.privacy import Consent, Vault

consent = Consent({"synthetic"})
vault = Vault(Path.home() / ".ghost-local", getpass(), consent)
# vault.save(event) for an event from the enabled source
```

One writer uses one file. Scrypt derives a key from the passphrase and
a random salt. AES-GCM authenticates each record with its own random nonce.
No key is saved. Losing the passphrase loses access. File size and timing
remain visible. Record authentication cannot detect deletion or reordering.
Deleting the file does not erase backups or guarantee physical overwriting.
Local folders can be redirected by the OS. Confirm the storage location.
Do not enable network streaming on a shared network.
