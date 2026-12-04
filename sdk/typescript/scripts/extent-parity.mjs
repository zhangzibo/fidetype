#!/usr/bin/env node
// Parity of commitExtent (full or prefix commit) with the Python reference
// fidetype.commits.commit_extent on the shared vectors test/commit-extent-vectors.json.
//
//   node scripts/extent-parity.mjs [--python PATH] [--vectors FILE]
//
// For each vector: TypeScript result == Python result == "expected".
// Exit 0 only if all agree. Python: --python, $FIDETYPE_PYTHON, the repo .venv, then python3 / python.

import { execFileSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const repo = resolve(here, "..", "..", "..");
const args = process.argv.slice(2);
const opt = (n, d = null) => (args.includes(n) ? args[args.indexOf(n) + 1] : d);

const dist = join(here, "..", "dist", "index.js");
if (!existsSync(dist)) {
  console.error("extent-parity: run `npm run build` first");
  process.exit(2);
}
const sdk = await import(pathToFileURL(dist).href);
const file = resolve(opt("--vectors", join(here, "..", "test", "commit-extent-vectors.json")));

const PY = `
import json, sys
from fidetype.commits import commit_extent
with open(sys.argv[1], encoding="utf-8") as f:
    data = json.load(f)
out = {}
for v in data["vectors"]:
    try:
        out[v["id"]] = commit_extent(v["event"])
    except Exception as e:
        out[v["id"]] = "error: " + type(e).__name__
print(json.dumps(out))
`;

function findPython() {
  const cands = [opt("--python"), process.env.FIDETYPE_PYTHON,
    join(repo, ".venv", "Scripts", "python.exe"), join(repo, ".venv", "bin", "python"), "python3", "python"].filter(Boolean);
  for (const c of cands) {
    try {
      execFileSync(c, ["-c", "import fidetype.commits"], { stdio: "ignore", cwd: repo });
      return c;
    } catch {
      // try the next one
    }
  }
  throw new Error("no Python with the fidetype package found (set --python or FIDETYPE_PYTHON)");
}

const python = findPython();
const py = JSON.parse(execFileSync(python, ["-c", PY, file], { cwd: repo, encoding: "utf8" }));
const data = sdk.parseJson(readFileSync(file, "utf8"), { allowConstants: true });
let bad = 0;
for (const v of data.vectors) {
  const ts = sdk.commitExtent(v.event);
  const p = Object.prototype.hasOwnProperty.call(py, v.id) ? py[v.id] : "missing";
  if (ts !== p || ts !== v.expected) {
    bad++;
    console.log(`  DIFF ${v.id}: python ${p}, typescript ${ts}, expected ${v.expected}`);
  }
}
const n = data.vectors.length;
console.log(`[extent-parity] ${n - bad}/${n} identical (python = typescript = expected)`);
console.log(bad === 0 && n > 0 ? "extent-parity: PASS" : "extent-parity: FAIL");
process.exit(bad === 0 && n > 0 ? 0 : 1);
