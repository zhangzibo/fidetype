// A small headless Chromium (Edge or Chrome) driver over the DevTools protocol, for the typing page tests.
// Needs Node 22 or later (built-in fetch and WebSocket); no npm packages. Licence: Apache-2.0.
//
//   const b = await openBrowser(browserExe);   // throws an Error with e.startup = true if the browser cannot start
//   await b.navigate(url);                      // returns when the new document has loaded
//   const v = await b.evaluate("document.title");
//   await b.waitFor("!!document.getElementById('x')", "the x element");
//   await b.close();

import { spawn } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function connect(wsUrl) {
  return new Promise((resolve, reject) => {
    const ws = new WebSocket(wsUrl);
    let next = 1;
    const waiting = new Map();
    ws.onmessage = (m) => {
      const msg = JSON.parse(m.data);
      if (msg.id && waiting.has(msg.id)) {
        const { ok, fail } = waiting.get(msg.id);
        waiting.delete(msg.id);
        if (msg.error) fail(new Error(JSON.stringify(msg.error)));
        else ok(msg.result);
      }
    };
    ws.onerror = () => reject(new Error("WebSocket error"));
    ws.onopen = () => resolve({
      send(method, params = {}) {
        const id = next++;
        ws.send(JSON.stringify({ id, method, params }));
        return new Promise((ok, fail) => waiting.set(id, { ok, fail }));
      },
      close() { ws.close(); },
    });
  });
}

export async function openBrowser(browser) {
  const dir = mkdtempSync(join(tmpdir(), "fidetype-page-"));
  const args = ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${dir}`, "--no-first-run",
    "--no-default-browser-check", "--disable-extensions", "--disable-sync", "--disable-dev-shm-usage"];
  // Linux CI runners (Ubuntu 24.04) block the unprivileged user namespaces of the Chromium sandbox.
  if (process.platform === "linux") args.push("--no-sandbox");
  args.push("about:blank");
  const proc = spawn(browser, args, { stdio: ["ignore", "ignore", "pipe"] });
  let browserLog = "";
  proc.stderr.on("data", (d) => { browserLog = (browserLog + d.toString()).slice(-2000); });
  let exited = null;
  proc.on("exit", (code) => { exited = code; });

  let page = null;
  let browserWs = null;
  async function close() {
    try { if (page) page.close(); } catch (e) { /* closing anyway */ }
    try { if (browserWs) await Promise.race([browserWs.send("Browser.close"), sleep(2000)]); } catch (e) { /* closed */ }
    try { proc.kill(); } catch (e) { /* already gone */ }
    await sleep(500);
    try { rmSync(dir, { recursive: true, force: true }); } catch (e) { /* a locked profile file: the OS cleans it */ }
  }

  try {
    const f = join(dir, "DevToolsActivePort");
    let port = null;
    for (let i = 0; i < 300 && !port; i++) {
      if (existsSync(f)) {
        try {
          port = readFileSync(f, "utf8").split("\n")[0].trim() || null;
        } catch (e) {
          // Windows: the browser can still hold the file open while it writes it. Poll again.
          if (e.code !== "EBUSY") throw e;
        }
      }
      if (!port) {
        if (exited !== null) break;
        await sleep(100);
      }
    }
    if (!port) {
      const e = new Error("the browser did not open a DevTools port (exit " + exited + "): " + browserLog.slice(-600));
      e.startup = true;
      throw e;
    }
    const version = await (await fetch(`http://127.0.0.1:${port}/json/version`)).json();
    browserWs = await connect(version.webSocketDebuggerUrl);
    const targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
    page = await connect(targets.find((t) => t.type === "page").webSocketDebuggerUrl);
    await page.send("Runtime.enable");
    await page.send("Page.enable");
  } catch (e) {
    await close();
    throw e;
  }

  async function evaluate(expr) {
    const r = await page.send("Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true });
    if (r.exceptionDetails) throw new Error("page error: " + JSON.stringify(r.exceptionDetails));
    return r.result.value;
  }
  // Poll expr until it is truthy (10 s). A page error in expr fails at once, with what we waited for.
  // Write expr so that it is false, not an error, while an element is missing.
  async function waitFor(expr, what, timeoutMs = 10000) {
    const end = Date.now() + timeoutMs;
    let last;
    for (;;) {
      try {
        last = await evaluate(expr);
      } catch (e) {
        throw new Error(`while waiting for ${what}: ${e.message}`);
      }
      if (last) return;
      if (Date.now() >= end) break;
      await sleep(100);
    }
    throw new Error(`timed out after ${timeoutMs} ms waiting for ${what} (last value: ${JSON.stringify(last)})`);
  }
  // Load url and wait until the NEW document has finished loading. Page.navigate can reply before the new
  // document exists or is parsed, so a check right after it can run on the old page or on a page without
  // its elements yet. The old document gets a mark first; a fresh document never has it.
  async function navigate(url, timeoutMs = 10000) {
    await evaluate("document.__fidetypeOld = true; true");
    const r = await page.send("Page.navigate", { url });
    if (r && r.errorText) throw new Error(`could not load ${url}: ${r.errorText}`);
    const end = Date.now() + timeoutMs;
    for (;;) {
      try {
        if (await evaluate(`!document.__fidetypeOld && document.readyState === "complete"`)) return;
      } catch (e) {
        // While the browser swaps documents, the DevTools protocol can answer that the old execution context
        // is gone. That means "not loaded yet"; any other error fails at once.
        if (!/execution context/i.test(e.message)) throw new Error(`while loading ${url}: ${e.message}`);
      }
      if (Date.now() >= end) throw new Error(`timed out after ${timeoutMs} ms waiting for the page ${url} to load`);
      await sleep(100);
    }
  }
  return { send: (m, p) => page.send(m, p), evaluate, waitFor, navigate, close };
}

// Find a Chromium browser (Edge or Chrome): first on PATH, then at the usual install paths. The same order as
// _browser() in tests/test_typing_ui.py. Returns the path, or null. FIDETYPE_BROWSER, if set, wins.
export function findBrowser() {
  if (process.env.FIDETYPE_BROWSER) return existsSync(process.env.FIDETYPE_BROWSER) ? process.env.FIDETYPE_BROWSER : null;
  const win = process.platform === "win32";
  const dirs = (process.env.PATH || "").split(win ? ";" : ":").filter(Boolean);
  for (const name of ["msedge", "chrome", "chromium", "google-chrome"]) {
    for (const d of dirs) {
      const p = join(d, win ? name + ".exe" : name);
      if (existsSync(p)) return p;
    }
  }
  for (const p of ["C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    "C:/Program Files/Microsoft/Edge/Application/msedge.exe",
    "C:/Program Files/Google/Chrome/Application/chrome.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Chromium.app/Contents/MacOS/Chromium"]) {
    if (existsSync(p)) return p;
  }
  return null;
}
