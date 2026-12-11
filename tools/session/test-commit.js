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
const ID = { GIT_AUTHOR_NAME: 'Test', GIT_AUTHOR_EMAIL: 'noreply@example.com',
  GIT_COMMITTER_NAME: 'Test', GIT_COMMITTER_EMAIL: 'noreply@example.com' };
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

// ---- Cases from the cold review of the first version -------------------------------------------------------------

test('with core.ignorecase the listed path is mapped to its real case', (t) => {
  const { clone, msg } = setup(t);
  g(clone, 'config', 'core.ignorecase', 'true');
  write(clone, 'pkg/m.py', 'm v2\n');
  assert.equal(run(['--no-push', '-F', msg, '--', 'PKG/M.py'], { cwd: clone, ...quiet }), 0);
  assert.deepEqual(changed(clone), ['M\tpkg/m.py']);
  assert.equal(g(clone, 'status', '--porcelain'), '');
});

test('a listed folder does not add new files; a new file listed by its own path is added', (t) => {
  const { clone, msg } = setup(t);
  write(clone, 'pkg/m.py', 'm v2\n');
  write(clone, 'pkg/other.py', 'another agent, half done\n');
  assert.throws(() => run(['--no-push', '-F', msg, '--', 'pkg'], { cwd: clone, ...quiet }),
    (e) => e.exitCode === 2 && /add new files[\s\S]*pkg\/other\.py/.test(e.message));
  write(clone, 'pkg/mine.py', 'mine\n');
  assert.throws(() => run(['--no-push', '-F', msg, '--', 'pkg', 'pkg/mine.py'], { cwd: clone, ...quiet }),
    (e) => e.exitCode === 2 && /pkg\/other\.py/.test(e.message) && !/pkg\/mine\.py/.test(e.message));
  fs.rmSync(path.join(clone, 'pkg', 'other.py'));
  assert.equal(run(['--no-push', '-F', msg, '--', 'pkg', 'pkg/mine.py'], { cwd: clone, ...quiet }), 0);
  assert.deepEqual(changed(clone).sort(), ['A\tpkg/mine.py', 'M\tpkg/m.py']);
});

test('an inherited GIT_INDEX_FILE does not leak into pull, reset or push', (t) => {
  const { clone, msg, seed, root } = setup(t);
  write(seed, 'b.txt', 'b from remote\n');
  g(seed, 'commit', '-q', '-am', 'remote change');
  g(seed, 'push', '-q');
  write(clone, 'a.txt', 'a v2\n');
  const stale = path.join(root, 'stale.idx');
  spawnSync('git', ['read-tree', 'HEAD'], { cwd: clone, env: { ...process.env, GIT_INDEX_FILE: stale } });
  const old = process.env.GIT_INDEX_FILE;
  process.env.GIT_INDEX_FILE = stale;
  try {
    assert.equal(run(['-F', msg, '--', 'a.txt'], { cwd: clone, ...quiet }), 0);
  } finally {
    if (old === undefined) delete process.env.GIT_INDEX_FILE; else process.env.GIT_INDEX_FILE = old;
  }
  assert.equal(g(clone, 'status', '--porcelain'), '');
  assert.equal(g(clone, 'diff', '--cached', '--name-only'), '');
  assert.deepEqual(changed(clone), ['M\ta.txt']);
  assert.equal(g(clone, 'log', '-1', '--format=%s', 'HEAD^'), 'remote change');
});

test('the message is cleaned (BOM, CRLF) and a missing trailer gives a warning', (t) => {
  const { clone, root } = setup(t);
  const msg = path.join(root, 'crlf.txt');
  fs.writeFileSync(msg, '﻿Subj\r\n\r\nBody  \r\n\r\n');
  write(clone, 'a.txt', 'a v2\n');
  const warns = [];
  assert.equal(run(['--no-push', '-F', msg, '--', 'a.txt'], { cwd: clone, log: () => {}, warn: (s) => warns.push(s) }), 0);
  const raw = g(clone, 'cat-file', 'commit', 'HEAD');
  assert.ok(raw.endsWith('\n\nSubj\n\nBody'), JSON.stringify(raw.slice(-20)));
  assert.ok(!raw.includes('\r') && !raw.includes('﻿'));
  assert.ok(warns.some((w) => /Co-Authored-By/.test(w)));
  fs.writeFileSync(msg, 'Subj\n\nBody\n\nCo-Authored-By: Tool <noreply@example.com>\n');
  write(clone, 'a.txt', 'a v3\n');
  warns.length = 0;
  assert.equal(run(['--no-push', '-F', msg, '--', 'a.txt'], { cwd: clone, log: () => {}, warn: (s) => warns.push(s) }), 0);
  assert.deepEqual(warns, []);
});

