// Tests for tools/session/commit.js. Run: node --test tools/session/test-commit.js
// Each test builds throw-away git repositories (a bare remote and clones) in the temp folder.
'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const { spawnSync, spawn } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { run, Refusal, covered } = require('./commit.js');

const HELPER = path.join(__dirname, 'commit.js');
const ID = { GIT_AUTHOR_NAME: 'Test', GIT_AUTHOR_EMAIL: 'test@example.invalid',
  GIT_COMMITTER_NAME: 'Test', GIT_COMMITTER_EMAIL: 'test@example.invalid' };
Object.assign(process.env, ID);

function g(cwd, ...args) {
  const r = spawnSync('git', args, { cwd, encoding: 'utf8' });
  if (r.status !== 0) throw new Error(`git ${args.join(' ')}: ${r.stderr}`);
  return r.stdout.trim();
}

function write(dir, rel, text) {
  const f = path.join(dir, rel);
  fs.mkdirSync(path.dirname(f), { recursive: true });
  fs.writeFileSync(f, text);
}

// A bare remote with one commit (a.txt, b.txt, pkg/m.py, pkg/n.py) and a clone of it on branch main.
function setup(t) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'fidetype-commit-test-'));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  const remote = path.join(root, 'remote.git');
  const seed = path.join(root, 'seed');
  g(root, 'init', '-q', '--bare', '-b', 'main', remote);
  g(root, 'init', '-q', '-b', 'main', seed);
  for (const f of ['a.txt', 'b.txt', 'pkg/m.py', 'pkg/n.py']) write(seed, f, `${f} v1\n`);
  g(seed, 'add', '.');
  g(seed, 'commit', '-q', '-m', 'seed');
  g(seed, 'remote', 'add', 'origin', remote);
  g(seed, 'push', '-q', '-u', 'origin', 'main');
  const clone = path.join(root, 'work');
  g(root, 'clone', '-q', remote, clone);
  const msg = path.join(root, 'msg.txt');
  fs.writeFileSync(msg, 'Change a\n\nBody.\n');
  return { root, remote, seed, clone, msg };
}

const quiet = { log: () => {} };
const changed = (repo, rev = 'HEAD') => g(repo, 'show', '--name-status', '--format=', rev).split('\n').filter(Boolean);

test('commits only the listed path, pushes, leaves nothing staged', (t) => {
  const { clone, msg, remote } = setup(t);
  write(clone, 'a.txt', 'a v2\n');
  write(clone, 'b.txt', 'b v2 (another agent, not listed)\n');
  g(clone, 'add', 'b.txt'); // another agent staged this in the shared index
  assert.equal(run(['-F', msg, '--', 'a.txt'], { cwd: clone, ...quiet }), 0);
  assert.deepEqual(changed(clone), ['M\ta.txt']);
  assert.equal(g(remote, 'rev-parse', 'main'), g(clone, 'rev-parse', 'HEAD'));
  assert.equal(g(clone, 'log', '-1', '--format=%s'), 'Change a');
  // The other agent's staged file stays as it was; our path is not staged and not modified.
  assert.deepEqual(g(clone, 'diff', '--cached', '--name-only').split('\n'), ['b.txt']);
  assert.equal(g(clone, 'status', '--porcelain', '--', 'a.txt'), '');
});

test('refuses a deletion that is not allowed, and allows it with --allow-delete', (t) => {
  const { clone, msg } = setup(t);
  const head = g(clone, 'rev-parse', 'HEAD');
  fs.rmSync(path.join(clone, 'pkg', 'n.py'));
  write(clone, 'pkg/m.py', 'm v2\n');
  assert.throws(() => run(['--no-push', '-F', msg, '--', 'pkg'], { cwd: clone, ...quiet }),
    (e) => e instanceof Refusal && e.exitCode === 2 && /deletes files[\s\S]*pkg\/n\.py/.test(e.message));
  assert.equal(g(clone, 'rev-parse', 'HEAD'), head);
  assert.equal(run(['--no-push', '-F', msg, '--allow-delete', 'pkg/n.py', '--', 'pkg'], { cwd: clone, ...quiet }), 0);
  assert.deepEqual(changed(clone).sort(), ['D\tpkg/n.py', 'M\tpkg/m.py']);
});

test('refuses an empty change and a path outside the repository', (t) => {
  const { clone, msg, root } = setup(t);
  assert.throws(() => run(['--no-push', '-F', msg, '--', 'a.txt'], { cwd: clone, ...quiet }),
    (e) => e.exitCode === 2 && /nothing to commit/.test(e.message));
  assert.throws(() => run(['--no-push', '-F', msg, '--', path.join(root, 'msg.txt')], { cwd: clone, ...quiet }),
    (e) => e.exitCode === 1 && /outside the repository/.test(e.message));
  assert.throws(() => run(['--no-push', '-F', msg, '--', '.'], { cwd: clone, ...quiet }),
    (e) => e.exitCode === 1 && /root is not allowed/.test(e.message));
});

test('globs are literal: "*.txt" does not stage a.txt', (t) => {
  const { clone, msg } = setup(t);
  write(clone, 'a.txt', 'a v2\n');
  assert.throws(() => run(['--no-push', '-F', msg, '--', '*.txt'], { cwd: clone, ...quiet }),
    (e) => e.exitCode === 1 && /did not match/.test(e.message));
});

