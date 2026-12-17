'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { buildQueue, nextReady, query, render, loadQueue } = require('./engineering-queue');

const task = (id, status, work_type = 'engineering') => ({ id, status, work_type, title: id, milestone: 'P1' });
const tracker = { tasks: [
  task('P1-19', 'todo', 'other'), task('P1-20', 'todo', 'other'), task('P2-52', 'todo'),
  task('P5-43', 'todo', 'mixed'), task('P14-77', 'externally_blocked', 'outside'),
  task('P3-02', 'in_progress'), task('M3-05', 'todo', 'outside'), task('P2-73', 'done'),
  task('future', 'todo', 'unclassified'), task('new-outside', 'todo', 'outside'),
  task('P18-01', 'parked'),
] };
const roadmap = '#### P1-19 Tooling\n- **Priority:** high.\n- **Done when:** Test field types.\n' +
  '#### P1-20 Tables\n- **Depends on:** P1-19; CPU.\n- **Done when:** Typed tables pass.\n';
const before = JSON.stringify(tracker);
const rows = buildQueue(tracker, roadmap);
const item = id => query(rows, ['--id', id]);
assert.equal(JSON.stringify(tracker), before);
assert.equal(rows.length, tracker.tasks.length - 2);
assert.equal(rows.some(r => r.id === 'P18-01'), false);
assert.equal(item('P1-19').criterion, 'Test field types.');
assert.equal(item('P1-19').priority, 'high');
assert.equal(item('P1-19').classification, 'technical remainder');
assert.equal(item('P3-02').state, 'active');
assert.equal(item('P5-43').state, 'waiting');
assert.match(item('P5-43').completionGate, /Owner deferred/);
assert.equal(item('P14-77').state, 'waiting');
assert.equal(item('M3-05').state, 'outside');
assert.equal(item('future').state, 'waiting');
assert.equal(item('new-outside').classification, 'needs classification');
assert.deepEqual(item('P1-20').references, [{ id: 'P1-19', status: 'todo' }]);
assert.equal(item('P1-20').state, 'waiting');
const next = query(rows, ['--next', '2']);
assert.deepEqual(next.map(r => r.id), ['P1-19', 'P2-52']);
assert.equal(next[1].selection, 'read-only scoping');
assert.match(next[1].instruction, /Read-only/);
assert.equal(query(rows, ['--next', '1', '--exclude-path', 'TOOLS\\spec'])[0].id, 'P2-52');
assert.equal(query(rows, ['--next', '1', '--exclude-id', 'P1-19'])[0].id, 'P2-52');
assert.deepEqual(nextReady(rows, 0), []);
assert.throws(() => query(rows, ['--next', '2', '--exclude-path', '../outside']));
assert.deepEqual(nextReady([...rows, { ...item('P3-02'), paths: ['tests/test_spec_docs.py'] }], 1)[0].id, 'P2-52');
tracker.tasks[0].status = 'done';
const after = buildQueue(tracker, roadmap);
assert.equal(query(after, ['--id', 'P1-20']).state, 'ready');
assert(!after.some(r => r.id === 'P1-19'));
assert.match(render(rows), /engineering-queue.js --next 4/);

const criterion = 'the full suite passes on a branch with all 5 patches applied (CI run id recorded) before the RUNBOOK applies them to main.';
const combined = buildQueue({ tasks: [task('P2-53', 'todo')] },
  '#### P2-53 Combined regression\n- **Done when:** ' + criterion);
const pending = query(combined, ['--id', 'P2-53']);
assert.equal(pending.state, 'waiting');
assert.equal(pending.status, 'todo');
assert.equal(pending.criterion, criterion);
assert.equal(pending.criterionSource, 'roadmap');
assert.match(pending.action, /D-47 dated 2026-12-16/);
assert.match(pending.completionGate, /46989812159, 46992296364 and 46998832807/);
assert.match(pending.completionGate, /five patches only.*pre-landing timing remains unverified/i);
assert.doesNotMatch(pending.action, /inventory|assemble the combined regression manifest/i);
assert.deepEqual(query(combined, ['--state', 'ready']), []);
assert.deepEqual(query(combined, ['--next', '4']), []);
assert.match(render(combined), /No eligible ready steps\./);

const root = path.resolve(__dirname, '../..');
const actual = JSON.parse(fs.readFileSync(path.join(root, 'wiki/progress/tracker.json'), 'utf8'));
const live = loadQueue(root, actual);
assert.deepEqual(live.map(r => r.id).sort(), actual.tasks.filter(t => t.status !== 'done' && t.status !== 'parked').map(t => t.id).sort());
assert(live.filter(r => ['mixed', 'engineering'].includes(r.work_type)).every(r => r.state !== 'outside'));
assert.deepEqual(live, loadQueue(root, { tasks: [...actual.tasks].reverse() }));
console.log('Engineering queue coverage, admission, dependency changes and disjoint next steps passed.');
