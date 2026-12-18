#!/usr/bin/env node
// Builds the static project site from files that already exist in the repository. Nothing on the
// site is hand-copied: every page is generated from a repository file at build time.
//
//   node tools/site/build.js                 build into _site/ (git-ignored)
//   node tools/site/build.js --out DIR       build into DIR
//   node tools/site/build.js --check-only    check the links of an existing build (default _site/)
//
// Pages (source -> site):
//   tools/site/templates/home.html + numbers.json + README.md (install) -> index.html (home page)
//   tools/site/templates/how-it-works.html + numbers.json  -> how-it-works.html (visual guide)
//   templates/benchmark.html + benchmark/site/leaderboard.json + benchmark/results/v0.2/*.json
//     + tracks-v0.2 split files + hub registry             -> benchmark/index.html
//   benchmark/site/index.html                              -> benchmark/leaderboard.html
//   benchmark/site/tracks/*.html (one page per track)      -> benchmark/tracks/*.html (P13-09)
//   src/fidetype/benchmark/hub/datasets-0.1.json           -> hub/index.html
//   spec/conformance/certified.json (+ evidence reports)   -> conformance/index.html
//   docs/*.md, benchmark/README.md, spec/README.md, spec/nts-1.0-rc4.md -> docs/*.html, spec/*.html
//   demo/, wiki/diagrams/, wiki/progress/ (generated HTML) -> demo/, diagrams/, progress/
//   tools/site/templates/*.css, *.js, tools/site/assets/fonts/ -> assets/ (own CSS, own JS, fonts)
//
// The site is static. It runs only our own JavaScript (assets/*.js: theme button, copy buttons, the
// home-page animation, simulation and chart; every page also works without it). It makes no external
// requests: no CDN, no web fonts from other servers (the fonts are self-hosted, SIL OFL 1.1), no
// trackers. The build fails if a generated page or stylesheet loads a script, style or font from
// another server. It works offline from file:// (every link names a file, never a bare folder), at
// phone width, in dark mode and with reduced motion.
// Numbers check: each number on the home page and on how-it-works.html comes from
// tools/site/numbers.json, and the build fails if it is not found word for word in its source file.
// On benchmark/index.html each leaderboard number comes from a committed score card, and the build
// fails if benchmark/site/leaderboard.json does not give the same value (benchmarkNumbers).
// Exit 0: built and no broken local links. Exit 1: a source is missing, a number check fails or a
// link is broken.
// Nothing is uploaded. Publishing is a maintainer step: docs/publishing-checklist.md (section G).
// No dependencies.
'use strict';
const fs = require('fs');
const path = require('path');
const md = require('./md');

const ROOT = path.resolve(__dirname, '..', '..');
const REPO = 'https://github.com/zhangzibo/fidetype';
const BLOB = `${REPO}/blob/main/`;
const TREE = `${REPO}/tree/main/`;
const P = path.posix;
const esc = md.esc;

function parseArgs(argv) {
  const a = { out: path.join(ROOT, '_site'), checkOnly: false };
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === '--out') a.out = path.resolve(argv[++i]);
    else if (argv[i] === '--check-only') a.checkOnly = true;
    else { console.error(`unknown argument: ${argv[i]}`); process.exit(2); }
  }
  return a;
}

const read = f => fs.readFileSync(path.join(ROOT, f), 'utf8');
const readJson = f => JSON.parse(read(f));
const exists = f => fs.existsSync(path.join(ROOT, f));
const isDir = f => exists(f) && fs.statSync(path.join(ROOT, f)).isDirectory();

// ---------------------------------------------------------------------------------------------
// Site map. NAV = top bar. MD_PAGES = Markdown files rendered as pages. COPIED = generated HTML
// pages copied as they are (the site adds only its top bar). ASSETS = other files.

// Publishing decision D6 (docs/publishing-checklist.md): false leaves the progress dashboard
// (task times, agent token counts) off the site.
const INCLUDE_PROGRESS = true;
const QUEUE_SOURCE = 'wiki/progress/engineering-queue.html';
const QUEUE_PAGE = 'progress/engineering-queue.html';

// The logo links the home page (index.html).
const NAV = [
  ['search.html', 'Search'],
  ['how-it-works.html', 'How it works'],
  ['docs/index.html', 'Docs'],
  ['benchmark/index.html', 'Benchmark'],
  ['hub/index.html', 'Hub'],
  ['spec/index.html', 'Spec'],
  ['conformance/index.html', 'Conformance'],
  ['demo/index.html', 'Demo'],
  ['research.html', 'Research'],
];

// Project internals: public, but not user documentation. Linked from the footer of each page,
// not from the top bar.
// The draw.io page holds internal research diagrams; how-it-works.html is the visual guide for users.
const INTERNALS = [
  ['diagrams/index.html', 'Research diagrams (draw.io)'],
  ['progress/index.html', 'Progress dashboard'],
].filter(([h]) => INCLUDE_PROGRESS || h !== 'progress/index.html');

// Docs that stay on GitHub only (maintainer checklists).
const DOCS_SKIP = new Set(['docs/publishing-checklist.md']);

function mdPages() {
  const pages = [];
  for (const f of fs.readdirSync(path.join(ROOT, 'docs')).sort()) {
    if (!f.endsWith('.md')) continue;
    const src = `docs/${f}`;
    if (DOCS_SKIP.has(src)) continue;
    pages.push({ src, out: f === 'README.md' ? 'docs/index.html' : `docs/${f.replace(/\.md$/, '.html')}`, nav: 'docs/index.html' });
  }
  pages.push({ src: 'RESEARCH.md', out: 'research.html', nav: 'research.html' });
  pages.push({ src: 'benchmark/README.md', out: 'benchmark/guide.html', nav: 'benchmark/index.html' });
  for (const language of ['typescript', 'rust', 'c', 'csharp', 'kotlin', 'kotlin/ime', 'react',
    'wasm', 'grpc', 'linux-ibus', 'macos-input']) {
    pages.push({ src: `sdk/${language}/README.md`, out: `sdk/${language}/index.html`, nav: 'docs/index.html' });
  }
  pages.push({ src: 'spec/README.md', out: 'spec/index.html', nav: 'spec/index.html' });
  pages.push({ src: 'spec/neuraltextstream-v0.1.md', out: 'spec/0.1/index.html', nav: 'spec/index.html' });
  pages.push({ src: currentSpec(), out: `spec/${P.basename(currentSpec(), '.md')}.html`, nav: 'spec/index.html' });
  // The spec reference (tables generated by tools/spec/specdocs.py, prose by hand).
  for (const f of fs.readdirSync(path.join(ROOT, 'spec/reference')).filter(f => f.endsWith('.md')).sort())
    pages.push({ src: `spec/reference/${f}`, out: `spec/reference/${f === 'README.md' ? 'index' : f.replace(/\.md$/, '')}.html`, nav: 'spec/index.html' });
  return pages;
}

// The newest NTS 1.0 release candidate in spec/ (nts-1.0-rcN.md, highest N).
function currentSpec() {
  const rcs = fs.readdirSync(path.join(ROOT, 'spec')).map(f => /^nts-1\.0-rc(\d+)\.md$/.exec(f)).filter(Boolean)
    .sort((a, b) => +b[1] - +a[1]);
  if (!rcs.length) throw new Error('missing source: spec/nts-1.0-rcN.md');
  return `spec/${rcs[0][0]}`;
}

const COPIED = [
  { src: 'benchmark/site/index.html', out: 'benchmark/leaderboard.html', nav: 'benchmark/index.html' },
  { src: 'demo/index.html', out: 'demo/index.html', nav: 'demo/index.html' },
  { src: 'wiki/diagrams/index.html', out: 'diagrams/index.html', nav: 'diagrams/index.html', wikiDir: 'wiki/diagrams',
    replace: [['../../tools/drawio/viewer-static.min.js', 'viewer-static.min.js']] },
  { src: 'wiki/progress/index.html', out: 'progress/index.html', nav: 'progress/index.html', wikiDir: 'wiki/progress' },
  // P13-09: one generated page per track. Their "back" links name the leaderboard file.
  ...trackPages().map(f => ({ src: `benchmark/site/tracks/${f}`, out: `benchmark/tracks/${f}`, nav: 'benchmark/index.html',
    replace: [['href="../index.html', 'href="../leaderboard.html']], leaderboardNote: true })),
].filter(c => INCLUDE_PROGRESS || c.out !== 'progress/index.html');

// The per-track pages that the leaderboard generator wrote (benchmark/site/tracks/*.html).
function trackPages() {
  const dir = path.join(ROOT, 'benchmark/site/tracks');
  return fs.existsSync(dir) ? fs.readdirSync(dir).filter(f => f.endsWith('.html')).sort() : [];
}

function assetList() {
  const a = [
    ['benchmark/site/leaderboard.json', 'benchmark/leaderboard.json'],
    ['benchmark/site/leaderboard.md', 'benchmark/leaderboard.md'],
    ['benchmark/site/history.json', 'benchmark/history.json'],
    ['demo/decision-log.json', 'demo/decision-log.json'],
    ['tools/drawio/viewer-static.min.js', 'diagrams/viewer-static.min.js'],
    ['tools/drawio/LICENSE', 'diagrams/drawio-LICENSE.txt'],
    ['src/fidetype/benchmark/hub/datasets-0.1.json', 'hub/datasets-0.1.json'],
    ['tools/site/templates/common.js', 'assets/common.js'],
    ['tools/site/templates/home.js', 'assets/home.js'],
    ['tools/site/templates/how.js', 'assets/how.js'],
    ...FONTS.map(([, file]) => [`tools/site/assets/fonts/${file}`, `assets/fonts/${file}`]),
    ['LICENSES/OFL-1.1-fonts.txt', 'assets/fonts/OFL.txt'],
    ['spec/conformance/certified.json', 'conformance/certified.json'],
  ];
  const board = readJson('benchmark/site/leaderboard.json');
  for (const row of Object.values(board.tracks).flat()) {
    if (!row.timing_evidence) continue;
    const file = row.timing_evidence;
    if (!/^[a-z0-9-]+\.json$/.test(file)) throw new Error('invalid timing evidence filename');
    a.push([`benchmark/site/${file}`, `benchmark/${file}`]);
  }
  for (const f of fs.readdirSync(path.join(ROOT, 'spec/conformance/certified')).sort())
    if (f.endsWith('.json')) a.push([`spec/conformance/certified/${f}`, `conformance/certified/${f}`]);
  if (isDir('docs/img'))
    for (const f of fs.readdirSync(path.join(ROOT, 'docs/img')).sort()) a.push([`docs/img/${f}`, `docs/img/${f}`]);
  return a;
}

// repo path -> site path, for every file that is on the site.
function siteMap() {
  const m = new Map([['README.md', 'index.html'], ['tools/site/templates/how-it-works.html', 'how-it-works.html']]);
  for (const p of mdPages()) m.set(p.src, p.out);
  m.set('spec/feps/README.md', 'spec/feps/index.html');
  for (const c of COPIED) m.set(c.src, c.out);
  if (INCLUDE_PROGRESS) m.set(QUEUE_SOURCE, QUEUE_PAGE);
  for (const [from, to] of assetList()) m.set(from, to);
  return m;
}

// ---------------------------------------------------------------------------------------------
// Links

const warnings = [];

