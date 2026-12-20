# Privacy checks for the local work log

**Local result on Windows with Python 3.12.16 and cryptography 50.0.2**

All 13 tests passed. None were skipped. The tests used generated values and
temporary folders. They required no camera, sensor, account or recording.
This result covers the local test run. Release checks must also pass in CI.

| Check | Observed result |
|---|---|
| Startup | The work log started locked with all five choices off. It opened no vault, started no listener and scheduled no polling. The temporary home stayed empty. |
| Network | Two isolated Python processes reported zero socket or name lookup attempts during the tested operations. One opened, wrote, reopened, read and deleted a vault. The other started the work log, unlocked it, loaded and searched the demo, then used Delete all. |
| Storage defaults | With no consent, the vault rejected writes for all seven sources. The demo stored 21 derived events and no extra records. Only EEG and EMG allowed raw storage, each with separate permission. Revoking raw access left permitted events readable. |
| Encryption | An independent reader authenticated the header and four records with scrypt and AES-GCM. All five nonces differed. The archive contained no plaintext test label, sample marker, passphrase or key. A wrong passphrase and modified event and raw records were rejected. |
| Deletion | One call removed both events and both raw channels, even when none were visible with the current permissions. The vault folder was empty and an unrelated file was unchanged. The demo returned to its locked state. |

## Repeat the checks

Use a development install with pytest and the Python package's `sign` extra.
Run both suites from the repository root in PowerShell.

```powershell
$scratch = Join-Path $env:TEMP ("ghost-privacy-" + [guid]::NewGuid())
.venv\Scripts\python.exe -I -B -m pytest -q -rs -p no:cacheprovider --basetemp $scratch `
    tests/test_ghost_io_privacy.py tests/test_ghost_io_privacy_checks.py
```

## Limits

The network checks use Python audit hooks before the application imports.
They block socket creation and cover local and outbound addresses. The tests
simulate connection attempts and use stand-ins for Tk widgets. They do not
inspect native code or capture packets. An explicitly enabled live listener
uses local networking and falls outside these checks.

Deleting a vault removes its file. It cannot guarantee physical erasure or
remove backups. Keep the folder outside cloud sync. See [local state event
storage](ghost-data-flow.md) for consent, metadata and backup precautions.
