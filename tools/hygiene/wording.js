#!/usr/bin/env node
// Public-wording check for reader guides, tutorials, site sources and package descriptions.
//
//   node tools/hygiene/wording.js            report every internal id found in the public pages
//   node tools/hygiene/wording.js --ci       the same, but exit 1 if there is a finding (CI job "hygiene")
//   node tools/hygiene/wording.js --count    one line per file with the number of findings
//   node tools/hygiene/wording.js FILE...    check only these files
//
// Public pages must not show internal project-management ids. Those ids belong in the internal
// records (wiki/, experiments/, HANDOFF.md). A public page may link to a record ("Details: ...").
// Forbidden: roadmap task codes (P5-37), gap numbers ("gap 98"), calibration-run ids (tcfg-...),
// experiment IDs in Markdown link labels and "user decision" text. Not checked: design records,
// maintainer pages, docs/archive/ and
// CHANGELOG.md (they are records by nature). Text inside links is checked; link targets are not
// (a "Details:" link may point to a record whose file name has a code). The generated leaderboard
// pages in benchmark/site are checked too (see boardPages). No dependencies.
'use strict';
const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..', '..');

// Pages that are records or maintainer pages. They carry a first-line label instead.
const EXEMPT = new Set([
  'docs/hub-design.md',
  'docs/safe-wpm-v0.2-proposal.md',
  'docs/publishing-checklist.md',
  'docs/RELEASING.md',
]);
// Maintained guides and site inputs. Versioned standards, design records and the
// private wiki are outside this reader-facing set.
const EXTRA = ['README.md', 'RESEARCH.md', 'LICENSE-WEIGHTS.md', 'benchmark/README.md', 'benchmark/submissions/README.md',
  'spec/README.md', 'demo/index.html', 'tools/site/build.js', 'tools/site/search.js',
  'tools/site/numbers.json', 'tools/site/recovery.js',
  'sdk/kotlin/ime/README.md', 'sdk/c/packaging/consumer/README.md',
  'sdk/csharp/PACKAGE.md', 'sdk/linux-ibus/native-test.md', 'sdk/macos-input/controller.md',
  'examples/adapter-quickstarts/consumer-devices.md',
  'pyproject.toml', 'sdk/csharp/src/Fidetype.csproj'];

// NTS 1.0 RC4 Appendix C.2 names these conformance gaps. Other pages, including
// the leaderboard, get no exemption for the same spelling.
const STANDARD_IDS = new Map([
  ['spec/README.md', new Set(['G-2', 'G-3', 'G-4', 'G-12', 'G-13'])],
  ['sdk/rust/README.md', new Set(['G-1'])],
]);

const RULES = [
  [/\bP\d{1,2}-\d+[a-z]?\b/g, 'roadmap task code'],
  [/\bgaps? \d+/gi, 'gap number'],
  [/\btcfg-[0-9a-f]{6,}/g, 'calibration-run id'],
  [/\buser decisions?\b/gi, '"user decision" text'],
  [/\b(?:M\d{1,2}-\d+[a-z]?|[DGR]-\d+[a-z]?)\b/g, 'model, decision, gap or records code'],
];

function children(dir, pattern) {
  return fs.readdirSync(path.join(ROOT, dir), { withFileTypes: true })
    .filter(f => f.isFile() && pattern.test(f.name)).map(f => dir + '/' + f.name).sort();
}

function defaultFiles() {
  const docs = children('docs', /\.md$/).filter(f => !EXEMPT.has(f));
  const tut = children('tutorials', /^(?:\d\d_.*\.py|.*\.md)$/);
  const guides = [];
  for (const dir of ['sdk', 'examples']) {
    for (const child of fs.readdirSync(path.join(ROOT, dir), { withFileTypes: true })) {
      if (!child.isDirectory() || /^(?:archive|private|node_modules|\.)/.test(child.name)) continue;
      const base = dir + '/' + child.name;
      guides.push(base + '/README.md');
      if (dir === 'sdk') guides.push(base + '/package.json', base + '/Cargo.toml');
    }
  }
  return [...EXTRA, ...docs, ...tut, ...guides, ...children('spec/reference', /\.md$/),
    ...children('tools/site/templates', /\.(?:html|js)$/), ...boardPages()]
    .filter(f => fs.existsSync(path.join(ROOT, f)));
}

// The generated leaderboard pages. The site publishes them (benchmark/leaderboard.html, benchmark/tracks/,
// benchmark/leaderboard.md), and their text comes from score cards and commit subjects, which may hold ids.
// The generator removes the ids (src/fidetype/benchmark/leaderboard.py, public_text); this check keeps it so.
// Title tooltips are checked too. The JSON files are data, not pages: they are not checked.
function boardPages() {
  const site = 'benchmark/site';
  const dir = path.join(ROOT, site, 'tracks');
  const tracks = fs.existsSync(dir)
    ? fs.readdirSync(dir).filter((f) => f.endsWith('.html')).sort().map((f) => `${site}/tracks/${f}`)
    : [];
  return [`${site}/leaderboard.md`, `${site}/index.html`, ...tracks];
}

