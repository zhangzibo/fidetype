# Session tools

## One writer per shared file per round

The publisher assigns one writer to each shared file for the entire round.
Other contributors send proposed rows to that writer. This applies to the
whole file, including separate tables in the same README. Keep the files
closed to edits from review through publication.

Use [verify_shared.py](verify_shared.py) from the checkout root with Python
3.12 or later. It supports `README.md`, `docs/README.md`, `docs/index.md`,
`docs/glossary.md` and `wiki/index.md`. List only files that exist and that
the publisher intends to include. Use the exact names with forward slashes.
Never substitute a folder or glob.

### Freeze the review candidate

Finish synchronization before review. The writer checks the whole diff
against the intended base, including any changes present before the round.
Resolve unexpected edits with their authors first. Keep the receipt outside
the checkout in a private directory. This PowerShell example uses two files.

```powershell
$python = '.venv\Scripts\python.exe'
$tool = 'tools/session/verify_shared.py'
$files = @('docs/README.md', 'docs/glossary.md')
$receipt = Join-Path $env:TEMP ("shared-" + [guid]::NewGuid() + ".json")
$pin = & $python -I -B $tool freeze --baseline $receipt -- @files
if ($LASTEXITCODE -ne 0) { throw 'Freeze failed' }
```

The reviewer checks the actual edits, runs the check below against the
candidate, and records the approved SHA-256 and file list separately from
the receipt. Hand those values to the publisher through the review channel.
The receipt stores relative names, a checkout path digest and per-line
hashes. Treat it as private because short lines can be guessed.

### Check immediately before publication

Use the same checkout and receipt. Use the pin and exact file list retained
from review. In another shell restore those values from the review handoff.
Do not recompute the pin from the receipt.

```powershell
& $python -I -B $tool check --baseline $receipt --sha256 $pin -- @files
if ($LASTEXITCODE -ne 0) { throw 'Stop publication and investigate' }
```

| Exit | Publisher action |
|---|---|
| 0 | The listed files matched at check time. Keep the writer hold in force. |
| 1 | Stop. Inspect the reported changes locally and reconcile them with the writer. |
| 2 | Stop. Check the arguments, file types, receipt, digest, scope and checkout. |

For example, `docs/README.md: foreign replace (reviewed 8, current 8-9)`
maps line 8 of the reviewed copy to lines 8 through 9 of the current copy.
Ranges are one-based and inclusive. Insertions use current positions and
deletions use reviewed positions. Repeated identical lines can have more
than one valid alignment. Line endings and the last newline count.

### Limits

- “Foreign” means changed since the freeze. The tool cannot identify an
  author or detect an unwanted line already included in the reviewed copy.
  A legitimate edit after approval also requires a fresh review and receipt.
- This standalone check reads working files. It does not check the Git base,
  index, modes, filters or unlisted paths. Use literal publication paths.
  A passing result covers only the reviewed list.
- There is no lock or automatic hook. [commit.js](commit.js) stages whole
  files and normally pulls first. After a verified fast-forward before
  review, the publisher can use its `--no-pull` option to avoid another
  pull between verification and staging. If the base, scope or files change,
  or publication must retry, stop and repeat review and verification.
  Never refresh a baseline just to clear a failure.

Run the [generated repository tests](test_verify_shared.py) with
`.venv\Scripts\python.exe -I -B -m pytest -q -p no:cacheprovider tools/session/test_verify_shared.py`.
The tests initialize empty temporary repositories and leave their files untracked.

For reserved CPU workers see [follow-ups](followups.md).
