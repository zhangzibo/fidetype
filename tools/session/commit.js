#!/usr/bin/env node
// Safe commit helper for the Git publisher (roadmap P2-49, open gap 335).
// The publisher is the orchestrator, or a single CLI agent that works alone. Worker subagents do not run it:
// they leave their changes unstaged.
//
// Usage:
//   node tools/session/commit.js -F <message-file> [options] -- <path> [<path> ...]
//   node tools/session/commit.js --push-only          (push existing local commits; see the option below)
//
// What it does, in order:
//   1. git pull --ff-only (skip with --no-pull; --dry-run does not pull and checks against the current HEAD).
//   2. Builds a FRESH private index (GIT_INDEX_FILE in the temp folder) from HEAD, right before the commit.
//   3. Stages the listed paths only (literal pathspecs, no globs). A listed folder covers the changed and deleted
//      tracked files under it. A NEW file must be listed by its own path: a folder never adds new files, because
//      they can be another agent's unfinished work.
//   4. Refuses the commit (exit 2) when the staged change against HEAD
//        - is empty,
//        - touches a path that is not in the list,
//        - adds a new file that is not listed by its own path, or
//        - deletes a file that no --allow-delete entry names.
//   5. Writes the commit with plumbing (write-tree, commit-tree) and moves the branch with a compare-and-swap
//      (git update-ref <branch> <new> <old>). If another commit landed on the branch in the meantime, the swap
//      fails and the helper starts again at step 2 with a fresh index (up to --attempts times). So a stale
//      private index can never revert another agent's commit.
//   6. Deletes the private index. Syncs the shared index for the listed paths (git reset -q -- <paths>), so no
//      file is left staged. It retries while .git/index.lock is busy. If the reset still fails, it stops with
//      exit 4 and prints the exact command to run. Crash window: if the process dies between steps 5 and 6, the
//      shared index shows the listed paths as a staged revert ("MM"); run `git reset -q -- <paths>`.
//   7. git push (skip with --no-push). It retries only when the remote head is an ancestor of the local head.
//      If the remote has commits that the local branch lacks, it stops with exit 3: the branch, the work tree and
//      the shared index stay unchanged, and it prints the recovery (stop the other agents, git pull --rebase, check,
//      push). It never forces.
//
// Options:
//   -F, --file <path>        commit message file (required; UTF-8; first line = subject). The helper strips a
//                            BOM, converts CRLF to LF and warns when no Co-Authored-By trailer is present.
//   --allow-delete <path>    allow deletions under this listed path (repeatable)
//   --no-pull                do not pull first
//   --no-push                do not push after the commit
//   --push-only              push existing local commits, only when the remote head is an ancestor of the local
//                            head; no new commit. A diverged branch stops with exit 3 and nothing changes.
//   --dry-run                stop after the checks; print what would be committed (no pull)
//   --attempts <n>           compare-and-swap attempts (default 5)
//
// Paths: with core.ignorecase=true (Windows, macOS) the helper maps each listed path to its real case.
// Exit codes: 0 done, 1 usage or git error, 2 refused by a check, 3 push failed (commit stays local),
// 4 commit made but the shared index could not be synced.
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

// Variables that redirect git to another index, repository or work tree. An inherited value would make the pull,
// reset or push act on the wrong index and stage reverts. The helper strips them from every call.
const REDIRECT_VARS = ['GIT_INDEX_FILE', 'GIT_DIR', 'GIT_WORK_TREE', 'GIT_PREFIX', 'GIT_COMMON_DIR',
  'GIT_OBJECT_DIRECTORY', 'GIT_ALTERNATE_OBJECT_DIRECTORIES', 'GIT_NAMESPACE'];

function baseEnv() {
  const env = { ...process.env };
  for (const k of Object.keys(env)) if (REDIRECT_VARS.includes(k.toUpperCase())) delete env[k];
  env.GIT_LITERAL_PATHSPECS = '1';
  return env;
}

function git(args, { cwd, env, input, allowFail = false } = {}) {
  const r = spawnSync('git', args, {
    cwd, input, encoding: 'utf8', maxBuffer: 256 * 1024 * 1024, env: { ...baseEnv(), ...env },
  });
  if (r.error) throw new Refusal(`cannot run git: ${r.error.message}`, 1);
  if (r.status !== 0 && !allowFail) {
    throw new Refusal(`git ${args.join(' ')} failed (${r.status}):\n${(r.stderr || r.stdout || '').trim()}`, 1);
  }
  return r;
}

