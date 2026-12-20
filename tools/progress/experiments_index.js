#!/usr/bin/env node
// Builds experiments/INDEX.md: one table of every experiment folder, newest first.
// The output is generated. Never edit experiments/INDEX.md by hand.
// Usage: node tools/progress/experiments_index.js [--check]   (tools/progress/build.js also runs it)
//   --check: exit 1 if INDEX.md is not up to date (writes nothing).
// Reads only. It never changes a file inside an experiment folder.
'use strict';
const fs = require('fs');
const path = require('path');
const { execFileSync } = require('child_process');

const ROOT = path.resolve(__dirname, '..', '..');
const EXP = path.join(ROOT, 'experiments');
const OUT = path.join(EXP, 'INDEX.md');
const HEADLINE_MAX = 140;

// Redo families named in the 2026-12-19 repo audit: a later folder redoes the earlier one.
// Key: earlier folder. Value: the folder that replaces it.
const SUPERSEDED_BY = {
  '2026-11-12-paper1-r1-analyses': '2026-11-12-paper1-r4-analyses',
  '2026-11-12-paper1-r3-analyses': '2026-11-12-paper1-r4-analyses',
  '2026-11-13-confirmatory-t12': '2026-11-13-confirmatory-t12-v2',
  '2026-11-13-m4-01-02-lookahead': '2026-11-14-m4-12-decoder-retrain',
  '2026-11-29-commit-guard-safety': '2026-12-04-commit-guard-v2',
};

// Places that "cite" an experiment folder: tracked text files under these roots.
const CITE_ROOTS = ['src', 'tests', 'docs', 'papers'];
const TEXT_EXT = /\.(md|py|js|mjs|ts|tsx|json|toml|yml|yaml|tex|bib|txt|html|cfg|ini|rs|csv|sh|ps1)$/i;

const read = p => { try { return fs.readFileSync(p, 'utf8'); } catch { return null; } };
const git = args => { try { return execFileSync('git', args, { cwd: ROOT, encoding: 'utf8', maxBuffer: 1 << 28 }); } catch { return ''; } };

