import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { fileURLToPath, pathToFileURL } from "node:url";
import { findBrowser, openBrowser } from "./cdp_browser.mjs";

test("the public demo types only completed commits in recorded order", { skip: !findBrowser() }, async t => {
  const root = fileURLToPath(new URL("../../", import.meta.url));
  const tmp = mkdtempSync(join(tmpdir(), "fidetype-demo-transcript-"));
  t.after(() => rmSync(tmp, { recursive: true, force: true }));
  const out = join(tmp, "site");
  execFileSync(process.execPath, ["tools/site/build.js", "--out", out], { cwd: root });
  const { utterances } = JSON.parse(readFileSync(join(root, "demo/decision-log.json"), "utf8"));
  const url = pathToFileURL(join(out, "demo/index.html"));
  const browser = await openBrowser(findBrowser());
  t.after(() => browser.close());
  const text = () => browser.evaluate("document.getElementById('typed-text').textContent");
  const completed = [];
  for (const [i, u] of utterances.entries()) {
    // Reload at the recorded start and end, including the exact final boundary.
    for (const [position, time] of [["start", u.t0], ["end", u.t0 + u.duration]]) {
      if (position === "end" && u.final.action === "COMMIT") completed.push(u.final.shown[0]);
      await browser.navigate(`${url.href}?phrase=${i}-${position}#t=${time}`);
      assert.equal(await text(), completed.join(" ") || "No text typed yet.");
    }
  }
  await browser.evaluate("document.getElementById('reset').click()");
  assert.equal(await text(), "No text typed yet.");
  await browser.evaluate("document.getElementById('all').click()");
  assert.equal(await text(), completed.join(" "));
});
