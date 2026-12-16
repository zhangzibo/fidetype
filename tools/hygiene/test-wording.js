'use strict';
const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const test = require('node:test');
const { checkText, defaultFiles } = require('./wording.js');

const hits = (file, text) => checkText(file, text).map(finding => finding.text);

test('the CI default includes maintained guides, package descriptions and site sources', () => {
  const files = defaultFiles();
  for (const file of ['README.md', 'RESEARCH.md', 'docs/safe-wpm.md', 'docs/weights-licence-audit.md',
    'tutorials/02_trust_and_safe_wpm.py', 'spec/README.md', 'spec/reference/data-model.md',
    'sdk/rust/README.md', 'sdk/react/README.md', 'sdk/kotlin/ime/README.md', 'sdk/csharp/PACKAGE.md',
    'tools/site/templates/home.html', 'tools/site/templates/how.js', 'tools/site/build.js',
    'tools/site/numbers.json', 'tools/site/recovery.js', 'demo/index.html',
    'pyproject.toml', 'sdk/react/package.json', 'sdk/rust/Cargo.toml', 'sdk/csharp/src/Fidetype.csproj',
    'benchmark/site/leaderboard.md', 'benchmark/site/index.html']) assert.ok(files.includes(file), file);
  assert.ok(files.some(f => f.startsWith('benchmark/site/tracks/')));
  assert.equal(new Set(files).size, files.length);
  assert.ok(!files.some(f => /^(wiki|experiments|docs\/archive)\/|CHANGELOG|HANDOFF|hub-design|publishing-checklist/.test(f)));
});

test('model, decision, gap and records codes are checked alongside the original rules', () => {
  const ids = ['M4-13', 'D-02', 'G-13a', 'R-73', 'P14-05', 'gap 98', 'tcfg-abcdef', 'user decision'];
  for (const file of ['docs/safe-wpm.md', 'tools/site/templates/home.html', 'tools/site/build.js',
    'tutorials/02_trust_and_safe_wpm.py', 'benchmark/site/index.html']) {
    assert.deepEqual(hits(file, ids.join(' ')).sort(), [...ids].sort());
  }
});

test('only documented NTS references in the relevant guides are allowed', () => {
  assert.deepEqual(hits('spec/README.md', 'G-2 G-3 G-4 G-12 G-13 G-13a G-99 D-02'), ['G-13a', 'G-99', 'D-02']);
  assert.deepEqual(hits('sdk\\rust\\README.md', 'G-1 G-12 R-73'), ['G-12', 'R-73']);
  assert.deepEqual(hits('benchmark/site/index.html', 'G-1 G-12'), ['G-1', 'G-12']);
  assert.deepEqual(hits('docs/README.md', 'G-1 GEN-11 FEP-0005 SEG-6 RC4'), ['G-1']);
});

test('link text and tooltips are visible, targets and technical IDs are not', () => {
  const page = '[M4-13](../D-01.md "R-73") <a href="G-2" id="P1-11" title="D-02">G-9</a>';
  assert.deepEqual(hits('docs/example.md', page), ['M4-13', 'R-73', 'D-02', 'G-9']);
});

test('Markdown evidence labels expose experiment IDs even when targets stay unchanged', () => {
  const file = 'docs/device-support.md';
  const ids = ['2026-11-16-p11-01-emg-decoder', '2026-11-16-p6-02-scorer', '2026-11-11-m1-09-async-full'];
  const links = labels => ids.map((id, i) => '[' + labels[i] + '](../experiments/' + id + '/results.md)');
  const old = links(ids);
  const page = old[0] + ', ' + old[1] + '\n' + old[2] + ', ' + old[1];
  assert.deepEqual(checkText(file, page).map(f => [f.line, f.text]),
    [[1, ids[0]], [1, ids[1]], [2, ids[2]], [2, ids[1]]]);
  assert.deepEqual(hits(file, links(['Decoder results', 'Baseline results', 'MEG results']).join(', ')), []);
  assert.deepEqual(hits(file, '[Evidence: `' + ids[0] + '`][report]'), [ids[0]]);
});

