# Check a stream in your browser

Build the JSON Lines validator from the repository root with Rust and the
`wasm32-unknown-unknown` target installed:

```sh
cargo build --manifest-path sdk/wasm/Cargo.toml --locked --release --target wasm32-unknown-unknown
cp sdk/wasm/target/wasm32-unknown-unknown/release/fidetype_wasm.wasm sdk/wasm/
python -m http.server 8000 --bind 127.0.0.1 --directory sdk/wasm
```

Open `http://127.0.0.1:8000/`, select a JSON Lines file, choose the required
level and press **Check file**. The browser reads the whole file into memory.
The result shows whether it reached your requested level. The list includes
failures at higher levels too. File contents stay in the browser.

To use the checker in another browser module:

```js
import { createStreamChecker } from "./index.mjs";

const response = await fetch("./fidetype_wasm.wasm");
if (!response.ok) throw new Error("Could not load the validator");
const checker = await createStreamChecker(await response.arrayBuffer());
const report = checker.checkJsonLines(new Uint8Array(await file.arrayBuffer()), "core");
console.log(report.ok, report.level_reached, report.checks);
```

Here `file` is a browser `File`. The checker also accepts a JSON Lines string.
The levels are `core`, `trust-ready` and `provenance`. The module uses the
Rust SDK's in-memory stream checks. A filename is unnecessary for this report.

For a local parity check, build the native validator from the same checkout.
Run the following commands with Node.js 22 or later and a Chromium browser installed:

```sh
cargo build --locked --manifest-path sdk/rust/Cargo.toml --bin fidetype-rs
node sdk/wasm/test-browser.mjs sdk/wasm/fidetype_wasm.wasm sdk/rust/target/debug/fidetype-rs
```

On Windows use the native executable's `.exe` suffix. Set `FIDETYPE_BROWSER`
to the executable path if browser discovery needs an override.

On relevant pushes and pull requests, the [browser parity workflow](../../.github/workflows/wasm-parity.yml)
builds both validators from one checkout. It compares their reports on a valid
and an invalid sparse stream at all three levels, then checks the file picker
and displayed core failures for both fixtures in headless Chromium.
