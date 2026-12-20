#!/usr/bin/env node
// Builds wiki/progress/index.html from wiki/progress/tracker.json.
// The page is self-contained (no external libraries), so it works offline.
// Usage: node tools/progress/build.js
// Optional: set PROGRESS_NOW=2026-11-08T12:00:00-08:00 to build the page for a different "now".
'use strict';
const fs = require('fs');
const path = require('path');
const { execFileSync } = require('child_process');

const ROOT = path.resolve(__dirname, '..', '..');
const DIR = path.join(ROOT, 'wiki', 'progress');
const SRC = path.join(DIR, 'tracker.json');
// Merge agent fragments (wiki/progress/fragments/*.json) into tracker.json first. See tools/progress/README.md.
// Set PROGRESS_NO_MERGE=1 to skip the merge.
if (!process.env.PROGRESS_NO_MERGE) {
  const mr = require('./fragments').mergeFragments({ trackerPath: SRC, fragDir: path.join(DIR, 'fragments') });
  if (mr.merged.length) console.log(`Merged ${mr.merged.length} fragment(s) into tracker.json: ${mr.merged.join(', ')}${mr.created.length ? ` (new tasks: ${mr.created.join(', ')})` : ''}. Archived in wiki/progress/fragments/archive/.`);
}
const data = JSON.parse(fs.readFileSync(SRC, 'utf8'));

const START_DATE = data.start_date || '2026-11-07';
const FINAL_TARGET = data.final_target || '2026-11-15';
const AXIS_FROM = START_DATE;           // first day column
const AXIS_TO = '2026-11-16';           // last day column (inclusive)

// ---------- helpers ----------
const esc = s => String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const pad = n => String(n).padStart(2, '0');
const DAY = 86400000;

// The timeline shows wall-clock times as recorded.
const nowDate = process.env.PROGRESS_NOW ? new Date(process.env.PROGRESS_NOW) : new Date();
const localIso = d => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
const NOW_WALL = process.env.PROGRESS_NOW ? process.env.PROGRESS_NOW.slice(0, 16) : localIso(nowDate);
const TODAY = NOW_WALL.slice(0, 10);

// Day number (UTC-based, so no DST issues) of a "YYYY-MM-DD" string.
const dayNum = s => Date.UTC(+s.slice(0, 4), +s.slice(5, 7) - 1, +s.slice(8, 10)) / DAY;
// Fractional day number from wall-clock "YYYY-MM-DDTHH:MM" (offset ignored = wall-clock as recorded).
const wallNum = s => dayNum(s.slice(0, 10)) + (s.length >= 16 ? (+s.slice(11, 13) * 60 + +s.slice(14, 16)) / 1440 : 0);

const fmtHMS = sec => {
  sec = Math.round(sec || 0);
  const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), s = sec % 60;
  return `${h}:${pad(m)}:${pad(s)}`;
};
const fmtDur = ms => {
  if (ms == null || isNaN(ms)) return '—';
  const min = Math.round(ms / 60000);
  if (min < 60) return `${min} min`;
  const h = Math.floor(min / 60), m = min % 60;
  if (h < 48) return `${h} h ${pad(m)} min`;
  return `${(h / 24).toFixed(1)} d`;
};
const fmtNum = n => (n || 0).toLocaleString('en-US');
const fmtTokensShort = n => n >= 1e6 ? (n / 1e6).toFixed(2) + ' M' : n >= 1e3 ? Math.round(n / 1e3) + ' k' : String(n);
const fmtWhen = s => s ? `${s.slice(5, 10)} ${s.slice(11, 16)}` : '—';
const shortDate = s => s.slice(5, 10);

// ---------- aggregate ----------
const runs = t => t.agent_runs || [];
// A row with "time_only": true records the wall time of a detached GPU / CPU job (no tokens, no tool uses).
// It is not a subagent run, so it is not in the agent-time sum or the run count (R-34, 2026-11-23). Before R-34
// these rows were added to "Agent time", so a period that an agent waited through was counted twice.
const agentRuns = t => runs(t).filter(r => !r.time_only);
const jobRuns = t => runs(t).filter(r => r.time_only);
const sum = (arr, f) => arr.reduce((a, x) => a + (f(x) || 0), 0);
const taskAgentS = t => sum(agentRuns(t), r => r.duration_s);
const taskJobS = t => sum(jobRuns(t), r => r.duration_s);
const taskTokens = t => sum(runs(t), r => r.tokens);
const taskTools = t => sum(runs(t), r => r.tool_uses);

const tasks = data.tasks;
const inProgress = tasks.filter(task => task.status === 'in_progress');
const reviewReady = inProgress.filter(task => task.review_ready === true);

const cutoff = nowDate.getTime() - DAY;
function recordedFinish(value) {
  // Legacy tracker date-times without an offset use the documented local time, UTC-8.
  const match = /^(\d{4}-\d\d-\d\dT\d\d:\d\d)(:\d\d(?:\.\d+)?)?(Z|[+-]\d\d:\d\d)?$/.exec(value);
  if (!match) return NaN;
  const wall = match[1] + (match[2] || '');
  const utc = Date.parse(wall + 'Z');
  // Reject impossible dates that Date.parse silently rolls into the following day.
  if (!Number.isFinite(utc) || new Date(utc).toISOString().slice(0, 16) !== match[1]) return NaN;
  return Date.parse(wall + (match[3] || '-08:00'));
}
const recentFinishes = new Set(tasks.filter(task => {
  const finish = recordedFinish(task.finished_at);
  return task.status === 'done' && cutoff < finish && finish <= nowDate.getTime();
}).map(task => task.id));