function sleep(ms) { Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms); }

function parseArgs(argv) {
  const o = { file: null, allowDelete: [], pull: true, push: true, pushOnly: false, dryRun: false, attempts: 5, paths: [] };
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
    else if (a === '--push-only') o.pushOnly = true;
    else if (a === '--dry-run') o.dryRun = true;
    else if (a === '--attempts') o.attempts = Number(need(a));
    else if (a === '-h' || a === '--help') o.help = true;
    else if (a.startsWith('-')) throw new Refusal(`unknown option ${a}`, 1);
    else o.paths.push(a);
  }
  if (!Number.isInteger(o.attempts) || o.attempts < 1) throw new Refusal('--attempts must be a positive integer', 1);
  return o;
}

// Clean a commit message: no BOM, LF line ends, no trailing blank lines, one final newline.
function cleanMessage(text) {
  let s = text.replace(/^﻿/, '').replace(/\r\n?/g, '\n');
  s = s.split('\n').map((l) => l.replace(/[ \t]+$/, '')).join('\n').replace(/\n+$/, '');
  return s + '\n';
}

// Real-case relative path (forward slashes) of `rel` under `top` when the file system ignores case.
function realCase(top, rel, headFiles) {
  const parts = rel.split('/');
  let dir = top;
  const out = [];
  for (let k = 0; k < parts.length; k++) {
    let names;
    try { names = fs.readdirSync(dir); } catch { names = null; }
    const hit = names && (names.find((n) => n === parts[k]) || names.find((n) => n.toLowerCase() === parts[k].toLowerCase()));
    if (!hit) {
      // Not on disk (for example a deleted file): take the case from HEAD.
      const low = rel.toLowerCase();
      const m = headFiles().find((f) => f.toLowerCase() === low || f.toLowerCase().startsWith(low + '/'));
      return m ? m.slice(0, rel.length) : rel;
    }
    out.push(hit);
    dir = path.join(dir, hit);
  }
  return out.join('/');
}

// Make a path relative to the repo top, with forward slashes. Refuse paths outside the repo.
function normalise(top, cwd, p) {
  if (!p || typeof p !== 'string') throw new Refusal('empty path', 1);
  const abs = path.resolve(cwd, p);
  let rel = path.relative(top, abs);
  if (rel === '') throw new Refusal('the repository root is not allowed as a path; list the files', 1);
  if (rel === '..' || rel.startsWith('..' + path.sep) || path.isAbsolute(rel)) {
    throw new Refusal(`path outside the repository: ${p}`, 1);
  }
  rel = rel.split(path.sep).join('/');
  if (rel.toLowerCase() === '.git' || rel.toLowerCase().startsWith('.git/')) throw new Refusal(`path inside .git: ${p}`, 1);
  return rel;
}

function covered(file, list, ignoreCase = false) {
  const f = ignoreCase ? file.toLowerCase() : file;
  return list.some((p0) => {
    const p = ignoreCase ? p0.toLowerCase() : p0;
    return f === p || f.startsWith(p.endsWith('/') ? p : p + '/');
  });
}

function exact(file, list, ignoreCase = false) {
  return list.some((p) => (ignoreCase ? p.toLowerCase() === file.toLowerCase() : p === file));
}

// Changes between two trees or a tree and the index, as [{status, path}]; renames are split into delete + add.
function parseNameStatus(out) {
  const parts = out.split('\0').filter((s) => s !== '');
  const res = [];
  for (let k = 0; k + 1 < parts.length; k += 2) res.push({ status: parts[k][0], path: parts[k + 1] });
  return res;
}

function stagedChanges(top, env, base) {
  return parseNameStatus(git(['diff', '--cached', '--no-renames', '--name-status', '-z', base], { cwd: top, env }).stdout);
}

function checkChanges(changes, paths, allowDelete, ignoreCase = false) {
  if (changes.length === 0) throw new Refusal('nothing to commit: the listed paths have no change against HEAD', 2);
  const foreign = changes.filter((c) => !covered(c.path, paths, ignoreCase)).map((c) => c.path);
  if (foreign.length) {
    throw new Refusal(`refused: the staged change touches paths that are not in the list:\n  ${foreign.join('\n  ')}`, 2);
  }
  const added = changes.filter((c) => c.status === 'A' && !exact(c.path, paths, ignoreCase)).map((c) => c.path);
  if (added.length) {
    throw new Refusal(
      'refused: a listed folder would add new files. New files can be another agent\'s work; list each new file '
      + `by its own path:\n  ${added.join('\n  ')}`, 2);
  }
  const deleted = changes.filter((c) => c.status === 'D' && !covered(c.path, allowDelete, ignoreCase)).map((c) => c.path);
  if (deleted.length) {
    throw new Refusal(
      `refused: the staged change deletes files (name them with --allow-delete if this is intended):\n  ${deleted.join('\n  ')}`, 2);
  }
}