test('a pull that would overwrite a listed local change stops before any commit', (t) => {
  const { clone, msg, seed } = setup(t);
  write(seed, 'a.txt', 'a from remote\n');
  g(seed, 'commit', '-q', '-am', 'remote a');
  g(seed, 'push', '-q');
  const head = g(clone, 'rev-parse', 'HEAD');
  write(clone, 'a.txt', 'local\n');
  assert.throws(() => run(['-F', msg, '--', 'a.txt'], { cwd: clone, ...quiet }),
    (e) => e.exitCode === 1 && /pull --ff-only failed; nothing was committed/.test(e.message));
  assert.equal(g(clone, 'rev-parse', 'HEAD'), head);
  assert.equal(fs.readFileSync(path.join(clone, 'a.txt'), 'utf8'), 'local\n');
});

// Every file under the work tree (except .git) with its content.
function snapshotTree(dir, rel = '', out = {}) {
  for (const e of fs.readdirSync(path.join(dir, rel), { withFileTypes: true })) {
    const r = rel ? rel + '/' + e.name : e.name;
    if (r === '.git') continue;
    if (e.isDirectory()) snapshotTree(dir, r, out);
    else out[r] = fs.readFileSync(path.join(dir, r), 'utf8');
  }
  return out;
}

// Another agent commits in the seed clone and pushes.
function other(seed, fn) {
  fn(seed);
  g(seed, 'add', '-A');
  g(seed, 'commit', '-q', '-m', 'other agent');
  g(seed, 'push', '-q');
}

// Push-refusal cases from the review of the removed automatic rebuild. Each must end in exit 3, with the branch at
// our one commit, the work tree byte for byte as before, nothing staged and the remote unchanged.
const refusal = [
  ['R1 ours adds file x, theirs adds x/y', (s) => write(s, 'x/y', 't\n'), (c) => write(c, 'x', 'o\n'), 'x'],
  ['R2 ours adds d/f, theirs adds file d', (s) => write(s, 'd', 't\n'), (c) => write(c, 'd/f', 'o\n'), 'd/f'],
  ['R3 theirs adds nd/f, untracked local file nd', (s) => write(s, 'nd/f', 't\n'),
    (c) => { write(c, 'nd', 'junk\n'); write(c, 'a.txt', 'a v2\n'); }, 'a.txt'],
  ['R4 theirs edits b, another agent has an unstaged edit on b', (s) => write(s, 'b.txt', 'b2\n'),
    (c) => { write(c, 'b.txt', 'b LOCAL\n'); write(c, 'a.txt', 'a v2\n'); }, 'a.txt'],
  ['R5 theirs deletes b', (s) => fs.rmSync(path.join(s, 'b.txt')), (c) => write(c, 'a.txt', 'a v2\n'), 'a.txt'],
  ['R7 theirs renames b.txt to B.txt', (s) => g(s, 'mv', 'b.txt', 'B.txt'), (c) => write(c, 'a.txt', 'a v2\n'), 'a.txt'],
];
for (const [name, theirs, ours, listed] of refusal) {
  test(`push refused, nothing changed: ${name}`, (t) => {
    const { clone, msg, seed, remote } = setup(t);
    other(seed, theirs);
    const remoteHead = g(remote, 'rev-parse', 'main');
    const base = g(clone, 'rev-parse', 'HEAD');
    ours(clone);
    const before = snapshotTree(clone);
    assert.throws(() => run(['--no-pull', '-F', msg, '--', listed], { cwd: clone, ...quiet }),
      (e) => e.exitCode === 3 && /git pull --rebase/.test(e.message) && /nothing else changed/.test(e.message));
    const head = g(clone, 'rev-parse', 'HEAD');
    assert.equal(g(clone, 'rev-parse', 'HEAD^'), base, 'one local commit on the old head');
    assert.deepEqual(changed(clone).map((l) => l.split('\t')[1]), [listed]);
    assert.deepEqual(snapshotTree(clone), before, 'no file lost or changed');
    assert.equal(g(clone, 'diff', '--cached', '--name-only', 'HEAD'), '', 'nothing staged');
    assert.equal(g(remote, 'rev-parse', 'main'), remoteHead);
    // --push-only on the diverged branch also stops with exit 3 and changes nothing.
    assert.throws(() => run(['--push-only'], { cwd: clone, ...quiet }),
      (e) => e.exitCode === 3 && /1 commit\(s\) that the remote does not have/.test(e.message));
    assert.equal(g(clone, 'rev-parse', 'HEAD'), head);
    assert.deepEqual(snapshotTree(clone), before);
    assert.equal(g(remote, 'rev-parse', 'main'), remoteHead);
  });
}