const git = (...args) => execFileSync('git', args, {
  cwd: ROOT, encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'], maxBuffer: 32 * 1024 * 1024,
  env: { ...process.env, GIT_NO_LAZY_FETCH: '1', GIT_CEILING_DIRECTORIES: path.dirname(ROOT) },
}).trim();

function completedSteps() {
  if (!Array.isArray(data.completed_batches)) return '';
  const parents = new Set(tasks.map(task => task.id));
  const groups = new Map();
  let history, count = 0;
  for (const batch of data.completed_batches) {
    if (!Array.isArray(batch?.steps) || typeof batch.finished_at !== 'string' ||
        typeof batch.commit !== 'string' || !/^[a-f0-9]{7,40}$/i.test(batch.commit)) continue;
    const finish = recordedFinish(batch.finished_at);
    if (!(cutoff < finish && finish <= nowDate.getTime())) continue;
    // Resolve abbreviations once against local history. A plausible hash alone is not evidence.
    if (!history) {
      try {
        history = git('rev-list', '--timestamp', 'HEAD').split(/\r?\n/).map(line => line.split(' '));
      } catch {
        return '';
      }
    }
    const prefix = batch.commit.toLowerCase();
    const matches = history.filter(([, hash]) => hash.startsWith(prefix));
    if (matches.length !== 1 || Number(matches[0][0]) * 1000 > nowDate.getTime()) continue;
    const commit = matches[0][1];
    for (const step of batch.steps) {
      if (step?.status !== 'done' || typeof step.parent !== 'string' || !step.parent.trim() ||
          !parents.has(step.parent) || typeof step.title !== 'string' || !step.title.trim()) continue;
      if (!groups.has(commit)) groups.set(commit, new Map());
      const group = groups.get(commit);
      const title = step.title.trim();
      const key = JSON.stringify([step.parent, title]);
      if (group.has(key)) continue;
      group.set(key, `<li>${esc(step.parent)} &middot; ${esc(title)} &middot; done</li>`);
      count++;
    }
  }
  if (!count) return '';
  const batches = Array.from(groups, ([commit, steps]) =>
    `<code title="${commit}">${commit.slice(0, 8)}</code><ul>${[...steps.values()].join('')}</ul>`);
  return `<div class="work-mix"><details><summary>${count} ${count === 1 ? 'step' : 'steps'} done in committed batches</summary>${batches.join('')}</details></div>\n      `;
}

function countAddedTasks() {
  const trackerPath = 'wiki/progress/tracker.json';
  try {
    const [head, headTime] = git('log', '-1', '--format=%H %ct', 'HEAD').split(' ');
    if (Number(headTime) * 1000 > nowDate.getTime()) return null;
    const base = git('rev-list', '--first-parent', '-1', `--until=@${Math.floor(cutoff / 1000)}`, head);
    const before = new Set();
    if (base && git('ls-tree', '--name-only', base, '--', trackerPath)) {
      const baseline = JSON.parse(git('cat-file', 'blob', `${base}:${trackerPath}`));
      if (!Array.isArray(baseline.tasks)) return null;
      for (const task of baseline.tasks) {
        if (!task.id || before.has(task.id)) return null;
        before.add(task.id);
      }
    } else {
      if (!base && git('rev-parse', '--is-shallow-repository') !== 'false') return null;
      // An empty baseline needs evidence that this tracker was versioned within the window.
      if (!git('log', '--first-parent', '-1', '--format=%H', base ? `${base}..${head}` : head, '--', trackerPath)) return null;
    }
    return tasks.filter(task => !before.has(task.id)).length;
  } catch {
    // The dashboard also builds in source archives and with missing Git objects.
    return null;
  }
}
const added = countAddedTasks();
const snapshot = nowDate.toISOString();
const localBuildTime = new Intl.DateTimeFormat('en-US', {
  year: 'numeric', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit', timeZoneName: 'short',
}).format(nowDate);
const ext = t => t.status === 'externally_blocked';
// Parked items (owner decision, for example D-33) are deferred breadth: not countable, never late, not to do.
const parked = t => t.status === 'parked';
const sizePoints = new Map([['S', 1], ['M', 2], ['L', 3]]);
function taskWeight(task) {
  if (task.size == null) return 1;
  if (!sizePoints.has(task.size)) throw new Error(`Unknown size on ${task.id}: ${task.size}`);
  return sizePoints.get(task.size);
}
const resultLabels = new Map([['negative', 'Negative result'], ['null', 'Null result']]);
for (const task of tasks) {
  if (task.outcome != null && !resultLabels.has(task.outcome)) throw new Error(`Unknown outcome on ${task.id}`);
}
const countable = tasks.filter(t => !ext(t) && !parked(t));
const totalWeight = sum(countable, taskWeight);
const doneWeight = sum(countable.filter(t => t.status === 'done'), taskWeight);
const resultCounts = Array.from(resultLabels.keys(), kind => {
  const count = countable.filter(t => t.status === 'done' && t.outcome === kind).length;
  return count ? `${count} ${kind}` : '';
}).filter(Boolean).join(', ');
const doneCount = countable.filter(t => t.status === 'done').length;
const extCount = tasks.filter(ext).length;
const parkedCount = tasks.filter(parked).length;
// Group by the assigned milestone. A task can keep its original ID after it moves.
const roadmapGroups = new Map([
  ['Research & decoding', ['R', 'M0', 'M1', 'M4', 'P11', 'P15', 'P16']],
  ['Trust & safety', ['M2', 'M3', 'P5']],
  ['Standards & SDKs', ['P1', 'P2', 'P7']],
  ['Devices & pipelines', ['M6', 'P3', 'P4', 'P12', 'P18']],
  ['Benchmarks & publications', ['M5', 'P6', 'P13', 'PUB']],
  ['Products & community', ['M7', 'P8', 'P9', 'P10', 'P14', 'P17']],
]);
const categoryByMilestone = new Map();
const categoryTasks = new Map();
const workLabels = new Map([
  ['engineering', 'Engineering'], ['mixed', 'Both'], ['outside', 'Outside action'],
  ['other', 'Other project work'], ['unclassified', 'Unclassified'],
]);
for (const [name, milestones] of roadmapGroups) {
  categoryTasks.set(name, []);
  for (const milestone of milestones) categoryByMilestone.set(milestone, name);
}
for (const task of tasks) {
  const name = categoryByMilestone.get(task.milestone) || 'Other milestones';
  if (!categoryTasks.has(name)) categoryTasks.set(name, []);
  categoryTasks.get(name).push(task);
}