// Returns the href for a link written in repository file `fromRepo`, on site page `fromSite`.
function makeLinker(map, fromRepo, fromSite) {
  return href => {
    if (!href || /^([a-z][a-z0-9+.-]*:|\/\/|#)/i.test(href)) return href;
    const [p, ...rest] = href.split('#');
    const hash = rest.length ? `#${rest.join('#')}` : '';
    let repoPath = P.normalize(P.join(P.dirname(fromRepo), decodeURI(p)));
    if (repoPath.startsWith('..')) { warnings.push(`${fromRepo}: ${href} (outside the repository)`); return href; }
    repoPath = repoPath.replace(/\/$/, '');
    // The home page is a designed page, not a render of README.md: a link to a README section goes to
    // that section on GitHub.
    if (repoPath === 'README.md' && hash) return `${BLOB}README.md${hash}`;
    let target = map.get(repoPath);
    if (!target && isDir(repoPath)) target = map.get(`${repoPath}/README.md`);
    if (target) return siteRel(fromSite, target) + hash;
    if (!exists(repoPath)) warnings.push(`${fromRepo}: ${href} (no such file in the repository)`);
    return (isDir(repoPath) ? TREE : BLOB) + repoPath.split('/').map(encodeURIComponent).join('/') + hash;
  };
}

function siteRel(fromSite, toSite) {
  const r = P.relative(P.dirname(fromSite), toSite);
  return r || P.basename(toSite);
}

// The checkout queue includes worker instructions and evidence notes. The site
// uses the same selection, with links to the full criteria on the repository.
function engineeringQueuePage(map) {
  const queue = require('../progress/engineering-queue');
  const rows = queue.loadQueue(ROOT, readJson('wiki/progress/tracker.json'));
  const link = makeLinker(map, QUEUE_SOURCE, QUEUE_PAGE);
  const next = queue.nextReady(rows, 4).map(row => {
    const title = publicName(row.title.replace(/\s*\(open gap \d+\)/gi, ''))
      .replace(/\b(?:[DGR]-\d+[a-z]?|gaps? \d+|tcfg-[a-f0-9]{6,})\b/gi, '').trim();
    return `<li><a href="${esc(link(row.roadmap))}">${esc(title || 'Roadmap item')}</a></li>`;
  });
  const labels = { ready: 'Ready for scoping', active: 'In progress', waiting: 'Waiting or under review', outside: 'Outside the engineering queue' };
  const counts = Object.entries(labels).map(([state, label]) =>
    `<tr><th scope="row">${label}</th><td>${rows.filter(row => row.state === state).length}</td></tr>`).join('\n');
  return page({ sitePath: QUEUE_PAGE, title: 'Engineering work queue', active: 'progress/index.html',
    sources: ['wiki/progress/tracker.json'], body: `<p><a href="index.html">Progress dashboard</a></p>
<h1>Engineering work queue</h1><p>${rows.length} unfinished items in the project tracker.</p>
<table><thead><tr><th>Status</th><th>Items</th></tr></thead><tbody>${counts}</tbody></table>
<h2>Next ready steps</h2>${next.length ? '<ol>' + next.join('\n') + '</ol>' : '<p>No ready steps.</p>'}
<p><a href="${link('../questions/roadmap-standard.md')}">Full project roadmap on GitHub</a></p>` });
}

function rewriteWikiLinks(html, wikiDir) {
  // href="../concepts/x.md" (relative to wikiDir) -> absolute GitHub blob link.
  return html.replace(/(href|src)="(?!https?:|#|mailto:|data:)([^"]+\.md)(#[^"]*)?"/g, (m, attr, rel, hash) => {
    const repoPath = P.normalize(P.join(wikiDir, rel));
    if (repoPath.startsWith('..')) return m;
    return `${attr}="${BLOB}${repoPath}${hash || ''}"`;
  });
}

// ---------------------------------------------------------------------------------------------
// Layout

const CSS = `
/* Doc layout. Fonts, tokens, top bar and footer come from templates/tokens.css (the build puts them first). */
.site-search label{display:block;font-weight:600}
.site-search input{box-sizing:border-box;width:100%;margin:.5rem 0;padding:.7rem .85rem;border:1px solid var(--line);border-radius:8px;background:var(--surface);color:var(--fg);font:inherit}
.site-search ul{padding:0;list-style:none}
.site-search li{padding:.8rem 0;border-top:1px solid var(--line);overflow-wrap:anywhere}
.site-search li p{margin:.25rem 0 0;color:var(--muted)}
:root{--card:var(--surface);--head:var(--surface-2);--accent:var(--brand-ink);--ok:var(--commit);--bad:var(--wrong);--badbg:var(--wrong-soft);--code:var(--surface-2);--warn:#8a5a00;--warnbg:#fff4dc}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){--warn:#f0c674;--warnbg:#2e2614}}
:root[data-theme="dark"]{--warn:#f0c674;--warnbg:#2e2614}
main{max-width:1100px;margin:0 auto;padding:28px 16px 56px}
main.doc{max-width:900px}
h1{font-size:1.85rem;line-height:1.25;margin:0 0 10px;font-family:var(--f-head)}
h2{font-size:1.35rem;line-height:1.3;margin:36px 0 10px;font-family:var(--f-head);padding-bottom:4px;border-bottom:1px solid var(--line)}
h3{font-size:1.1rem;margin:26px 0 8px;font-family:var(--f-head)}
h4,h5,h6{font-size:1rem;margin:20px 0 6px}
h1,h2,h3,h4,h5,h6{position:relative;scroll-margin-top:64px;overflow-wrap:anywhere}
.anchor{position:absolute;left:-0.9em;width:0.9em;color:var(--muted);text-decoration:none;opacity:0;font-weight:400}
h1:hover .anchor,h2:hover .anchor,h3:hover .anchor,h4:hover .anchor,.anchor:focus{opacity:1}
p,li{overflow-wrap:anywhere}
.lead{font-size:1.1rem;color:var(--fg)}
.muted{color:var(--muted)}
code{font:0.86em/1.4 var(--f-mono);background:var(--code);border-radius:4px;padding:0.1em 0.3em}
pre{background:var(--code);border:1px solid var(--line);border-radius:8px;padding:12px 14px;overflow-x:auto;line-height:1.45}
pre code{background:none;padding:0;font-size:13.5px;white-space:pre}
blockquote{margin:14px 0;padding:8px 14px;border-left:4px solid var(--line);background:var(--card);border-radius:0 8px 8px 0;color:var(--fg)}
blockquote p{margin:6px 0}
blockquote.callout.status{border-left-color:var(--warn);background:var(--warnbg)}
blockquote.callout.contradiction{border-left-color:var(--bad);background:var(--badbg)}
blockquote.callout.our{border-left-color:var(--accent)}
.table-wrap{overflow-x:auto;margin:14px 0;border:1px solid var(--line);border-radius:8px;background:var(--card)}
table{border-collapse:collapse;width:100%;font-size:14px}
th,td{padding:7px 10px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{background:var(--head);font-weight:600}
tbody tr:last-child td{border-bottom:none}
td{overflow-wrap:normal;word-break:normal;min-width:6em}
td code{white-space:normal;overflow-wrap:anywhere}
td.num{font-variant-numeric:tabular-nums;white-space:nowrap;min-width:0}
td.nw,td.nw code{white-space:nowrap}
img{max-width:100%;height:auto;border:1px solid var(--line);border-radius:8px}
hr{border:none;border-top:1px solid var(--line);margin:28px 0}
.badge{display:inline-block;font-size:12px;font-weight:700;letter-spacing:.02em;padding:1px 7px;border-radius:999px;border:1px solid currentColor;white-space:nowrap;vertical-align:1px}
.badge.ro{color:var(--bad)}
.badge.ok{color:var(--ok)}
.badge.warn{color:var(--warn)}
.badge.muted{color:var(--muted)}
.banner{margin:0 0 18px;padding:10px 14px;border-radius:8px;border:1px solid var(--warn);background:var(--warnbg);color:var(--fg)}
.banner b{color:var(--warn)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:12px;margin:14px 0}
.card{display:block;border:1px solid var(--line);border-radius:10px;background:var(--card);padding:14px 16px;text-decoration:none;color:var(--fg)}
a.card:hover{border-color:var(--accent)}
.card h3{margin:0 0 4px;font-size:1.02rem;color:var(--accent)}
.card p{margin:0;color:var(--muted);font-size:14.5px}
.toc{border:1px solid var(--line);border-radius:8px;background:var(--card);padding:8px 14px;margin:14px 0 20px}
.toc summary{cursor:pointer;font-weight:600}
.toc ol{margin:8px 0 4px;padding-left:20px;font-size:14.5px}
.crumbs{font-size:14px;color:var(--muted);margin:0 0 12px}
.bench-links{display:flex;flex-wrap:wrap;gap:.4rem 1.1rem;font-size:.93rem}
.guard-data summary{cursor:pointer;font-weight:600;color:var(--accent);padding:.65rem 0}
.guard-data details{border-top:1px solid var(--line)}
.guard-data caption{text-align:left;padding:10px;color:var(--muted)}
.guard-data td{font-variant-numeric:tabular-nums}
.guard-pair th[scope=row]{background:transparent}
.guard-pair td{min-width:0}
.guard-pair .delta{background:var(--brand-soft)}
.guard-pair td[colspan]{text-align:center}
@media(max-width:540px){
  .guard-pair th,.guard-pair td{padding:6px 4px;font-size:.8rem}
  .guard-pair th[scope=row]{width:36%;overflow-wrap:anywhere}
}
.acts{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px;margin:14px 0}
.act{border:1px solid var(--line);border-left:5px solid var(--muted);border-radius:8px;background:var(--card);padding:10px 14px}
.act b{display:block;font-family:var(--f-head)}
.act span{color:var(--muted);font-size:14.5px}
.act.commit{border-left-color:var(--commit)}
.act.offer{border-left-color:var(--offer)}
.act.withhold{border-left-color:var(--withhold)}
figure.flow{margin:16px 0;border:1px solid var(--line);border-radius:10px;background:var(--card);padding:12px}
.flow-scroll{overflow-x:auto}
figure.flow svg{display:block;width:100%;min-width:560px;height:auto;max-width:760px;margin:0 auto}
.lbt td:first-child{min-width:15em}
figure.flow figcaption{color:var(--muted);font-size:14.5px;margin-top:8px}
.fl-box rect{fill:var(--surface-2);stroke:var(--line);stroke-width:1.5}
.fl-key rect{stroke:var(--brand-ink);stroke-width:2.5}
.fl-out rect{stroke:var(--commit);stroke-width:2.5}
.fl-t{fill:var(--fg);font:600 17px var(--f-head);text-anchor:middle}
.fl-s{fill:var(--muted);font:13px var(--f-body);text-anchor:middle}
.fl-line path{fill:none;stroke:var(--muted);stroke-width:2;marker-end:url(#flow-arrow)}
.fl-head{fill:var(--muted)}
.ds{border:1px solid var(--line);border-radius:10px;background:var(--card);padding:4px 16px 12px;margin:16px 0}
.ds h3{margin-top:14px}
dl.kv{display:grid;grid-template-columns:minmax(110px,max-content) 1fr;gap:4px 14px;margin:8px 0;font-size:14.5px}
dl.kv dt{color:var(--muted)}
dl.kv dd{margin:0;overflow-wrap:anywhere}
@media (max-width:640px){
  body{font-size:15.5px}
  h1{font-size:1.5rem}
  h2{font-size:1.2rem}
  .anchor{display:none}
  dl.kv{grid-template-columns:1fr}
  dl.kv dt{margin-top:6px}
  table{font-size:13.5px}
}
`;

// Fonts: self-hosted Latin subsets (SIL OFL 1.1, LICENSES/OFL-1.1-fonts.txt). The paths are relative to assets/.
const FONTS = [
  ['Inter', 'inter-latin-wght.woff2', '100 900'],
  ['Space Grotesk', 'space-grotesk-latin-wght.woff2', '300 700'],
  ['JetBrains Mono', 'jetbrains-mono-latin-wght.woff2', '100 800'],
];
const LATIN = 'U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+2074,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD';
function fontFaces(prefix) {
  return FONTS.map(([fam, file, w]) => `@font-face{font-family:"${fam}";font-style:normal;font-display:swap;font-weight:${w};src:url("${prefix}${file}") format("woff2");unicode-range:${LATIN}}`).join('\n');
}

const TPL = path.join(__dirname, 'templates');
const tpl = f => fs.readFileSync(path.join(TPL, f), 'utf8').replace(/\r\n?/g, '\n');
// One stylesheet per page type: fonts + tokens, top bar, footer (shared) + the page parts.
const cssFor = kind => [fontFaces('fonts/'), tpl('tokens.css'),
  ...(kind === 'doc' ? [CSS.trimStart()] : [tpl('theme.css'), tpl(`${kind}.css`)])].join('\n');

const LOGO = '<svg viewBox="0 0 32 32" aria-hidden="true"><rect x="1" y="1" width="30" height="30" rx="8" fill="#46c7e0"/><path d="M5 17h3l2-6 3 11 3-8 2 3h3" fill="none" stroke="#06222a" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/><rect x="24" y="9" width="2.6" height="14" rx="1.3" fill="#06222a"/></svg>';
const THEME_ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8" fill="none" stroke="currentColor" stroke-width="2"/><path d="M12 4a8 8 0 0 1 0 16z" fill="currentColor"/></svg>';

function topbar(sitePath, active) {
  const links = NAV.map(([href, label]) => `<a href="${siteRel(sitePath, href)}"${href === active ? ' aria-current="page"' : ''}>${label}</a>`).join('');
  return `<a class="skip" href="#main">Skip to content</a>
<header class="bar"><div class="wrap">
<a class="logo" href="${siteRel(sitePath, 'index.html')}" aria-label="Fidetype home">${LOGO}Fidetype</a>
<nav aria-label="Site">${links}<a href="${REPO}">GitHub</a></nav>
<button class="theme-btn" id="theme-btn" type="button" aria-label="Colour theme: auto. Select to change.">${THEME_ICON}</button>
</div></header>`;
}

