const test = require('node:test');
const assert = require('node:assert/strict');
const { mkdtempSync, writeFileSync, rmSync } = require('node:fs');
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
  assert.deepEqual(rules.map(([title]) => title).sort(), Object.keys(map.rules).sort());
  for (const [id, , href] of rules) assert.equal(href, map.source.split(' ')[0].replace(/\.md$/, '.html#') + id);
  assert.ok(!rows.some(([, , href]) => /^(404\.html|spec\/(latest|rule)\/)/.test(href)));
  assert.deepEqual(checkLinks(dir).broken, []);
  writeFileSync(path.join(dir, 'bad.html'), '<a href="/index.html">Other site</a><a href="/fidetype/../outside.html">Outside</a>');
  assert.equal(checkLinks(dir).broken.length, 2);
});