// Sync the shared index for `paths` to HEAD. Retry while another git process holds .git/index.lock.
function syncSharedIndex(top, paths, hooks, log) {
  const cmd = `git reset -q -- ${paths.map((p) => (/[\s"'$`*?]/.test(p) ? `"${p}"` : p)).join(' ')}`;
  let last = '';
  for (let attempt = 1; attempt <= 40; attempt++) {
    if (hooks.beforeReset) hooks.beforeReset({ top, attempt });
    const r = git(['reset', '-q', '--', ...paths], { cwd: top, allowFail: true });
    const left = git(['diff', '--cached', '--name-only', 'HEAD', '--', ...paths], { cwd: top, allowFail: true });
    if (r.status === 0 && left.status === 0 && left.stdout.trim() === '') return;
    last = (r.stderr || '').trim();
    if (!/index\.lock/.test(last)) break;
    if (attempt === 1) log('the shared index is locked by another git process; waiting');
    sleep(hooks.resetSleepMs ?? 250);
  }
  throw new Refusal(
    '!!! THE COMMIT IS MADE, BUT THE SHARED INDEX STILL STAGES A REVERT OF IT !!!\n'
    + 'A later plain "git commit" would undo the change. Run this now, then check "git status":\n'
    + `  ${cmd}\n${last}`, 4);
}

const RECOVERY = 'Recovery: stop the other agents, run "git pull --rebase", check the result, then run '
  + '"git push" or "node tools/session/commit.js --push-only". Never force-push.';

// Push the local branch. Retry only when the remote head is an ancestor of the local head (a race with another
// push of the same commits). Otherwise stop with exit 3; the branch, the work tree and the shared index stay as
// they are (only the remote-tracking ref is fetched).
function pushOrStop(top, log) {
  let reason = '';
  for (let attempt = 1; attempt <= 3; attempt++) {
    log('git push');
    const p = git(['push', '-q'], { cwd: top, allowFail: true });
    if (p.status === 0) return;
    reason = (p.stderr || '').trim();
    git(['fetch', '-q'], { cwd: top, allowFail: true });
    const anc = git(['merge-base', '--is-ancestor', '@{u}', 'HEAD'], { cwd: top, allowFail: true });
    if (anc.status !== 0) {
      reason = `the remote has commits that the local branch does not have.
${reason}`;
      break;
    }
  }
  throw new Refusal(`push failed; the commit stays local and nothing else changed.
${RECOVERY}
${reason}`, 3);
}

// --push-only: push existing local commits, only when the remote head is an ancestor of the local head.
function pushOnly(top, log) {
  git(['fetch', '-q'], { cwd: top, allowFail: true });
  const up = git(['rev-parse', '--verify', '-q', '@{u}'], { cwd: top, allowFail: true }).stdout.trim();
  if (!up) throw new Refusal('the branch has no upstream; nothing was pushed', 1);
  const ahead = Number(git(['rev-list', '--count', '@{u}..HEAD'], { cwd: top }).stdout.trim());
  const behind = Number(git(['rev-list', '--count', 'HEAD..@{u}'], { cwd: top }).stdout.trim());
  if (ahead === 0) {
    log(behind === 0 ? 'nothing to push: the local branch equals the remote'
      : `nothing to push: the local branch has no new commits and is ${behind} commit(s) behind the remote; run "git pull --ff-only"`);
    return;
  }
  if (behind > 0) {
    throw new Refusal(`not pushed: the local branch has ${ahead} commit(s) that the remote does not have, and the remote has `
      + `${behind} commit(s) that the local branch does not have. Nothing changed.
