// Run after the SDK build with Node 22+ and a local Chromium browser.
import assert from "node:assert/strict";
import { once } from "node:events";
import { readFile } from "node:fs/promises";
import { createServer } from "node:http";
import test from "node:test";
import { findBrowser, openBrowser } from "../../../tests/js/cdp_browser.mjs";

test("the browser SDK validates a fetched stream and rejects a frame before its header", async (t) => {
  const exe = findBrowser();
  assert.ok(exe, "install a Chromium browser or set FIDETYPE_BROWSER");
  const root = new URL("../", import.meta.url);
  const entry = new URL(import.meta.resolve("@fidetype/sdk"));
  const entryPath = entry.href.slice(root.href.length);
  assert.ok(entry.href.startsWith(root.href) && entryPath.startsWith("dist/"));
  const imports = { "@fidetype/sdk": "/" + entryPath };
  const server = createServer(async (req, res) => {
    if (req.url === "/") {
      res.writeHead(200, { "Content-Type": "text/html" });
      res.end(`<script type="importmap">${JSON.stringify({ imports })}</script>`);
    } else if (/^\/dist\/(?:[\w-]+\/)*[\w-]+(?:\.[\w-]+)*\.js$/.test(req.url)) {
      try {
        const js = await readFile(new URL("." + req.url, root));
        res.writeHead(200, { "Content-Type": "text/javascript" });
        res.end(js);
      } catch {
        res.writeHead(404).end();
      }
    } else {
      res.writeHead(404).end();
    }
  });
  server.listen(0, "127.0.0.1");
  await once(server, "listening");
  t.after(() => new Promise((resolve) => {
    server.close(resolve);
    server.closeAllConnections();
  }));
  const browser = await openBrowser(exe);
  t.after(() => browser.close());
  await browser.navigate(`http://127.0.0.1:${server.address().port}/`);
  const result = await browser.evaluate(`(async () => {
    const { toJsonl, validateNtsStream, StreamEventError } = await import("@fidetype/sdk");
    const text = toJsonl({ source: "generated", vocab: ["é", "b"], blank_id: null }, w => {
      w.frame(0.04, { probs: [0.25, 0.75] });
    });
    async function consume(jsonl) {
      const url = URL.createObjectURL(new Blob([jsonl]));
      try {
        const response = await fetch(url);
        const events = [];
        for await (const { event, result } of validateNtsStream(response.body)) {
          events.push({ kind: result.kind, t: result.t, vocab: event.vocab });
        }
        return events;
      } finally {
        URL.revokeObjectURL(url);
      }
    }
    const events = await consume(text);
    try {
      await consume(JSON.stringify({ type: "frame", t: 0, log_probs: [0] }));
    } catch (error) {
      return { events, rejected: error instanceof StreamEventError && /before the header/.test(error.message) };
    }
    return { events, rejected: false };
  })()`);
  assert.deepEqual(result, {
    events: [{ kind: "header", vocab: ["é", "b"] }, { kind: "frame", t: 0.04 }, { kind: "end" }],
    rejected: true,
  });
});
