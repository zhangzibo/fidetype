// Read-only query: node tools/progress/engineering-queue.js [--next N | --id ID | --state ready|active|waiting|outside]
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const { localSteps, residuals, technical, nontechnical, holds } = require('./engineering-policy');

const roadmapFile = '../questions/roadmap-standard.md';
const priorities = ['high', 'medium', 'unspecified', 'low'];
const states = ['ready', 'active', 'waiting', 'outside'];
const idOrder = new Intl.Collator('en', { numeric: true });
const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const anchor = title => title.toLowerCase().replace(/[^\p{L}\p{N}\s_-]/gu, '').replace(/ /g, '-');
function plain(value) {
  return (value || '').replace(/\[([^\]]+)\]\([^)]+\)/g, '$1').replace(/[`*]/g, '')
    .replace(/[A-Z]:[\\/]Users[\\/][^\\/\s]+/gi, '<user-home>')
    .replace(/[\w.+-]+@[\w.-]+\.[a-z]{2,}/gi, '<contact>').trim();
}

function readRoadmap(text) {
  const sections = new Map();
  const phases = new Map();
  let section;
  let field;
  for (const line of text.split(/\r?\n/)) {
    const heading = line.match(/^#{1,6}\s+(.+)$/);
    if (heading) {
      section = null;
      field = null;
      const id = heading[1].match(/^(P\d+-\d+)\b/);
      const phase = heading[1].match(/^(P\d+)\.\s/);
      const link = roadmapFile + '#' + anchor(heading[1]);
      if (phase) phases.set(phase[1], link);
      if (id) {
        section = { link };
        sections.set(id[1], section);
      }
    } else if (section) {
      const item = line.match(/^- \*\*([^:]+):\*\*\s*(.*)$/);
      if (item) {
        field = item[1];
        section[field] = plain(item[2]);
      } else if (field && /^\s+\S/.test(line)) {
        section[field] += ' ' + plain(line);
      } else field = null;
    }
  }
  return { sections, phases };
}

function trackerField(notes, name) {
  const start = (notes || '').split(name + ': ')[1];
  return start ? plain(start.split(/\s+(?:Source|Roadmap|Priority|Done when|Depends on|Serves): |\n/)[0]) : '';
}

// Entries with CPU and CI work that can begin in a checkout. Dependent IDs are
// read from the roadmap on every build. Native/hosted completion still needs the stated platform.
const localEngineering = new Set(('P1-22 P2-27 P2-35 P2-39 P2-40 P2-41 P2-42 P2-49 P2-50 P2-51 P2-52 P2-54 P2-56 P2-59 ' +
  'P2-62 P2-73 P2-74 P2-78 P4-45 P8-01 P8-05 P8-10 P8-11 P8-13 P13-02 P14-39 P14-74 P14-82 P14-83 ' +
  'P14-84 P14-85 P14-86 P14-88 P14-90 P14-91 P14-92 P14-93 P14-96 P14-113 P14-115 P14-118 P14-127 P14-130').split(' '));

function buildQueue(data, roadmapText) {
  const { sections, phases } = readRoadmap(roadmapText);
  const byId = new Map(data.tasks.map(t => [t.id, t]));
  const rows = [];
  for (const task of data.tasks) {
    if (task.status === 'done' || task.status === 'parked') continue;
    const { id, status, work_type: kind = 'unclassified' } = task;
    const section = sections.get(id) || {};
    const criterion = section['Done when'] || trackerField(task.notes, 'Done when') || plain(task.title);
    const dependency = section['Depends on'] || trackerField(task.notes, 'Depends on');
    const priorityText = section.Priority || trackerField(task.notes, 'Priority');
    const priority = (priorityText.match(/\b(high|medium|low)\b/i) || [])[1]?.toLowerCase() || 'unspecified';
    const references = [...new Set(dependency.match(/\b(?:P|M|R)\d*-\d+\b/g) || [])]
      .filter(ref => ref !== id).map(ref => ({ id: ref, status: byId.get(ref)?.status || 'unlisted' }));
    const special = kind === 'other' || kind === 'outside';
    const excluded = special && nontechnical.get(id);
    const audited = !special || !!technical[id] || !!excluded;
    const step = localSteps[id];
    const residual = residuals.get(id);
    const requires = step || localEngineering.has(id)
      ? [...new Set([...(step?.requires || []), ...references.map(r => r.id)])] : [];
    const unmet = requires.filter(ref => byId.get(ref)?.status !== 'done');
    const evidence = plain((task.notes || '').split(/ Earlier record:/)[0]);
    const recorded = section.Status || '';
    const sourceStatus = recorded.match(/^(done|in_progress|todo|externally_blocked)\b/)?.[1];
    const gates = [];
    let state;
    if (excluded) {
      state = 'outside';
    } else {
      if (!audited || !['engineering', 'mixed', 'outside', 'other'].includes(kind)) gates.push('Review the remaining criterion and classify its technical work.');
      if (sourceStatus === 'done') gates.push('Roadmap records completion. Reconcile the open tracker row against published evidence.');
      if (status === 'externally_blocked') gates.push('Tracker records an external blocker.');
      if (unmet.length) gates.push('Required tracker items still open: ' + unmet.join(', ') + '.');
      if (holds[id]) gates.push(holds[id]);
      if (!step && residual) gates.push(residual.gate);
      if (!step && !localEngineering.has(id) && !residual && !holds[id]) {
        // Preserve the full dependency expression (alternatives and optional clauses included).
        // In-progress is an existing tracker state; it does not reserve a worker.
        if (status !== 'in_progress' || /(GPU|owner|hardware|held.out|clean machine|approval|real (?:data|device)|hosted|ethics)/i.test(dependency)) {
          gates.push(dependency || 'Confirm the remaining inputs and scope against the linked record before assignment.');
        }
      }
      state = gates.length ? 'waiting' : status === 'in_progress' ? 'active' : 'ready';
    }
    rows.push({
      id, title: plain(task.title), milestone: task.milestone, status, work_type: kind, size: task.size ?? null,
      state, priority, priorityText, criterion, criterionSource: section['Done when'] ? 'roadmap' : 'tracker',
      action: excluded || step?.action || residual?.action || technical[id] || criterion,
      resources: step?.resources || dependency || residual?.gate || '', dependency, references, gates,
      completionGate: residual?.gate || '', paths: step?.paths || [], requires,
      evidence: status === 'in_progress' && !step && !holds[id] ? evidence.slice(0, 650) : '',
      roadmap: section.link || phases.get(task.milestone) || roadmapFile,
      classification: excluded ? 'audited non-engineering' : technical[id] && special ? 'technical remainder' :
        !audited || kind === 'unclassified' ? 'needs classification' : kind,
    });
  }
  return rows.sort((a, b) => states.indexOf(a.state) - states.indexOf(b.state)
    || priorities.indexOf(a.priority) - priorities.indexOf(b.priority)
    || Number(!!b.paths.length) - Number(!!a.paths.length)
    || idOrder.compare(a.id, b.id));
}

function comparablePath(p) {
  const normalized = path.posix.normalize(p.replace(/\\/g, '/')).replace(/\/$/, '').toLowerCase();
  if (!normalized || normalized === '..' || normalized.startsWith('../') || /^(?:\/|[a-z]:)/.test(normalized)) {
    throw new Error('Use a repository-relative path.');
  }
  return normalized;
}

function overlaps(a, b) {
  return a === '.' || b === '.' || a === b || a.startsWith(b + '/') || b.startsWith(a + '/');
}

function nextReady(rows, limit, excludedIds = [], excludedPaths = []) {
  const selected = [];
  const claimed = new Set(excludedIds);
  const used = [...excludedPaths, ...rows.filter(r => r.status === 'in_progress' || claimed.has(r.id))
    .flatMap(r => r.paths)].map(comparablePath);
  const ready = rows.filter(r => r.state === 'ready' && !claimed.has(r.id));
  for (const row of [...ready.filter(r => r.paths.length), ...ready.filter(r => !r.paths.length)]) {
    if (selected.length === limit) break;
    const paths = row.paths.map(comparablePath);
    if (paths.some(p => used.some(q => overlaps(p, q)))) continue;
    selected.push({ ...row, selection: paths.length ? 'proposed scoped step' : 'read-only scoping',
      instruction: paths.length ? 'Check current ownership, freezes and admission before claiming.' :
        'Identify the exact source, test paths and prerequisites. Read-only scoping until the orchestrator assigns a bounded brief.' });
    used.push(...paths);
  }
  return selected;
}

function query(rows, args) {
  if (!args.length) return rows;
  const [flag, value] = args;
  if (flag === '--next' && /^\d+$/.test(value)) {
    const ids = [], paths = [];
    for (let i = 2; i < args.length; i += 2) {
      if (!args[i+1] || !['--exclude-id', '--exclude-path'].includes(args[i])) throw new Error('Expected --exclude-id ID or --exclude-path RELATIVE_PATH.');
      (args[i] === '--exclude-id' ? ids : paths).push(args[i+1]);
    }
    return nextReady(rows, Number(value), ids, paths);
  }
  if (args.length === 2) {
    if (flag === '--state' && states.includes(value)) return rows.filter(r => r.state === value);
    if (flag === '--id' && rows.some(r => r.id === value)) return rows.find(r => r.id === value);
  }
  throw new Error('Use --next N, --id OPEN-ID, --state ready|active|waiting|outside, or no arguments for all unfinished rows.');
}

function render(rows) {
  const link = r => `<a href="${esc(r.roadmap)}">${esc(r.id)}</a>`;
  const next = nextReady(rows, 4).map(r => `<li>${link(r)} <strong>${esc(r.action)}</strong><br>${esc(r.resources)} &middot; ${r.paths.length ? r.paths.map(p => `<code>${esc(p)}</code>`).join(', ') : esc(r.instruction)}</li>`).join('\n');
  const count = state => rows.filter(r => r.state === state).length;
  const sections = states.map(state => {
    const body = rows.filter(r => r.state === state).map(r => `<tr><td>${link(r)}<br>${esc(r.priority)}</td><td><details><summary>${esc(r.title)}</summary>
<p>${esc(r.action)}</p>${r.criterion !== r.action ? '<p>Completion criterion &middot; ' + esc(r.criterion) + '</p>' : ''}
${r.completionGate ? '<p>Completion gate &middot; ' + esc(r.completionGate) + '</p>' : ''}
${r.evidence ? '<p>Tracker note &middot; ' + esc(r.evidence) + '</p>' : ''}</details></td><td>${esc(r.gates.join(' ') || r.resources || r.action)}</td><td>${esc(r.status)}<br>${esc(r.work_type)}${r.size ? ' / '+esc(r.size) : ''}</td></tr>`).join('\n');
    const title = { ready: 'Ready for scoping', active: 'Active in tracker', waiting: 'Waiting or needs triage', outside: 'Reviewed outside this queue' }[state];
    return `<details><summary>${title} (${count(state)})</summary><table><thead><tr><th>Item / priority</th><th>Work and criterion</th><th>Admission or resources</th><th>Tracker</th></tr></thead><tbody>${body}</tbody></table></details>`;
  });
  return `<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Engineering work queue</title>
<style>body{font:16px/1.45 system-ui,sans-serif;max-width:76rem;margin:auto;padding:1rem;color:#18232d;background:#fafbfc}a{color:#175590}li,details{margin:.55rem 0}summary{cursor:pointer}table{border-collapse:collapse;width:100%;font-size:.9rem}td,th{padding:.45rem;vertical-align:top;text-align:left;border-bottom:1px solid #ccd3d9;overflow-wrap:anywhere}code{overflow-wrap:anywhere}td:first-child{min-width:6em}</style>
<main><a href="index.html">Progress dashboard</a><h1>Engineering work queue</h1>
<p>${rows.length-count('outside')} engineering or unassessed items among ${rows.length} unfinished tracker rows. Tracker status and size are preserved. Rows without a recorded size have no effort estimate.</p>
<h2>Next independent steps</h2><ol>${next || '<li>No eligible ready steps.</li>'}</ol>
<p>These are proposed checkout-local steps. Check current assignments, frozen paths and admission before claiming one. A ready step can have a separate completion gate. Active reflects tracker status, not worker presence.</p>
<p>Within each group, roadmap priority sorts first, then scoped steps and task ID. Next selects disjoint scoped steps first and then read-only scoping. Query the current sources with <code>node tools/progress/engineering-queue.js --next 4</code>, <code>--state waiting</code> or <code>--id ID</code>. Pass current claims with repeatable <code>--exclude-id ID</code> and <code>--exclude-path PATH</code> on a next query. Without arguments the command returns all unfinished rows as JSON.</p>
${sections.join('\n')}</main></html>\n`;
}

function loadQueue(root, data) {
  return buildQueue(data, fs.readFileSync(path.join(root, 'wiki/questions/roadmap-standard.md'), 'utf8'));
}
if (require.main === module) {
  const root = path.resolve(__dirname, '../..');
  const data = JSON.parse(fs.readFileSync(path.join(root, 'wiki/progress/tracker.json'), 'utf8'));
  try { console.log(JSON.stringify(query(loadQueue(root, data), process.argv.slice(2)), null, 2)); }
  catch (error) { console.error(error.message); process.exitCode = 2; }
}
module.exports = { buildQueue, loadQueue, nextReady, query, render };
