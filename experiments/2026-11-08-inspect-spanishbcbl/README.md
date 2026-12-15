**PowerShell paths**

Set `$BciData` to the data folder used by the runner. This setting only affects the examples in this guide.

```powershell
$BciData = Join-Path $HOME 'bci-data'
```

Run: `uv sync --extra data` then `uv run python experiments/2026-11-08-inspect-spanishbcbl/inspect_subject.py "$BciData/SpanishBCBL" 25_12032` (writes `results.md` and `results/*.png` here; data stays outside the repo).
