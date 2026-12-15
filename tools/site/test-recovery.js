'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const test = require('node:test');
const md = require('./md');
const { writeRecovery } = require('./recovery');

const root = path.resolve(__dirname, '../..');
const ruleMap = require('../../spec/conformance/kit/rule-map.json');
const specSource = ruleMap.source.split(' ')[0];
const specHtml = specSource.replace(/\.md$/, '.html');
const projectPath = '/fidetype/';

function site(t) {
  const out = fs.mkdtempSync(path.join(os.tmpdir(), 'nts-recovery-'));
  t.after(() => fs.rmSync(out, { recursive: true, force: true }));
  fs.mkdirSync(path.join(out, 'spec/0.1'), { recursive: true });
  const { html } = md.render(fs.readFileSync(path.join(root, specSource), 'utf8'));
  fs.writeFileSync(path.join(out, specHtml), html);
  fs.writeFileSync(path.join(out, 'index.html'), '<title>Fidetype</title>');
  return out;
}

test('each shortcut resolves to its indexed definition with or without refresh', t => {
  const out = site(t);
  fs.writeFileSync(path.join(out, 'spec/0.1/index.html'), '<title>Release</title>');
  writeRecovery(out, { specSource, ruleMap, projectPath });
  const read = name => fs.readFileSync(path.join(out, name), 'utf8');
  const rendered = read(specHtml);
  const ids = Object.keys(ruleMap.rules).sort();
  assert.deepEqual(fs.readdirSync(path.join(out, 'spec/rule')).sort(), ids);
  const origin = 'https://example.invalid';
  function check(route, expected) {
    const html = read(route + 'index.html');
    const href = /<a href="([^"]+)"/.exec(html)[1];
    assert.equal(/content="0; url=([^"]+)"/.exec(html)[1], href);
    assert.equal(new URL(href, origin + projectPath + route).href, origin + projectPath + expected);
    assert.doesNotMatch(html, /<script/i);
  }
  check('spec/latest/', 'spec/0.1/');
  assert.equal(read('spec/0.1/index.html'), '<title>Release</title>');
  for (const id of ids) {
    check('spec/rule/' + id + '/', specHtml + '#' + id);
    assert.equal(rendered.split(`id="${id}"`).length, 2);
    assert.ok(rendered.includes(`<strong id="${id}">[${id}]</strong>`));
  }
  assert.match(rendered, /for example <strong>\[FRM-4\]<\/strong>/);
  const recovery = read('404.html');
  assert.doesNotMatch(recovery, /<script|http-equiv="refresh"/i);
  const urls = [...recovery.matchAll(/<a href="([^"]+)"/g)].map(m =>
    new URL(m[1], origin + projectPath + 'arbitrarily/deep/missing'));
  assert.deepEqual(urls.map(u => u.href), [origin + projectPath + 'index.html', origin + projectPath + 'spec/latest/']);
  for (const u of urls) {
    const file = u.pathname.slice(projectPath.length);
    assert.ok(fs.statSync(path.join(out, file, file.endsWith('/') ? 'index.html' : '')).isFile());
  }
});

test('reject unsafe destinations, stale maps and missing or ambiguous anchors before writing', t => {
  const out = site(t);
  const options = { specSource, ruleMap, projectPath };
  const before = fs.readFileSync(path.join(out, specHtml), 'utf8');
  assert.throws(() => writeRecovery(out, options), /Missing NTS release page/);
  fs.writeFileSync(path.join(out, 'spec/0.1/index.html'), '<title>Release</title>');
  for (const projectPath of ['//example.invalid/', '/a/../', '/a"/', '/a%2fb/']) {
    assert.throws(() => writeRecovery(out, { ...options, projectPath }));
  }
  for (const overrides of [
    { source: 'spec/other.md Appendix C.1' },
    { rules: { '../escape': {} } },
    { rules: { 'TD-9"><script>': {} } },
    { rules: { 'MISSING-999': {} } },
  ]) {
    assert.throws(() => writeRecovery(out, { ...options, ruleMap: { ...ruleMap, ...overrides } }));
  }
  assert.equal(fs.readFileSync(path.join(out, specHtml), 'utf8'), before);
  fs.appendFileSync(path.join(out, specHtml), '<strong>[TD-9]</strong>');
  assert.throws(() => writeRecovery(out, options), /Ambiguous rule anchor/);
  assert.ok(!fs.existsSync(path.join(out, '404.html')));
  assert.ok(!fs.existsSync(path.join(out, 'spec/rule')));
});