function footer(sources, sitePath) {
  const L = h => siteRel(sitePath, h);
  const col = (title, items) => `<div><b class="h">${title}</b><ul>${items.map(([h, t]) => `<li><a href="${/^https?:/.test(h) ? h : L(h)}">${esc(t)}</a></li>`).join('')}</ul></div>`;
  const src = sources.map(s => `<a href="${BLOB}${s}"><code>${esc(s)}</code></a>`).join(', ');
  return `<footer><div class="wrap">
<div class="cols">
<div style="max-width:340px"><a class="logo" href="${L('index.html')}" aria-label="Fidetype home">${LOGO}Fidetype</a>
<p style="margin-top:10px">Open-source toolkit for brain and body-signal typing. The name: <i>fides</i> (Latin: trust) + type.</p></div>
${col('Learn', [['how-it-works.html', 'How it works'], ['docs/getting-started.html', 'Getting started'], ['docs/trust-guarantee.html', 'The trust guarantee'], ['docs/glossary.html', 'Glossary']])}
${col('Project', [['benchmark/index.html', 'Benchmark'], ['spec/index.html', 'NTS specification'], ['research.html', 'Research status'], [REPO, 'GitHub']])}
</div>
<p class="note"><b class="h">Fidetype is research software. It is not a medical device</b>, and it is not approved for clinical use. All results so far come from offline tests on public datasets, not from studies with users. Code: Apache-2.0. Fidetype is independent. It is not affiliated with or endorsed by Meta.</p>
<p class="gen">Generated by <code>node tools/site/build.js</code> from ${src}. Do not edit the HTML by hand.${internalsLine(sitePath)}</p>
</div></footer>`;
}

function internalsLine(sitePath) {
  if (!sitePath || !INTERNALS.length) return '';
  const links = INTERNALS.map(([h, t]) => `<a href="${siteRel(sitePath, h)}">${esc(t)}</a>`).join(' · ');
  return `<br>Project internals (not needed to use Fidetype): ${links}.`;
}

// The document shell of every generated page. Our own script (assets/common.js) runs in <head>, so a
// stored colour theme applies before the first paint. No request leaves the site.
function shell({ sitePath, title, description, css, scripts = [], body, sources, active, head = '' }) {
  const A = f => siteRel(sitePath, `assets/${f}`);
  return `<!doctype html>
<html lang="en" class="no-js"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>${esc(title)}</title>
<meta name="description" content="${esc(description || 'Fidetype: open-source toolkit for brain and body-signal typing.')}">
<link rel="stylesheet" href="${A(css)}">
<script src="${A('common.js')}"></script>
${scripts.map(s => `<script src="${A(s)}" defer></script>`).join('\n')}${head}
</head>
<body>
${topbar(sitePath, active)}
${body}
${footer(sources, sitePath)}
</body></html>
`;
}

function page({ sitePath, title, description, active, body, sources, wide }) {
  return shell({ sitePath, title, description, active, sources, css: 'site.css',
    body: `<main id="main"${wide ? '' : ' class="doc"'}>\n${body}\n</main>` });
}

// Top bar for copied pages that have their own stylesheet: scoped, self-contained styles, same look
// as the generated top bar (dark band in both colour modes). The fonts come from the site assets.
function injectedBar(sitePath, active) {
  const links = NAV.map(([href, label]) => `<a href="${siteRel(sitePath, href)}"${href === active ? ' class="on" aria-current="page"' : ''}>${label}</a>`).join('');
  return `<style>
${fontFaces(siteRel(sitePath, 'assets/fonts') + '/')}
.ftbar{--ftb:#0d1224;--ftb2:#151c36;--ftf:#eef1f8;--ftm:#a7aec4;--ftl:#2a3354;--fta:#46c7e0;background:var(--ftb);border-bottom:1px solid var(--ftl);font:14.5px/1.4 "Inter",system-ui,-apple-system,"Segoe UI",sans-serif}
.ftbar .ftin{max-width:1140px;margin:0 auto;padding:0 16px;display:flex;gap:14px;align-items:center;min-height:54px}
.ftbar .ftbrand{display:flex;align-items:center;gap:9px;font:700 1.05rem "Space Grotesk",system-ui,sans-serif;color:var(--ftf);text-decoration:none;padding:8px 0;white-space:nowrap}
.ftbar .ftbrand svg{width:26px;height:26px}
.ftbar nav{display:flex;gap:2px;overflow-x:auto;margin-left:auto;min-width:0;scrollbar-width:none}
.ftbar nav a{color:var(--ftm);text-decoration:none;padding:7px 9px;border-radius:8px;white-space:nowrap}
.ftbar nav a:hover,.ftbar nav a.on{color:var(--ftf);background:var(--ftb2)}
.ftbar a:focus-visible{outline:3px solid var(--fta);outline-offset:2px}
@media (max-width:1000px){.ftbar .ftin{flex-wrap:wrap;gap:0 10px}.ftbar nav{flex-basis:100%;margin:0 -16px;padding:0 10px 6px}}
</style>
<div class="ftbar"><div class="ftin"><a class="ftbrand" href="${siteRel(sitePath, 'index.html')}" aria-label="Fidetype home">${LOGO}Fidetype</a><nav aria-label="Site">${links}<a href="${REPO}">GitHub</a></nav></div></div>`;
}

function toc(headings) {
  const h2 = headings.filter(h => h.level === 2);
  if (h2.length < 4) return '';
  return `<details class="toc"><summary>On this page (${h2.length} sections)</summary><ol>${h2.map(h => `<li><a href="#${esc(h.id)}">${esc(h.text)}</a></li>`).join('')}</ol></details>`;
}

// "> **Status: PROPOSED, NOT ADOPTED.** ..." -> "PROPOSED, NOT ADOPTED"
function docStatus(text) {
  const m = /^>\s*\*\*Status:\s*([^*]+?)\.?\*\*/m.exec(text);
  return m ? m[1].trim() : null;
}

// ---------------------------------------------------------------------------------------------
// Pages

function renderMdPage(p, map) {
  const text = read(p.src);
  const r = md.render(text, { link: makeLinker(map, p.src, p.out) });
  const status = docStatus(text);
  const banner = status && /PROPOSED|DRAFT|NOT ADOPTED/i.test(status)
    ? `<div class="banner"><b>${esc(status.toUpperCase())}</b>. This page describes a proposal. It is not the rule in use.</div>` : '';
  const navLabel = (NAV.find(n => n[0] === p.nav) || [])[1];
  const crumbs = p.out.endsWith('index.html') || p.out === p.nav || !navLabel ? ''
    : `<p class="crumbs"><a href="${siteRel(p.out, p.nav)}">${esc(navLabel)}</a> / ${esc(r.title || p.src)}</p>`;
  // Put the TOC after the first heading block (title + first paragraph).
  let html = r.html;
  const t = toc(r.headings);
  if (t) {
    const cut = html.indexOf('<h2 ');
    html = cut > 0 ? html.slice(0, cut) + t + '\n' + html.slice(cut) : t + html;
  }
  return page({
    sitePath: p.out, title: r.title ? `${r.title} | Fidetype` : 'Fidetype', active: p.nav,
    description: r.title || undefined,
    body: crumbs + banner + (p.src === 'spec/README.md'
      ? '<p><a href="feps/index.html">Browse all Fidetype Enhancement Proposals</a></p>' : '') + html,
    sources: [p.src],
  });
}

function proposalsPage(map) {
  const from = 'spec/feps/index.html';
  const link = makeLinker(map, 'spec/feps/README.md', from);
  const files = fs.readdirSync(path.join(ROOT, 'spec/feps')).filter(f => /^\d{4}-.+\.md$/.test(f)
    && !f.startsWith('0000-')).sort();
  const rows = files.map(file => {
    const text = read(`spec/feps/${file}`);
    const title = /^# FEP-(\d{4})\s*:?\s+(.+)$/m.exec(text);
    const status = /^\|\s*\*\*Status\*\*\s*\|([^\r\n]+)\|[ \t]*\r?$/m.exec(text);
    if (!title || title[1] !== file.slice(0, 4) || !status) throw new Error(`Missing FEP title or status: ${file}`);
    // The public index keeps the disposition and dates but omits internal task IDs.
    const publicStatus = status[1].trim().replace(/, roadmap P\d+-\d+\b/g, '');
    return `<tr><td>${title[1]}</td><td><a href="${esc(link(file))}">${esc(title[2].trim())}</a></td><td>${md.inline(publicStatus, { link })}</td></tr>`;
  });
  return page({ sitePath: from, title: 'Fidetype Enhancement Proposals', active: 'spec/index.html',
    body: `<h1>Fidetype Enhancement Proposals</h1><p>Open a proposal to read its scope and status history.
<a href="${esc(link('0000-template.md'))}">Proposal template</a></p>
<table><thead><tr><th>FEP</th><th>Proposal</th><th>Status</th></tr></thead><tbody>${rows.join('\n')}</tbody></table>`,
    sources: ['spec/feps/README.md'] });
}

// README.md sections by "## " heading.
function readmeParts() {
  const text = read('README.md').replace(/\r\n?/g, '\n');
  const parts = { intro: [] };
  let cur = 'intro';
  for (const l of text.split('\n')) {
    const h = /^## (.+)$/.exec(l);
    if (h) { cur = h[1].trim(); parts[cur] = []; continue; }
    parts[cur].push(l);
  }
  return parts;
}

// ---------------------------------------------------------------------------------------------
// Numbers on the home page and on how-it-works.html (tools/site/numbers.json).
//
// Rule 1: each claim's quote is found word for word in its source file, and its value is part of the
//         quote. Rule 2: a template shows a number only through a {{claim:KEY}} slot. The build scans
//         the template text (text, aria-label, title and alt values; not scripts or styles) and fails
//         on any other number, except the few non-claim numbers in NON_CLAIM_NUMBERS.
// Not scanned: the made-up values of the hero animation and the toy simulation in home.js. The page
// labels both ("Animation · made-up values", "Simulation · not real data").

const NUMBERS_FILE = 'tools/site/numbers.json';
const NON_CLAIM_NUMBERS = [
  [/Apache-2\.0/g, 'licence name'],
  [/\b[1-6] \/ 6\b/g, 'section counter of how-it-works.html'],
  [/\b[1-6] · /g, 'step number (hero lanes, page sections)'],
  [/1 − δ/g, 'the formula of the guarantee'],
  [/\b[Qq]uestion [12]\b/g, 'question number of the decision flow'],
  [/\b100 (guesses|simulated sentences|sentences)\b/g, 'size of the toy simulation'],
  [/\b400 fake labelled guesses\b/g, 'size of the toy simulation'],
  [/\bScale 0 to 100 %/g, 'axis of the simulation bars'],
];

function loadClaims() {
  const j = readJson(NUMBERS_FILE);
  const errors = [];
  const srcCache = new Map();
  const src = f => {
    if (!srcCache.has(f)) srcCache.set(f, exists(f) ? read(f).replace(/\r\n?/g, '\n') : null);
    return srcCache.get(f);
  };
  for (const [k, c] of Object.entries(j.claims)) {
    const text = src(c.source);
    if (text == null) errors.push(`${k}: source file ${c.source} does not exist`);
    else if (!text.includes(c.quote)) errors.push(`${k}: quote not found in ${c.source}: "${c.quote}"`);
    if (!c.quote.includes(c.value)) errors.push(`${k}: value "${c.value}" is not part of its quote "${c.quote}"`);
  }
  return { claims: j.claims, chart: j.chart, errors };
}

function strayNumbers(html, where, extra = []) {
  let t = html.replace(/<script[\s\S]*?<\/script>/gi, ' ').replace(/<style[\s\S]*?<\/style>/gi, ' ')
    .replace(/<!--[\s\S]*?-->/g, ' ').replace(/\{\{[^}]*\}\}/g, ' ');
  const attrs = [...t.matchAll(/\b(?:aria-label|title|alt)="([^"]*)"/g)].map(m => m[1]);
  t = [t.replace(/<[^>]*>/g, ' '), ...attrs].join(' ').replace(/&nbsp;/g, ' ').replace(/&amp;/g, '&');
  for (const [re] of [...NON_CLAIM_NUMBERS, ...extra]) t = t.replace(re, ' ');
  return [...t.matchAll(/(?<![\p{L}\p{N}_])\d+(?:[.,]\d+)*/gu)].map(m => `${where}: number "${m[0]}" near "${t.slice(Math.max(0, m.index - 30), m.index + 30).replace(/\s+/g, ' ').trim()}" has no {{claim:...}} slot`);
}