test('the next run after exit 3 names the recovery at the pull', (t) => {
  const { clone, msg, seed } = setup(t);
  other(seed, (s) => write(s, 'b.txt', 'b2\n'));
  write(clone, 'a.txt', 'a v2\n');
  assert.throws(() => run(['--no-pull', '-F', msg, '--', 'a.txt'], { cwd: clone, ...quiet }), (e) => e.exitCode === 3);
  write(clone, 'pkg/m.py', 'm v2\n');
  assert.throws(() => run(['-F', msg, '--', 'pkg/m.py'], { cwd: clone, ...quiet }),
    (e) => e.exitCode === 1 && /nothing was committed/.test(e.message) && /git pull --rebase/.test(e.message));
});

test('--push-only pushes local commits when the remote head is an ancestor', (t) => {
  const { clone, msg, remote } = setup(t);
  write(clone, 'a.txt', 'a v2\n');
  assert.equal(run(['--no-push', '-F', msg, '--', 'a.txt'], { cwd: clone, ...quiet }), 0);
  assert.notEqual(g(remote, 'rev-parse', 'main'), g(clone, 'rev-parse', 'HEAD'));
  assert.equal(run(['--push-only'], { cwd: clone, ...quiet }), 0);
  assert.equal(g(remote, 'rev-parse', 'main'), g(clone, 'rev-parse', 'HEAD'));
});

test('--push-only behind the remote with no local commit: nothing to push, nothing changed (R6)', (t) => {
  const { clone, seed, remote } = setup(t);
  other(seed, (s) => write(s, 'b.txt', 'b2\n'));
  const head = g(clone, 'rev-parse', 'HEAD');
  const before = snapshotTree(clone);
  const logs = [];
  assert.equal(run(['--push-only'], { cwd: clone, log: (s) => logs.push(s) }), 0);
  assert.ok(logs.some((l) => /nothing to push: the local branch has no new commits and is 1 commit\(s\) behind/.test(l)), logs.join('\n'));
  assert.ok(!logs.some((l) => /more than one commit/.test(l)));
  assert.equal(g(clone, 'rev-parse', 'HEAD'), head);
  assert.deepEqual(snapshotTree(clone), before);
  assert.notEqual(g(remote, 'rev-parse', 'main'), head);
});

test('a rename needs both names listed and --allow-delete for the old one', (t) => {
  const { clone, msg } = setup(t);
  fs.renameSync(path.join(clone, 'b.txt'), path.join(clone, 'c.txt'));
  assert.equal(run(['--no-push', '-F', msg, '--', 'c.txt'], { cwd: clone, ...quiet }), 0);
  assert.deepEqual(changed(clone), ['A\tc.txt']);
  assert.equal(g(clone, 'status', '--porcelain'), 'D b.txt'); // only the listed path; the deletion stays unstaged
  assert.throws(() => run(['--no-push', '-F', msg, '--', 'b.txt'], { cwd: clone, ...quiet }), (e) => e.exitCode === 2);
  assert.equal(run(['--no-push', '-F', msg, '--allow-delete', 'b.txt', '--', 'b.txt'], { cwd: clone, ...quiet }), 0);
  assert.equal(g(clone, 'status', '--porcelain'), '');
});

