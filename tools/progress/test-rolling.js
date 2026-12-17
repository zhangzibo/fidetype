// Exercise the normal builder with small local Git snapshots and a working tracker.
'use strict';
const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'progress-rolling-'));
const builder = path.join(temp, 'tools', 'progress', 'build.js');
const dir = path.join(temp, 'wiki', 'progress');
const repo = path.join(temp, 'history.git');
const env = { ...process.env, HIP_VISIBLE_DEVICES: '-1', CUDA_VISIBLE_DEVICES: '-1', OMP_NUM_THREADS: '1' };
const git = (...args) => execFileSync('git', args, { cwd: temp, env, stdio: 'pipe' });
const row = (id, status, finished_at = null) => ({ id, status, finished_at, milestone: 'R', title: id });
const tracker = (tasks, completed_batches) => JSON.stringify({ milestones: [{ id: 'R', name: 'Research' }], tasks, completed_batches });
// The window crosses the Pacific fall clock change.
const end = '2026-11-01T12:00:00-08:00';
const cutoff = Date.parse(end) / 1000 - 86400;

function createHistory(target, snapshots) {
  git('init', '--bare', '--initial-branch=main', target);
  const input = snapshots.map(([time, tasks]) => {
    const file = tasks === null ? 'placeholder' : 'wiki/progress/tracker.json';
    const contents = tasks === null ? '' : tracker(tasks);
    return `commit refs/heads/main\ncommitter Fixture <> ${time} +0000\ndata 1\nx\nM 100644 inline ${file}\ndata ${Buffer.byteLength(contents)}\n${contents}\n\n`;
  }).join('');
  execFileSync('git', ['--git-dir', target, 'fast-import', '--quiet'], { cwd: temp, env, input });
}

function checkBar(page, label, earlier, recent, unfinished, blocked = 0) {
  const bar = page.match(new RegExp(`<div class="segments"[^>]*aria-label="${label}"[^>]*>`))?.[0];
  assert.ok(bar, label);
  const done = earlier + recent, total = done + unfinished;
  assert.ok(bar.includes(`grid-template-columns:${earlier}fr ${recent}fr 0fr 0fr 0fr 0fr ${unfinished}fr${blocked ? ` ${blocked}fr` : ''}"`));
  assert.ok(bar.includes(`aria-valuemax="${total}" aria-valuenow="${done}"`));
  assert.ok(bar.includes(`aria-valuetext="${done} of ${total} tasks done. Other done: ${earlier}, Finished in last 24 hours: ${recent}, Engineering: 0, Both: 0, Outside action: 0, Other project work: 0, Unclassified: ${unfinished}${blocked ? `, Externally blocked (not counted): ${blocked}` : ''}."`));
}

function render(gitDir, tasks, now = end, batches) {
  fs.writeFileSync(path.join(dir, 'tracker.json'), tracker(tasks, batches));
  execFileSync(process.execPath, [builder], {
    cwd: temp, env: { ...env, TZ: 'America/Los_Angeles', GIT_DIR: gitDir, PROGRESS_NOW: now, PROGRESS_NO_MERGE: '1' },
  });
  return fs.readFileSync(path.join(dir, 'index.html'), 'utf8');
}

