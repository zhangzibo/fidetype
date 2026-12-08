// Serve the browser demo and its installed dependencies on loopback. Run `npm run build` first.
//
//   node examples/browser/serve.mjs          prints the URL; stop with Ctrl+C
//   import { startDemoServer } from "...";   const s = await startDemoServer(); s.url; await s.close();
import { createServer } from "node:http";
import { readFile, realpath } from "node:fs/promises";
import { extname, join, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";

const here = resolve(fileURLToPath(new URL(".", import.meta.url)));
const pkg = resolve(here, "..", "..");
const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8" };

async function roots() {
  return [
    ["/dist/", join(pkg, "dist")],
    ["/sdk/", join(await realpath(join(pkg, "node_modules", "@fidetype", "sdk")), "dist")],
    ["/", here],
  ];
}

export async function startDemoServer({ port = 0 } = {}) {
  const bundle = await build({ entryPoints: [join(here, "app.js")], bundle: true, write: false,
    format: "esm", platform: "browser", define: { "process.env.NODE_ENV": '"development"' } });
  const map = await Promise.all((await roots()).map(async ([prefix, dir]) => [
    prefix, await realpath(dir),
  ]));
  const server = createServer(async (req, res) => {
    const host = `127.0.0.1:${server.address().port}`;
    if (req.headers.host !== host) {
      res.writeHead(400, { "content-type": "text/plain" });
      res.end("bad request");
      return;
    }
    try {
      let path = decodeURIComponent(new URL(req.url, "http://x").pathname);
      if (path === "/") path = "/index.html";
      if (path === "/app.js") {
        res.writeHead(200, { "content-type": TYPES[".js"], "cache-control": "no-store" });
        res.end(bundle.outputFiles[0].contents);
        return;
      }
      const hit = map.find(([prefix]) => path.startsWith(prefix));
      const [prefix, dir] = hit;
      const file = resolve(dir, path.slice(prefix.length));
      if (!file.startsWith(dir + sep) || !TYPES[extname(file)]) throw Object.assign(new Error("not served"), { code: "ENOENT" });
      const canonical = await realpath(file);
      if (!canonical.startsWith(dir + sep)) throw Object.assign(new Error("not served"), { code: "ENOENT" });
      const body = await readFile(canonical);
      res.writeHead(200, { "content-type": TYPES[extname(file)], "cache-control": "no-store" });
      res.end(body);
    } catch (e) {
      const status = e instanceof URIError ? 400 : ["ENOENT", "ENOTDIR", "EISDIR"].includes(e.code) ? 404 : 500;
      res.writeHead(status, { "content-type": "text/plain" });
      res.end({ 400: "bad request", 404: "not found", 500: "error" }[status]);
    }
  });
  await new Promise((resolveListen, rejectListen) => {
    server.once("error", rejectListen);
    server.listen(port, "127.0.0.1", () => {
      server.off("error", rejectListen);
      resolveListen();
    });
  });
  const url = `http://127.0.0.1:${server.address().port}/`;
  return { url, close: () => new Promise((ok) => { server.closeAllConnections?.(); server.close(() => ok()); }) };
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const s = await startDemoServer({ port: Number(process.env.PORT || 0) });
  console.log(`Fidetype React demo: ${s.url}  (add ?play to play the scripted decisions)`);
}