test('a detached HEAD is refused', (t) => {
  const { clone, msg } = setup(t);
  g(clone, 'checkout', '-q', '--detach');
  write(clone, 'a.txt', 'a v2\n');
  assert.throws(() => run(['--no-push', '-F', msg, '--', 'a.txt'], { cwd: clone, ...quiet }),
    (e) => e.exitCode === 1 && /detached/.test(e.message));
});

test('the work-tree content is committed when the shared index stages other content', (t) => {
  const { clone, msg } = setup(t);
  write(clone, 'a.txt', 'staged\n');
  g(clone, 'add', 'a.txt');
  write(clone, 'a.txt', 'worktree\n');
  assert.equal(run(['--no-push', '-F', msg, '--', 'a.txt'], { cwd: clone, ...quiet }), 0);
  assert.equal(g(clone, 'show', 'HEAD:a.txt'), 'worktree');
  assert.equal(g(clone, 'status', '--porcelain'), '');
});

test('the shared-index reset waits for a busy index.lock', (t) => {
  const { clone, msg } = setup(t);
  write(clone, 'a.txt', 'a v2\n');
  const lock = path.join(clone, '.git', 'index.lock');
  const hooks = { beforeReset: ({ attempt }) => {
    if (attempt === 1) fs.writeFileSync(lock, '');
    if (attempt === 3) fs.rmSync(lock);
  } };
  assert.equal(run(['--no-push', '-F', msg, '--', 'a.txt'], { cwd: clone, ...quiet, hooks }), 0);
  assert.equal(g(clone, 'status', '--porcelain'), '');
});

test('a reset that keeps failing exits 4 with the exact command', (t) => {
  const { clone, msg } = setup(t);
  write(clone, 'a.txt', 'a v2\n');
  const lock = path.join(clone, '.git', 'index.lock');
  const head = g(clone, 'rev-parse', 'HEAD');
  const hooks = { resetSleepMs: 1, beforeReset: () => fs.writeFileSync(lock, '') };
  assert.throws(() => run(['--no-push', '-F', msg, '--', 'a.txt'], { cwd: clone, ...quiet, hooks }),
    (e) => e.exitCode === 4 && /git reset -q -- a\.txt/.test(e.message));
  fs.rmSync(lock);
  assert.notEqual(g(clone, 'rev-parse', 'HEAD'), head, 'the commit is made');
  g(clone, 'reset', '-q', '--', 'a.txt');
  assert.equal(g(clone, 'status', '--porcelain'), '');
});

test('names that start with two dots are inside the repository', (t) => {
  const { clone, msg } = setup(t);
  write(clone, '..foo', 'x\n');
  assert.equal(run(['--no-push', '-F', msg, '--', '..foo'], { cwd: clone, ...quiet }), 0);
  assert.deepEqual(changed(clone), ['A\t..foo']);
});

test('dry run says it does not pull', (t) => {
  const { clone, msg } = setup(t);
  write(clone, 'a.txt', 'a v2\n');
  const logs = [];
  assert.equal(run(['--dry-run', '-F', msg, '--', 'a.txt'], { cwd: clone, log: (s) => logs.push(s) }), 0);
  assert.ok(logs.some((l) => /no pull/.test(l)));
});

test('the commit is signed when commit.gpgSign is true (SSH key)', (t) => {
  const { clone, msg, root } = setup(t);
  const key = path.join(root, 'key');
  const kg = spawnSync('ssh-keygen', ['-q', '-t', 'ed25519', '-N', '', '-f', key], { encoding: 'utf8' });
  if (kg.error || kg.status !== 0) { t.skip('ssh-keygen is not available'); return; }
  g(clone, 'config', 'gpg.format', 'ssh');
  g(clone, 'config', 'user.signingkey', key.split(path.sep).join('/'));
  g(clone, 'config', 'commit.gpgSign', 'true');
  write(clone, 'a.txt', 'a v2\n');
  assert.equal(run(['--no-push', '-F', msg, '--', 'a.txt'], { cwd: clone, ...quiet }), 0);
  assert.match(g(clone, 'cat-file', 'commit', 'HEAD'), /^gpgsig -----BEGIN SSH SIGNATURE-----/m);
});
