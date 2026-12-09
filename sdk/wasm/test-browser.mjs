import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { readFile } from "node:fs/promises";
import http from "node:http";
import { fileURLToPath } from "node:url";
import { findBrowser, openBrowser } from "../../tests/js/cdp_browser.mjs";

const [wasm, native] = process.argv.slice(2);
if (!wasm || !native) throw new Error("Usage: node test-browser.mjs <wasm> <fidetype-rs>");
const assets = new Map([
  ["/", ["text/html", new URL("index.html", import.meta.url)]],
  ["/index.mjs", ["text/javascript", new URL("index.mjs", import.meta.url)]],
  ["/fidetype_wasm.wasm", ["application/wasm", wasm]],
]);
const server = http.createServer(async (req, res) => {
  const asset = assets.get(req.url);
  if (req.method !== "GET" || !asset) return res.writeHead(404).end();
  try {
    const data = await readFile(asset[1]);
    res.writeHead(200, { "Content-Type": asset[0] }).end(data);
  } catch {
    res.writeHead(500).end();
  }
});
await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
let browser;
try {
  const executable = findBrowser();
  if (!executable) throw new Error("Set FIDETYPE_BROWSER to a Chromium browser executable");
  browser = await openBrowser(executable);
  console.log("Browser started.");
  await browser.navigate("http://127.0.0.1:" + server.address().port);
  await browser.evaluate(`(async () => {
    const {createStreamChecker} = await import("./index.mjs");
    window.validator = await createStreamChecker(await (await fetch("./fidetype_wasm.wasm")).arrayBuffer());
    return true;
  })()`);
  for (const name of ["v42-sparse-valid", "v43-sparse-unnormalised"]) {
    const file = fileURLToPath(new URL("../../spec/conformance/v0.1/" + name + ".jsonl", import.meta.url));
    const input = JSON.stringify(await readFile(file, "utf8"));
    let coreFailures;
    for (const level of ["core", "trust-ready", "provenance"]) {
      const cli = spawnSync(native, ["validate", file, "--level", level, "--json"], {encoding: "utf8"});
      if (cli.error) throw cli.error;
      const {target, ...expected} = JSON.parse(cli.stdout);
      assert.equal(cli.status === 0, expected.ok);
      const actual = await browser.evaluate(`validator.checkJsonLines(${input}, "${level}")`);
      assert.deepEqual(actual, expected);
      if (level === "core") coreFailures = expected.checks.filter(c => c.status === "fail")
        .map(c => `${c.id} (${c.level}): ${c.title}`);
    }
    console.log(name + ": native and browser reports matched at all three levels.");
    const {root} = await browser.send("DOM.getDocument");
    const {nodeId} = await browser.send("DOM.querySelector", {nodeId: root.nodeId, selector: "#file"});
    await browser.send("DOM.setFileInputFiles", {nodeId, files: [file]});
    await browser.waitFor("!document.querySelector('#run').disabled", "file selection");
    await browser.evaluate("document.querySelector('#run').click(); true");
    const valid = name === "v42-sparse-valid";
    await browser.waitFor(`document.querySelector("#status").textContent.startsWith("${valid ? "Passed" : "Failed"} at core.")`, "file report");
    assert.deepEqual(await browser.evaluate("Array.from(document.querySelectorAll('#failures li'), li => li.textContent)"), coreFailures);
  }
  console.log("Six native/browser report comparisons and two browser file checks passed.");
} finally {
  try { if (browser) await browser.close(); } finally { server.close(); }
}
