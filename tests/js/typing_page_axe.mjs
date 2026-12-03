// WCAG 2.2 level AA scan of the typing page (fidetype.typing_ui) with axe-core in a headless Chromium browser.
//
//   node tests/js/typing_page_axe.mjs <browser.exe> <url of an empty session> <url of a session with 4 kinds>
//
// Install the pinned engine first: `npm ci --ignore-scripts --prefix tests/js/axe` (the lockfile checks the
// integrity hash of the npm tarball; this script also checks the SHA-256 of axe.min.js). It scans the page in
// several states (see STATES below) with the rule tags wcag2a, wcag2aa, wcag21aa and wcag22aa, prints one JSON
// line and exits 1 on any violation. Used by tests/test_typing_ui.py (test_page_wcag_scan) and by the CI job
// "typing page WCAG scan". axe-core: MPL-2.0, Deque Systems. This script: Apache-2.0.
//
// An automated scan finds only part of the WCAG failures. Manual checks with screen readers and switch access
// are still needed (docs/typing-ui.md, section "Automated accessibility scan").

import { readFileSync, existsSync } from "node:fs";
import { createHash } from "node:crypto";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { openBrowser, sleep } from "./cdp_browser.mjs";

const AXE_VERSION = "4.14.1";
const AXE_SHA256 = "29348999450cdf2849a8e70b7912fc2da85a849da39c0d0d5394f51d4a9ed95c";
const TAGS = ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"];
// Documented exceptions: rule id -> reason. A rule here is still run and reported, but it does not fail the scan.
// Keep this empty unless a rule cannot apply to the page; never add a rule only to make the scan pass.
const EXCEPTIONS = {};

const [browser, emptyUrl, fullUrl] = process.argv.slice(2);
if (!browser || !emptyUrl || !fullUrl) {
  console.error("usage: node typing_page_axe.mjs <browser> <empty-session url> <four-kinds url>");
  process.exit(2);
}
const axePath = join(dirname(fileURLToPath(import.meta.url)), "axe", "node_modules", "axe-core", "axe.min.js");

const out = { ok: false, axe: AXE_VERSION, tags: TAGS, exceptions: EXCEPTIONS, states: {} };
let b = null;

async function scan(name) {
  await sleep(150);  // let a style change (dark mode, viewport) settle
  const r = await b.evaluate(`axe.run(document, {
      runOnly: { type: "tag", values: ${JSON.stringify(TAGS)} },
      resultTypes: ["violations", "incomplete"]
    }).then(function (r) {
      function brief(list) {
        return list.map(function (v) {
          return { id: v.id, impact: v.impact, help: v.help,
                   nodes: v.nodes.slice(0, 5).map(function (n) { return n.target.join(" ") + " | " + (n.failureSummary || "").split("\\n").slice(0, 2).join(" "); }) };
        });
      }
      return { violations: brief(r.violations), incomplete: brief(r.incomplete) };
    })`);
  out.states[name] = r;
}

async function load(url, cards) {
  await b.navigate(url);
  await b.waitFor(`(function () {
    var conn = document.getElementById("conn");
    return !!conn && conn.textContent === "Connected" &&
      document.querySelectorAll("#entries li.card").length === ${cards};
  })()`, `the connected page with ${cards} decision cards`);
  await b.evaluate(readFileSync(axePath, "utf8") + "\n;true");
  const v = await b.evaluate("axe.version");
  if (v !== AXE_VERSION) throw new Error(`axe-core ${v} was loaded, expected ${AXE_VERSION}`);
}

const click = (key) => b.evaluate(`(function () {
  var e = document.querySelector('[data-focus="${key}"]');
  if (!e) return false;
  e.click();
  return true;
})()`);

try {
  if (!existsSync(axePath)) {
    const e = new Error("axe-core is not installed: run `npm ci --ignore-scripts --prefix tests/js/axe`");
    e.missing = true;
    throw e;
  }
  const sha = createHash("sha256").update(readFileSync(axePath)).digest("hex");
  if (sha !== AXE_SHA256) throw new Error(`axe.min.js SHA-256 is ${sha}, expected ${AXE_SHA256} (axe-core ${AXE_VERSION})`);

  b = await openBrowser(browser);
  for (const scheme of ["light", "dark"]) {
    await b.send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: scheme }] });
    await load(emptyUrl, 0);
    await scan(`${scheme}: empty`);

    await load(fullUrl, 4);
    await b.evaluate(`document.querySelectorAll("#entries details").forEach(function (d) { d.open = true; }); true`);
    await scan(`${scheme}: full, prefix, offer and abstain shown`);

    if (!(await click("correct-1"))) throw new Error("no correct button on the prefix card");
    await b.waitFor(`!!document.getElementById("fix-1")`, "the correction form");
    await scan(`${scheme}: correction form open`);
    await b.evaluate(`(function () {
      var i = document.getElementById("fix-1");
      i.value = "";
      i.dispatchEvent(new Event("input", { bubbles: true }));
      i.form.querySelector('button[type="submit"]').click();
      return true;
    })()`);
    await b.waitFor(`(function () { var e = document.getElementById("error"); return !!e && e.className === "show"; })()`,
                    "the error message");
    await scan(`${scheme}: correction form with an error message`);
  }

  // After user actions (light, then a narrow phone-width viewport). Actions change the server session, so
  // these scans come last.
  await b.send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: "light" }] });
  await load(fullUrl, 4);
  if (!(await click("choice-2-0"))) throw new Error("no choice button");
  await b.waitFor(`!!document.querySelector('[data-focus="undo-2"]')`, "the accepted offer");
  if (!(await click("delete-0"))) throw new Error("no delete button");
  await b.waitFor(`!!document.querySelector('[data-focus="undo-0"]')`, "the deleted card");
  await scan("light: after accept and delete");
  await b.send("Emulation.setDeviceMetricsOverride", { width: 360, height: 740, deviceScaleFactor: 1, mobile: true });
  await scan("light: phone width (360 px)");
  await b.send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: "dark" }] });
  await scan("dark: phone width (360 px)");

  const failing = [];
  for (const [name, r] of Object.entries(out.states)) {
    for (const v of r.violations) if (!EXCEPTIONS[v.id]) failing.push(`${name}: ${v.id}`);
  }
  out.failing = failing;
  out.ok = failing.length === 0;
} catch (e) {
  out.ok = false;
  out.error = String(e && e.message ? e.message : e);
  out.startup = !!(e && e.startup);
  out.missing = !!(e && e.missing);
} finally {
  if (b) await b.close();
}
console.log(JSON.stringify(out));
process.exit(out.ok ? 0 : 1);
