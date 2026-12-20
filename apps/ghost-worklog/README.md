# Private work log and EEG replay

The default work log uses only a constant detector. It cannot tell what mattered
to you. Demo rankings are scripted. Live features always produce abstentions.
The separate EEG viewer reads an existing encrypted replay archive.
Personal use only, not for workplace or school emotion monitoring.

## Start from the repository root

On Windows x64, the [work log launcher](../../docs/ghost-worklog-windows.md)
includes private Python setup. Run this in PowerShell from a trusted checkout.

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\apps\ghost-worklog\launch.ps1
```

For an existing Python environment, use the command below.
Use an editable source checkout with the Python `sign` extra and Tk.

```sh
python -I apps/ghost-worklog/app.py
```

The app starts locked, with every signal off. To review a simulated day,
choose **Synthetic**, enter a unique passphrase of at least 12 characters,
unlock and load the demo day. Keep the private folder `~/.fidetype-worklog`
out of backups and sync. The [encrypted vault](../../docs/ghost-data-flow.md)
saves events and their local times. Lock to reset permissions. **Delete all**
removes the entire archive, including entries for disabled signals.

- Ask **What did I find important yesterday?** for the five highest simulated
  moments that passed the offer threshold. Each row shows the three stub
  probabilities. Scripted scores do not measure you.
- Search **yesterday design**, a local date such as **2026-12-18**, or
  **all** to see up to five latest matches, including abstentions.
  Search uses date and word filters on titles and event types, without an LLM.
- For a disposable preview without a desktop, run
  `python -I apps/ghost-worklog/app.py --demo --query "yesterday design"`.
  This opts into synthetic events only, writes a temporary encrypted day,
  reopens it for search and removes it afterwards.

## Review an EEG replay

Replace `PATH` with the existing run directory that contains `ghost-v1.enc`
under `~/bci-data/derived/ghost-replay/`. If the producer used
`FIDETYPE_BCI_DATA`, set the same local data root before starting the viewer.
Keep archives outside the repository and cloud sync.

```sh
python -I apps/ghost-worklog/app.py --replay-folder PATH
python -I apps/ghost-worklog/app.py --replay-folder PATH --query all --enable eeg
```

On the desktop, check **EEG replay** and unlock with the archive passphrase.
Lock to clear the view and reset consent. The second command prompts for
the passphrase in the terminal. Both views are read-only. Neither can start
the listener, add demo events or delete the archive.

Search **all** for every trial, **error** for BNCI 013-2015 (internal benchmark)
or **surprise** for bigP3BCI Study A (CC BY 4.0). The viewer orders trials by
their one-based number across the run. Each row shows the licence, probability,
detector abstention flag, guard decision and marker-to-guard delay in milliseconds.
The delay (`marker_to_guard_ms`) adds the recorded wait from the marker to
the end of the required window to measured CPU processing through the guard.
The separate marker-to-log time includes the encrypted append and its file
close, excluding the later receipt write and any OS flush to physical storage.
The guard can abstain even when the detector
does not. The viewer never ranks trials or acts on a decision.

## Optional live inputs

Install the `lsl` and `ws` extras and follow the [webcam bridge](../../docs/ghost-webcam.md)
instructions on an isolated machine. Connect one local bridge. Choose
**Synthetic** for the stub, **Gaze**, **Face and blink**, and the application
marker types you permit. Unlock and start listening. Instrument the source
application to send its screen changes or AI actions to the bridge. No screen
image, key text, model prompt or camera frame is collected by the log.

The listener joins gaze, blink and face geometry by timestamp for 800 ms
after each permitted marker. It skips incomplete windows. Derived events
carry the kind and local processing time. The app assigns generic titles
and never ranks these abstentions as highlights. Stop listening before
closing the bridge. The app never authorizes actions.
