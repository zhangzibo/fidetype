# Offline SDK preview handoff

Use the combined builder once, from the checkout that contains the site and SDK
changes under review. It builds the ordinary site first and adds the SDK, CLI
and matrix pages to that tree. The archive command can also take an existing
combined build. Supply the original measured JSON from
`sdk/typescript/scripts/cross-check.mjs` with Python, TypeScript and Rust
enabled. The verifier checks the report digest, vector roster and displayed
pair counts against the checkout.

## Owner batch on Windows

Run from the repository root. Set `FIDETYPE_PREVIEW_REPORT` to the existing
three-SDK report. Use the checkout's Python 3.12+ environment with NumPy and
Sphinx, Node with the local TypeScript and TypeDoc dependencies, and a ready
Rust toolchain with the locked crates cached. A partial build can serve as a
local documentation preview, but it fails the archive's route checks.

```powershell
$env:OMP_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:CARGO_NET_OFFLINE='true'
$env:RUSTUP_AUTO_INSTALL='0'
$env:CARGO_BUILD_JOBS='1'
$work = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid().ToString()))
$report = (Resolve-Path -LiteralPath $env:FIDETYPE_PREVIEW_REPORT -ErrorAction Stop).Path
.venv\Scripts\python.exe -I -B -m pytest -q tools/site/test_package_sdk_preview.py tools/site/test_verify_sdk_preview.py
if ($LASTEXITCODE) { throw 'Preview tests failed' }
.venv\Scripts\python.exe -I -B tools/site/build_sdk_reference.py --out "$work/site" --cross-check "$report"
if ($LASTEXITCODE) { throw 'Combined build failed' }
.venv\Scripts\python.exe -I -B tools/site/package_sdk_preview.py "$work/site" --cross-check "$report" --out "$work/pages.tar"
if ($LASTEXITCODE) { throw 'Archive validation failed' }
```

For an existing preview, run the last command with its directory in place of
`"$work/site"`. Use a dedicated build directory containing only public site
files and keep it quiescent during the snapshot. The handoff copies regular
files into temporary storage, checks the combined routes, and runs the site
builder's link, fragment and external-resource checks in check-only mode. It
writes a new uncompressed tar with `index.html` and `.nojekyll` at the root
and prints its SHA-256. Identical file names and bytes yield the same archive.
The output filesystem must support hard links for atomic creation.

## Hosted preview workflow

For matching pull requests and pushes to main, the workflow prepares the SDK
dependencies on GitHub's `ubuntu-latest` runner, measures agreement, builds
the preview and verifies its public routes. The final step packages that same
tree with the same agreement report and prints the archive digest. The tar
stays at `$RUNNER_TEMP/pages.tar` until runner cleanup. Use the Windows batch
above for a persistent local copy.