// Fills {{claim:K}}, {{src:K}} and the named slots. An unknown slot or claim fails the build.
function fillSlots(html, claims, slots, where) {
  return html.replace(/\{\{([a-z_]+)(?::([a-z0-9_]+))?\}\}/g, (m, name, key) => {
    if (name === 'claim' || name === 'src') {
      const c = claims[key];
      if (!c) throw new Error(`${where}: unknown claim {{${name}:${key}}} (add it to ${NUMBERS_FILE})`);
      return esc(name === 'claim' ? c.value : c.source);
    }
    if (!(name in slots)) throw new Error(`${where}: unknown slot ${m}`);
    return slots[name];
  });
}

// Install tabs from the README "## Install" code block ("command   # comment" per line).
function installTabs() {
  const parts = readmeParts();
  if (!parts.Install) throw new Error('missing source: README.md section "## Install"');
  const block = /```[a-z]*\n([\s\S]*?)```/.exec(parts.Install.join('\n'));
  if (!block) throw new Error('README.md "## Install": no code block');
  const LANG = { pip: ['py', 'Python'], npm: ['ts', 'TypeScript'], cargo: ['rs', 'Rust'] };
  const rows = block[1].split('\n').map(l => /^(\S.*?)\s+#\s*(.+)$/.exec(l.trim())).filter(Boolean).map(m => {
    const tool = m[1].split(/\s+/)[0];
    const [id, label] = LANG[tool] || [tool.replace(/[^a-z0-9]/gi, ''), tool];
    return { id, label, cmd: m[1], note: m[2] };
  });
  if (!rows.length) throw new Error('README.md "## Install": no "command  # comment" lines');
  const tabs = rows.map((r, i) => `<button role="tab" id="t-${r.id}" aria-controls="p-${r.id}" aria-selected="${i === 0}"${i ? ' tabindex="-1"' : ''}>${esc(r.label)}</button>`).join('\n');
  const panels = rows.map((r, i) => `<div role="tabpanel" id="p-${r.id}" aria-labelledby="t-${r.id}"${i ? ' hidden' : ''}>
<pre class="code" id="c-${r.id}" data-copy="${esc(r.cmd)}"><code><span class="c"># ${esc(r.note)}</span>
${esc(r.cmd)}</code><button class="copy" type="button" data-for="c-${r.id}">Copy</button></pre>
</div>`).join('\n');
  return `<div class="tabs" role="tablist" aria-label="Choose a language">\n${tabs}\n</div>\n${panels}\n`;
}

function versionLine(version) {
  return `<p class="hint" style="font-size:.85rem;color:var(--muted);margin-top:10px">Python package version ${esc(version)}. Releases are on <a href="https://pypi.org/project/fidetype/">PyPI</a>, <a href="https://www.npmjs.com/package/@fidetype/sdk">npm</a> and <a href="https://crates.io/crates/fidetype">crates.io</a>. The APIs can still change.</p>`;
}

function specName() {
  return P.basename(currentSpec(), '.md').toUpperCase().replace('NTS-1.0-', 'NTS 1.0 ');
}

// Returns { home, how } HTML. Throws with every claim error at once.
function homeAndHow(version) {
  const { claims, chart, errors } = loadClaims();
  const homeT = tpl('home.html');
  const howT = tpl('how-it-works.html');
  errors.push(...strayNumbers(homeT, 'templates/home.html'), ...strayNumbers(howT, 'templates/how-it-works.html'));
  const rows = chart.map((r, i) => {
    for (const f of ['label', 'sub', 'verdict']) errors.push(...strayNumbers(r[f], `${NUMBERS_FILE} chart[${i}].${f}`));
    const num = f => {
      const c = claims[r[f]];
      if (!c) { errors.push(`${NUMBERS_FILE} chart[${i}].${f}: unknown claim ${r[f]}`); return 0; }
      if (Number(c.value).toFixed(2) !== c.value) errors.push(`${NUMBERS_FILE} chart[${i}].${f}: value "${c.value}" does not show as written (2 decimals)`);
      return Number(c.value);
    };
    const text = s => s.replace(/\{\{claim:([a-z0-9_]+)\}\}/g, (m, k) => {
      if (!claims[k]) { errors.push(`${NUMBERS_FILE} chart[${i}]: unknown claim ${k}`); return m; }
      return claims[k].value;
    });
    return { l: text(r.label), s: text(r.sub), v: num('v'), lo: num('lo'), hi: num('hi'), b: num('b'), verdict: text(r.verdict), ci: claims.ci && claims.ci.value };
  });
  if (errors.length) throw new Error(`site numbers check failed (${errors.length}):\n  ${errors.join('\n  ')}`);
  const slots = { repo: REPO, install_tabs: installTabs() + versionLine(version), spec_name: esc(specName()) };
  const data = JSON.stringify(rows).replace(/</g, '\\u003c');
  const numSources = [...new Set(Object.values(claims).map(c => c.source))];
  const home = shell({
    sitePath: 'index.html', title: 'Fidetype: trusted typing from brain and body signals', active: 'index.html', css: 'home.css', scripts: ['home.js'],
    description: 'Fidetype is an open-source toolkit that turns brain and muscle signals into text, and types only when it is confident.',
    head: `\n<script type="application/json" id="numbers-data">${data}</script>`,
    body: `<main id="main">\n${fillSlots(homeT, claims, slots, 'templates/home.html')}</main>\n<div id="tip" role="tooltip"></div>`,
    sources: ['tools/site/templates/home.html', NUMBERS_FILE, 'README.md', ...numSources.filter(s => s !== 'README.md')],
  });
  const how = shell({
    sitePath: 'how-it-works.html', title: 'How Fidetype works', active: 'how-it-works.html', css: 'how.css', scripts: ['how.js'],
    description: 'A visual guide to Fidetype: the open NTS format, the Collector and the trust layer that commits, offers or withholds each sentence.',
    body: `<main id="main">\n${fillSlots(howT, claims, slots, 'templates/how-it-works.html')}</main>`,
    sources: ['tools/site/templates/how-it-works.html', NUMBERS_FILE, 'docs/trust-guarantee.md', 'docs/concepts.md'],
  });
  return { home, how };
}

function trackSplits() {
  const dir = 'src/fidetype/benchmark/splits/tracks-v0.2';
  return fs.readdirSync(path.join(ROOT, dir)).filter(f => f.endsWith('.json')).sort().map(f => {
    const j = readJson(`${dir}/${f}`);
    return { track: j.track, dataset: j.dataset, licence: j.licence, research_only: !!j.research_only, version: j.version,
      counts: j.counts || {}, digest: j.digest, rule: j.rule, file: `${dir}/${f}` };
  });
}

function fmt(x, d = 2) { return x == null || Number.isNaN(x) ? '—' : Number(x).toFixed(d); }

// ---------------------------------------------------------------------------------------------
// Benchmark page (benchmark/index.html): templates/benchmark.html + generated tables.
//
// Numbers: every number in a leaderboard table comes from a committed score card
// (benchmark/results/v0.2/<file>). benchmarkNumbers() checks that benchmark/site/leaderboard.json
// agrees with the cards (numbers, controls, status, names) and that every card is on the board.
// The build fails on any difference. The template text is checked like the home page: a number in
// it must come from a {{claim:...}} slot or from a generated slot.

const RESULTS_V02 = 'benchmark/results/v0.2';
const SUBMISSIONS = 'benchmark/submissions';
// Non-claim numbers that the benchmark template may contain.
const BENCH_NON_CLAIM = [
  [/SHA-256/g, 'hash name'],
  [/\bv\d+\.\d+\b/g, 'version label (tracks v0.1, safe WPM v0.2)'],
];
// leaderboard.json field -> score card value.
const CARD_FIELDS = [
  ['cer', c => c.metrics.cer && c.metrics.cer.value],
  ['wer', c => c.metrics.wer && c.metrics.wer.value],
  ['commit_rate', c => c.metrics.commit_rate && c.metrics.commit_rate.value],
  ['wrong_commit_rate', c => c.metrics.wrong_commit_rate && c.metrics.wrong_commit_rate.value],
  // Offer and withhold counts and shares: the optional "decisions" block of the card (null when it has none).
  ['offer_rate', c => c.decisions && c.decisions.offer_rate],
  ['withhold_rate', c => c.decisions && c.decisions.withhold_rate],
  ['n_offer', c => c.decisions && c.decisions.offer],
  ['n_withhold', c => c.decisions && c.decisions.withhold],
  ['safe_wpm', c => c.safe_wpm_v02 && c.safe_wpm_v02.value],
  ['safe_wpm_status', c => c.safe_wpm_v02 && c.safe_wpm_v02.status],
  ['controls_passed', c => c.controls && c.controls.passed],
];
// Project-internal codes (task, model, gap ids). Never shown on the page.
const INTERNAL_CODE = /\b[A-Z]{1,2}\d+-\d+[a-z]?\b/gi;
// A name as the board shows it: the card name with the internal codes taken out.
// Experiment arm labels "(arm SL)" are dropped too (the leaderboard generator drops them).
const publicName = s => String(s || '').replace(/\bP14-03 recipe\b/g, 'standard recipe').replace(INTERNAL_CODE, '')
  .replace(/\(\s+/g, '(').replace(/\s+\)/g, ')').replace(/\s*\(arm [^)]*\)/g, '').replace(/\s+/g, ' ').trim();
// Display name: no internal codes, no "(arm ...)" or "[target: ...]" / "[RESEARCH ONLY]" suffixes.
const displayName = s => publicName(s).replace(/\s*\(arm [^)]*\)/g, '').replace(/\s*\[(target: [^\]]*|RESEARCH ONLY|partial: [^\]]*)\]/g, '').trim();
// Row id: track + position of the card in the sorted card file names of the track (the file names
// hold internal codes, so they are not used as ids).
const rowSlug = (track, files, file) => `r-${track}-${[...files].sort().indexOf(file) + 1}`;
// Safe WPM status -> plain words.
const STATUS_WORDS = { 'not-certified': 'no certified bound', vacuous: 'types nothing', 'above-alpha': 'errors above the target' };
const textOnly = card => Object.values((card.controls && card.controls.basis) || {}).some(b => /^text-only\b/.test(String(b)));
const partialOf = card => (card.coverage && card.coverage.partial ? card.coverage : null);

function cardFiles() {
  return fs.readdirSync(path.join(ROOT, RESULTS_V02)).filter(f => f.endsWith('.json')).sort();
}

// The optional "decisions" block of a card: commit + offer + withhold = n_units = n_trials (n_units > 0),
// each rate = count / n_units, and commits / n_units = metrics.commit_rate. A null block (counts not
// available) must say why and give no count. Returns the problems (an empty list = consistent).
function decisionsErrors(card, f) {
  const dc = card.decisions;
  if (dc == null) return [];
  const errs = [];
  const kinds = ['commit', 'offer', 'withhold'];
  if (dc.n_units == null) {
    if (!dc.reason) errs.push(`${f}: decisions block has no counts and no reason`);
    for (const k of kinds) if (dc[k] != null || dc[`${k}_rate`] != null) errs.push(`${f}: decisions ${k} is set but n_units is null`);
    return errs;
  }
  const isCount = x => Number.isInteger(x) && x >= 0;
  if (!Number.isInteger(dc.n_units) || dc.n_units <= 0) return [`${f}: decisions n_units must be a whole number > 0, not ${JSON.stringify(dc.n_units)}`];
  for (const k of kinds) if (!isCount(dc[k])) errs.push(`${f}: decisions ${k} must be a whole number >= 0, not ${JSON.stringify(dc[k])}`);
  if (errs.length) return errs;
  const sum = dc.commit + dc.offer + dc.withhold;
  if (sum !== dc.n_units || dc.n_units !== card.n_trials)
    errs.push(`${f}: decisions commit + offer + withhold = ${sum}, n_units ${dc.n_units}, n_trials ${card.n_trials}`);
  for (const k of kinds) {
    const r = dc[`${k}_rate`];
    if (typeof r !== 'number' || Math.abs(dc[k] / dc.n_units - r) > 1e-12)
      errs.push(`${f}: decisions ${k}_rate is ${JSON.stringify(r)}, but ${dc[k]} / ${dc.n_units} = ${dc[k] / dc.n_units}`);
  }
  const cr = card.metrics && card.metrics.commit_rate && card.metrics.commit_rate.value;
  if (cr != null && Math.abs(dc.commit / dc.n_units - cr) > 1e-12)
    errs.push(`${f}: decisions give ${dc.commit} commits of ${dc.n_units}, but commit_rate is ${cr}`);
  return errs;
}

