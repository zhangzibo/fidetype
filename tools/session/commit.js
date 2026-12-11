#!/usr/bin/env node
// Safe commit helper for parallel agents (roadmap P2-49, open gap 335).
//
// Usage:
//   node tools/session/commit.js -F <message-file> [options] -- <path> [<path> ...]
//
// What it does, in order:
//   1. git pull --ff-only (skip with --no-pull).
//   2. Builds a FRESH private index (GIT_INDEX_FILE in the temp folder) from HEAD, right before the commit.
//   3. Stages the listed paths only (literal pathspecs, no globs). A listed directory covers the files under it.
//   4. Refuses the commit (exit 2) when the staged change against HEAD
//        - is empty,
//        - touches a path that is not in the list, or
//        - deletes a file that no --allow-delete entry names.
//   5. Writes the commit with plumbing (write-tree, commit-tree) and moves the branch with a compare-and-swap
//      (git update-ref <branch> <new> <old>). If another commit landed on the branch in the meantime, the swap
//      fails and the helper starts again at step 2 with a fresh index (up to --attempts times). So a stale
//      private index can never revert another agent's commit.
//   6. Deletes the private index. Syncs the shared index for the listed paths (git reset -q -- <paths>), so no
//      file is left staged.
//   7. git push (skip with --no-push). If the push is refused and the remote head is an ancestor of the local
//      head, it retries once. Otherwise it stops with exit 3 and does not force anything.
//
// Options:
//   -F, --file <path>        commit message file (required; UTF-8; first line = subject)
//   --allow-delete <path>    allow deletions under this listed path (repeatable)
//   --no-pull                do not pull first
//   --no-push                do not push after the commit
//   --dry-run                stop after the checks; print what would be committed
//   --attempts <n>           compare-and-swap attempts (default 5)
//
// Exit codes: 0 committed (or dry run passed), 1 usage or git error, 2 refused by a check, 3 push failed.
// Hooks: the helper uses plumbing, so commit hooks do not run (the repo has none). It signs the commit when
// commit.gpgSign is true.

'use strict';

const { spawnSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const crypto = require('node:crypto');

class Refusal extends Error {
  constructor(msg, code) { super(msg); this.exitCode = code; }
}

function git(args, { cwd, env, input, allowFail = false } = {}) {
  const r = spawnSync('git', args, {
    cwd, input, encoding: 'utf8', maxBuffer: 256 * 1024 * 1024,
    env: { ...process.env, GIT_LITERAL_PATHSPECS: '1', ...env },
  });
  if (r.error) throw new Refusal(`cannot run git: ${r.error.message}`, 1);
  if (r.status !== 0 && !allowFail) {
    throw new Refusal(`git ${args.join(' ')} failed (${r.status}):\n${(r.stderr || r.stdout || '').trim()}`, 1);
  }
  return r;
}

function parseArgs(argv) {
  const o = { file: null, allowDelete: [], pull: true, push: true, dryRun: false, attempts: 5, paths: [] };
  let i = 0;
  const need = (flag) => {
    if (i + 1 >= argv.length) throw new Refusal(`${flag} needs a value`, 1);
    return argv[++i];
  };
  for (; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--') { o.paths.push(...argv.slice(i + 1)); break; }
    else if (a === '-F' || a === '--file') o.file = need(a);
    else if (a === '--allow-delete') o.allowDelete.push(need(a));
    else if (a === '--no-pull') o.pull = false;
    else if (a === '--no-push') o.push = false;
    else if (a === '--dry-run') o.dryRun = true;
    else if (a === '--attempts') o.attempts = Number(need(a));
    else if (a === '-h' || a === '--help') o.help = true;
    else if (a.startsWith('-')) throw new Refusal(`unknown option ${a}`, 1);
    else o.paths.push(a);
  }
  if (!Number.isInteger(o.attempts) || o.attempts < 1) throw new Refusal('--attempts must be a positive integer', 1);
  return o;
}

// Make a path relative to the repo top, with forward slashes. Refuse paths outside the repo.
function normalise(top, cwd, p) {
  if (!p || typeof p !== 'string') throw new Refusal('empty path', 1);
  const abs = path.resolve(cwd, p);
  let rel = path.relative(top, abs);
  if (rel === '' ) throw new Refusal('the repository root is not allowed as a path; list the files', 1);
  if (rel.startsWith('..') || path.isAbsolute(rel)) throw new Refusal(`path outside the repository: ${p}`, 1);
  rel = rel.split(path.sep).join('/');
  if (rel === '.git' || rel.startsWith('.git/')) throw new Refusal(`path inside .git: ${p}`, 1);
  return rel;
}

function covered(file, list) {
  return list.some((p) => file === p || file.startsWith(p.endsWith('/') ? p : p + '/'));
}

// Staged changes against HEAD as [{status, path}], renames split into delete + add.
function stagedChanges(top, env, base) {
  const out = git(['diff', '--cached', '--no-renames', '--name-status', '-z', base], { cwd: top, env }).stdout;
  const parts = out.split('\0').filter((s) => s !== '');
  const res = [];
  for (let k = 0; k + 1 < parts.length; k += 2) res.push({ status: parts[k][0], path: parts[k + 1] });
  return res;
}

function checkChanges(changes, paths, allowDelete) {
  if (changes.length === 0) throw new Refusal('nothing to commit: the listed paths have no change against HEAD', 2);
  const foreign = changes.filter((c) => !covered(c.path, paths)).map((c) => c.path);
  if (foreign.length) {
    throw new Refusal(`refused: the staged change touches paths that are not in the list:\n  ${foreign.join('\n  ')}`, 2);
  }
  const deleted = changes.filter((c) => c.status === 'D' && !covered(c.path, allowDelete)).map((c) => c.path);
  if (deleted.length) {
    throw new Refusal(
      `refused: the staged change deletes files (name them with --allow-delete if this is intended):\n  ${deleted.join('\n  ')}`, 2);
  }
}

/**
 * Run the helper. `hooks.beforeSwap({top, base})` is a test seam: it runs after the commit object is written
 * and before the branch moves.
 */
function run(argv, { cwd = process.cwd(), log = (s) => process.stdout.write(s + '\n'), hooks = {} } = {}) {
  const o = parseArgs(argv);
  if (o.help) { log(fs.readFileSync(__filename, 'utf8').split('\n').slice(1, 35).map((l) => l.replace(/^\/\/ ?/, '')).join('\n')); return 0; }
  if (!o.file) throw new Refusal('a commit message file is required (-F <file>)', 1);
  if (o.paths.length === 0) throw new Refusal('list the paths to commit after --', 1);

  const top = git(['rev-parse', '--show-toplevel'], { cwd }).stdout.trim();
  const topAbs = path.resolve(top);
  const paths = [...new Set(o.paths.map((p) => normalise(topAbs, cwd, p)))];
  const allowDelete = o.allowDelete.map((p) => normalise(topAbs, cwd, p));
  const notListed = allowDelete.filter((p) => !covered(p, paths));
  if (notListed.length) throw new Refusal(`--allow-delete path is not under a listed path: ${notListed.join(', ')}`, 1);

  const msgFile = path.resolve(cwd, o.file);
  const message = fs.readFileSync(msgFile, 'utf8');
  if (!message.split('\n')[0].trim()) throw new Refusal('the commit message has an empty subject line', 1);

  const ref = git(['symbolic-ref', '-q', 'HEAD'], { cwd: top, allowFail: true }).stdout.trim();
  if (!ref) throw new Refusal('HEAD is detached; check out a branch first', 1);

  if (o.pull && !o.dryRun) {
    log('git pull --ff-only');
    git(['pull', '--ff-only', '-q'], { cwd: top });
  }

  const sign = git(['config', '--bool', 'commit.gpgSign'], { cwd: top, allowFail: true }).stdout.trim() === 'true';
  let committed = null;
  for (let attempt = 1; attempt <= o.attempts && !committed; attempt++) {
    const idx = path.join(os.tmpdir(), `fidetype-idx-${crypto.randomUUID()}.tmp`);
    const env = { GIT_INDEX_FILE: idx };
    try {
      const base = git(['rev-parse', '--verify', `${ref}^{commit}`], { cwd: top }).stdout.trim();
      git(['read-tree', base], { cwd: top, env });
      git(['add', '--all', '--', ...paths], { cwd: top, env });
      const changes = stagedChanges(top, env, base);
      checkChanges(changes, paths, allowDelete);
      log(git(['diff', '--cached', '--no-renames', '--stat', base], { cwd: top, env }).stdout.trimEnd());
      if (o.dryRun) { log('dry run: checks passed, nothing committed'); return 0; }
      const tree = git(['write-tree'], { cwd: top, env }).stdout.trim();
      const commit = git(['commit-tree', tree, '-p', base, '-F', msgFile, ...(sign ? ['-S'] : [])], { cwd: top }).stdout.trim();
      if (hooks.beforeSwap) hooks.beforeSwap({ top, base, attempt });
      const subject = message.split('\n')[0].trim();
      const swap = git(['update-ref', '-m', `commit (fidetype helper): ${subject}`, ref, commit, base], { cwd: top, allowFail: true });
      if (swap.status === 0) committed = commit;
      else log(`branch moved during the commit (attempt ${attempt}); rebuilding the private index from the new head`);
    } finally {
      fs.rmSync(idx, { force: true });
      fs.rmSync(idx + '.lock', { force: true });
    }
  }
  if (!committed) throw new Refusal(`the branch kept moving; no commit after ${o.attempts} attempts`, 1);

  // Sync the shared index for our paths only, so nothing stays staged and git status is clean for them.
  git(['reset', '-q', '--', ...paths], { cwd: top, allowFail: true });
  log(`committed ${committed.slice(0, 12)} on ${ref.replace('refs/heads/', '')}`);

  if (o.push) {
    log('git push');
    let p = git(['push', '-q'], { cwd: top, allowFail: true });
    if (p.status !== 0) {
      git(['fetch', '-q'], { cwd: top, allowFail: true });
      const anc = git(['merge-base', '--is-ancestor', '@{u}', 'HEAD'], { cwd: top, allowFail: true });
      if (anc.status === 0) p = git(['push', '-q'], { cwd: top, allowFail: true });
      if (p.status !== 0) {
        throw new Refusal(`push failed; the commit stays local. Do not force-push. Pull, check, push again.\n${(p.stderr || '').trim()}`, 3);
      }
    }
  }
  return 0;
}

if (require.main === module) {
  try {
    process.exitCode = run(process.argv.slice(2));
  } catch (e) {
    process.stderr.write(`commit.js: ${e.message}\n`);
    process.exitCode = e instanceof Refusal ? e.exitCode : 1;
  }
}

module.exports = { run, Refusal, parseArgs, checkChanges, covered };
