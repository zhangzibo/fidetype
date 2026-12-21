const test = require('node:test');
const assert = require('node:assert/strict');
const { mkdirSync, mkdtempSync, writeFileSync, rmSync } = require('node:fs');
const { tmpdir } = require('node:os');
const path = require('node:path');
const { entries } = require('./search');
const { build, checkLinks } = require('./build');
const { readFileSync } = require('node:fs');

test('indexes the actual definition, inline rules and heading targets', t => {
  const dir = mkdtempSync(path.join(tmpdir(), 'site-search-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const html = `<title>Spec | Fidetype</title><main><p>Example <strong>[FRM-4]</strong>.</p>
    <h2 id="frames"><a href="#frames">#</a>Frames</h2>
    <li><strong id="FRM-4">[FRM-4]</strong> Statement. <strong id="LSL-X3">[LSL-X3]</strong> Another rule.</li>
    <p>&lt;/script&gt;</p></main><footer>Excluded footer</footer>`;
  writeFileSync(path.join(dir, 'spec.html'), html);
  const data = entries(dir, ['spec.html', 'spec.html']);
  assert.ok(!data.includes('</script>'));
  assert.ok(!data.includes('Excluded footer'));
  const rows = JSON.parse(data);
  assert.deepEqual(rows.map(row => row[2]), ['spec.html', 'spec.html#frames',
    'spec.html#FRM-4', 'spec.html#LSL-X3']);
  assert.equal(rows[2][3], 'Statement.');
});

test('indexes late public prose without copying non-content or attribute values', t => {
  const dir = mkdtempSync(path.join(tmpdir(), 'site-search-prose-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const intro = '<p>Public guide. </p>'.repeat(180);
  const hidden = `<!-- private-comment -->
    <script type="application/json">{"data":"</main> private-script"}</script>
    <style>.private-style{}</style><pre><code>private-example</code></pre>
    <template>private-template</template><span hidden><span>private-hidden</span> private-tail</span>
    <button data-copy="a > private-attribute">private-control</button>
    <p title="a > private-title">Available <code>private-code</code> locally.</p>`;
  const urls = ['demo.html', 'guide.html'];
  for (const url of urls) {
    const section = url === 'guide.html' ? '<h2 id="details">Details</h2>Section content.' : '';
    writeFileSync(path.join(dir, url), `<title>Guide</title><main>${intro}${hidden} late-needle${section}</main>`);
  }
  const data = entries(dir, urls);
  assert.ok(!data.includes('private-'));
  assert.deepEqual(JSON.parse(data).filter(row => row[3].includes('late-needle')).map(row => row[2]), urls);
});

test('keeps visible inline code in heading labels with the rendered anchor', t => {
  const dir = mkdtempSync(path.join(tmpdir(), 'site-search-labels-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const html = `<title>Submission guide | Fidetype</title><main>
    <h3 id="submissionjson"><a class="anchor" href="#submissionjson" aria-hidden="true">#</a><code>submission.json</code></h3>
    <p>Public description. <code>private-prose</code></p>
    <h3 id="exact-anchor-2"><a href="#exact-anchor-2">#</a>Use <code>#tag</code><span hidden>private-tail</span></h3>
    <h4 id="tag"><code title="private-attribute">#tag</code></h4>
    <h3 id="empty"><span aria-hidden="true"><code>private-label</code></span><button>private-action</button></h3>
    <pre><code>private-example</code></pre></main>`;
  writeFileSync(path.join(dir, 'guide.html'), html);
  const data = entries(dir, ['guide.html']);
  assert.ok(!data.includes('private-'));
  const rows = JSON.parse(data);
  assert.deepEqual(rows.map(([label, , url]) => [label, url]), [
    ['Submission guide', 'guide.html'], ['submission.json', 'guide.html#submissionjson'],
    ['Use #tag', 'guide.html#exact-anchor-2'], ['#tag', 'guide.html#tag'],
  ]);
  assert.equal(rows[1][3], 'Public description.');
});

test('keeps signed infinity in rule excerpts without admitting other code or hidden literals', t => {
  const dir = mkdtempSync(path.join(tmpdir(), 'site-search-literals-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  writeFileSync(path.join(dir, 'rule.html'), `<title>Rule</title><main>
    <h2 id="frames">Frames</h2>
    <li><strong id="FRM-4">[FRM-4]</strong> Log-probabilities MUST NOT be NaN or <code>+inf</code>. They MAY be <code>-inf</code>.</li>
    <code>+inf extra</code><code hidden>-inf</code><pre><code>+inf</code></pre>
    <span aria-hidden="true"><code>-inf</code></span></main>`);
  const [, section, rule] = JSON.parse(entries(dir, ['rule.html']));
  const prose = 'Log-probabilities MUST NOT be NaN or +inf. They MAY be -inf.';
  assert.equal(section[3], '[FRM-4] ' + prose);
  assert.deepEqual(rule, ['FRM-4', 'Rule', 'rule.html#FRM-4', prose]);
});

test('removes internal references from searchable fields and keeps the rendered targets', t => {
  const dir = mkdtempSync(path.join(tmpdir(), 'site-search-public-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  writeFileSync(path.join(dir, 'guide.html'), `<title>Guide (P13-06) | Fidetype</title><main>
    <p>See gap 47, D-44, R-109, G-102 and tcfg-abcdef12.</p>
    <h3 id="schema-p1-02">Schema (informative; added by roadmap task P1-02, 2026-11-15; updated in RC5)</h3>
    <p>Frame checks (M4-01/02). See FEP-0010, CC0-1.0 and HB24-1058.</p>
    <h3 id="results">Results (<code>P5-27a</code>; proposed)</h3>
    <p><strong id="LSL-X3">[LSL-X3]</strong> Keep this rule (roadmap p1-04).</p></main>`);
  const rows = JSON.parse(entries(dir, ['guide.html']));
  assert.deepEqual(rows.map(([label, , href]) => [label, href]), [
    ['Guide', 'guide.html'],
    ['Schema (informative; added 2026-11-15; updated in RC5)', 'guide.html#schema-p1-02'],
    ['Results (proposed)', 'guide.html#results'],
    ['LSL-X3', 'guide.html#LSL-X3'],
  ]);
  for (const [label, page, , body] of rows) {
    assert.doesNotMatch([label, page, body].join(' '), /\b(?:[PM]\d+-\d+|[DGR]-\d+|gap 47|tcfg-)/i);
  }
  assert.equal(rows[1][3], 'Frame checks. See FEP-0010, CC0-1.0 and HB24-1058.');
  assert.equal(rows[3][3], 'Keep this rule.');
});

for (const [source, reference] of [['README.md', '8.2.6'], ['data-model.md', '1000']]) {
  test('preserves the Gap reference in a separate table cell in ' + source, t => {
    const dir = mkdtempSync(path.join(tmpdir(), 'site-search-reference-'));
    t.after(() => rmSync(dir, { recursive: true, force: true }));
    const file = path.join(__dirname, '../../spec/reference', source);
    const { html } = require('./md').render(readFileSync(file, 'utf8'));
    writeFileSync(path.join(dir, 'reference.html'), '<title>Reference</title><main>' + html + '</main>');
    const rows = JSON.parse(entries(dir, ['reference.html']));
    assert.ok(rows.some(([, , , body]) => (' ' + body + ' ').includes(' Gap ' + reference + ' ')));
  });
}

test('keeps numbers across table cells but removes project references within a cell', t => {
  const dir = mkdtempSync(path.join(tmpdir(), 'site-search-cells-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  writeFileSync(path.join(dir, 'table.html'), '<title>Fields</title><main><table>' +
    '<tr><th>Gap</th><th>47</th></tr><tr><td>See gap <b>47</b></td><td>Details</td></tr>' +
    '</table></main>');
  const [row] = JSON.parse(entries(dir, ['table.html']));
  assert.equal(row[3], 'Gap 47 See gap Details');
});

test('distinguishes public conformance references from project codes by page', t => {
  const dir = mkdtempSync(path.join(tmpdir(), 'site-search-conformance-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const urls = ['spec/nts-1.0-rc5.html', 'spec/index.html', 'sdk/rust/index.html', 'guide.html'];
  for (const url of urls) {
    mkdirSync(path.dirname(path.join(dir, url)), { recursive: true });
    writeFileSync(path.join(dir, url), `<title>Guide</title><main>
      <p>G-1 G-12 G-102</p><p><strong id="D-44">[D-44]</strong> Note</p>
      <h2 id="api">Use <code>check()</code></h2></main>`);
  }
  const rows = JSON.parse(entries(dir, urls));
  assert.deepEqual(rows.filter(([label]) => label === 'Guide').map(row => row[3].match(/G-\d+/g) || []),
    [['G-1', 'G-12'], ['G-12'], ['G-1'], []]);
  assert.equal(rows.filter(([label]) => label === 'Use check()').length, urls.length);
  assert.ok(rows.every(([label, page, , body]) => ![label, page, body].join(' ').includes('D-44')));
});

test('base preview indexes canonical rule targets and confines project links', t => {
  const dir = mkdtempSync(path.join(tmpdir(), 'site-search-preview-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  build(dir);
  const html = readFileSync(path.join(dir, 'search.html'), 'utf8');
  const rows = JSON.parse(html.match(/id="site-index">([\s\S]*?)<\/script>/)[1]);
  assert.ok(rows.every(([label]) => label.trim().length > 0));
  assert.ok(rows.some(([label, , url]) =>
    label === 'submission.json' && url === 'docs/benchmark-submission.html#submissionjson'));
  assert.ok(rows.some(row => row[2] === 'demo/index.html' && row[3].includes('ltt-binomial')));
  const release = 'spec/0.1/index.html';
  const spec = readFileSync(path.join(dir, 'spec/index.html'), 'utf8');
  assert.ok(spec.includes('href="0.1/index.html">NeuralTextStream</a>'));
  const page = readFileSync(path.join(dir, release), 'utf8');
  assert.ok(page.includes('href="../../search.html"'));
  assert.ok(page.includes('href="../index.html"'));
  assert.ok(page.includes('href="../feps/index.html"'));
  assert.ok(page.includes('NeuralTextStream specification, v0.1</h1>'));
  assert.ok(page.includes('https://github.com/zhangzibo/fidetype/blob/main/src/fidetype/streams/spec.py'));
  assert.ok(rows.some(([title, , url]) => url === release && title === 'NeuralTextStream specification, v0.1'));
  assert.ok(rows.some(row => row[2] === release + '#3-data-model'));
  const map = require('../../spec/conformance/kit/rule-map.json');
  const rules = rows.filter(([title]) => Object.hasOwn(map.rules, title));
  assert.equal(rules.find(([title]) => title === 'FRM-4')[3],
    'Log-probabilities MUST NOT be NaN or +inf. They MAY be -inf.');
  for (const [label, page, , body] of rows) {
    assert.doesNotMatch([label, page, body].join(' '), /\b[PM]\d+-\d+[a-z]?\b/i);
  }
  assert.deepEqual(rules.map(([title]) => title).sort(), Object.keys(map.rules).sort());
  for (const [id, , href] of rules) assert.equal(href, map.source.split(' ')[0].replace(/\.md$/, '.html#') + id);
  assert.ok(!rows.some(([, , href]) => /^(404\.html|spec\/(latest|rule)\/)/.test(href)));
  assert.deepEqual(checkLinks(dir).broken, []);
  writeFileSync(path.join(dir, 'bad.html'), '<a href="/index.html">Other site</a><a href="/fidetype/../outside.html">Outside</a>');
  assert.equal(checkLinks(dir).broken.length, 2);
});
