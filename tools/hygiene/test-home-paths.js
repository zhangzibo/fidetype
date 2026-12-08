// Exercise git grep on a generated work tree using the repository's read-only index.
'use strict';
const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const test = require('node:test');

test('tracked local homes fail without disclosing the path; portable examples pass', t => {
  const root = path.resolve(__dirname, '../..');
  const gitDir = execFileSync('git', ['rev-parse', '--absolute-git-dir'], { cwd: root, encoding: 'utf8' }).trim();
  const scratch = fs.mkdtempSync(path.join(os.tmpdir(), 'fidetype-home-paths-'));
  t.after(() => fs.rmSync(scratch, { recursive: true, force: true }));
  const env = { ...process.env, GIT_DIR: gitDir, GIT_WORK_TREE: scratch, GIT_OPTIONAL_LOCKS: '0' };
  const check = () => JSON.parse(execFileSync(process.execPath, [
    '-e', 'console.log(JSON.stringify(require(process.argv[1]).homePathErrors(process.cwd())))',
    require.resolve('./home-paths'),
  ], { cwd: scratch, env, encoding: 'utf8' }));
  const readme = path.join(scratch, 'README.md');
  const sample = 'generated-profile';
  const roots = ['D:', 'Users', sample, 'cache'];
  for (const local of [roots.join('\\'), roots.join('\\\\'), roots.join('/'),
    ['', 'Users', sample].join('/'), ['', 'home', sample].join('/')]) {
    fs.writeFileSync(readme, 'Source: "' + local + '"\n');
    const errors = check();
    assert.equal(errors.length, 1);
    assert.match(errors[0], /^README\.md:/);
    assert.ok(!errors[0].includes(sample));
  }
  fs.writeFileSync(readme, '[cache](<' + ['', 'home', sample, 'local cache'].join('/') + '>)');
  const markdownErrors = check();
  assert.equal(markdownErrors.length, 1);
  assert.match(markdownErrors[0], /^README\.md:/);
  assert.ok(!markdownErrors[0].includes(sample));
  fs.writeFileSync(readme, ['<bci-data>/cache', '~/bci-data', 'C:/Users/<user>/cache',
    '/home/${USER}/cache', 'https://example.org/Users/generated/profile'].join('\n'));
  assert.deepEqual(check(), []);
});
