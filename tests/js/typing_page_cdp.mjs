// Drive the typing page (fidetype.typing_ui) in a headless Chromium browser (Edge or Chrome) over the
// DevTools protocol, and print what the page shows after each user step as JSON.
//
//   node tests/js/typing_page_cdp.mjs <browser.exe> <page url>
//
// Used by tests/test_typing_ui.py (test_page_javascript_in_a_headless_browser). Needs Node 22 or later
// (built-in fetch and WebSocket); no npm packages. Licence: Apache-2.0.

import { spawn } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const [browser, url] = process.argv.slice(2);
if (!browser || !url) {
  console.error("usage: node typing_page_cdp.mjs <browser> <url>");
  process.exit(2);
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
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

async function devtoolsPort() {
  const f = join(dir, "DevToolsActivePort");
  for (let i = 0; i < 300; i++) {
    if (existsSync(f)) {
      const port = readFileSync(f, "utf8").split("\n")[0].trim();
      if (port) return port;
    }
    if (exited !== null) break;
    await sleep(100);
  }
  const e = new Error("the browser did not open a DevTools port (exit " + exited + "): " + browserLog.slice(-600));
  e.startup = true;
  throw e;
}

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

let page = null;
let browserWs = null;
async function evaluate(expr) {
  const r = await page.send("Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true });
  if (r.exceptionDetails) throw new Error("page error: " + JSON.stringify(r.exceptionDetails));
  return r.result.value;
}
async function waitFor(expr, what) {
  for (let i = 0; i < 100; i++) {
    if (await evaluate(expr)) return;
    await sleep(100);
  }
  throw new Error("timed out waiting for: " + what);
}
const snapshot = () => evaluate(`({
  text: document.getElementById("text").textContent,
  cards: Array.from(document.querySelectorAll("#entries li.card")).map(function (li) {
    return { id: Number(li.getAttribute("data-entry")), cls: li.className,
             buttons: Array.from(li.querySelectorAll("button")).map(function (b) { return b.textContent; }) };
  }),
  counts: document.getElementById("counts").textContent,
  conn: document.getElementById("conn").textContent,
  error: document.getElementById("error").textContent
})`);
const click = (key) => evaluate(`(function () {
  var b = document.querySelector('[data-focus="${key}"]');
  if (!b) return false;
  b.click();
  return true;
})()`);

const out = { steps: {} };
try {
  const port = await devtoolsPort();
  const version = await (await fetch(`http://127.0.0.1:${port}/json/version`)).json();
  browserWs = await connect(version.webSocketDebuggerUrl);
  const targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
  const target = targets.find((t) => t.type === "page");
  page = await connect(target.webSocketDebuggerUrl);
  await page.send("Runtime.enable");
  await page.send("Page.enable");
  await page.send("Page.navigate", { url });
  await waitFor(`document.querySelectorAll("#entries li.card").length === 4`, "four decision cards");
  out.steps.loaded = await snapshot();

  // pick the first choice of the offer (entry 2)
  if (!(await click("choice-2-0"))) throw new Error("no choice button");
  await waitFor(`document.getElementById("text").textContent.indexOf("call my wife") >= 0`, "the chosen text");
  out.steps.chosen = await snapshot();

  // delete the full commit (entry 0)
  if (!(await click("delete-0"))) throw new Error("no delete button");
  await waitFor(`document.getElementById("text").textContent.indexOf("yes please") < 0`, "the deleted text to go");
  out.steps.deleted = await snapshot();

  // finish the partial sentence (entry 1) with the correct form
  if (!(await click("correct-1"))) throw new Error("no correct button");
  await waitFor(`!!document.getElementById("fix-1")`, "the correction form");
  await evaluate(`(function () {
    var i = document.getElementById("fix-1");
    i.value = "turn on the light";
    i.dispatchEvent(new Event("input", { bubbles: true }));
    i.form.querySelector('button[type="submit"]').click();
    return true;
  })()`);
  await waitFor(`document.getElementById("text").textContent.indexOf("turn on the light") >= 0`, "the corrected text");
  out.steps.corrected = await snapshot();

  // keyboard: U on the deleted card undoes the delete
  await evaluate(`(function () {
    var c = document.getElementById("card-0");
    c.focus();
    c.dispatchEvent(new KeyboardEvent("keydown", { key: "u", bubbles: true }));
    return true;
  })()`);
  await waitFor(`document.getElementById("text").textContent.indexOf("yes please") >= 0`, "the undo by key U");
  out.steps.undone = await snapshot();
  out.ok = true;
} catch (e) {
  out.ok = false;
  out.error = String(e && e.message ? e.message : e);
  out.startup = !!(e && e.startup);
} finally {
  try { if (page) page.close(); } catch (e) { /* closing anyway */ }
  try { if (browserWs) await Promise.race([browserWs.send("Browser.close"), sleep(2000)]); } catch (e) { /* closed */ }
  try { proc.kill(); } catch (e) { /* already gone */ }
  await sleep(500);
  try { rmSync(dir, { recursive: true, force: true }); } catch (e) { /* a locked profile file: the OS cleans it */ }
}
console.log(JSON.stringify(out));
process.exit(out.ok ? 0 : 1);
