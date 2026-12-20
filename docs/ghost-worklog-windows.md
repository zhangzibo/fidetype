# Start the private work log on Windows

Use a trusted, complete source checkout on Windows 11 x64. Open PowerShell
in the repository root. No Python installation or administrator access is
required.

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\apps\ghost-worklog\launch.ps1
```

The launcher downloads [portable Python with Tk](https://github.com/astral-sh/python-build-standalone/releases/tag/20261215)
and five Python wheels from PyPI. It checks their pinned SHA-256 hashes.
It keeps the runtime under `%LOCALAPPDATA%\Fidetype\Worklog` and leaves
the system Python and PATH alone. Repeat the command to use the cached
runtime offline. A change to the runtime or dependency pins needs another
download. The app runs the code in your checkout.

## Try a generated day

1. The window opens locked with every signal off. Select **Synthetic**,
   enter a unique passphrase of at least 12 characters and click **Unlock**.
2. Click **Load demo day**. The five highlights have scripted scores.
   Search for **yesterday design** to find **Design review**.
3. Click **Lock** to reset consent, or close the window. **Delete all**
   removes the entire work log, including entries for disabled signals.

The [encrypted log](ghost-data-flow.md) lives in
`%USERPROFILE%\.fidetype-worklog`. Keep it out of sync services.
The demo generates webcam features in memory. It opens no camera and
saves no video. For optional live use, the launcher includes the local
LSL listener. A [separate webcam bridge](ghost-webcam.md) supplies
features and markers after explicit consent. Live scores always abstain.
Personal use only, not for workplace or school emotion monitoring.

## Check startup on a disposable Windows runner

Run after checkout without setting up Python. Use a runner that supports
desktop windows.

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\apps\ghost-worklog\launch.ps1 -SmokeTest
```

This uses a fresh runtime under the runner's temporary directory. It opens
the desktop window, checks the locked state, loads a generated day in a
temporary vault, checks the highlights, locks and closes. It prints
`PASS` after the event loop exits and the temporary vault is removed.
The runner can discard the runtime when the job ends.