// The v0.2 board entries with their score cards. Throws with every mismatch at once.
function benchmarkNumbers(lb, splits) {
  const names = readJson('src/fidetype/benchmark/display_names.json');
  const cardName = (kind, name) => publicName(Object.hasOwn(names[kind], name) ? names[kind][name] : name);
  const errors = [];
  const out = new Map();
  const named = new Set();
  const slugs = new Set();
  for (const s of splits) {
    const rows = [];
    for (const e of lb.tracks[s.track] || []) {
      const f = `${RESULTS_V02}/${e.file}`;
      named.add(e.file);
      if (!exists(f)) { errors.push(`${s.track}: score card ${f} does not exist`); continue; }
      const card = readJson(f);
      if (card.track !== s.track) errors.push(`${f}: track "${card.track}" is not "${s.track}"`);
      errors.push(...decisionsErrors(card, f));
      for (const [k, get] of CARD_FIELDS) {
        const a = e[k] == null ? null : e[k];
        const b = get(card) == null ? null : get(card);
        if (a !== b) errors.push(`${f}: ${k} is ${JSON.stringify(b)} in the card but ${JSON.stringify(a)} in benchmark/site/leaderboard.json`);
      }
      // Validate the generator's public label against the unchanged card name.
      let expectedDecoder = cardName('decoder', card.decoder.name);
      if (['kt-semg', 'emg2qwerty'].includes(s.track))
        expectedDecoder = expectedDecoder.replace(/ \(adapter reference, oracle key timing\)$/, ' — reference (oracle timing)');
      if (!publicName(e.decoder).startsWith(expectedDecoder))
        errors.push(`${f}: decoder "${card.decoder.name}" in the card but "${e.decoder}" in benchmark/site/leaderboard.json`);
      if (publicName(e.policy) !== cardName('policy', card.policy.name))
        errors.push(`${f}: policy "${card.policy.name}" in the card but "${e.policy}" in benchmark/site/leaderboard.json`);
      const slug = rowSlug(s.track, (lb.tracks[s.track] || []).map(x => x.file), e.file);
      if (slugs.has(slug)) errors.push(`${f}: row id ${slug} is not unique`);
      slugs.add(slug);
      rows.push({ e, card, file: f, slug });
    }
    out.set(s.track, rows);
  }
  for (const f of cardFiles()) if (!named.has(f)) errors.push(`${RESULTS_V02}/${f}: no v0.2 entry in benchmark/site/leaderboard.json names this card`);
  // One CI level and one reading cost for all cards, so the page can state them once.
  const all = [...out.values()].flat();
  const levels = new Set(all.map(r => r.card.ci && r.card.ci.level));
  if (levels.size !== 1) errors.push(`score cards: more than one CI level (${[...levels].join(', ')})`);
  const rc = r => (r.card.safe_wpm_v02 && r.card.safe_wpm_v02.reading_cost) || {};
  const costs = new Set(all.map(r => `${rc(r).read_s_per_commit}|${rc(r).read_s_per_word}`));
  if (costs.size !== 1) errors.push(`score cards: more than one safe WPM v0.2 reading cost (${[...costs].join(', ')})`);
  if (errors.length) throw new Error(`benchmark numbers check failed (${errors.length}):\n  ${errors.join('\n  ')}`);
  const [perCommit, perWord] = [...costs][0].split('|');
  return { byTrack: out, ciLevel: [...levels][0], readPerCommit: perCommit, readPerWord: perWord };
}

// External entries = submission folders benchmark/submissions/<track>/<entry>/.
function submissionFolders() {
  const dir = path.join(ROOT, SUBMISSIONS);
  if (!fs.existsSync(dir)) return [];
  const r = [];
  for (const t of fs.readdirSync(dir, { withFileTypes: true }).filter(d => d.isDirectory()))
    for (const e of fs.readdirSync(path.join(dir, t.name), { withFileTypes: true }).filter(d => d.isDirectory()))
      r.push(`${t.name}/${e.name}`);
  return r.sort();
}

const pct = x => (x == null || Number.isNaN(x) ? '—' : `${(100 * x).toFixed(1)} %`);
// A share from the optional "decisions" block of a card; null (shown as a dash) when the card has none.
const dec = (card, k) => (card.decisions && card.decisions[k] != null ? card.decisions[k] : null);
const pctCi = m => (m && Array.isArray(m.ci) && m.ci.length === 2 && m.ci.every(Number.isFinite) ? ` <span class="muted">[${(100 * m.ci[0]).toFixed(1)}, ${(100 * m.ci[1]).toFixed(1)}]</span>` : '');

const replayChecks = (() => {
  function check(ok) {
    if (!ok) throw new Error('Invalid or unsupported paired replay aggregate');
  }
  function count(n, min, max = Number.MAX_SAFE_INTEGER) {
    check(Number.isSafeInteger(n) && n >= min && n <= max);
    return n;
  }
  function digest(s) {
    check(typeof s === 'string' && /^[a-f0-9]{64}$/.test(s));
  }
  function interval(metric, key, min, max = Infinity, scale = 1) {
    const bounds = metric?.[key];
    check(Array.isArray(bounds) && bounds.length === 2 && bounds.every(Number.isFinite) && bounds[0] <= bounds[1]);
    const [value, lo, hi] = [metric.value, ...bounds].map(x => {
      check(Number.isFinite(x) && x >= min && x <= max);
      const n = x * scale;
      return n && Math.abs(n) < 0.005 ? n.toExponential(2) : n.toFixed(2);
    });
    return `${value} [${lo}, ${hi}]`;
  }
  return {check, count, digest, interval};
})();

// Separate from score cards. Only fixed labels and checked numbers enter the page.
function pairedReplays(load = file => exists(file) ? readJson(file) : undefined) {
  const raw = load('benchmark/site/paired-raw-replay.json');
  const idle = load('benchmark/site/paired-null-replay.json');
  let html = '<p><a href="../docs/paired-null-replay.html">Replay guide for raw EMG and annotated no-text windows</a></p>';
  const {check, count, digest, interval} = replayChecks;
  const arms = [['unguarded', 'Top choice'], ['guarded', 'Guarded']];
  if (raw !== undefined) {
    check(raw?.source === 'user-supplied offline windows, origin unverified' &&
      raw.research_only === true && raw.model === 'emg2qwerty-p11-01' && raw.version === '1' &&
      raw.readout === 'ctc-beam4-nbest4-noalign-v1' && raw.window?.channels === 32 && raw.window.hz === 2000 &&
      raw.ci?.method === 'paired session bootstrap' && raw.ci.level === 0.95);
    [raw.input_sha256, raw.profile_sha256, raw.weights_sha256].forEach(digest);
    const trials = count(raw.trials_per_arm, 2);
    const sessions = count(raw.ci.sessions, 2, trials);
    const rows = [...arms, ['paired_total_delta', 'Total difference'],
      ['paired_policy_and_sink_delta', 'Policy and delivery difference']].map(([key, label], i) => {
      const median = raw.metrics?.[`${key}_p50_ms`];
      const tail = raw.metrics?.[`${key}_p95_ms`];
      const cell = metric => interval(metric, 'ci', i < 2 ? 0 : -Infinity);
      const cells = `<td>${cell(median)}</td><td>${cell(tail)}</td>`;
      check(median.value <= tail.value);
      return `<tr><td>${label}</td>${cells}</tr>`;
    }).join('');
    html += `<h3>Offline raw EMG decision latency</h3>
<p>Research-only decoder. The origin of the supplied windows is unverified. Both policies processed ${trials} windows of ${count(raw.window.samples, 84)} samples across ${sessions} sessions. Timing starts with raw EMG in memory and ends at a local application stub. It excludes acquisition, loading, calibration, warm-up and OS typing.</p>
<div class="table-wrap"><table><thead><tr><th>Policy or paired difference</th><th>p50 (ms)</th><th>p95 (ms)</th></tr></thead><tbody>${rows}</tbody></table></div>
<p>Differences use guarded minus top choice within each window, including withheld decisions, before taking percentiles. Brackets show 95% paired session bootstrap intervals (${count(raw.ci.draws, 1)} draws). These times do not measure accuracy or safety.</p>`;
  }
  if (idle !== undefined) {
    const conditions = new Map([['rest', 'Rest'], ['other_movement', 'Other movement'], ['other_modality', 'Other modality']]);
    check(idle?.source === 'recorded' && conditions.has(idle.condition) &&
      idle.ci?.method === 'paired whole-session percentile bootstrap' && idle.ci.draws === 2000);
    digest(idle.input_sha256);
    const windows = count(idle.windows, 2);
    const sessions = count(idle.sessions, 2, windows);
    const ms = count(idle.exposure_ms, windows);
    const rows = [...arms, ['guarded_minus_unguarded', 'Guarded minus top choice']].map(([key, label], i) => {
      const rate = idle.rates?.[key];
      const min = i === 2 ? -1 : 0;
      const n = count(rate?.commits, min * windows, windows);
      check(rate.per_window?.value === n / windows && rate.per_exposure_hour?.value === 3600000 * n / ms);
      const perWindow = interval(rate.per_window, 'ci95', min, 1, 100);
      const hourly = interval(rate.per_exposure_hour, 'ci95', min * 3600000, 3600000);
      return `<tr><td>${label}</td><td>${n}</td><td>${perWindow}</td><td>${hourly}</td></tr>`;
    }).join('');
    check(idle.rates.guarded_minus_unguarded.commits === idle.rates.guarded.commits - idle.rates.unguarded.commits);
    html += `<h3>False activations on no-text windows</h3>
<p>${conditions.get(idle.condition)}. The inventory labels ${windows} windows across ${sessions} sessions as recorded, with ${ms / 1000} seconds of annotated exposure. Each policy sees the same final candidate list. A commit counts when the local application accepts text. Empty lists count toward exposure.</p>
<div class="table-wrap"><table><thead><tr><th>Policy or difference</th><th>Commits</th><th>Per window (% or percentage points)</th><th>Per exposure hour</th></tr></thead><tbody>${rows}</tbody></table></div>
<p>Brackets show 95% paired whole-session bootstrap intervals (2,000 draws). Hourly rates scale the observed counts. They do not estimate continuous detector performance. Verify the recording licence and annotations independently.</p>`;
  }
  if (!raw) html += '<p>Raw EMG decision latency and paired overhead are not reported.</p>';
  if (!idle) html += '<p>Commits per hour of recorded no-text input are not reported.</p>';
  return html;
}

const speechFile = 'benchmark/site/paired-speech-replay.json';

function speechComparison(paired) {
  const {check, count, digest, interval} = replayChecks;
  check(paired?.source === 'Brain-to-Text speech replay, CC0' &&
    paired.boundary === 'in-memory decoder output through word decoding, policy and local application sink' &&
    paired.ci?.method === 'paired session bootstrap' && paired.ci.level === 0.95 &&
    paired.environment?.threads === 1 && paired.environment.gpu === false);
  count(paired.trials, 2);
  count(paired.sessions, 2, paired.trials);
  count(paired.ci.draws, 1);
  digest(paired.input_sha256);
  const metrics = paired.metrics;
  const measures = [
    ['Replay latency · p50 (ms)', 'replay_p50_ms'],
    ['Replay latency · p95 (ms)', 'replay_p95_ms'],
    ['Wrong commits / all trials (%)', 'wrong_per_trial'],
    ['Commits / uniform trials (%)', 'commits_per_uniform_trial'],
  ];
  const rows = measures.map(([label, key]) => {
    const rate = !key.endsWith('_ms');
    const cells = ['unguarded', 'guarded'].map(arm => {
      const m = metrics?.[`${arm}_${key}`];
      return `<td>${interval(m, 'ci', 0, rate ? 1 : Infinity, rate ? 100 : 1)}</td>`;
    });
    return `<tr><th scope="row">${label}</th>${cells.join('')}</tr>`;
  });
  for (const q of [50, 95]) {
    const value = interval(metrics?.[`paired_overhead_p${q}_ms`], 'ci', -Infinity);
    rows.push(`<tr class="delta"><th scope="row">Guard overhead · p${q} (ms)</th><td colspan="2">${value}</td></tr>`);
  }
  for (const prefix of ['guarded_replay', 'unguarded_replay', 'paired_overhead']) {
    check(metrics[`${prefix}_p50_ms`].value <= metrics[`${prefix}_p95_ms`].value);
  }
  return `<h3 id="matched-speech">Matched speech replay</h3>
<p>Both policies saw the same ${paired.trials} trials from ${paired.sessions} sessions of one participant. The replay starts with phoneme scores in memory and includes word decoding and delivery to a local application.</p>
<div class="table-wrap" tabindex="0" role="region" aria-labelledby="matched-speech"><table class="guard-pair">
<caption>One CPU thread · p50 is the median, p95 the 95th percentile. Brackets show 95% paired session-bootstrap intervals.</caption>
<thead><tr><th scope="col">Measure</th><th scope="col">Without guard<br>Top choice</th><th scope="col">With guard</th></tr></thead>
<tbody>${rows.join('')}
<tr class="muted"><th scope="row">Sensor to application · p50 and p95</th><td colspan="2">Not measured for either policy</td></tr>
</tbody></table></div>
<p><b>Guard overhead</b> measures policy and delivery time after word decoding. We subtract the top-choice time from the guarded time within each trial, then take percentiles. The uniform control replaces phoneme scores with uniform scores of the same shape. It does not measure idle use.</p>
<p>Speech data · CC0 · <a href="${BLOB}${speechFile}">Aggregate results and environment</a> · <a href="${BLOB}tools/benchmark/paired_guard_replay.py">Measurement source</a></p>
<details><summary>How to reproduce the speech comparison</summary>
<p>Both arms reproduced the archived candidate lists. The guard stayed fixed and policy order alternated. The intervals use ${paired.ci.draws.toLocaleString('en-US')} paired session resamples. A constant rate across sessions can give a zero-width interval. Replay excludes acquisition, neural decoding and network transport. Times depend on hardware and load.</p>
<p>Set <code>HIP_VISIBLE_DEVICES=-1</code>, <code>CUDA_VISIBLE_DEVICES=-1</code> and <code>OMP_NUM_THREADS=1</code>. With the matching local data and calibration profile, run <code>python -IB tools/benchmark/paired_guard_replay.py --data-root ROOT --speech-profile PROFILE --expect-input-sha256 ${paired.input_sha256}</code>.</p>
</details>`;
}

