const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { build, checkLinks } = require('./build');

test('public SDK guides resolve from the SDK index and from each other', t => {
  const out = fs.mkdtempSync(path.join(os.tmpdir(), 'fidetype-sdk-guides-'));
  t.after(() => fs.rmSync(out, { recursive: true, force: true }));
  build(out);
  const read = url => fs.readFileSync(path.join(out, url), 'utf8');
  const index = read('docs/sdks.html');
  const benchmark = read('benchmark/index.html');
  assert.ok(benchmark.includes('href="../docs/sdks.html"'));
  assert.ok(benchmark.includes('href="../docs/trust-quickstart.html"'));
  assert.doesNotMatch(benchmark, /href="\.\.\/sdk\/[^/]+\/api\//);
  assert.equal(benchmark.match(/id="guard-comparison"/g).length, 1);
  assert.equal(benchmark.match(/id="matched-speech"/g).length, 1);
  assert.match(benchmark, /tabindex="0" role="region" aria-labelledby="matched-speech"/);
  for (const slug of ['c', 'csharp', 'kotlin', 'kotlin/ime', 'react', 'wasm', 'grpc',
    'linux-ibus', 'macos-input', 'rust', 'typescript']) {
    const url = `sdk/${slug}/index.html`;
    assert.ok(index.includes(`href="../${url}"`), url);
    const guide = read(url);
    for (const asset of ['site.css', 'common.js']) {
      const relative = path.posix.relative(path.posix.dirname(url), 'assets/' + asset);
      assert.ok(guide.includes(`="${relative}"`), `${slug}: ${asset}`);
    }
  }
  assert.ok(read('sdk/kotlin/index.html').includes('href="ime/index.html"'));
  assert.ok(read('sdk/grpc/index.html').includes('href="../../docs/collector.html#read-a-local-grpc-replay"'));
  assert.ok(read('sdk/csharp/index.html').includes(String.raw`Microsoft.NET\Framework64\v4.0.30319\csc.exe`));
  for (const [slug, example] of [['c', 'examples/minimal.cpp'], ['react', 'examples/basic.tsx'],
    ['kotlin/ime', 'example/CollectorField.kt']]) {
    const source = `sdk/${slug}/${example}`;
    assert.ok(fs.statSync(path.resolve(__dirname, '../..', source)).isFile());
    assert.match(read(`sdk/${slug}/index.html`), /href="https:\/\/github\.com\//);
    assert.ok(read(`sdk/${slug}/index.html`).includes(`/blob/main/${source}"`));
  }
  assert.deepEqual(checkLinks(out).broken, []);
});