// Remove markdown link targets "](...)" so that file names of linked records do not count.
function stripTargets(line) {
  return line.replace(/\]\((?:<[^>]*>|(?:[^()\s]|\([^()]*\))*)/g, '](')
    .replace(/<[a-z][^>]*>/gi, tag =>
      tag.replace(/(\s(?:href|src|id)\s*=\s*)(?:"[^"]*"|'[^']*')/gi, '$1""'));
}

// A label may show a file path for a command example. Flag standalone dated
// project and model IDs, including those formatted as code inside a label.
const EXPERIMENT_ID = /(?<![\w/\\-])20\d{2}-\d{2}-\d{2}-[pm]\d+-\d+[a-z]?(?:-[a-z0-9]+)*(?![\w/\\-])/g;

function experimentLabels(line) {
  const ids = [];
  // Consume inline code samples before looking for links inside them.
  for (const match of line.matchAll(/(`+).*?\1|\[([^\[\]]+)\](?=\(|\[)/g)) {
    if (match[2]) ids.push(...(match[2].match(EXPERIMENT_ID) || []));
  }
  return ids;
}

function checkText(rel, text) {
  const out = [];
  const file = path.relative(ROOT, path.resolve(ROOT, rel.replace(/\\/g, '/'))).split(path.sep).join('/');
  // Preserve source line numbers while skipping unrelated package metadata.
  let offset = 0;
  if (file.endsWith('/package.json') || file.endsWith('.csproj')) {
    const json = file.endsWith('/package.json');
    const field = json ? /"description"\s*:/.exec(text) : /<Description>([\s\S]*?)<\/Description>/i.exec(text);
    if (!field) return out;
    offset = text.slice(0, field.index).split('\n').length - 1;
    text = json ? JSON.parse(text).description || '' : field[1];
  }
  if (file.startsWith('tools/site/templates/') && file.endsWith('.html')) {
    text = text.replace(/<!--[\s\S]*?-->/g, s => s.replace(/[^\n]/g, ''));
  }
  if (file === 'demo/index.html') {
    // Only the embedded decision log is machine input. Check all displayed text.
    text = text.replace(/<script type="application\/json" id="log">[\s\S]*?<\/script>/g, s => s.replace(/[^\n]/g, ''));
  }
  if (file === 'tools/site/numbers.json') {
    // Keep the strings displayed by homeAndHow, preserving their source lines.
    // Evidence quotes, source paths and chart lookup keys are not display text.
    const field = /("(?:value|label|sub|verdict)"\s*:\s*)?("(?:[^"\\]|\\.)*")/g;
    text = text.replace(field, (_, key, value) => key
      ? key.replace(/[^\n]/g, '') + JSON.parse(value).replace(/[\r\n]/g, ' ') : '');
  }
  let delimiter;
  let fence;
  const lines = text.split(/\r?\n/);
  lines.forEach((raw, i) => {
    if (file.endsWith('.toml')) {
      if (!delimiter) {
        const field = /^\s*description\s*=\s*("""|'''|"|')/.exec(raw);
        if (!field) return;
        delimiter = field[1];
        raw = raw.slice(field[0].length);
      }
      if (delimiter.startsWith('"')) raw = raw.replace(/\\["\\]/g, ' ');
      const end = raw.indexOf(delimiter);
      if (end !== -1) {
        raw = raw.slice(0, end);
        delimiter = undefined;
      }
    }
    if (file.endsWith('.js') && /^\s*\/\//.test(raw)) return;
    const line = file === 'tools/site/numbers.json' ? raw : stripTargets(raw);
    if (file.endsWith('.md')) {
      const marker = raw.match(/^ {0,3}(`{3,}|~{3,})/);
      if (fence) {
        if (marker && marker[1].startsWith(fence) && !raw.slice(marker[0].length).trim()) fence = undefined;
      } else if (marker) {
        fence = marker[1];
      } else {
        for (const id of experimentLabels(line)) {
          out.push({ rel, line: i + 1, text: id, why: 'experiment id in link label' });
        }
      }
    }
    for (const [re, why] of RULES) {
      re.lastIndex = 0;
      let m;
      while ((m = re.exec(line)) !== null) {
        if (!STANDARD_IDS.get(file)?.has(m[0])) out.push({ rel, line: offset + i + 1, text: m[0], why });
      }
    }
  });
  return out;
}

function main() {
  const args = process.argv.slice(2);
  const ci = args.includes('--ci');
  const count = args.includes('--count');
  const files = args.filter((a) => !a.startsWith('--'));
  const list = files.length ? files.map((f) => f.replace(/\\/g, '/')) : defaultFiles();
  let total = 0;
  for (const rel of list) {
    const found = checkText(rel, fs.readFileSync(path.resolve(ROOT, rel), 'utf8'));
    total += found.length;
    if (count) { if (found.length) console.log(`${String(found.length).padStart(4)}  ${rel}`); continue; }
    for (const f of found) console.log(`${f.rel}:${f.line}: ${f.why}: ${f.text}`);
  }
  console.log(`wording: ${list.length} files checked, ${total} internal ids found`);
  if (total) {
    console.log('Fix: say it in plain words and link the internal record ("Details: ..."). '
      + 'Rules: tools/hygiene/wording.js header.');
  }
  if (ci && total) process.exit(1);
}

if (require.main === module) main();
module.exports = { checkText, defaultFiles };