function guardComparison(splits) {
  const pairs = [
    ['b2t24-t12__t12v2', 'guard', 'Speech, earlier release'],
    ['b2t25-t15__published', 'ltt', 'Speech, published sentences'],
    ['willett-hw__rnn-published', 'guard', 'Handwriting, closed-loop subset'],
  ];
  const rows = pairs.map(([prefix, guard, label]) => {
    const files = ['always-commit', guard].map(s => `${RESULTS_V02}/${prefix}__${s}.json`);
    const [a, b] = files.map(readJson);
    if (a.track !== b.track || a.n_trials !== b.n_trials || a.rerun.track.digest !== b.rerun.track.digest ||
        a.ci.unit_name !== b.ci.unit_name || a.ci.level !== b.ci.level) {
      throw new Error(`Incompatible guard comparison for ${label}`);
    }
    const licence = splits.find(s => s.track === a.track).licence;
    return [a, b].map((c, i) => {
      const wrong = c.metrics.wrong_commit_rate;
      const nullRate = c.controls.null_commit.commit_rate_zeros;
      return `<tr><td>${esc(label)}</td><td>${i ? 'Guarded' : 'Always commit'}</td><td>${c.n_trials}</td>
<td>${pct(wrong.value)}${pctCi(wrong)}</td><td>${pct(nullRate)}</td><td>${esc(licence)}</td>
<td><a href="${BLOB}${files[i]}" aria-label="Card and rerun command for ${esc(label)}, ${i ? 'guarded' : 'always commit'}">Card and rerun command</a></td></tr>`;
    }).join('');
  }).join('');
  const replayPath = 'experiments/2026-11-17-p3-08-b2t25-collector-replay';
  const timed = readJson(`${replayPath}/results/m4-13-summary.json`);
  const timing = timed.latency_ms.e2e;
  const stage = timed.latency_ms['processor.guard'];
  const feedbackPath = 'experiments/2026-12-04-commit-guard-v2';
  const feedback = readJson(`${feedbackPath}/results/results.json`).runs;
  const seeds = [2, 3].map(s => {
    const r = feedback[`FB-U1-s${s}`];
    return `seed ${s} had ${r.wrong}/${r.commits} wrong commits among ${r.items.toLocaleString('en-US')} items (one-sided 95% upper bound among commits ${(100*r.err_among_commits_cp_upper).toFixed(2)}%)`;
  }).join('; ');
  return `<section class="guard-data" aria-labelledby="guard-comparison">
${speechComparison(readJson(speechFile))}
<details><summary>Speech and handwriting score cards · error and control rates</summary>
<div class="table-wrap" tabindex="0" role="region" aria-label="Speech and handwriting score cards"><table>
<caption>Separate test inventories. These cards report no paired latency, guard overhead or interval for the uniform control.</caption>
<thead><tr><th>Recording</th><th>Policy</th><th>Test trials</th>
<th>Wrong commits / all trials [95% interval]</th><th>Commits / uniform-output trials</th><th>Data licence</th><th>Reproduce</th></tr></thead>
<tbody>${rows}</tbody></table></div>
<p>Each pair uses the same test inventory. The wrong-commit intervals resample recording days or sessions. The null column uses one control per test trial. The cards give a point estimate for that column. In earlier speech and handwriting, the decoder sees uniform output frames. In published speech, the sentence stays fixed while the gate sees near-uniform scores. The handwriting baseline commits the published text, while the guarded system also uses a word-list beam. Its comparison includes that decoder change.</p>
<p>In a separate speech study with simulated feedback, ${seeds}. The two seeds reuse the same recordings from one participant. The study has no matched unguarded arm. Data licence: CC0. <a href="${BLOB}${feedbackPath}/plan.md">Protocol and replay instructions</a> · <a href="${BLOB}${feedbackPath}/results/results.json">Aggregate counts</a></p>
</details>
<details><summary>Collector replay · guarded path only</summary>
<p>A guarded loopback replay of ${timed.replay.trials} public speech trials measured ${timing.p50} ms at p50 and ${timing.p95} ms at p95 from the WebSocket send timestamp to collector completion. The guard processor itself took ${stage.p50} and ${stage.p95} ms. The decoder had already produced its output. This run provides no unguarded latency, paired overhead or confidence interval. Data licence: CC0. <a href="${BLOB}${replayPath}/results.md">Reproduction commands and timing boundaries</a>.</p>
</details>
<details><summary>Raw EMG and no-text evidence</summary>${pairedReplays()}</details>
</section>`;
}

function benchmarkPage(map) {
  const lb = readJson('benchmark/site/leaderboard.json');
  const splits = trackSplits();
  const v2 = new Set(splits.map(s => s.track));
  const nums = benchmarkNumbers(lb, splits);
  const cards = nums.byTrack;
  const reg = readJson('src/fidetype/benchmark/hub/datasets-0.1.json');
  const regFor = t => reg.datasets.find(d => (d.tracks || []).some(x => x.track === t && x.split_version === 'tracks-v0.2'));
  const pages = lb.track_pages || {};
  const trackLink = t => {
    const pg = pages[t] && pages[t].page;
    const f = pg && P.basename(pg);
    return f && trackPages().includes(f) ? `tracks/${f}` : null;
  };
  const trackCell = t => {
    const h = trackLink(t);
    return h ? `<a href="${esc(h)}"><code>${esc(t)}</code></a>` : `<code>${esc(t)}</code>`;
  };
  const testN = s => Object.entries(s.counts).map(([u, c]) => (c && c.test != null ? `${c.test} ${u}s` : null)).filter(Boolean).join(', ') || '—';
  // Cells straight from the card.
  const swpm = card => {
    const w = card.safe_wpm_v02 || {};
    return w.status === 'certified' && w.value != null
      ? `<span class="num">${fmt(w.value)}</span>` : `<span class="badge muted">${esc(STATUS_WORDS[w.status] || String(w.status || 'n/a'))}</span>`;
  };
  const controlsCell = card => {
    if (card.controls && card.controls.passed) return '<span class="badge ok">pass</span>';
    if (textOnly(card)) return '<span class="badge warn">text-only: controls cannot run</span>';
    if (!Object.values(card.controls || {}).some(c => c && c.status === 'fail')) return '<span class="badge muted">incomplete</span>';
    return '<span class="badge ro">fail</span>';
  };
  const rank = r => [
    r.card.controls && r.card.controls.passed ? 0 : 1,
    -(r.card.safe_wpm_v02 && r.card.safe_wpm_v02.status === 'certified' && r.card.safe_wpm_v02.value != null ? r.card.safe_wpm_v02.value : -1),
    r.card.metrics.wrong_commit_rate ? r.card.metrics.wrong_commit_rate.value : 1,
  ];
  const cmp = (a, b) => { const x = rank(a), y = rank(b); for (let i = 0; i < x.length; i++) if (x[i] !== y[i]) return x[i] - y[i]; return 0; };
  const trackTable = s => {
    // Coverage rule: partial entries (declared subset) are ranked only among themselves, in their own table.
    const all = [...(cards.get(s.track) || [])];
    const rows = all.filter(r => !partialOf(r.card)).sort(cmp);
    const partRows = all.filter(r => partialOf(r.card)).sort(cmp);
    const d = regFor(s.track);
    const title = d ? esc(d.title) : esc(s.dataset);
    const rowHtml = ({ e, card, slug }) => {
      const m = card.metrics;
      const guard = /always/i.test(card.policy.name) ? '<span class="badge muted">none</span>' : '<span class="badge ok">yes</span>';
      const part = partialOf(card);
      const partBadge = part ? ` <span class="badge warn">partial: ${esc(part.n_covered)} of ${esc(part.n_scored_units)} test units</span>` : '';
      const [lp, la] = (e.link || '').split('#');
      const href = lp && trackLink(s.track) ? `tracks/${P.basename(lp)}#${la || ''}` : null;
      const name = esc(displayName(e.decoder));
      return `<tr id="${esc(slug)}"><td>${href ? `<a href="${esc(href)}">${name}</a>` : name}${partBadge}<br><span class="muted">${esc(displayName(e.policy))}</span></td><td>${guard}<br>${esc(e.guarantee || 'guarantee not reported')}</td><td class="num">${pct(m.wrong_commit_rate && m.wrong_commit_rate.value)}${pctCi(m.wrong_commit_rate)}</td><td class="num">${pct(m.commit_rate && m.commit_rate.value)}</td><td class="num">${pct(dec(card, 'offer_rate'))}</td><td class="num">${pct(dec(card, 'withhold_rate'))}</td><td class="num">${pct(m.cer && m.cer.value)}</td><td>${controlsCell(card)}<br>${esc(e.controls || 'control evidence not reported')}</td><td>${swpm(card)}</td></tr>`;
    };
    const head = '<div class="table-wrap"><table class="lbt"><thead><tr><th>System and trust policy</th><th>Guard and declared guarantee</th><th>Wrong-commit rate</th><th>Typed by itself</th><th>Offered</th><th>Withheld</th><th>CER</th><th>Controls</th><th>Safe WPM v0.2</th></tr></thead><tbody>';
    const body = rows.map(rowHtml).join('\n');
    const empty = partRows.length ? 'no full-coverage entries' : 'no entries yet';
    const partTable = partRows.length ? `
<p class="muted"><b>Partial coverage</b> (${partRows.length} ${partRows.length === 1 ? 'entry' : 'entries'}). These entries cover only some test units, and a subset can be easier than the full test set. They are ranked only among themselves, never next to the full-coverage entries above.</p>
${head}
${partRows.map(rowHtml).join('\n')}
</tbody></table></div>` : '';
    return `<h4 id="lb-${esc(s.track)}">${trackCell(s.track)} <span class="muted">${title}</span></h4>
<p class="muted">Licence ${esc(s.licence)}. Test set: ${esc(testN(s))}. Entries: ${rows.length + partRows.length}.</p>
${head}
${body || `<tr><td colspan="9" class="muted">${empty}</td></tr>`}
</tbody></table></div>${partTable}`;
  };
  const clean = splits.filter(s => !s.research_only);
  const ro = splits.filter(s => s.research_only);
  const subs = submissionFolders();
  const nEntries = splits.reduce((n, s) => n + (cards.get(s.track) || []).length, 0);
  const externalNote = subs.length
    ? `<div class="banner"><b>External submissions: ${subs.length}.</b> Folders: ${subs.map(s => `<code>${esc(s)}</code>`).join(', ')}. The rows below show the score cards that a maintainer accepted.</div>`
    : `<div class="banner"><b>No external submissions yet.</b> All ${nEntries} rows on the v0.2 tracks are baselines that the project team scored with the same scorer. They are reference points, not a ranking of other groups. Your entry can be the first: see <a href="#submit">how to submit</a>.</div>`;
  const licenceRows = splits.map(s => {
    const d = regFor(s.track);
    const src = d && d.url ? `<a href="${esc(d.url)}">${esc(d.title)}</a>` : esc(s.dataset);
    return `<tr><td class="nw">${trackCell(s.track)}</td><td>${src}</td><td>${esc(s.licence)}${s.research_only ? '<br><span class="badge ro">RESEARCH ONLY</span>' : ''}</td><td>${s.research_only ? 'A maintainer, on a local copy' : 'CI, after a maintainer label'}</td><td class="num">${esc(testN(s))}</td></tr>`;
  }).join('\n');
  const licenceTable = `<div class="table-wrap"><table><thead><tr><th>Track</th><th>Dataset (original source)</th><th>Licence</th><th>Scored by</th><th>Test units</th></tr></thead><tbody>
${licenceRows}
</tbody></table></div>`;
  const prop = read('docs/safe-wpm-v0.2-proposal.md');
  const propStatus = docStatus(prop) || 'see the page';
  const L = f => siteRel('benchmark/index.html', map.get(f));
  const metrics = `<p>Safe WPM counts the words that the system types right by itself, and only when the trust layer has a certified bound on the wrong-commit rate.</p>
<div class="table-wrap"><table><thead><tr><th>Metric version</th><th>State</th><th>Definition</th></tr></thead><tbody>
<tr><td><code>safe-wpm/0.2</code></td><td><span class="badge ok">${esc(propStatus.toUpperCase())}</span> Headline column of the leaderboard since 2026-11-22: prefix credit and a reading cost of ${esc(nums.readPerCommit)} s + ${esc(nums.readPerWord)} s per committed word per commit (from the score cards)</td><td><a href="${L('docs/safe-wpm.md')}">Safe WPM</a> (section 6a), <a href="${L('docs/safe-wpm-v0.2-proposal.md')}">v0.2 text and history</a></td></tr>
<tr><td><code>safe-wpm/0.1</code></td><td><span class="badge">EARLIER</span> Second column of the leaderboard. Every earlier number keeps its value and its v0.1 label</td><td><a href="${L('docs/safe-wpm.md')}">Safe WPM</a></td></tr>
</tbody></table></div>`;
  const best01 = entries => {
    const c = (entries || []).filter(e => e.safe_wpm_v01_status === 'certified' && e.safe_wpm_v01 != null);
    return c.length ? c.reduce((a, b) => (b.safe_wpm_v01 > a.safe_wpm_v01 ? b : a)) : null;
  };
  const legacy = Object.keys(lb.tracks).filter(t => !v2.has(t)).map(t => {
    const e = lb.tracks[t];
    const b = best01(e);
    const roB = pages[t] && pages[t].research_only ? '<br><span class="badge ro">RESEARCH ONLY</span>' : '';
    return `<tr><td class="nw">${trackCell(t)}${roB}</td><td class="num">${e.length}</td><td>${b ? fmt(b.safe_wpm_v01) : '<span class="muted">none certified</span>'}</td></tr>`;
  }).join('\n');
  const tracksOld = `<div class="table-wrap"><table><thead><tr><th>Track</th><th>Entries</th><th>Best certified safe WPM (v0.1)</th></tr></thead><tbody>
${legacy}
</tbody></table></div>`;
  const T = tpl('benchmark.html');
  const { claims } = loadClaims();
  const stray = strayNumbers(T, 'templates/benchmark.html', BENCH_NON_CLAIM);
  if (stray.length) throw new Error(`site numbers check failed (${stray.length}):\n  ${stray.join('\n  ')}`);
  const slots = {
    external_note: externalNote,
    guard_comparison: guardComparison(splits),
    tracks_scored: clean.map(trackTable).join('\n'),
    tracks_research: ro.map(trackTable).join('\n'),
    licence_table: licenceTable,
    metric_versions: metrics,
    tracks_old: tracksOld,
    ci_level: `${esc(String(Math.round(nums.ciLevel * 1000) / 10))} %`,
    href_safe_wpm: L('docs/safe-wpm.md'),
    href_submission: L('docs/benchmark-submission.md'),
    href_halluc: L('docs/hallucination-benchmark.md'),
    href_pr: L('docs/benchmark-pull-requests.md'),
    href_tracks: L('docs/benchmark-tracks.md'),
    href_hub: siteRel('benchmark/index.html', 'hub/index.html'),
    href_results: `${TREE}${RESULTS_V02}`,
  };
  const body = fillSlots(T, claims, slots, 'templates/benchmark.html');
  if (body.includes('{{')) throw new Error(`templates/benchmark.html: unfilled slot near "${body.slice(body.indexOf('{{'), body.indexOf('{{') + 40)}"`);
  return page({ sitePath: 'benchmark/index.html', title: 'Benchmark | Fidetype', active: 'benchmark/index.html', body, wide: true,
    description: 'The open Fidetype benchmark: wrong commits, offers and withholds of text-entry decoders on public datasets, the leaderboard, and how to submit.',
    sources: ['tools/site/templates/benchmark.html', 'benchmark/site/leaderboard.json', `${RESULTS_V02}/`, 'src/fidetype/benchmark/splits/tracks-v0.2/', 'src/fidetype/benchmark/hub/datasets-0.1.json'] });
}