function completionBar(label, items, overall = false) {
  const openGroups = new Map(Array.from(workLabels.keys(), key => [key, []]));
  let done = 0, recent = 0;
  const parkedGroup = [], extGroup = [];
  for (const task of items) {
    if (parked(task)) {
      parkedGroup.push(task);
    } else if (ext(task)) {
      extGroup.push(task);
    } else if (task.status === 'done') {
      done++;
      if (recentFinishes.has(task.id)) recent++;
    } else {
      const kind = workLabels.has(task.work_type) ? task.work_type : 'unclassified';
      openGroups.get(kind).push(task);
    }
  }
  const segments = [
    ['prior', 'Other done', done - recent],
    ['recent', 'Finished in last 24 hours', recent],
    ...Array.from(openGroups, ([key, group]) => [`mix-${key}`, workLabels.get(key), group.length]),
    ...(extGroup.length ? [['mix-ext', 'Externally blocked (not counted)', extGroup.length]] : []),
    ...(parkedGroup.length ? [['mix-parked', 'Parked (not counted)', parkedGroup.length]] : []),
  ];
  // Countable tasks only: externally blocked and parked tasks are shown but not in the denominator.
  const total = items.length - extGroup.length - parkedGroup.length;
  const openCount = total - done;
  const value = total ? `${done} / ${total} tasks done · ${Math.round(100 * done / total)}%` : items.length ? 'No countable tasks' : 'No tasks';
  const counts = segments.map(([, name, count]) => `${name}: ${count}`);
  const description = `${done} of ${total} tasks done. ${counts.join(', ')}.`;
  const legend = overall && segments.map(([key], i) => `<span><i class="${key}"></i>${counts[i]}</span>`).join('');
  const lists = overall ? '' : Array.from(openGroups, ([key, group]) => group.length ?
    `<strong>${workLabels.get(key)} (${group.length})</strong><ul>${group.map(t =>
      `<li>${esc(t.id)} &middot; ${esc(t.title)}</li>`).join('')}</ul>` : '').join('') +
    [['Externally blocked', extGroup], ['Parked', parkedGroup]].map(([name, group]) => group.length ?
      `<strong>${name} (${group.length})</strong><ul>${group.map(t =>
      `<li>${esc(t.id)} &middot; ${esc(t.title)}</li>`).join('')}</ul>` : '').join('');
  const extras = [extGroup.length && `${extGroup.length} externally blocked`, parkedGroup.length && `${parkedGroup.length} parked`].filter(Boolean);
  return `<div class="completion">
    <div class="bar-label"><strong>${esc(label)}</strong><span>${value}</span></div>
${items.length ? `    <div class="segments" role="progressbar" aria-label="${esc(label)}" aria-valuemin="0" aria-valuemax="${total}" aria-valuenow="${done}" aria-valuetext="${description}" title="${description}" style="grid-template-columns:${segments.map(([, , count]) => count + 'fr').join(' ')}">
      ${segments.map(([key], i) => `<span class="${key}" title="${counts[i]}"></span>`).join('')}
    </div>` : ''}
${overall ? `    <p class="bar-legend">${legend}</p>` : ''}
${lists ? `    <div class="work-mix"><details><summary>View ${openCount} open tasks${extras.length ? ` &middot; ${extras.join(' &middot; ')}` : ''}</summary>${lists}</details></div>` : ''}
  </div>`;
}
const categoryBars = Array.from(categoryTasks, ([name, items]) => completionBar(name, items)).join('\n');
const allRuns = tasks.flatMap(agentRuns);
const allJobRuns = tasks.flatMap(jobRuns);
const totalAgentS = sum(allRuns, r => r.duration_s);
const totalJobS = sum(allJobRuns, r => r.duration_s);
const totalTokens = sum(allRuns, r => r.tokens);
const totalTools = sum(allRuns, r => r.tool_uses);
const daysSince = dayNum(TODAY) - dayNum(START_DATE);
const daysLeft = dayNum(FINAL_TARGET) - dayNum(TODAY);

// A milestone with "no_deadline": true (or no target_end) has no due date. It is never late and has no target bar.
const noDeadline = m => m.no_deadline === true || !m.target_end;

