# Private work log demo

This prototype uses only a constant detector. It cannot tell what mattered
to you. Demo rankings are scripted. Live features always produce abstentions.
Personal use only, not for workplace or school emotion monitoring.

## Start from the repository root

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
