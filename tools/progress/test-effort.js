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
assert.match(page, /Overall completion<\/strong><span>2 \/ 4 · 50% .*?2 of 7 size points complete">Effort 29%/);
assert.match(page, /Research &amp; decoding<\/strong><span>2 \/ 3 · 67% .*?2 of 5 size points complete">Effort 40%/);
assert.match(page, /Standards &amp; SDKs<\/strong><span>0 \/ 1 · 0% .*?0 of 2 size points complete">Effort 0%/);
assert.match(page, /aria-label="Overall completion"[^>]+grid-template-columns:1fr 1fr 2fr/);
assert.match(page, /Excludes 1 externally blocked tasks/);
assert.match(page, /3 open tasks/);
for (const label of ['Engineering', 'Both', 'Outside action']) assert.ok(page.includes(label + ' <b>33%</b>'));
assert.match(page, /Completed results: 1 negative, 1 null/);
assert.match(page, /old <strong class="result-mark">Negative result/);
assert.match(page, /recent <strong class="result-mark">Null result/);
const legacy = render(tasks.map(({ size, outcome, ...rest }) => rest));
assert.match(legacy, /2 of 4 size points complete">Effort 50%/);
assert.doesNotMatch(legacy, /class="result-mark"|Completed results:/);
const blocked = render([tasks[4]]);
assert.match(blocked, /No countable tasks/);
assert.doesNotMatch(blocked, /class="effort"|NaN/);
console.log('Offline effort, task counts, rolling window, outcomes and blocked denominator passed.');