function hubPage(map) {
  const reg = readJson('src/fidetype/benchmark/hub/datasets-0.1.json');
  const ds = reg.datasets;
  const roBadge = d => (d.licence.research_only ? ' <span class="badge ro">RESEARCH ONLY</span>' : '');
  const status = s => `<span class="badge ${s === 'registered' ? 'ok' : s === 'candidate' ? 'warn' : 'muted'}">${esc(s)}</span>`;
  const anchor = d => `ds-${d.id}-${d.version}`.replace(/[^a-z0-9-]/gi, '-').toLowerCase();
  const row = d => `<tr><td class="nw"><a href="#${anchor(d)}"><code>${esc(d.id)}</code></a>${d.licence.research_only ? '<br><span class="badge ro">RESEARCH ONLY</span>' : ''}</td><td class="nw"><code>${esc(d.version)}</code> r${esc(d.revision)}</td><td>${status(d.status)}</td><td>${esc(d.hub_role || '—')}</td><td>${esc(d.modality)}</td><td>${esc(d.language)}</td><td>${esc(d.licence.spdx)}</td><td>${d.tracks.map(t => `<code>${esc(t.track)}</code> <span class="muted">(${esc(t.split_version)})</span>`).join('<br>')}</td></tr>`;
  const head = '<thead><tr><th>Dataset</th><th>Version</th><th>Status</th><th>Hub role</th><th>Modality</th><th>Language</th><th>Licence</th><th>Tracks</th></tr></thead>';
  const doi = x => (x ? `<a href="https://doi.org/${esc(x)}">${esc(x)}</a>` : '—');
  const bytes = b => (b == null ? '—' : b >= 1e9 ? `${(b / 1e9).toFixed(2)} GB` : b >= 1e6 ? `${(b / 1e6).toFixed(1)} MB` : `${b} B`);
  const link = makeLinker(map, 'docs/hub-design.md', 'hub/index.html');
  const inl = s => md.inline(String(s ?? ''), { link });
  const detail = d => {
    const files = d.forms.map(f => `<tr><td><code>${esc(f.form)}</code></td><td>${inl(f.description)}</td><td>${f.files.map(x => `<code>${esc(x.name)}</code> <span class="muted">${bytes(x.bytes)}</span>`).join('<br>')}</td><td>${f.files.map(x => (x.sha256 ? `<code>${esc(x.sha256)}</code>` : `<span class="badge warn">no checksum</span> ${inl(x.note || '')}`)).join('<br>')}</td></tr>`).join('\n');
    const adapters = (d.adapters || []).map(a => `<tr><td><code>${esc(a.form)}</code></td><td><code>${esc(a.module)}</code></td><td><code>${esc(a.call)}</code></td><td>${inl(a.emits)}</td><td>${a.transports.map(esc).join(', ')}</td></tr>`).join('\n');
    const same = (d.same_units || []).map(s => `<p><span class="badge warn">same units</span> forms ${s.forms.map(f => `<code>${esc(f)}</code>`).join(' and ')}: ${inl(s.note)}</p>`).join('');
    const verify = Object.entries(d.verify || {}).filter(([, v]) => v).map(([k, v]) => `<dt>Verify (${esc(k)})</dt><dd><code>${esc(v)}</code></dd>`).join('');
    return `<section class="ds" id="${anchor(d)}">
<h3>${esc(d.title)}${roBadge(d)}</h3>
<dl class="kv">
<dt>Registry key</dt><dd><code>${esc(d.id)}</code> @ <code>${esc(d.version)}</code>, revision ${esc(d.revision)}, ${status(d.status)}</dd>
<dt>Citation</dt><dd>${inl(d.citation.text)}<br>Paper: ${doi(d.citation.doi)}. Data: ${doi(d.citation.data_doi)}</dd>
<dt>Source</dt><dd><a href="${esc(d.url)}">${esc(d.url)}</a></dd>
<dt>Licence</dt><dd>${esc(d.licence.source_text)} (<code>${esc(d.licence.spdx)}</code>). ${inl(d.licence.attribution || '')}</dd>
<dt>Participants</dt><dd>${d.participants == null ? 'not stated' : esc(d.participants)}. ${inl(d.personal_data.note || '')} Re-hosted: <b>${d.personal_data.rehost ? 'yes' : 'no'}</b>.</dd>
<dt>Download</dt><dd>${inl(d.download.instructions)}${d.download.login_required ? ' <span class="badge muted">login required</span>' : ''}</dd>
${verify}
${d.prepare ? `<dt>Prepare</dt><dd><code>${esc(d.prepare)}</code></dd>` : ''}
<dt>Steward</dt><dd>${esc(d.steward)}</dd>
</dl>
<h4>Forms and files</h4>
<div class="table-wrap"><table><thead><tr><th>Form</th><th>Content</th><th>Files</th><th>SHA-256</th></tr></thead><tbody>
${files}
</tbody></table></div>
${same}
<h4>Replay adapters</h4>
<div class="table-wrap"><table><thead><tr><th>Form</th><th>Module</th><th>Call</th><th>Emits</th><th>Transports</th></tr></thead><tbody>
${adapters || '<tr><td colspan="5" class="muted">none yet</td></tr>'}
</tbody></table></div>
</section>`;
  };
  const clean = ds.filter(d => !d.licence.research_only);
  const ro = ds.filter(d => d.licence.research_only);
  const design = siteRel('hub/index.html', map.get('docs/hub-design.md'));
  const body = `<h1>Benchmark hub: dataset registry</h1>
<p class="lead">The hub turns the leaderboard into a reproducible benchmark. Each entry below is one dataset version with its licence, checksums, download and verify commands, and replay adapters.</p>
<div class="banner"><b>Rule:</b> ${esc(reg.rule)}</div>
<p>Registry <code>${esc(reg.schema)}</code>, version ${esc(reg.registry_version)}, updated ${esc(reg.updated)}. Design: <a href="${design}">benchmark hub design</a>. Machine-readable: <a href="datasets-0.1.json">datasets-0.1.json</a>. Check a copy with <code>python -m fidetype.benchmark.hub</code>.</p>
<h2 id="commercially-clean">Commercially clean datasets</h2>
<div class="table-wrap"><table>${head}<tbody>
${clean.map(row).join('\n')}
</tbody></table></div>
<h2 id="research-only">Research-only datasets</h2>
<p>A research-only dataset gives research-only streams, results and weights. The licence flags travel with the data into every stream header.</p>
<div class="table-wrap"><table>${head}<tbody>
${ro.map(row).join('\n') || '<tr><td colspan="8" class="muted">none</td></tr>'}
</tbody></table></div>
<h2 id="entries">Entries</h2>
${[...clean, ...ro].map(detail).join('\n')}`;
  return page({ sitePath: 'hub/index.html', title: 'Hub registry | Fidetype', active: 'hub/index.html', body, wide: true,
    sources: ['src/fidetype/benchmark/hub/datasets-0.1.json'] });
}

function conformancePage(map) {
  const c = readJson('spec/conformance/certified.json');
  const levelBadge = l => `<span class="badge ${l === 'trust-ready' ? 'ok' : l === 'full' ? 'warn' : 'muted'}">${esc(l)}</span>`;
  const rows = c.entries.map(e => `<tr><td><b>${esc(e.id)}</b><br><span class="muted">${esc(e.implementation)}</span></td><td>${esc(e.language || '—')}</td><td>${esc(e.class || '—')}</td><td>${levelBadge(e.level)}</td><td>${(e.profiles || []).map(esc).join(', ') || '—'}</td><td class="nw">${(e.bindings || []).map(b => `<code>${esc(b)}</code>`).join('<br>') || '—'}</td><td class="num">${esc(e.kit_version || '—')}</td><td class="num">${esc(e.date || '—')}</td><td>${e.evidence ? `<a href="${esc(e.evidence)}">report</a>` : '—'}</td></tr>`).join('\n');
  const counts = {};
  for (const e of c.entries) counts[e.level] = (counts[e.level] || 0) + 1;
  const docs = siteRel('conformance/index.html', map.get('docs/conformance.md'));
  const body = `<h1>Certified implementations</h1>
<p class="lead">The self-certification list for ${esc(c.spec)} (section ${esc(c.section)}). ${c.entries.length} entries: ${Object.entries(counts).map(([k, v]) => `${v} ${esc(k)}`).join(', ')}.</p>
<div class="banner">${esc(c.note)}</div>
<p>How to run the kit and join the list: <a href="${docs}">conformance guide</a>. Machine-readable: <a href="certified.json">certified.json</a>.</p>
<div class="table-wrap"><table><thead><tr><th>Implementation</th><th>Language</th><th>Class</th><th>Level</th><th>Profiles</th><th>Bindings</th><th>Kit</th><th>Date</th><th>Evidence</th></tr></thead><tbody>
${rows}
</tbody></table></div>`;
  return page({ sitePath: 'conformance/index.html', title: 'Certified implementations | Fidetype', active: 'conformance/index.html', body, wide: true,
    sources: ['spec/conformance/certified.json'] });
}