test('Markdown examples, dates and literal file paths remain usable', () => {
  const id = '2026-11-17-p6-02b-v02-entries';
  const link = '[' + id + '](../experiments/' + id + '/results.md)';
  const page = [
    '[`experiments/' + id + '/results.md`](../experiments/' + id + '/results.md)',
    '[2026-11-17](report.md) [b2t_replay_ws.py](../experiments/' + id + '/b2t_replay_ws.py)',
    'Example: `' + link + '`', '```md', link, '```', link,
  ];
  assert.deepEqual(checkText('docs/guide.md', page.join('\n')).map(f => [f.line, f.text]), [[7, id]]);
});

test('the demo keeps its reproducible ID in the session only', () => {
  const file = 'demo/index.html';
  const page = fs.readFileSync(path.join(__dirname, '../../', file), 'utf8');
  const session = page.match(/<script type="application\/json" id="log">([\s\S]*?)<\/script>/);
  const id = require('../../demo/decision-log.json').config_id;
  assert.match(id, /^tcfg-[0-9a-f]+$/);
  assert.equal(JSON.parse(session[1]).config_id, id);
  assert.deepEqual(hits(file, page), []);
  const visible = `Trust configuration <code>${id}</code> (frozen,`;
  assert.deepEqual(hits(file, session[0] + '\n' + visible), [id]);
});

test('check chart copy and claim values without scanning evidence or lookup keys', () => {
  const data = {
    claims: { metric: { value: 'M4-13', source: 'D-03.md', quote: 'G-3' } },
    chart: [{ label: 'D-02', sub: 'R-73', verdict: 'P1-04', v: 'G-9' }],
  };
  assert.deepEqual(hits('tools/site/numbers.json', JSON.stringify(data)).sort(), ['D-02', 'M4-13', 'P1-04', 'R-73']);
  const multiline = '{\n  "chart": [{"label":\n    "D-\\u0030\\u0032"}]\n}';
  assert.deepEqual(checkText('tools/site/numbers.json', multiline).map(f => [f.line, f.text]), [[3, 'D-02']]);
  assert.deepEqual(hits('tools/site/recovery.js', "write('404.html', document('Page D-02', '<h1>G-9</h1>'));"),
    ['D-02', 'G-9']);
});

test('only public package descriptions are checked in manifests', () => {
  assert.deepEqual(hits('sdk/react/package.json', '{"name":"G-2","description":"R-72"}'), ['R-72']);
  assert.deepEqual(hits('pyproject.toml', 'version = "R-1"\ndescription = "D-02"'), ['D-02']);
  assert.deepEqual(hits('sdk/c/Cargo.toml', 'description = """\nM4-13\n""" # G-1\nname = "D-02"'), ['M4-13']);
  assert.deepEqual(hits('pyproject.toml', 'description = "Use \\"this\\" D-02" # R-1'), ['D-02']);
  assert.deepEqual(hits('sdk/csharp/src/Fidetype.csproj', '<Description>M4-13</Description>'), ['M4-13']);
});

test('source comments stay private and rendered text keeps its line number', () => {
  assert.deepEqual(hits('tools/site/build.js', '// P1-04\nconst label = "M4-13";'), ['M4-13']);
  const page = '<!-- D-02\nR-73 -->\n<p>G-9</p>';
  const found = checkText('tools/site/templates/home.html', page);
  assert.deepEqual(found.map(f => [f.line, f.text]), [[3, 'G-9']]);
});

test('explicit file CLI preserves report, count and failing CI modes', t => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'wording-'));
  const file = path.join(dir, 'guide.md');
  t.after(() => { fs.unlinkSync(file); fs.rmdirSync(dir); });
  fs.writeFileSync(file, 'Guide\nD-02\n');
  const run = flag => spawnSync(process.execPath, [require.resolve('./wording.js'), flag, file], { encoding: 'utf8' });
  const report = run('--count');
  assert.equal(report.status, 0);
  assert.match(report.stdout, /1 files checked, 1 internal ids found/);
  const ci = run('--ci');
  assert.equal(ci.status, 1);
  assert.match(ci.stdout, /guide\.md:2: .*D-02/);
});