const msInfo = data.milestones.map(m => {
  const mt = tasks.filter(t => t.milestone === m.id);
  const md = mt.filter(t => t.status === 'done').length;
  const starts = mt.map(t => t.started_at).filter(Boolean).sort();
  const fins = mt.map(t => t.finished_at).filter(Boolean).sort();
  // Externally blocked and parked tasks never keep a milestone from done and never make it late.
  const mc = mt.filter(t => !ext(t) && !parked(t));
  const openCountable = mc.filter(t => t.status !== 'done').length;
  const allDone = mc.length > 0 && openCountable === 0;
  const open = mt.some(t => t.started_at && !t.finished_at);
  let badge;
  if (allDone || (mt.length === 0 && m.status === 'done')) badge = 'done';
  else if (noDeadline(m)) badge = 'nodeadline';
  else if (openCountable === 0) badge = 'waiting';
  else if (dayNum(TODAY) > dayNum(m.target_end)) badge = 'late';
  else badge = 'ontrack';
  return {
    m, tasks: mt, total: mt.length, done: md, ext: mt.filter(ext).length,
    firstStart: starts[0] || null,
    lastFinish: allDone ? (fins[fins.length - 1] || null) : null,
    lastAny: fins[fins.length - 1] || null,
    open, badge,
    started: starts.length > 0,
    agentS: sum(mt, taskAgentS), tokens: sum(mt, taskTokens), runs: sum(mt, t => agentRuns(t).length),
  };
});

const BADGE = { done: ['Done', 'b-done'], late: ['Late', 'b-late'], ontrack: ['On track', 'b-ontrack'], nodeadline: ['No deadline', 'b-nodl'], waiting: ['Blocked or parked only', 'b-nodl'] };
const STATUS = {
  done: ['Done', 's-done'], in_progress: ['In progress', 's-prog'], todo: ['To do', 's-todo'],
  blocked: ['Blocked', 's-blocked'], externally_blocked: ['Ext. blocked', 's-ext'],
  parked: ['Parked', 's-parked'],
};
const chip = st => { const [l, c] = STATUS[st] || [st, 's-todo']; return `<span class="chip ${c}">${esc(l)}</span>`; };

// ---------- summary cards ----------
const cards = [
  ['Days since start', String(daysSince), `Start: ${START_DATE}`],
  ['Days left to target', String(daysLeft), `Target: ${FINAL_TARGET} (M1–M7)`],
  ['Effort', `${doneWeight} / ${totalWeight} points`, 'Countable tasks by size (S = 1, M = 2, L = 3, unsized = 1)'],
  ['Tasks done', `${doneCount} / ${tasks.length}`, `Includes ${extCount} externally blocked${parkedCount ? ` and ${parkedCount} parked` : ''}`],
  ['Agent time', fmtHMS(totalAgentS), `Sum of subagent run durations. Detached job wall time (${allJobRuns.length} rows, ${fmtHMS(totalJobS)}) is not added`],
  ['Tokens', fmtNum(totalTokens), 'Sum of subagent tokens'],
  ['Agent runs', String(allRuns.length), `${fmtNum(totalTools)} tool uses`],
].map(([k, v, s]) => `<div class="card"><div class="k">${esc(k)}</div><div class="v">${esc(v)}</div><div class="s">${esc(s)}</div></div>`).join('');

// ---------- milestone rows ----------
const msRows = msInfo.map(i => {
  const pct = i.total ? Math.round(100 * i.done / i.total) : 0;
  const [bl, bc] = BADGE[i.badge];
  const actual = i.firstStart
    ? `${fmtWhen(i.firstStart)} → ${i.lastFinish ? fmtWhen(i.lastFinish) : '<em>open</em>'}`
    : '<span class="muted">Not started</span>';
  return `<div class="ms">
    <div class="ms-head">
      <div class="ms-name"><b>${esc(i.m.id)}</b> ${esc(i.m.name)}</div>
      <span class="badge ${bc}">${bl}</span>
    </div>
    <div class="bar" role="progressbar" aria-valuenow="${pct}" aria-valuemin="0" aria-valuemax="100" title="${i.done} of ${i.total} done"><span style="width:${pct}%"></span></div>
    <div class="ms-grid">
      <div><span class="lbl">Done</span>${i.done} / ${i.total}${i.ext ? ` <span class="muted">(${i.ext} ext. blocked)</span>` : ''}</div>
      <div><span class="lbl">Target</span>${noDeadline(i.m) ? '<span class="muted">No deadline</span>' : `${shortDate(i.m.target_start)} → ${shortDate(i.m.target_end)}`}</div>
      <div><span class="lbl">Actual</span>${actual}</div>
      <div><span class="lbl">Agent time</span>${fmtHMS(i.agentS)}</div>
      <div><span class="lbl">Tokens</span>${fmtNum(i.tokens)}</div>
    </div>
  </div>`;
}).join('\n');

