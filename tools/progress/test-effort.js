// Render a disposable tracker through the normal offline dashboard entry point.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { execFileSync } = require('node:child_process');

const root = fs.mkdtempSync(path.join(os.tmpdir(), 'progress-effort-'));
const tool = path.join(root, 'tools/progress/build.js');
const dir = path.join(root, 'wiki/progress');
fs.mkdirSync(path.dirname(tool), { recursive: true });
fs.mkdirSync(dir, { recursive: true });
fs.cpSync(__dirname, path.dirname(tool), { recursive: true });
fs.mkdirSync(path.join(root, 'wiki/questions'), { recursive: true });
fs.writeFileSync(path.join(root, 'wiki/questions/roadmap-standard.md'), '');
const milestones = [{ id: 'R', name: 'Research' }, { id: 'P2', name: 'SDKs' }];
const env = { ...process.env, PROGRESS_NO_MERGE: '1', PROGRESS_NOW: '2026-12-07T12:00:00-08:00' };

function render(tasks) {
  fs.writeFileSync(path.join(dir, 'tracker.json'), JSON.stringify({ milestones, tasks }));
  execFileSync(process.execPath, [tool], { cwd: root, env, stdio: 'pipe' });
  return fs.readFileSync(path.join(dir, 'index.html'), 'utf8');
}
function row(id, status, fields) {
  return { id, title: id, milestone: 'R', status, ...fields };
}

const tasks = [
  row('old', 'done', { outcome: 'negative' }),
  row('recent', 'done', { size: 'S', outcome: 'null', finished_at: env.PROGRESS_NOW }),
  row('experiment', 'todo', { size: 'L', work_type: 'engineering' }),
  row('sdk', 'in_progress', { milestone: 'P2', size: 'M', work_type: 'mixed' }),
  row('partner', 'externally_blocked', { milestone: 'P2', size: 'L', work_type: 'outside' }),
];
const page = render(tasks);
assert.ok(page.includes('>Tasks done</div><div class="v">2 / 5</div><div class="s">Includes 1 externally blocked</div>'));
assert.ok(page.includes('>Done</span>0 / 2 <span class="muted">(1 ext. blocked)</span>'));
assert.ok(page.includes('P2 · SDKs <span class="muted">(0/2 done, 1 ext. blocked)</span>'));
assert.match(page, /Overall completion<\/strong><span>2 \/ 4 tasks done \u00b7 50%/);
assert.match(page, /Research &amp; decoding<\/strong><span>2 \/ 3 tasks done \u00b7 67%/);
assert.match(page, /Standards &amp; SDKs<\/strong><span>0 \/ 1 tasks done \u00b7 0%/);
assert.match(page, /aria-label="Overall completion"[^>]+grid-template-columns:1fr 1fr 1fr 1fr 0fr 0fr 0fr 1fr"/);
assert.match(page, /4 countable \u00b7 1 externally blocked \u00b7 0 parked/);
assert.match(page, /Remaining work &middot; 2 open tasks/);
assert.match(page, /View 1 open tasks &middot; 1 externally blocked<\/summary>.*partner &middot; partner/);
assert.doesNotMatch(page, /mix-strip|Effort \d+%/);
for (const label of ['Engineering', 'Both', 'Externally blocked (not counted)']) assert.ok(page.includes(label + ': 1</span>'));
assert.ok(page.includes('Outside action: 0</span>'));
assert.match(page, /2 \/ 7 points/);
assert.match(page, /Completed results: 1 negative, 1 null/);
assert.match(page, /old <strong class="result-mark">Negative result/);
assert.match(page, /recent <strong class="result-mark">Null result/);
const legacy = render(tasks.map(({ size, outcome, ...rest }) => rest));
assert.match(legacy, /2 \/ 4 points/);
assert.doesNotMatch(legacy, /class="result-mark"|Completed results:/);
const blocked = render([tasks[4]]);
assert.match(blocked, /<summary>0 of 0 in progress ready for review<\/summary>/);
assert.match(blocked, /Overall completion<\/strong><span>No countable tasks/);
assert.doesNotMatch(blocked, /class="effort"|NaN/);
const other = render([row('writing', 'todo', { work_type: 'other' }), row('unknown', 'todo', { work_type: 'unknown' })]);
assert.match(other, /grid-template-columns:0fr 0fr 0fr 0fr 0fr 1fr 1fr/);
// Parked tasks: not countable, not open, not in points, never make a milestone late.
const parkedMs = [{ id: 'R', name: 'Research', target_start: '2026-11-01', target_end: '2026-11-02' }, { id: 'P2', name: 'SDKs' }];
fs.writeFileSync(path.join(dir, 'tracker.json'), JSON.stringify({ milestones: parkedMs, tasks: [
  row('a', 'done'), row('b', 'done', { size: 'S' }),
  row('wide', 'parked', { size: 'L', work_type: 'engineering' }),
  row('far', 'externally_blocked', { work_type: 'outside' }),
] }));
execFileSync(process.execPath, [tool], { cwd: root, env, stdio: 'pipe' });
const pk = fs.readFileSync(path.join(dir, 'index.html'), 'utf8');
assert.match(pk, /Overall completion<\/strong><span>2 \/ 2 tasks done \u00b7 100%/);
assert.match(pk, /2 countable \u00b7 1 externally blocked \u00b7 1 parked/);
assert.match(pk, /Remaining work &middot; 0 open tasks/);
assert.match(pk, /Not counted: 1 externally blocked &middot; 1 parked/);
assert.match(pk, /2 \/ 2 points/);
assert.ok(pk.includes('Parked (not counted): 1</span>'));
assert.ok(pk.includes('Includes 1 externally blocked and 1 parked'));
assert.match(pk, /<b>R<\/b> Research<\/div>\s*<span class="badge b-done">/);
assert.doesNotMatch(pk, /class="badge b-late"/);
const reviewTasks = [
  row('R-1', 'in_progress', { review_ready: true, title: 'Review <A> & B' }),
  row('P2-2', 'in_progress', { review_ready: true, milestone: 'P2' }),
  row('legacy', 'in_progress', { notes: 'Ready for review' }),
  row('text', 'in_progress', { review_ready: 'true' }),
  row('off', 'in_progress', { review_ready: false }),
  ...['done', 'todo', 'blocked', 'parked', 'externally_blocked'].map(status =>
    row(status, status, { review_ready: true })),
];
const disclosure = /<details>\s*<summary>\d+ of \d+ in progress ready for review<\/summary>[\s\S]*?<\/details>/;
const reviewPage = render(reviewTasks);
const reviewList = reviewPage.match(disclosure)[0];
assert.match(reviewList, /2 of 5 in progress ready for review/);
assert.deepEqual([...reviewList.matchAll(/<li>(.*?)<\/li>/g)].map(match => match[1]),
  ['R-1 &middot; Review &lt;A&gt; &amp; B', 'P2-2 &middot; P2-2']);
assert.match(reviewList, /href="owner-review\.md"/);
const unmarked = render(reviewTasks.map(({ review_ready, ...task }) => task));
assert.match(unmarked, /0 of 5 in progress ready for review/);
assert.equal(unmarked.replace(disclosure, ''), reviewPage.replace(disclosure, ''));
console.log('Offline effort, task counts, rolling window, outcomes and blocked denominator passed.');