// ---------- markdown helpers ----------
function body(text) {
  // Drop YAML frontmatter.
  if (text.startsWith('---')) {
    const end = text.indexOf('\n---', 3);
    if (end > 0) return text.slice(text.indexOf('\n', end + 1) + 1);
  }
  return text;
}
function firstHeading(text) {
  if (!text) return '';
  const m = body(text).match(/^#\s+(.+)$/m) || body(text).match(/^#{2,3}\s+(.+)$/m);
  if (m) return m[1];
  const fm = text.match(/^title:\s*(.+)$/m);
  return fm ? fm[1].replace(/^["']|["']$/g, '') : '';
}
// Plain one-line text: no links, no emphasis, no quoted sentence texts, no home paths.
function plain(s) {
  return String(s)
    .replace(/!\[[^\]]*\]\([^)]*\)/g, '')
    .replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
    .replace(/<[^>]+>/g, '')
    .replace(/[*_]{2,}/g, '')
    // Quoted strings of 3 or more words may be decoded or prompt sentences: hide them.
    .replace(/(["“])([^"”]*\s[^"”]*\s[^"”]*)(["”])/g, '[text]')
    .replace(/[A-Z]:[\\/]Users[\\/][^\\/\s`]+/gi, '<user-home>')
    .replace(/\s+/g, ' ')
    .trim();
}
function trim(s, n) {
  if (s.length <= n) return s;
  const cut = s.slice(0, n - 1);
  const sp = cut.lastIndexOf(' ');
  return (sp > n * 0.6 ? cut.slice(0, sp) : cut).replace(/[\s,;:.(-]+$/, '') + '…';
}
const cell = s => String(s).replace(/\|/g, '\\|');

const KEY = /short answer|headline|verdict|outcome|tl;?dr|summary|answer|result/i;
const META = /^(data|run|plan|settings|code|commit|task|date|status|machine|inputs?|rerun|how to run|source|hardware|gpu|cpu)\b[^:]{0,30}:/i;

// One prose line from a block of lines: skip blanks, headings, metadata, code fences; tables give their first data row.
function proseFrom(lines, start, span = 40) {
  let fence = false;
  let tableRow = '';
  for (let i = start; i < lines.length && i < start + span; i++) {
    let l = lines[i];
    if (/^\s*```/.test(l)) { fence = !fence; continue; }
    if (fence || !l.trim()) continue;
    if (/^#{1,6}\s/.test(l)) continue;
    if (/^\s*\|/.test(l)) {
      if (/^\s*\|[\s:|-]+\|\s*$/.test(l)) continue;
      const next = lines[i + 1] || '';
      if (/^\s*\|[\s:|-]+\|\s*$/.test(next)) continue; // header row
      if (!tableRow) tableRow = plain(l.split('|').map(c => c.trim()).filter(Boolean).join(': '));
      continue;
    }
    if (/^\s*\*\*[^*]+\*\*\s*$/.test(l)) continue; // a bold line used as a heading
    l = l.replace(/^\s*(>\s*)+/, '').replace(/^\s*([-*+]|\d+\.)\s+/, '');
    // Join the wrapped lines of the same paragraph or list item.
    for (let j = i + 1; j < lines.length && j < i + 8; j++) {
      const n = lines[j];
      if (!n.trim() || /^\s*(#|\||```|[-*+]\s|\d+\.\s|>)/.test(n)) break;
      l += ' ' + n.trim();
    }
    const p = plain(l);
    if (!p || META.test(p) || /:$/.test(p)) continue;
    return p;
  }
  return tableRow;
}
function headline(text) {
  if (!text) return '';
  const lines = body(text).split(/\r?\n/);
  // 1. A "Short answer" / "Headline" / "Verdict" heading: first prose line under it.
  for (const pass of [/short answer|headline|tl;?dr/i, /verdict|outcome/i, KEY]) {
    for (let i = 0; i < lines.length; i++) {
      if (/^#{2,4}\s/.test(lines[i]) && pass.test(lines[i])) {
        const p = proseFrom(lines, i + 1);
        if (p) return p;
      }
    }
    // 2. A bold lead-in on one line: "**Verdict:** ...", "**Short answer.** ...".
    for (const l of lines) {
      const m = l.match(/^\s*(?:[-*>]\s*)?\*\*([^*]{2,40})\*\*[:.]?\s*(.*)$/);
      if (m && pass.test(m[1])) {
        const p = plain(m[1].replace(/[:.]$/, '') + ': ' + m[2]);
        if (m[2].trim()) return p;
      }
    }
  }
  // 3. First prose line after the title.
  const t = lines.findIndex(l => /^#\s/.test(l));
  return proseFrom(lines, t >= 0 ? t + 1 : 0, lines.length);
}

// ---------- status ----------
// Text markers: a status line (frontmatter `status:` or a "**Status:**" line), a bold banner
// ("> **SUPERSEDED", "> **INVALID", ...) or a sentence like "This run is superseded", near the top.
function textStatus(texts) {
  const self = /\b(this|these|the) (run|runs|result|results|experiment|folder|analysis|analyses|page)s? (is|are|was|were) (superseded|withdrawn|invalid|void)/i;
  for (const text of texts) {
    if (!text) continue;
    const top = body(text).split(/\r?\n/).slice(0, 60);
    const fm = (text.match(/^status:\s*(.+)$/m) || [])[1] || '';
    const marked = top.filter(l => /^\s*(\*\*)?status\b/i.test(l) || /^\s*>\s*\*\*(superseded|withdrawn|invalid|void|dry[- ]?run)/i.test(l)).concat(fm);
    for (const l of marked.concat(top.filter(l => self.test(l)))) {
      if (/\b(superseded|withdrawn|retracted)\b/i.test(l) && !/findings? (were |are )?withdrawn/i.test(l)) return 'superseded';
      if (/\b(invalid|void)\b/i.test(l)) return 'invalid';
      if (/\bdry[- ]?run\b|\bsmoke\b/i.test(l)) return 'dry-run';
    }
  }
  return '';
}

// ---------- citations ----------
function citeCorpus() {
  const files = git(['ls-files', '--', ...CITE_ROOTS]).split('\n').filter(f => f && TEXT_EXT.test(f));
  const out = {};
  for (const root of CITE_ROOTS) out[root] = [];
  for (const f of files) {
    const t = read(path.join(ROOT, f));
    if (t != null && t.includes('experiments')) out[f.split('/')[0]].push(t);
  }
  return out;
}
function citedBy(name, corpus) {
  const parts = [];
  const re = new RegExp('experiments[\\\\/]+' + name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '(?![\\w-])');
  for (const root of CITE_ROOTS) {
    const n = corpus[root].filter(t => re.test(t)).length;
    if (n) parts.push(`${root} ${n}`);
  }
  return parts.join(', ') || '—';
}

// ---------- main ----------
function folderDate(name) {
  const m = name.match(/^(\d{4}-\d{2}-\d{2})/);
  if (m) return m[1];
  const d = git(['log', '--diff-filter=A', '--format=%ad', '--date=short', '--', `experiments/${name}`]).trim().split('\n').pop();
  return d || '';
}

function build() {
  const tracked = new Set(git(['ls-files', '--', 'experiments']).split('\n').filter(Boolean).map(f => f.split('/')[1]));
  const names = fs.readdirSync(EXP, { withFileTypes: true })
    .filter(e => e.isDirectory() && !e.name.startsWith('_') && !e.name.startsWith('.') && tracked.has(e.name))
    .map(e => e.name);
  const corpus = citeCorpus();
  const rows = names.map(name => {
    const dir = path.join(EXP, name);
    const files = fs.readdirSync(dir);
    const resultMd = files.filter(f => /^results.*\.md$/i.test(f)).sort((a, b) => (a === 'results.md' ? -1 : b === 'results.md' ? 1 : a.localeCompare(b)));
    const readme = files.find(f => /^readme\.md$/i.test(f));
    const results = resultMd.length ? read(path.join(dir, resultMd[0])) : null;
    const readmeT = readme ? read(path.join(dir, readme)) : null;
    const plan = files.includes('plan.md') ? read(path.join(dir, 'plan.md')) : null;
    // A folder with no results/README/plan page: use prereg.md if present, else its first other top-level page.
    const otherMd = !resultMd.length && !readme && !plan
      ? (files.includes('prereg.md') ? 'prereg.md' : files.filter(f => /\.md$/i.test(f)).sort()[0])
      : null;
    const other = otherMd ? read(path.join(dir, otherMd)) : null;
    // Sub-analyses: subfolders with their own results.md (for example the Paper 1 analyses).
    const subResults = files.filter(f => fs.statSync(path.join(dir, f)).isDirectory() && fs.existsSync(path.join(dir, f, 'results.md')));
    const resultJson = files.some(f => /^results.*\.json$/i.test(f));
    const resDir = path.join(dir, 'results');
    const hasResultFiles = (fs.existsSync(resDir) && fs.readdirSync(resDir).some(f => !/^dryrun/i.test(f))) || resultJson || subResults.length > 0;
    const onlyDryRun = fs.existsSync(resDir) && !hasResultFiles && fs.readdirSync(resDir).length > 0;

    const title = plain(firstHeading(results) || firstHeading(readmeT) || firstHeading(plan) || firstHeading(other) || name);
    let status;
    if (SUPERSEDED_BY[name]) status = `superseded by [${SUPERSEDED_BY[name]}](${SUPERSEDED_BY[name]}/)`;
    else {
      const ts = textStatus([results, readmeT, plan, other]);
      if (ts) status = ts;
      else if (/dry-?run|smoke/i.test(name) || (onlyDryRun && !results)) status = 'dry-run';
      else if (results || (readmeT && hasResultFiles) || hasResultFiles) status = 'done';
      else status = 'no results';
    }
    let head = headline(results || readmeT || other);
    if (!head && subResults.length) head = `(${subResults.length} sub-analyses with their own results.md: ${subResults.join(', ')})`;
    if (!head && !results && hasResultFiles) head = '(result files only, no results page)';
    if (!head && !results) head = plan ? '(plan only)' : '(code only)';
    const link = resultMd.length ? `${name}/${resultMd[0]}` : readme ? `${name}/${readme}` : plan ? `${name}/plan.md` : otherMd ? `${name}/${otherMd}` : `${name}/`;
    return { name, link, date: folderDate(name), title: trim(title, 110), status, head: trim(head, HEADLINE_MAX), cited: citedBy(name, corpus) };
  });
  rows.sort((a, b) => (b.date.localeCompare(a.date)) || b.name.localeCompare(a.name));

  const counts = {};
  for (const r of rows) { const k = r.status.startsWith('superseded') ? 'superseded' : r.status; counts[k] = (counts[k] || 0) + 1; }
  const order = ['done', 'superseded', 'invalid', 'dry-run', 'no results'];
  const summary = order.filter(k => counts[k]).map(k => `${counts[k]} ${k}`).join(', ');

  const out = [
    '> **Research records. Not needed to use Fidetype.** Generated by `node tools/progress/experiments_index.js`. **Do not edit this file by hand.**',
    '',
    '# Experiments index',
    '',
    `${rows.length} experiment folders, newest first: ${summary}. The rules for experiments are in [README.md](README.md). A plain summary of the results is in [RESEARCH.md](../RESEARCH.md).`,
    '',
    '| Column | Meaning |',
    '|---|---|',
    '| Folder | Link to the results page (or README, or plan) |',
    '| Status | `done`: a results page or result files exist. `superseded`: a later folder redoes it, or its text says so. `invalid` / `dry-run`: a status line or banner says so. `no results`: plan or code only |',
    '| Headline | First line under a "Short answer", "Headline" or "Verdict" heading (else the first prose line), shortened. Quoted sentence texts are hidden |',
    '| Cited by | Number of tracked files in src/, tests/, docs/ and papers/ that name the folder |',
    '',
    '| Folder | Date | Title | Status | Headline | Cited by |',
    '|---|---|---|---|---|---|',
    ...rows.map(r => `| [${r.name}](${r.link}) | ${r.date} | ${cell(r.title)} | ${r.status} | ${cell(r.head)} | ${r.cited} |`),
    '',
  ].join('\n');
  return { out, rows, counts };
}

// Write INDEX.md and return a one-line summary. Used by tools/progress/build.js.
function write() {
  const { out, rows, counts } = build();
  fs.writeFileSync(OUT, out);
  return `Wrote experiments/INDEX.md: ${rows.length} folders (${Object.entries(counts).map(([k, v]) => `${k} ${v}`).join(', ')}).`;
}
module.exports = { build, write };

if (require.main === module) {
  if (process.argv.includes('--check')) {
    if (read(OUT) !== build().out) { console.error('experiments/INDEX.md is out of date. Run: node tools/progress/experiments_index.js'); process.exit(1); }
    console.log('experiments/INDEX.md is up to date.');
  } else console.log(write());
}