// ---------- timeline SVG ----------
const d0 = dayNum(AXIS_FROM), d1 = dayNum(AXIS_TO) + 1;
const LABEL_W = 150, DAY_W = 64, ROW_H = 30, TOP = 34, W = LABEL_W + (d1 - d0) * DAY_W + 10;
const H = TOP + msInfo.length * ROW_H + 22;
const xOf = dn => LABEL_W + (Math.min(Math.max(dn, d0), d1) - d0) * DAY_W;
let svg = `<svg class="tl" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="Timeline: target window and actual window per milestone">`;
for (let d = d0; d < d1; d++) {
  const x = xOf(d);
  const ds = new Date(d * DAY).toISOString().slice(0, 10);
  const wk = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'][new Date(d * DAY).getUTCDay()];
  const isTarget = ds === FINAL_TARGET;
  svg += `<line x1="${x}" y1="${TOP - 4}" x2="${x}" y2="${H - 22}" class="grid"/>`;
  svg += `<text x="${x + DAY_W / 2}" y="14" class="ax${isTarget ? ' ax-t' : ''}" text-anchor="middle">${shortDate(ds)}</text>`;
  svg += `<text x="${x + DAY_W / 2}" y="27" class="ax2" text-anchor="middle">${wk}</text>`;
}
svg += `<line x1="${xOf(d1)}" y1="${TOP - 4}" x2="${xOf(d1)}" y2="${H - 22}" class="grid"/>`;
// final target line (end of 11-15)
const xt = xOf(dayNum(FINAL_TARGET) + 1);
svg += `<line x1="${xt}" y1="${TOP - 4}" x2="${xt}" y2="${H - 22}" class="tgtline"/>`;
msInfo.forEach((i, k) => {
  const y = TOP + k * ROW_H;
  if (k % 2 === 0) svg += `<rect x="0" y="${y}" width="${W}" height="${ROW_H}" class="zebra"/>`;
  svg += `<text x="6" y="${y + ROW_H / 2 + 4}" class="rl"><tspan font-weight="700">${esc(i.m.id)}</tspan> ${esc(i.m.name.length > 16 ? i.m.name.slice(0, 15) + '…' : i.m.name)}</text>`;
  if (!noDeadline(i.m)) {
    const tx0 = xOf(dayNum(i.m.target_start)), tx1 = xOf(dayNum(i.m.target_end) + 1);
    svg += `<rect x="${tx0 + 1}" y="${y + 5}" width="${Math.max(tx1 - tx0 - 2, 2)}" height="${ROW_H - 10}" rx="4" class="tbar"><title>${esc(i.m.id)} target: ${i.m.target_start} → ${i.m.target_end}</title></rect>`;
  } else {
    svg += `<text x="${LABEL_W + 6}" y="${y + ROW_H / 2 + 4}" class="ax2">No deadline (outside timelines)</text>`;
  }
  if (i.firstStart) {
    const a0 = wallNum(i.firstStart);
    const endWall = i.lastFinish || NOW_WALL;
    let a1 = wallNum(endWall);
    if (!i.lastFinish && i.lastAny && wallNum(i.lastAny) > a1) a1 = wallNum(i.lastAny);
    const ax0 = xOf(a0), ax1 = Math.max(xOf(a1), ax0 + 6);
    svg += `<rect x="${ax0}" y="${y + 10}" width="${ax1 - ax0}" height="${ROW_H - 20}" rx="3" class="abar${i.lastFinish ? '' : ' abar-open'}"><title>${esc(i.m.id)} actual: ${fmtWhen(i.firstStart)} → ${i.lastFinish ? fmtWhen(i.lastFinish) : 'open (now ' + fmtWhen(NOW_WALL) + ')'}</title></rect>`;
  }
});
const xn = xOf(wallNum(NOW_WALL));
svg += `<line x1="${xn}" y1="${TOP - 4}" x2="${xn}" y2="${H - 18}" class="today"/>`;
svg += `<text x="${xn + 3}" y="${H - 6}" class="today-t">Today ${fmtWhen(NOW_WALL)}</text>`;
svg += `<text x="${xt - 3}" y="${H - 6}" class="tgt-t" text-anchor="end">Target end</text>`;
svg += `</svg>`;

// ---------- task table ----------
const taskRows = msInfo.map(i => {
  const head = `<tr class="grp"><th colspan="10">${esc(i.m.id)} · ${esc(i.m.name)} <span class="muted">(${i.done}/${i.total} done${i.ext ? `, ${i.ext} ext. blocked` : ''})</span></th></tr>`;
  const rows = i.tasks.map(t => {
    const approx = t.approx_times ? ' <span class="approx" title="Approximate time">≈</span>' : '';
    let elapsed = '—';
    if (t.started_at) {
      const endMs = t.finished_at ? Date.parse(t.finished_at) : nowDate.getTime();
      elapsed = fmtDur(endMs - Date.parse(t.started_at)) + (t.finished_at ? '' : ' (open)');
    }
    const nr = agentRuns(t).length;
    const nj = jobRuns(t).length;
    const jobNote = nj ? ` <span class="muted" title="Detached job wall time; not in the agent-time sum">+ job ${fmtHMS(taskJobS(t))}</span>` : '';
    const agent = t.orchestrator_only ? '<span class="muted">Orchestrator only</span>' : nr ? fmtHMS(taskAgentS(t)) + (nr > 1 ? ` <span class="muted">(${nr} runs)</span>` : '') + jobNote : nj ? '—' + jobNote : '—';
    const runLabels = runs(t).map(r => r.label).filter(Boolean).join('; ');
    const notes = [t.notes, runLabels ? `Runs: ${runLabels}` : ''].filter(Boolean).join(' ');
    return `<tr class="${ext(t) ? 'is-ext' : ''}">
      <td data-l="ID"><span><code>${esc(t.id)}</code></span></td>
      <td data-l="Task" class="title"><span>${esc(t.title)}${resultLabels.has(t.outcome) ? ` <strong class="result-mark">${resultLabels.get(t.outcome)}</strong>` : ''}</span></td>
      <td data-l="Status"><span>${chip(t.status)}</span></td>
      <td data-l="Start" class="num"><span>${fmtWhen(t.started_at)}${t.started_at ? approx : ''}</span></td>
      <td data-l="Finish" class="num"><span>${fmtWhen(t.finished_at)}${t.finished_at ? approx : ''}</span></td>
      <td data-l="Elapsed" class="num"><span>${elapsed}</span></td>
      <td data-l="Agent time" class="num"><span>${agent}</span></td>
      <td data-l="Tokens" class="num"><span>${nr ? fmtNum(taskTokens(t)) : '—'}</span></td>
      <td data-l="Tools" class="num"><span>${nr ? taskTools(t) : '—'}</span></td>
      <td data-l="Notes" class="notes"><span>${esc(notes)}</span></td>
    </tr>`;
  }).join('');
  return head + rows;
}).join('\n');