test('a stale index cannot revert a commit that landed in between (compare-and-swap)', (t) => {
  // The old failure: a private index built before another commit landed deleted that commit's files.
  const { clone, msg } = setup(t);
  write(clone, 'a.txt', 'a v2\n');
  let calls = 0;
  const hooks = {
    beforeSwap: ({ top }) => {
      if (calls++ > 0) return;
      // Another agent commits a new package and a change to b.txt right now, in the same checkout.
      write(top, 'sig/__init__.py', 'x\n');
      write(top, 'b.txt', 'b v2\n');
      g(top, 'add', 'sig/__init__.py', 'b.txt');
      g(top, 'commit', '-q', '-m', 'other agent');
    },
  };
  const logs = [];
  assert.equal(run(['--no-pull', '--no-push', '-F', msg, '--', 'a.txt'], { cwd: clone, hooks, log: (s) => logs.push(s) }), 0);
  assert.equal(calls, 2, 'the helper retried once with a fresh index');
  assert.ok(logs.some((l) => /branch moved/.test(l)));
  assert.deepEqual(changed(clone), ['M\ta.txt']);
  assert.equal(g(clone, 'log', '-1', '--format=%s', 'HEAD^'), 'other agent');
  assert.equal(g(clone, 'show', 'HEAD:sig/__init__.py'), 'x');
  assert.equal(g(clone, 'show', 'HEAD:b.txt'), 'b v2');
});

test('dry run passes the checks and commits nothing', (t) => {
  const { clone, msg } = setup(t);
  const head = g(clone, 'rev-parse', 'HEAD');
  write(clone, 'a.txt', 'a v2\n');
  assert.equal(run(['--dry-run', '-F', msg, '--', 'a.txt'], { cwd: clone, ...quiet }), 0);
  assert.equal(g(clone, 'rev-parse', 'HEAD'), head);
  assert.equal(g(clone, 'diff', '--cached', '--name-only'), '');
});

test('pulls first, so the new commit sits on top of the remote head', (t) => {
  const { clone, msg, seed } = setup(t);
  write(seed, 'b.txt', 'b from remote\n');
  g(seed, 'commit', '-q', '-am', 'remote change');
  g(seed, 'push', '-q');
  write(clone, 'a.txt', 'a v2\n');
  assert.equal(run(['-F', msg, '--', 'a.txt'], { cwd: clone, ...quiet }), 0);
  assert.equal(g(clone, 'log', '-1', '--format=%s', 'HEAD^'), 'remote change');
  assert.equal(g(clone, 'show', 'HEAD:b.txt'), 'b from remote');
  assert.deepEqual(changed(clone), ['M\ta.txt']);
});

test('covered() matches files and directories, not name prefixes', () => {
  assert.ok(covered('pkg/m.py', ['pkg']));
  assert.ok(covered('pkg/m.py', ['pkg/']));
  assert.ok(covered('a.txt', ['a.txt']));
  assert.ok(!covered('pkg2/m.py', ['pkg']));
  assert.ok(!covered('a.txt.bak', ['a.txt']));
});

function runCli(cwd, args) {
  return new Promise((resolve) => {
    const p = spawn(process.execPath, [HELPER, ...args], { cwd, env: { ...process.env, ...ID } });
    let err = '';
    p.stderr.on('data', (d) => { err += d; });
    p.on('close', (code) => resolve({ code, err }));
  });
}

test('two agents commit and push at the same time from one checkout: no foreign change', async (t) => {
  const { clone, root, remote } = setup(t);
  const results = [];
  for (let round = 0; round < 3; round++) {
    const ma = path.join(root, `ma${round}.txt`);
    const mb = path.join(root, `mb${round}.txt`);
    fs.writeFileSync(ma, `Agent A round ${round}\n`);
    fs.writeFileSync(mb, `Agent B round ${round}\n`);
    write(clone, `a/${round}.txt`, `A ${round}\n`);
    write(clone, `b/${round}.txt`, `B ${round}\n`);
    results.push(...await Promise.all([
      runCli(clone, ['--no-pull', '--attempts', '20', '-F', ma, '--', `a/${round}.txt`]),
      runCli(clone, ['--no-pull', '--attempts', '20', '-F', mb, '--', `b/${round}.txt`]),
    ]));
  }
  for (const r of results) assert.equal(r.code, 0, r.err);
  const shas = g(clone, 'rev-list', 'HEAD', '--not', 'HEAD~6').split('\n');
  assert.equal(shas.length, 6);
  for (const sha of shas) {
    const subject = g(clone, 'log', '-1', '--format=%s', sha);
    const [, who, round] = subject.match(/^Agent (A|B) round (\d)$/);
    assert.deepEqual(changed(clone, sha), [`A\t${who.toLowerCase()}/${round}.txt`], `commit ${subject}`);
  }
  assert.equal(g(clone, 'status', '--porcelain'), '');
  assert.equal(g(remote, 'rev-parse', 'main'), g(clone, 'rev-parse', 'HEAD'));
});
