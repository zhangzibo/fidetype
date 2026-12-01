// Drive the typing page (fidetype.typing_ui) in a headless Chromium browser (Edge or Chrome) over the
// DevTools protocol, and print what the page shows after each user step as JSON.
//
//   node tests/js/typing_page_cdp.mjs <browser.exe> <page url>
//
// Used by tests/test_typing_ui.py (test_page_javascript_in_a_headless_browser). Needs Node 22 or later
// (built-in fetch and WebSocket); no npm packages.
// The browser driver is in cdp_browser.mjs. Licence: Apache-2.0.

import { openBrowser } from "./cdp_browser.mjs";

const [browser, url] = process.argv.slice(2);
if (!browser || !url) {
  console.error("usage: node typing_page_cdp.mjs <browser> <url>");
  process.exit(2);
}
let b = null;
const evaluate = (expr) => b.evaluate(expr);
const waitFor = (expr, what) => b.waitFor(expr, what);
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
  b = await openBrowser(browser);
  await b.send("Page.navigate", { url });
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
  if (b) await b.close();
}
console.log(JSON.stringify(out));
process.exit(out.ok ? 0 : 1);