// ---------- page ----------
const html = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Fidetype roadmap</title>
<style>
  :root { color-scheme: light; --bg:#f7f7f5; --card:#ffffff; --fg:#1d1d1f; --muted:#5f6368; --line:#e3e3e0; --zebra:#f6f6f3;
    --accent:#2a78d6; --tbar:#cde2fb; --tbar-line:#86b6ef; --abar:#1c5cab; --today:#d03b3b; --tgt:#7a6a00;
    --good:#0a7d0a; --good-bg:#e3f4e3; --prog:#1c5cab; --prog-bg:#e3eefc; --todo:#5f6368; --todo-bg:#efefec;
    --bad:#b52f2f; --bad-bg:#fbe5e5; --ext:#8a5a00; --ext-bg:#fff3d6; }
  @media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) { color-scheme: dark; --bg:#16171a; --card:#1f2024; --fg:#ececec; --muted:#a0a4ab; --line:#33353b; --zebra:#232429;
    --accent:#86b6ef; --tbar:#1f3557; --tbar-line:#3e6aa8; --abar:#5598e7; --today:#e66767; --tgt:#d9c25a;
    --good:#7fd67f; --good-bg:#183a1c; --prog:#9ec5f4; --prog-bg:#1b2f4d; --todo:#b9bcc2; --todo-bg:#2b2d33;
    --bad:#ff9a9a; --bad-bg:#4a1f1f; --ext:#f5c661; --ext-bg:#3d3015; } }
  :root[data-theme="dark"] { color-scheme: dark; --bg:#16171a; --card:#1f2024; --fg:#ececec; --muted:#a0a4ab; --line:#33353b; --zebra:#232429;
    --accent:#86b6ef; --tbar:#1f3557; --tbar-line:#3e6aa8; --abar:#5598e7; --today:#e66767; --tgt:#d9c25a;
    --good:#7fd67f; --good-bg:#183a1c; --prog:#9ec5f4; --prog-bg:#1b2f4d; --todo:#b9bcc2; --todo-bg:#2b2d33;
    --bad:#ff9a9a; --bad-bg:#4a1f1f; --ext:#f5c661; --ext-bg:#3d3015; }
  * { box-sizing: border-box; }
  body { margin:0; background:var(--bg); color:var(--fg); font:15px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif; }
  .wrap { max-width:1150px; margin:0 auto; padding:28px 16px 48px; }
  h1 { margin:0 0 4px; font-size:26px; }
  h2 { margin:32px 0 10px; font-size:19px; }
  .sub, .muted { color:var(--muted); }
  .sub { margin:0 0 4px; }
  .note { margin:0 0 18px; font-size:14px; color:var(--muted); max-width:90ch; }
  .overview { max-width:840px; margin:auto; }
  .overview h2 { margin:20px 0 8px; font-size:17px; }
  .overview header p, .focus p { margin:0; color:var(--muted); }
  .overall, .categories { background:var(--card); border:1px solid var(--line); border-radius:10px; padding:16px 20px; }
  .overall { margin-top:18px; }
  .result-mark { font-size:0.8em; color:var(--muted); white-space:nowrap; }
  .overall .bar-label { font-size:19px; }
  .overall p { margin:6px 0 0; color:var(--muted); font-size:13px; }
  .categories { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:18px 32px; }
  .work-mix { margin-top:10px; }
  .mix-engineering { background:#197788; } .mix-outside { background:#cf8639; }
  .mix-mixed { background:#8465ad; } .mix-other { background:#79926b; }
  .mix-unclassified { background:#92959b; }
  .mix-ext { background:repeating-linear-gradient(45deg, #cf8639 0 3px, transparent 3px 6px); }
  .mix-parked { background:repeating-linear-gradient(135deg, #b9bcc2 0 3px, transparent 3px 6px); }
  .work-mix details { margin:3px 0 0; font-size:13px; }
  .work-mix summary { max-width:none; margin:0; padding:2px 0; border:0; }
  .work-mix ul { padding-left:1.3em; margin:3px 0 8px; }
  .bar-label { display:flex; justify-content:space-between; align-items:baseline; flex-wrap:wrap; gap:0 8px; }
  .bar-label span { font-size:13px; color:var(--muted); font-variant-numeric:tabular-nums; white-space:nowrap; }
  .segments { display:grid; height:12px; margin-top:5px; border-radius:3px; overflow:hidden; outline:1px solid var(--muted); }
  .overview { --prior:#11355e; --recent:#4486c3; }
  @media (prefers-color-scheme:dark) { :root:not([data-theme="light"]) .overview { --prior:#397dad; --recent:#afdfff; } }
  :root[data-theme="dark"] .overview { --prior:#397dad; --recent:#afdfff; }
  .prior { background:var(--prior); }
  .recent { background:var(--recent); }
  .bar-legend { display:flex; flex-wrap:wrap; gap:2px 16px; }
  .bar-legend i { display:inline-block; width:12px; height:10px; margin-right:4px; outline:1px solid var(--muted); }
  @media (forced-colors:active) {
    .segments, .bar-legend i { forced-color-adjust:none; outline-color:CanvasText; }
    .prior { background:CanvasText; }
    .recent { background:repeating-linear-gradient(135deg, Highlight 0 2px, Canvas 2px 4px); }
  }
  .focus { margin-top:18px; border-inline-start:3px solid var(--abar); padding-inline-start:12px; }
  .focus h2 { margin:0 0 2px; }
  details { margin-top:24px; }
  summary { max-width:840px; margin:0 auto 12px; padding:10px 0; border-top:1px solid var(--line); color:var(--prog); cursor:pointer; font-weight:600; }
  @media (max-width:640px) { .categories { grid-template-columns:1fr; gap:12px; } }
  .cards { display:grid; grid-template-columns:repeat(auto-fit, minmax(150px, 1fr)); gap:12px; }
  .card { background:var(--card); border:1px solid var(--line); border-radius:10px; padding:12px 14px; }
  .card .k { font-size:13px; color:var(--muted); }
  .card .v { font-size:26px; font-weight:650; font-variant-numeric:tabular-nums; margin:2px 0; }
  .card .s { font-size:12px; color:var(--muted); }
  .mss { display:grid; grid-template-columns:repeat(auto-fit, minmax(320px, 1fr)); gap:12px; }
  .ms { background:var(--card); border:1px solid var(--line); border-radius:10px; padding:12px 14px; }
  .ms-head { display:flex; justify-content:space-between; align-items:center; gap:8px; }
  .ms-name { font-size:15px; }
  .bar { height:8px; background:var(--todo-bg); border-radius:4px; margin:8px 0 10px; overflow:hidden; }
  .bar span { display:block; height:100%; background:var(--accent); border-radius:4px; }
  .ms-grid { display:grid; grid-template-columns:1fr 1fr; gap:4px 14px; font-size:13px; font-variant-numeric:tabular-nums; }
  .ms-grid .lbl { display:block; color:var(--muted); font-size:11px; text-transform:uppercase; letter-spacing:.04em; }
  .badge { font-size:12px; font-weight:600; padding:2px 9px; border-radius:999px; white-space:nowrap; }
  .badge::before { margin-right:4px; }
  .b-done { color:var(--good); background:var(--good-bg); } .b-done::before { content:"✓"; }
  .b-late { color:var(--bad); background:var(--bad-bg); } .b-late::before { content:"!"; }
  .b-ontrack { color:var(--prog); background:var(--prog-bg); } .b-ontrack::before { content:"→"; }
  .b-nodl { color:var(--todo); background:var(--todo-bg); border:1px dashed var(--todo); } .b-nodl::before { content:"∞"; }
  .tl-box { background:var(--card); border:1px solid var(--line); border-radius:10px; padding:10px; overflow-x:auto; }
  .tl { display:block; max-width:none; }
  .tl .grid { stroke:var(--line); stroke-width:1; }
  .tl .zebra { fill:var(--zebra); }
  .tl .ax { fill:var(--fg); font-size:12px; font-weight:600; }
  .tl .ax-t { fill:var(--tgt); }
  .tl .ax2 { fill:var(--muted); font-size:11px; }
  .tl .rl { fill:var(--fg); font-size:12px; }
  .tl .tbar { fill:var(--tbar); stroke:var(--tbar-line); stroke-width:1; }
  .tl .abar { fill:var(--abar); }
  .tl .abar-open { opacity:.75; }
  .tl .today { stroke:var(--today); stroke-width:2; }
  .tl .today-t { fill:var(--today); font-size:11px; font-weight:600; }
  .tl .tgtline { stroke:var(--tgt); stroke-width:2; stroke-dasharray:5 3; }
  .tl .tgt-t { fill:var(--tgt); font-size:11px; font-weight:600; }
  .legend { display:flex; flex-wrap:wrap; gap:14px; font-size:13px; color:var(--muted); margin:8px 2px 0; }
  .legend i { display:inline-block; width:22px; height:10px; border-radius:3px; vertical-align:middle; margin-right:5px; }
  .lg-t { background:var(--tbar); border:1px solid var(--tbar-line); } .lg-a { background:var(--abar); }
  .lg-n { width:3px !important; height:14px !important; background:var(--today); border-radius:0 !important; }
  .lg-g { width:14px !important; height:0 !important; border-top:2px dashed var(--tgt); border-radius:0 !important; }
  table { width:100%; border-collapse:collapse; background:var(--card); border:1px solid var(--line); border-radius:10px; overflow:hidden; font-size:13px; }
  th, td { text-align:left; padding:6px 8px; border-bottom:1px solid var(--line); vertical-align:top; }
  thead th { font-size:12px; color:var(--muted); font-weight:600; background:var(--zebra); }
  tr.grp th { background:var(--zebra); font-size:14px; padding-top:10px; }
  td.num { font-variant-numeric:tabular-nums; white-space:nowrap; }
  td.title { min-width:220px; }
  td.notes { color:var(--muted); font-size:12px; min-width:160px; }
  tr.is-ext td { background:color-mix(in srgb, var(--ext-bg) 35%, transparent); }
  code { font-size:12px; white-space:nowrap; }
  .chip { display:inline-block; font-size:11.5px; font-weight:600; padding:1px 8px; border-radius:999px; white-space:nowrap; }
  .s-done { color:var(--good); background:var(--good-bg); }
  .s-prog { color:var(--prog); background:var(--prog-bg); }
  .s-todo { color:var(--todo); background:var(--todo-bg); }
  .s-blocked { color:var(--bad); background:var(--bad-bg); }
  .s-ext { color:var(--ext); background:var(--ext-bg); border:1px dashed var(--ext); }
  .s-parked { color:var(--muted); background:transparent; border:1px dotted var(--muted); }
  .approx { color:var(--muted); cursor:help; }
  footer { margin-top:28px; font-size:13px; color:var(--muted); border-top:1px solid var(--line); padding-top:12px; }
  @media (max-width: 760px) {
    .cards { grid-template-columns:1fr 1fr; gap:8px; }
    .card .v { font-size:22px; }
    .mss { grid-template-columns:1fr; }
    table, thead, tbody, tr, th, td { display:block; }
    thead { display:none; }
    table { border-radius:10px; }
    tr { border-bottom:1px solid var(--line); padding:6px 0; }
    tr.grp th { border-bottom:none; }
    td { border:none; padding:2px 10px; display:grid; grid-template-columns:96px 1fr; gap:8px; }
    td::before { content:attr(data-l); color:var(--muted); font-size:11px; text-transform:uppercase; letter-spacing:.03em; padding-top:2px; }
    td.title, td.notes { min-width:0; }
  }
</style>
</head>
<body>
<main class="wrap">
  <div class="overview">
    <header><h1>Fidetype roadmap</h1><p>Updated ${esc(String(data.updated).slice(0, 10))}</p></header>
    <div class="overall">
      ${completionBar('Overall completion', tasks, true)}
      <p>All tasks count equally. ${countable.length} countable · ${extCount} externally blocked · ${parkedCount} parked.${resultCounts ? ` Completed results: ${resultCounts}.` : ''}</p>
      <h2>Remaining work &middot; ${countable.length - doneCount} open tasks</h2>
      <p>Not counted: ${extCount} externally blocked &middot; ${parkedCount} parked.</p>
      <p><a href="engineering-queue.html">Engineering work queue and next ready steps</a></p>
      <div class="work-mix"><details>
        <summary>${reviewReady.length} of ${inProgress.length} in progress ready for review</summary>
${reviewReady.length ? `        <ul>${reviewReady.map(task => `<li>${esc(task.id)} &middot; ${esc(task.title)}</li>`).join('')}</ul>\n` : ''}        <a href="owner-review.md">Owner review notes</a>
      </details></div>
      <h2>Last 24 hours</h2>
      <div><span title="Recorded finishes only. Done tasks without a valid finish time are excluded."><strong>${recentFinishes.size}</strong> tasks finished</span> &middot; ${added === null ? 'Tasks added unavailable (local tracker history)' : `<span title="Task IDs present now and absent at the cutoff"><strong>${added}</strong> tasks added</span>`}</div>
      ${completedSteps()}<p>Snapshot built <time datetime="${snapshot}">${esc(localBuildTime)}</time>.</p>
    </div>
    ${data.focus ? `<section class="focus"><h2>Current focus</h2><p>${esc(data.focus)}</p></section>` : ''}
    <h2>Roadmap categories</h2>
    <p>Both means the task needs engineering and outside action.</p>
    <div class="categories">${categoryBars}</div>
  </div>

  <details>
  <summary>Milestones, timeline and task details</summary>
  <p class="sub">Actual effort and dates against the targets. Built ${esc(fmtWhen(NOW_WALL))} (${esc(TODAY)}). Tracker updated ${esc(String(data.updated).slice(0, 16).replace('T', ' '))}.</p>
  <p class="note">${esc(data.target_note)}</p>

  <div class="cards">${cards}</div>

  <h2>Milestones</h2>
  <div class="mss">
${msRows}
  </div>

  <h2>Timeline</h2>
  <div class="tl-box">${svg}</div>
  <div class="legend"><span><i class="lg-t"></i>Target window</span><span><i class="lg-a"></i>Actual window (lighter = still open)</span><span><i class="lg-n"></i>Today</span><span><i class="lg-g"></i>Target end (${esc(FINAL_TARGET)})</span></div>

  <h2>Tasks</h2>
  <p class="note">≈ = approximate time. Elapsed = wall-clock time from start to finish. Agent time = sum of subagent run durations. "+ job" = wall time of a detached GPU / CPU job; it is shown apart and not added, because an agent may have waited through the same period. Externally blocked tasks depend on outside people. They do not count as late and are not in the "done" total. Parked tasks are deferred breadth (owner decision D-33): they are not countable, never late and not to do. Milestones marked "No deadline" (for example PUB, publications) have no due date, never count as late and are not part of the ${esc(FINAL_TARGET)} target.</p>
  <table>
    <thead><tr><th>ID</th><th>Task</th><th>Status</th><th>Start</th><th>Finish</th><th>Elapsed</th><th>Agent time</th><th>Tokens</th><th>Tools</th><th>Notes</th></tr></thead>
    <tbody>
${taskRows}
    </tbody>
  </table>

  <footer>Source: wiki/progress/tracker.json. Rebuild: node tools/progress/build.js</footer>
  </details>
</main>
</body>
</html>
`;

const queue = require('./engineering-queue');
fs.writeFileSync(path.join(DIR, 'engineering-queue.html'), queue.render(queue.loadQueue(ROOT, data)));
fs.writeFileSync(path.join(DIR, 'index.html'), html);
// Generated navigation pages: open roadmap items, and the experiments table (only in a full checkout).
const nowPage = require('./roadmap_now').build(ROOT);
console.log(`Wrote wiki/questions/roadmap-now.md: ${nowPage.count} open items (${nowPage.linked} linked to the roadmap).`);
if (fs.existsSync(path.join(ROOT, 'experiments', 'README.md'))) console.log(require('./experiments_index').write());
console.log(`Built wiki/progress/index.html: ${doneCount}/${countable.length} countable tasks done, ${extCount} externally blocked, ${parkedCount} parked, ${allRuns.length} agent runs, ${fmtHMS(totalAgentS)} agent time (+ ${allJobRuns.length} job rows, ${fmtHMS(totalJobS)} job wall time, not added), ${fmtNum(totalTokens)} tokens, ${totalTools} tool uses.`);
