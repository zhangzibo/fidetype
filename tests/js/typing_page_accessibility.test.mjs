import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createServer } from "node:http";
import test from "node:test";
import { findBrowser, openBrowser, sleep } from "./cdp_browser.mjs";

const html = readFileSync(new URL("../../src/fidetype/typing_ui/web/index.html", import.meta.url));
const entry = id => ({
  id, kind: "abstain", label: "Not sure", state: "new", needs_user: true, text: "",
});

test("keyboard focus, long decision history and native clear confirmation", {timeout: 45000}, async t => {
  const browser = findBrowser();
  assert.ok(browser, "Set FIDETYPE_BROWSER to an installed Edge or Chrome executable");
  let entries = Array.from({length: 120}, (_, i) => entry(i));
  let version = 1;
  const commands = [];
  const server = createServer(async (req, res) => {
    if (req.url === "/") {
      res.writeHead(200, {"Content-Type": "text/html; charset=utf-8"}).end(html);
      return;
    }
    if (req.url.startsWith("/api/state?")) {
      await sleep(50);
      res.writeHead(200, {"Content-Type": "application/json"}).end(JSON.stringify({
        entries, version, candidates: [], source: {name: "fixture"}, counts: {abstain: entries.length, waiting: entries.length},
      }));
      return;
    }
    if (req.method === "POST" && req.url === "/api/control") {
      let body = "";
      for await (const chunk of req) body += chunk;
      commands.push(JSON.parse(body));
      if (commands.at(-1).op === "clear") { entries = []; version++; }
      res.writeHead(200, {"Content-Type": "application/json"}).end("{}");
      return;
    }
    res.writeHead(404).end();
  });
  await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
  t.after(() => { server.closeAllConnections(); server.close(); });
  const b = await openBrowser(browser);
  t.after(() => b.close());
  const key = async (key, code, number) => {
    for (const type of ["rawKeyDown", "keyUp"]) {
      await b.send("Input.dispatchKeyEvent", {type, key, code, windowsVirtualKeyCode: number});
    }
  };
  const tab = () => key("Tab", "Tab", 9);
  const focused = selector => b.waitFor(`document.activeElement.matches(${JSON.stringify(selector)})`, selector);
  async function ring(selector) {
    await focused(selector);
    assert.ok(await b.evaluate(`(() => {
      const el = document.activeElement, css = getComputedStyle(el), rect = el.getBoundingClientRect();
      return el.matches(":focus-visible") && css.outlineStyle === "solid" && parseFloat(css.outlineWidth) >= 2
        && css.outlineColor !== "rgba(0, 0, 0, 0)" && rect.right > 0 && rect.left < innerWidth
        && rect.bottom > 0 && rect.top < innerHeight;
    })()`), "visible focus ring on " + selector);
  }
  const url = "http://127.0.0.1:" + server.address().port + "/";
  for (const value of ["light", "dark"]) {
    await b.send("Emulation.setEmulatedMedia", {features: [{name: "prefers-color-scheme", value}]});
    await b.navigate(url);
    await b.waitFor("document.querySelectorAll('.card').length === 120", "generated session");
    await tab(); await ring(".skip");
    await tab(); await ring("#next");
    await key("n", "KeyN", 78); await ring("#card-119");
  }
  await key("n", "KeyN", 78); await ring("#card-118");
  await key("c", "KeyC", 67); await ring("#fix-118");
  await b.send("Input.insertText", {text: "draft"});
  entries.push(...Array.from({length: 8}, (_, i) => entry(120 + i)));
  version++;
  await b.waitFor("document.querySelectorAll('.card').length === 128", "history update");
  await ring("#fix-118");
  assert.deepEqual(await b.evaluate(`[document.activeElement.value, document.activeElement.selectionStart,
    document.querySelector("#entries .card").id, document.querySelector("#entries .card:last-child").id,
    document.querySelectorAll("#announce p").length]`), ["draft", 5, "card-127", "card-0", 5]);

  await b.navigate(url);
  await b.waitFor("document.querySelectorAll('.card').length === 128", "reloaded history");
  for (let i = 0; i < 8 && !await b.evaluate('document.activeElement.id === "clear"'); i++) await tab();
  for (const accept of [false, true]) {
    await ring("#clear");
    // Start the keypress and handle the real modal while its initiating command is pending.
    await Promise.all([key(" ", "Space", 32), (async () => {
      for (let attempt = 0; ; attempt++) {
        try { await b.send("Page.handleJavaScriptDialog", {accept}); return; }
        catch (err) {
          if (attempt >= 40 || !/No dialog is showing/i.test(err.message)) throw err;
          await sleep(25);
        }
      }
    })()]);
    if (!accept) {
      assert.equal(await b.evaluate("document.querySelectorAll('.card').length"), 128);
      assert.deepEqual(commands, []);
    }
  }
  await b.waitFor("document.querySelector('#entries').textContent === 'No decisions yet.'", "confirmed clear");
  assert.deepEqual(commands, [{op: "clear"}]);
  await ring("#clear");
});