${RECOVERY}`, 3);
  }
  pushOrStop(top, log);
}

/**
 * Run the helper. Test seams: `hooks.beforeSwap({top, base, attempt})` runs after the commit object is written
 * and before the branch moves; `hooks.beforeReset({top, attempt})` runs before each shared-index reset;
 * `hooks.resetSleepMs` shortens the wait between reset attempts.
 */
function run(argv, { cwd = process.cwd(), log = (s) => process.stdout.write(s + '\n'), warn = (s) => process.stderr.write(s + '\n'), hooks = {} } = {}) {
  const o = parseArgs(argv);
  if (o.help) { log(fs.readFileSync(__filename, 'utf8').split('\n').slice(1, 51).map((l) => l.replace(/^\/\/ ?/, '')).join('\n')); return 0; }

  const top = path.resolve(git(['rev-parse', '--show-toplevel'], { cwd }).stdout.trim());
  const ref = git(['symbolic-ref', '-q', 'HEAD'], { cwd: top, allowFail: true }).stdout.trim();
  if (!ref) throw new Refusal('HEAD is detached; check out a branch first', 1);

  if (o.pushOnly) {
    if (o.file || o.paths.length || o.dryRun || !o.push) throw new Refusal('--push-only takes no message, paths, --dry-run or --no-push', 1);
    pushOnly(top, log);
    return 0;
  }
  if (!o.file) throw new Refusal('a commit message file is required (-F <file>)', 1);
  if (o.paths.length === 0) throw new Refusal('list the paths to commit after --', 1);

  const ignoreCase = git(['config', '--bool', 'core.ignorecase'], { cwd: top, allowFail: true }).stdout.trim() === 'true';
  let headList = null;
  const headFiles = () => (headList ??= git(['ls-tree', '-r', '-z', '--name-only', '--full-tree', 'HEAD'], { cwd: top, allowFail: true })
    .stdout.split('\0').filter(Boolean));
  const fix = (p) => {
    const rel = normalise(top, cwd, p);
    return ignoreCase ? realCase(top, rel, headFiles) : rel;
  };
  const paths = [...new Set(o.paths.map(fix))];
  const allowDelete = o.allowDelete.map(fix);
  const notListed = allowDelete.filter((p) => !covered(p, paths, ignoreCase));
  if (notListed.length) throw new Refusal(`--allow-delete path is not under a listed path: ${notListed.join(', ')}`, 1);

  const message = cleanMessage(fs.readFileSync(path.resolve(cwd, o.file), 'utf8'));
  const subject = message.split('\n')[0].trim();
  if (!subject) throw new Refusal('the commit message has an empty subject line', 1);
  if (!/^Co-Authored-By: .+$/im.test(message)) warn('warning: the commit message has no Co-Authored-By trailer');

  if (o.dryRun) log('dry run: no pull; the checks use the current HEAD');
  else if (o.pull) {
    log('git pull --ff-only');
    const p = git(['pull', '--ff-only', '-q'], { cwd: top, allowFail: true });
    if (p.status !== 0) {
      throw new Refusal(`git pull --ff-only failed; nothing was committed.\n${(p.stderr || '').trim()}\n`
        + 'If an earlier push failed (exit 3), follow its recovery first: stop the other agents, run "git pull --rebase", '
        + 'check the result, then push.', 1);
    }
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
      checkChanges(stagedChanges(top, env, base), paths, allowDelete, ignoreCase);
      log(git(['diff', '--cached', '--no-renames', '--stat', base], { cwd: top, env }).stdout.trimEnd());
      if (o.dryRun) { log('dry run: checks passed, nothing committed'); return 0; }
      const tree = git(['write-tree'], { cwd: top, env }).stdout.trim();
      const commit = git(['commit-tree', tree, '-p', base, ...(sign ? ['-S'] : [])], { cwd: top, input: message }).stdout.trim();
      if (hooks.beforeSwap) hooks.beforeSwap({ top, base, attempt });
      const swap = git(['update-ref', '-m', `commit (fidetype helper): ${subject}`, ref, commit, base], { cwd: top, allowFail: true });
      if (swap.status === 0) committed = commit;
      else log(`branch moved during the commit (attempt ${attempt}); rebuilding the private index from the new head`);
    } finally {
      fs.rmSync(idx, { force: true });
      fs.rmSync(idx + '.lock', { force: true });
    }
  }
  if (!committed) throw new Refusal(`the branch kept moving; no commit after ${o.attempts} attempts`, 1);

  // Sync the shared index for our paths only, so nothing stays staged and no revert is staged.
  syncSharedIndex(top, paths, hooks, log);
  log(`committed ${committed.slice(0, 12)} on ${ref.replace('refs/heads/', '')}`);

  if (o.push) pushOrStop(top, log);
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

module.exports = { run, Refusal, parseArgs, checkChanges, covered, cleanMessage, normalise };