function leaderboardNote(map, from = 'benchmark/leaderboard.html') {
  const href = siteRel(from, map.get('docs/safe-wpm.md'));
  return `<div class="ftbar" style="border-bottom:none"><div class="ftin" style="display:block;padding:8px 16px;color:var(--ftm)">The headline column "Safe WPM v0.2 @ alpha" uses <code>safe-wpm/0.2</code>, <b style="color:var(--ftf)">ADOPTED 2026-11-22</b> (with the reading cost). The "Safe WPM v0.1 @ alpha" column keeps the earlier values and labels: <a style="color:var(--fta)" href="${href}">definition</a>.</div></div>`;
}

function pythonVersion() {
  const src = read('src/fidetype/__init__.py');
  const m = src.match(/__version__ = "([^"]+)"/);
  return m ? m[1] : 'unknown';
}

function write(out, rel, content) {
  const f = path.join(out, rel);
  fs.mkdirSync(path.dirname(f), { recursive: true });
  fs.writeFileSync(f, content);
}

function build(out) {
  warnings.length = 0;
  fs.rmSync(out, { recursive: true, force: true });
  fs.mkdirSync(out, { recursive: true });
  const map = siteMap();
  const { home, how } = homeAndHow(pythonVersion()); // number check first: fail before writing pages
  write(out, 'assets/site.css', cssFor('doc'));
  write(out, 'assets/home.css', cssFor('home'));
  write(out, 'assets/how.css', cssFor('how'));
  for (const [from, to] of assetList()) {
    if (!exists(from)) throw new Error(`missing source: ${from}`);
    if (from === 'benchmark/site/leaderboard.md') {
      // The site moves the board up one directory and renders the docs as HTML.
      const link = makeLinker(map, from, to);
      write(out, to, read(from).replace(/\]\((\.\.\/\.\.\/docs\/[^)]+)\)/g, (_, href) => `](${link(href)})`));
      continue;
    }
    fs.mkdirSync(path.dirname(path.join(out, to)), { recursive: true });
    fs.copyFileSync(path.join(ROOT, from), path.join(out, to));
  }
  for (const c of COPIED) {
    if (!exists(c.src)) throw new Error(`missing source: ${c.src}`);
    let html = read(c.src);
    for (const [a, b] of c.replace || []) html = html.split(a).join(b);
    if (c.wikiDir) html = rewriteWikiLinks(html, c.wikiDir);
    let bar = injectedBar(c.out, c.nav);
    if (c.out === 'benchmark/leaderboard.html' || c.leaderboardNote) bar += leaderboardNote(map, c.out);
    html = /<body[^>]*>/i.test(html) ? html.replace(/<body[^>]*>/i, m => `${m}\n${bar}`) : bar + html;
    write(out, c.out, html);
  }
  for (const p of mdPages()) {
    if (!exists(p.src)) throw new Error(`missing source: ${p.src}`);
    write(out, p.out, renderMdPage(p, map));
  }
  write(out, 'index.html', home);
  write(out, 'how-it-works.html', how);
  write(out, 'benchmark/index.html', benchmarkPage(map));
  if (INCLUDE_PROGRESS) write(out, QUEUE_PAGE, engineeringQueuePage(map));
  write(out, 'hub/index.html', hubPage(map));
  write(out, 'conformance/index.html', conformancePage(map));
  write(out, 'spec/feps/index.html', proposalsPage(map));
  require('./recovery').writeRecovery(out, { specSource: currentSpec(),
    ruleMap: readJson('spec/conformance/kit/rule-map.json'), projectPath: '/fidetype/' });
  const searchPages = [...NAV.map(([href]) => href).filter(href => href !== 'search.html'),
    'index.html', 'spec/feps/index.html', ...mdPages().map(p => p.out),
    ...COPIED.filter(p => !p.wikiDir).map(p => p.out)];
  const index = require('./search').entries(out, searchPages);
  write(out, 'search.html', page({ sitePath: 'search.html', title: 'Search | Fidetype', active: 'search.html',
    sources: ['tools/site/search.js'], body: `<h1>Search</h1><noscript>Enable JavaScript to search this local index.</noscript>
<div role="search" class="site-search"><label for="site-query">Search guides, pages and specification rules</label>
<input type="search" id="site-query" autocomplete="off" placeholder="Topic or rule ID">
<p id="site-status" role="status">Enter a topic or rule ID to find a page.</p>
<ul id="site-results"></ul></div><script type="application/json" id="site-index">${index}</script>` }));
  // GitHub Pages: serve files as they are (no Jekyll processing).
  fs.writeFileSync(path.join(out, '.nojekyll'), '');
}

function walk(dir) {
  const r = [];
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name);
    if (e.isDirectory()) r.push(...walk(p)); else r.push(p);
  }
  return r;
}

// Read attributes from tags, including rustdoc's unquoted source line IDs.
// Script strings, comments and attributes such as data-href are not links.
function linkMetadata(html) {
  const ids = new Set(), links = [], lines = new Set();
  let sourceScript = false;
  const tags = /<!--[\s\S]*?(?:-->|$)|<([a-z][\w:-]*)(?=[\s/>])((?:[^"'<>]|"[^"]*"|'[^']*')*)>/gi;
  for (let m; (m = tags.exec(html));) {
    if (!m[1]) continue;
    const tag = m[1].toLowerCase(), attrs = Object.create(null);
    for (const a of m[2].matchAll(/([^\s=/>]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+)))?/g)) {
      const key = a[1].toLowerCase();
      attrs[key] ??= (a[2] ?? a[3] ?? a[4] ?? '').replace(/&(amp|quot|lt|gt|apos|#39);/g,
        (_, entity) => ({amp:'&', quot:'"', lt:'<', gt:'>', apos:"'", '#39':"'"})[entity]);
    }
    if (attrs.id) ids.add(attrs.id);
    if (tag === 'a' && attrs.name) ids.add(attrs.name);
    if (attrs.href) links.push(attrs.href);
    if (attrs.src) links.push(attrs.src);
    if (tag === 'a' && /^[1-9]\d*$/.test(attrs.id) && attrs.href === '#' + attrs.id) lines.add(attrs.id);
    if (tag === 'script' && /(?:^|\/)src-script-[\w-]+\.js$/.test(attrs.src || '')) sourceScript = true;
    if (['script', 'style', 'textarea', 'title'].includes(tag)) {
      const end = new RegExp('</' + tag + '\\s*>', 'ig');
      end.lastIndex = tags.lastIndex;
      const close = end.exec(html);
      if (tag === 'script') {
        // Rustdoc expands this literal font list on hosted pages. Check each
        // resulting asset without executing JavaScript or requesting a font.
        const body = html.slice(tags.lastIndex, close?.index);
        const fonts = /"([^"\s]+)"\.split\(","\)\.map\(f=>`<link rel="preload" as="font" type="font\/woff2"\s*href="([^"$`]+)\$\{f\}">`\)/.exec(body);
        if (fonts) links.push(...fonts[1].split(',').map(name => fonts[2] + name));
      }
      tags.lastIndex = close ? end.lastIndex : html.length;
    }
  }
  return {ids, links, lines, sourceScript};
}

function hasFragment(page, fragment, target) {
  if (page.ids.has(fragment) || page.ids.has(decodeURIComponent(fragment))) return true;
  const range = /^(\d+)-(\d+)$/.exec(fragment);
  if (!range || !page.sourceScript || !/\/src\/.+\.rs\.html$/.test(target.split(path.sep).join('/'))) return false;
  const first = Number(range[1]), last = Number(range[2]);
  if (!Number.isSafeInteger(last) || first < 1 || last < first || last - first >= page.lines.size) return false;
  for (let line = first; line <= last; line++) if (!page.lines.has(String(line))) return false;
  return true;
}

// Returns { broken: [...], external: Set, files: n }.
function checkLinks(out) {
  const broken = [];
  const external = new Set();
  const files = walk(out);
  const pages = new Map();
  const pageOf = file => {
    if (!pages.has(file)) pages.set(file, linkMetadata(fs.readFileSync(file, 'utf8')));
    return pages.get(file);
  };
  for (const file of files.filter(f => f.endsWith('.html'))) {
    for (const link of pageOf(file).links) {
      if (!link || /^(mailto:|data:|javascript:)/.test(link)) continue;
      if (/^(https?:)?\/\//.test(link)) { external.add(link); continue; }
      const separator = link.indexOf('#');
      const p = separator < 0 ? link : link.slice(0, separator);
      const hash = separator < 0 ? '' : link.slice(separator + 1);
      const pathname = decodeURI(p.split('?')[0]);
      const projectRoot = pathname.startsWith('/fidetype/');
      const rel = path.relative(out, file).split(path.sep).join('/');
      if ((pathname.startsWith('/') && !projectRoot) || /[\\:]|%2f|%5c/i.test(pathname)) {
        broken.push(`${rel}: ${link} (outside the site)`); continue;
      }
      let target = projectRoot ? path.resolve(out, pathname.slice('/fidetype/'.length)) :
        pathname ? path.resolve(path.dirname(file), pathname) : file;
      const relative = path.relative(out, target);
      if (relative === '..' || relative.startsWith('..' + path.sep) || path.isAbsolute(relative)) {
        broken.push(`${rel}: ${link} (outside the site)`); continue;
      }
      if (p && (p.endsWith('/') || (fs.existsSync(target) && fs.statSync(target).isDirectory()))) target = path.join(target, 'index.html');
      if (!fs.existsSync(target)) { broken.push(`${rel}: ${link} (no file)`); continue; }
      if (hash && target.endsWith('.html') && !hasFragment(pageOf(target), hash, target)) broken.push(`${rel}: ${link} (no anchor #${hash})`);
    }
  }
  return { broken, external, files: files.length };
}

// Files that make the browser load a resource from another server (script, stylesheet, font, image,
// frame, preconnect). Links that the reader follows (a href) are fine.
function externalLoads(out) {
  const found = [];
  const res = [
    /<(?:script|img|iframe|audio|video|source|embed)\b[^>]*\bsrc="(?:https?:)?\/\/[^"]*"/gi,
    /<link\b[^>]*\bhref="(?:https?:)?\/\/[^"]*"[^>]*>/gi,
    /@import\s+(?:url\()?['"]?(?:https?:)?\/\//gi,
    /url\(\s*['"]?(?:https?:)?\/\/[^)]*\)/gi,
  ];
  for (const file of walk(out).filter(f => /\.(html|css)$/.test(f))) {
    const text = fs.readFileSync(file, 'utf8');
    const rel = path.relative(out, file).split(path.sep).join('/');
    for (const re of res) for (const m of text.matchAll(re)) found.push(`${rel}: ${m[0].slice(0, 120)}`);
  }
  return found;
}

function main() {
  const args = parseArgs(process.argv.slice(2));
  if (!args.checkOnly) {
    try { build(args.out); } catch (e) { console.error(`build failed: ${e.message}`); process.exit(1); }
  }
  const { broken, external, files } = checkLinks(args.out);
  console.log(`site: ${path.relative(process.cwd(), args.out) || args.out} (${files} files, ${external.size} external links not fetched)`);
  if (warnings.length) {
    console.log(`source links that point at no repository file (sent to GitHub, not broken on the site): ${warnings.length}`);
    for (const w of [...new Set(warnings)]) console.log(`  ${w}`);
  }
  const ext = externalLoads(args.out);
  if (ext.length) {
    console.error(`resources loaded from other servers (not allowed): ${ext.length}`);
    for (const e of ext) console.error(`  ${e}`);
    process.exit(1);
  }
  console.log('external loads: none');
  if (broken.length) {
    console.error(`broken local links: ${broken.length}`);
    for (const b of broken) console.error(`  ${b}`);
    process.exit(1);
  }
  console.log('local links: all OK');
}

if (require.main === module) main();
module.exports = { build, checkLinks, rewriteWikiLinks, siteMap, mdPages, COPIED, decisionsErrors, pairedReplays, speechComparison };