try {
  fs.mkdirSync(path.dirname(builder), { recursive: true });
  fs.mkdirSync(dir, { recursive: true });
  fs.cpSync(__dirname, path.dirname(builder), { recursive: true });
  fs.mkdirSync(path.join(temp, 'wiki/questions'), { recursive: true });
  fs.writeFileSync(path.join(temp, 'wiki/questions/roadmap-standard.md'), '');

  const before = [row('old', 'done'), row('to-close', 'todo'), row('removed', 'todo'), row('reopen', 'done')];
  const committed = [...before, row('new-open', 'todo')];
  const working = [
    row('old', 'done', end), row('to-close', 'done', '2026-10-24T12:00:00'), row('reopen', 'todo', end),
    row('new-open', 'todo'), row('new-done', 'done'), row('new-blocked', 'externally_blocked', end),
    ...[row('local', 'done', '2026-10-31T12:00:01'), row('cutoff', 'done', '2026-10-31T20:00:00Z'),
      row('future', 'done', '2026-11-01T20:00:00.001Z')].map(task => ({ ...task, milestone: 'P1' })),
  ];

  createHistory(repo, [[cutoff - 10, []], [cutoff, before], [cutoff + 1, committed]]);
  const expected = /<strong>2<\/strong> tasks finished.*<strong>6<\/strong> tasks added/;
  const unknown = /Tasks added unavailable/;
  const page = render(repo, working);
  assert.match(page, expected);
  assert.match(page, /<time datetime="2026-11-01T20:00:00\.000Z">Nov 1, 2026, 12:00 PM PST<\/time>/);
  assert.match(page, /<details>\s*<summary>Milestones, timeline and task details/);
  checkBar(page, 'Overall completion', 4, 2, 2, 1);
  checkBar(page, 'Research &amp; decoding', 2, 1, 2, 1);
  checkBar(page, 'Standards &amp; SDKs', 2, 1, 0);
  assert.equal(page.match(/class="segments"/g).length, 3);
  assert.equal(page.match(/class="bar-legend"/g).length, 1);
  const hash = rev => git('--git-dir', repo, 'rev-parse', rev).toString().trim();
  const head = hash('HEAD'), previous = hash('HEAD^');
  const step = { parent: 'reopen', title: 'Check <one> & "two"', status: 'done' };
  const batch = { commit: head, finished_at: end, steps: [step] };
  const excluded = [
    null, {}, { ...batch, steps: null }, { ...batch, commit: null },
    ...['', 'HEAD', 'uncommitted', 'deadbeef', '0'.repeat(40), '<script>'].map(commit => ({ ...batch, commit })),
    ...[null, [end], 'bad', '2026-11-01', '2026-10-31T20:00:00Z', '2026-11-01T20:00:00.001Z']
      .map(finished_at => ({ ...batch, finished_at })),
    { ...batch, steps: [null, {}, { ...step, parent: 'missing' }, { ...step, status: 'in_progress' },
      { ...step, title: '  ' }, { ...step, title: 1 }] },
  ];
  assert.equal(render(repo, working, end, excluded), page);
  assert.equal(render(repo, working, end, {}), page);
  const batches = [...excluded, batch,
    { ...batch, commit: head.slice(0, 7).toUpperCase(), steps: [step, { ...step, parent: 'old' }] },
    { ...batch, commit: previous, finished_at: '2026-10-31T12:00:01' },
  ];
  const withSteps = render(repo, working, end, batches);
  const block = withSteps.match(/<div class="work-mix"><details><summary>3 steps done in committed batches<\/summary>.*?<\/details><\/div>/)?.[0];
  assert.ok(block);
  assert.ok(withSteps.indexOf(block) > withSteps.indexOf('<h2>Last 24 hours</h2>'));
  assert.equal(withSteps.replace(block + '\n      ', ''), page);
  for (const commit of [head, previous]) {
    assert.equal(block.split(`<code title="${commit}">${commit.slice(0, 8)}</code>`).length, 2);
  }
  assert.equal(block.match(/<li>reopen &middot; Check &lt;one&gt; &amp; &quot;two&quot; &middot; done<\/li>/g).length, 2);
  assert.ok(block.includes('<li>old &middot; Check &lt;one&gt;'));
  assert.doesNotMatch(block, /<one>/);
  assert.match(render(repo, working, end, [batch]), /<summary>1 step done in committed batches/);
  const futureRepo = path.join(temp, 'future.git');
  createHistory(futureRepo, [[cutoff, before], [cutoff + 86401, committed]]);
  const futureCommit = git('--git-dir', futureRepo, 'rev-parse', 'HEAD').toString().trim();
  const futurePage = render(futureRepo, working, end, [{ ...batch, commit: futureCommit }]);
  assert.doesNotMatch(futurePage, /done in committed batches/);
  // A real commit on an unmerged branch is not part of HEAD's history.
  execFileSync('git', ['--git-dir', repo, 'fast-import', '--quiet'], {
    cwd: temp, env, input: `commit refs/heads/side\ncommitter Fixture <> ${cutoff + 2} +0000\ndata 1\nx\n\n`,
  });
  assert.equal(render(repo, working, end, [{ ...batch, commit: hash('side') }]), page);
  assert.match(render(repo, before), /<strong>0<\/strong> tasks finished.*<strong>0<\/strong> tasks added/);
  const backfilled = render(repo, [row('to-close', 'done', '2026-10-30T10:00:00-08:00'),
    row('undated', 'done'), row('date-only', 'done', '2026-11-01'), row('invalid', 'done', 'bad')]);
  checkBar(backfilled, 'Overall completion', 4, 0, 0);
  assert.match(render(repo, working, new Date(cutoff * 1000).toISOString()), unknown);
  const noGit = render(path.join(temp, 'unavailable.git'), working);
  assert.equal(render(path.join(temp, 'unavailable.git'), working, end, [batch]), noGit);
  assert.match(noGit, unknown);
  assert.match(noGit, /<strong>2<\/strong> tasks finished/);

  for (const start of [cutoff - 10, cutoff + 1]) {
    const never = path.join(temp, `never-${start}.git`);
    createHistory(never, [[start, null]]);
    assert.match(render(never, working), unknown);
    const fresh = path.join(temp, `fresh-${start}.git`);
    createHistory(fresh, [[start, null], [cutoff + 2, before]]);
    assert.match(render(fresh, working), /<strong>9<\/strong> tasks added/);
  }

  for (const depth of [1, 2]) {
    const shallow = path.join(temp, `shallow-${depth}.git`);
    git('clone', '--bare', `--depth=${depth}`, pathToFileURL(repo).href, shallow);
    assert.match(render(shallow, working), depth === 1 ? unknown : expected);
  }
  console.log('Rolling progress checks passed.');
} finally {
  if (path.dirname(temp) === path.resolve(os.tmpdir()) && path.basename(temp).startsWith('progress-rolling-')) {
    fs.rmSync(temp, { recursive: true, force: true });
  }
}
