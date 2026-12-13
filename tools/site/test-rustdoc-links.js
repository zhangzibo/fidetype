const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const { checkLinks } = require('./build');

test('check real rustdoc attributes, expanded fonts and source ranges', t => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'rustdoc-links-'));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  function write(name, contents = '') {
    const dest = path.join(root, name);
    fs.mkdirSync(path.dirname(dest), { recursive: true });
    fs.writeFileSync(dest, contents);
  }
  const fontScript = '<script>document.head.insertAdjacentHTML("beforeend","a.woff2,b.woff2".split(",").map(f=>`<link rel="preload" as="font" type="font/woff2"href="fonts/${f}">`).join(""))</script>';
  const lines = [1, 2, 3, 5].map(n => `<a href=#${n} id=${n} data-nosnippet>${n}</a>`).join('');
  write('src/unit.rs.html', "<script defer src='../static.files/src-script-abc.js'></script>" + lines);
  write('static.files/src-script-abc.js');
  write('fonts/a.woff2');
  write('fonts/b.woff2');
  const page = fontScript + `<a href="src/unit.rs.html#1-3">source</a><a href="src/unit.rs.html#5">line</a>
    <div id="impl-T%3CA%3E"></div><a href="#impl-T%3CA%3E">impl</a>
    <a name='a&amp;b'></a><a href="#a%26b">named target</a>
    <span data-href="absent" title='href="absent"'></span><!-- <a href="absent"> -->
    <script>const example = '<a href="absent" id="fake">';</script>`;
  write('index.html', page);
  assert.deepEqual(checkLinks(root).broken, []);

  fs.unlinkSync(path.join(root, 'fonts/b.woff2'));
  write('ordinary.html', lines);
  write('src/no-script.rs.html', lines);
  const invalid = ['src/unit.rs.html#2-5', 'src/unit.rs.html#3-1', 'src/unit.rs.html#6',
    'ordinary.html#1-2', 'src/no-script.rs.html#1-2', '#fake', '#impl-T%3CB%3E', 'missing.html'];
  write('index.html', page + invalid.map(h => `<a href='${h}'>bad</a>`).join(''));
  const broken = checkLinks(root).broken;
  assert.equal(broken.length, invalid.length + 1);
  for (const href of [...invalid, 'fonts/b.woff2']) {
    assert.ok(broken.some(message => message.startsWith('index.html: ' + href + ' (')), href);
  }
});
