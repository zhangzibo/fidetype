# Check the browser consumer on loopback

From a source checkout, use the installed Python package with its WebSocket
dependency, the existing browser SDK build at `sdk/typescript/dist/index.js`,
and an installed Microsoft Edge executable. Run from the repository root.

```powershell
$env:OMP_NUM_THREADS = '1'
$env:HIP_VISIBLE_DEVICES = '-1'
$env:CUDA_VISIBLE_DEVICES = '-1'
$edge = Join-Path ${env:ProgramFiles(x86)} 'Microsoft\Edge\Application\msedge.exe'
.venv\Scripts\python.exe -I -B examples/ws-browser/check_loopback.py $edge
```

The check starts the reference WebSocket server on a temporary loopback port
with the same static routes as `fidetype ws run --serve-example`. Headless
Edge loads the page with a fresh temporary profile. After the page subscribes,
the check publishes five generated decisions and a segment boundary through
the server's output channels.

The Decisions table shows the newest sequence first. The committed-text
display contains the full commit followed by the certified word of the prefix.
The preview, offered choices and malformed word count contribute no text to
that display. The input panel reports the segment boundary. A successful check
exits after Edge closes and the server releases its port.
