// Fidetype live training viewer (local page; no external loads). Polls the local server every 10 s.
'use strict';

const POLL_MS = 10000;
const $ = (id) => document.getElementById(id);
const STATE_WORD = { gpu: 'on the GPU now', running: 'running', done: 'done', failed: 'failed', stopped: 'stopped' };
const SOURCE_WORD = { registered: 'viewer.json', queue: 'GPU queue', known: 'known job', found: 'pid file or log', runs: 'trainer run' };
const state = { jobs: [], job: null, data: null, snaps: [], snapIdx: -1, snapCache: new Map(), playing: null, focus: null,
                model: null, modelSig: null, userPicked: false, sort: { k: 't_end', dir: -1 } };

// ---------------------------------------------------------------- helpers
function el(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k === 'class') e.className = v; else if (k === 'text') e.textContent = v; else e.setAttribute(k, v);
  }
  for (const c of kids) if (c != null) e.append(c);
  return e;
}
const svgNS = 'http://www.w3.org/2000/svg';
function s(tag, attrs) {
  const e = document.createElementNS(svgNS, tag);
  for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, v);
  return e;
}
function fmtNum(v, d = 3) {
  if (v == null || !isFinite(v)) return '-';
  const a = Math.abs(v);
  if (a !== 0 && (a < 1e-3 || a >= 1e5)) return v.toExponential(2);
  return (+v.toFixed(d)).toString();
}
function fmtInt(v) { return v == null ? '-' : Math.round(v).toLocaleString('en-US'); }
function fmtDur(sec) {
  if (sec == null || !isFinite(sec)) return '-';
  sec = Math.max(0, sec);
  if (sec < 90) return `${Math.round(sec)} s`;
  if (sec < 5400) return `${Math.round(sec / 60)} min`;
  const h = Math.floor(sec / 3600), m = Math.round((sec % 3600) / 60);
  return `${h} h ${m} min`;
}
function fmtTime(t) {
  if (!t) return '-';
  const d = new Date(t * 1000);
  const today = new Date();
  const hm = d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  return d.toDateString() === today.toDateString() ? hm : `${d.toLocaleDateString([], { month: 'short', day: 'numeric' })} ${hm}`;
}
async function getJSON(url) {
  const r = await fetch(url, { cache: 'no-store' });
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return r.json();
}
const tip = $('tip');
function showTip(html, x, y) {
  tip.innerHTML = html;
  tip.hidden = false;
  const w = tip.offsetWidth, h = tip.offsetHeight;
  tip.style.left = `${Math.min(window.innerWidth - w - 8, x + 14)}px`;
  tip.style.top = `${Math.max(8, Math.min(window.innerHeight - h - 8, y - h - 10))}px`;
}
function hideTip() { tip.hidden = true; }
function esc(t) { return String(t).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c])); }

// ---------------------------------------------------------------- theme
(function theme() {
  let saved = null;
  try { saved = localStorage.getItem('lv-theme'); } catch (e) { /* storage blocked */ }
  if (saved) document.documentElement.dataset.theme = saved;
  $('theme').addEventListener('click', () => {
    const dark = document.documentElement.dataset.theme
      ? document.documentElement.dataset.theme === 'dark'
      : window.matchMedia('(prefers-color-scheme: dark)').matches;
    const next = dark ? 'light' : 'dark';
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem('lv-theme', next); } catch (e) { /* ignore */ }
    if (state.snapIdx >= 0) drawSnapshot();
    if (state.data) renderCharts(state.data);
  });
})();
function isDark() {
  const t = document.documentElement.dataset.theme;
  return t ? t === 'dark' : window.matchMedia('(prefers-color-scheme: dark)').matches;
}

// ---------------------------------------------------------------- line chart (one y axis, hover crosshair)
function lineChart(host, series, opt = {}) {
  host.innerHTML = '';
  const pts = series.flatMap((sr) => sr.points).filter((p) => p[1] != null && isFinite(p[1]) && (!opt.log || p[1] > 0));
  if (pts.length < 1) { host.append(el('div', { class: 'empty', text: opt.empty || 'No data yet.' })); return; }
  const W = host.clientWidth || 600, H = host.clientHeight || 200;
  const m = { l: 52, r: 14, t: 10, b: 26 };
  const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
  let x0 = Math.min(...xs), x1 = Math.max(...xs);
  if (opt.xMax != null) x1 = Math.max(x1, opt.xMax);
  if (opt.xMin != null) x0 = Math.min(x0, opt.xMin);
  if (x1 === x0) x1 = x0 + 1;
  let y0 = Math.min(...ys), y1 = Math.max(...ys);
  if (opt.zero) y0 = Math.min(0, y0);
  const ty = opt.log ? Math.log10 : (v) => v;
  let a = ty(y0), b = ty(y1);
  if (a === b) { a -= opt.log ? 0.5 : Math.abs(a) * 0.1 + 1e-9; b += opt.log ? 0.5 : Math.abs(b) * 0.1 + 1e-9; }
  const pad = (b - a) * 0.06; a -= opt.zero && !opt.log ? 0 : pad; b += pad;
  const X = (v) => m.l + (v - x0) / (x1 - x0) * (W - m.l - m.r);
  const Y = (v) => H - m.b - (ty(v) - a) / (b - a) * (H - m.t - m.b);
  const svg = s('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': opt.aria || 'chart' });
  // y ticks
  let ticks = [];
  if (opt.log) {
    for (let e = Math.floor(a); e <= Math.ceil(b); e++) for (const k of [1, 2, 5]) {
      const v = k * 10 ** e; if (ty(v) >= a && ty(v) <= b) ticks.push(v);
    }
    if (ticks.length > 7) ticks = ticks.filter((v) => Math.abs(Math.log10(v) % 1) < 1e-9);
  } else {
    const span = b - a, step0 = 10 ** Math.floor(Math.log10(span / 4));
    const step = [1, 2, 5, 10].map((k) => k * step0).find((st) => span / st <= 5);
    for (let v = Math.ceil(a / step) * step; v <= b + 1e-12; v += step) ticks.push(+v.toPrecision(12));
  }
  for (const v of ticks) {
    svg.append(s('line', { x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v), class: 'gridline' }));
    const t = s('text', { x: m.l - 6, y: Y(v) + 4, 'text-anchor': 'end' }); t.textContent = (opt.yFmt || fmtNum)(v); svg.append(t);
  }
  svg.append(s('line', { x1: m.l, x2: W - m.r, y1: H - m.b, y2: H - m.b, class: 'axisline' }));
  // x ticks
  const xFmt = opt.xFmt || ((v) => fmtInt(v));
  const nx = Math.max(2, Math.min(6, Math.floor((W - m.l) / 110)));
  for (let i = 0; i <= nx; i++) {
    const v = x0 + (x1 - x0) * i / nx;
    const t = s('text', { x: X(v), y: H - 8, 'text-anchor': i === 0 ? 'start' : (i === nx ? 'end' : 'middle') });
    t.textContent = xFmt(v); svg.append(t);
  }
  series.forEach((sr, si) => {
    const p = sr.points.filter((q) => q[1] != null && isFinite(q[1]) && (!opt.log || q[1] > 0));
    if (!p.length) return;
    if (p.length > 1 && !sr.dots) {
      svg.append(s('path', { d: p.map((q, i) => `${i ? 'L' : 'M'}${X(q[0]).toFixed(1)},${Y(q[1]).toFixed(1)}`).join(''), class: `line${si + 1}` }));
    }
    if (sr.dots || p.length < 40) for (const q of p) svg.append(s('circle', { cx: X(q[0]), cy: Y(q[1]), r: 4, class: `dot${si + 1}` }));
    const last = p[p.length - 1];
    if (sr.label) {
      const t = s('text', { x: Math.min(X(last[0]) - 4, W - m.r), y: Y(last[1]) - 8, 'text-anchor': 'end', class: 'label' });
      t.textContent = sr.label; svg.append(t);
    }
  });
  // hover
  const cross = s('line', { y1: m.t, y2: H - m.b, class: 'cross', visibility: 'hidden' });
  const ring = s('circle', { r: 5, class: 'dot1', visibility: 'hidden' });
  svg.append(cross, ring);
  const hit = s('rect', { x: m.l, y: m.t, width: W - m.l - m.r, height: H - m.t - m.b, fill: 'transparent' });
  svg.append(hit);
  const all = series[0].points.filter((q) => q[1] != null && isFinite(q[1]));
  hit.addEventListener('mousemove', (ev) => {
    const r = svg.getBoundingClientRect();
    const xv = x0 + ((ev.clientX - r.left) * (W / r.width) - m.l) / (W - m.l - m.r) * (x1 - x0);
    let best = null, bd = Infinity;
    for (const q of all) { const d = Math.abs(q[0] - xv); if (d < bd) { bd = d; best = q; } }
    if (!best) return;
    cross.setAttribute('x1', X(best[0])); cross.setAttribute('x2', X(best[0])); cross.setAttribute('visibility', 'visible');
    ring.setAttribute('cx', X(best[0])); ring.setAttribute('cy', Y(best[1])); ring.setAttribute('visibility', 'visible');
    showTip(opt.tip ? opt.tip(best) : `${xFmt(best[0])}: ${fmtNum(best[1])}`, ev.clientX, ev.clientY);
  });
  hit.addEventListener('mouseleave', () => { cross.setAttribute('visibility', 'hidden'); ring.setAttribute('visibility', 'hidden'); hideTip(); });
  host.append(svg);
}

// ---------------------------------------------------------------- jobs
async function loadJobs() {
  const r = await getJSON('/api/jobs');
  const sel = $('job');
  const cur = state.job;
  sel.innerHTML = '';
  for (const j of r.jobs) {
    const age = j.last_write ? ` - last log ${fmtTime(j.last_write)}` : '';
    const pre = j.state === 'gpu' ? 'ON THE GPU NOW: ' : (j.state === 'running' ? 'running: ' : '');
    sel.append(el('option', { value: j.id, text: `${pre}${j.label}${age}` }));
  }
  state.jobs = r.jobs;
  if (!state.userPicked || !cur) state.job = r.active || (r.jobs[0] && r.jobs[0].id) || null;
  if (state.job) sel.value = state.job;
  renderJobs();
}
function pickJob(id) {
  state.job = id; state.userPicked = true; $('job').value = id;
  state.snaps = []; state.snapIdx = -1; state.snapCache.clear(); state.model = null; state.modelSig = null;
  refresh(true);
}
function renderJobs() {
  const tb = document.querySelector('#jobs tbody'); tb.innerHTML = '';
  const n = { gpu: 0, running: 0 };
  for (const j of state.jobs) {
    if (n[j.state] != null) n[j.state]++;
    const tr = el('tr', { class: j.id === state.job ? 'sel' : '', tabindex: '0' },
      el('td', { text: j.label }), el('td', { class: `st-${j.state}`, text: STATE_WORD[j.state] || j.state }),
      el('td', { text: SOURCE_WORD[j.source] || j.source }), el('td', { text: fmtTime(j.last_write) }));
    tr.addEventListener('click', () => pickJob(j.id));
    tr.addEventListener('keydown', (e) => { if (e.key === 'Enter') pickJob(j.id); });
    tb.append(tr);
  }
  $('jobs-note').textContent = `${state.jobs.length} jobs; ${n.gpu ? 'one on the GPU now' : 'none on the GPU now'}${n.running ? `, ${n.running} other running` : ''}`;
}
$('job').addEventListener('change', (e) => pickJob(e.target.value));

// ---------------------------------------------------------------- render: status
function renderStatus(d) {
  const st = $('status');
  st.textContent = d.gpu_now ? 'on the GPU now' : d.status;
  st.className = `pill ${d.gpu_now ? 'gpu' : d.status}`;
  const ol = $('stages'); ol.innerHTML = '';
  let curDesc = '';
  for (const x of d.stages || []) {
    const word = { done: 'done', current: 'now', todo: 'not started', skipped: 'skipped' }[x.state] || x.state;
    const li = el('li', { class: x.state, title: x.desc || '' }, x.label, el('span', { class: 'st', text: word }));
    ol.append(li);
    if (x.state === 'current') curDesc = `${x.label}: ${x.desc}`;
  }
  $('stage-desc').textContent = curDesc;
  const p = d.progress || {};
  $('prog-label').textContent = p.label || 'Progress';
  const frac = p.frac != null ? Math.min(1, p.frac) : (p.total ? Math.min(1, (p.done || 0) / p.total) : null);
  $('prog-num').textContent = p.total ? `${fmtInt(p.done)} / ${fmtInt(p.total)} (${(frac * 100).toFixed(1)} %${p.frac != null ? ' of the sessions' : ''})` : (p.done != null ? fmtInt(p.done) : '');
  $('bar-fill').style.width = frac != null ? `${(frac * 100).toFixed(2)}%` : '0';
  $('bar').setAttribute('aria-valuenow', frac != null ? (frac * 100).toFixed(1) : '0');
  const replay = isReplay(d);
  const tr = replay ? {} : (d.trainer || {});  // in the replay stage the trainer numbers are of the finished base stage
  const tiles = [];
  tiles.push([p.eta_estimate ? 'Time left in this stage (estimate)' : 'Time left in this stage', p.eta_s != null ? fmtDur(p.eta_s) : '-', p.eta_at ? `ends about ${fmtTime(p.eta_at)}` : (d.status === 'running' ? 'no estimate yet' : 'the job does not run')]);
  if (tr.s_per_step != null) tiles.push(['Seconds per step', fmtNum(tr.s_per_step, 3), 'median of the last 5 log lines']);
  if (tr.train && tr.train.length) {
    const last = tr.train[tr.train.length - 1];
    tiles.push(['Training loss', fmtNum(last[2], 4), `at step ${fmtInt(last[1])}`]);
  }
  if (tr.best_val) tiles.push([`Best validation ${tr.val_label || 'PER'}`, fmtNum(tr.best_val.val_per, 4), `at step ${fmtInt(tr.best_val.step)}`]);
  tiles.push(['GPU clock', d.gpu_hours != null ? `${fmtNum(d.gpu_hours, 2)} h` : '-', 'wall time of the job (it holds the GPU)']);
  tiles.push(['Last log write', d.last_write ? fmtDur(d.now - d.last_write) + ' ago' : '-', d.last_write ? fmtTime(d.last_write) : '']);
  const box = $('tiles'); box.innerHTML = '';
  for (const [k, v, dd] of tiles) box.append(el('div', { class: 'tile' }, el('div', { class: 'k', text: k }), el('div', { class: 'v', text: v }), el('div', { class: 'd', text: dd })));
  const found = d.registered ? 'Registered by the job (viewer.json).' : (d.source === 'found' ? 'Not registered: found by its pid file or log (generic log parser).' : '');
  const notes = [d.status_note, d.plan_note, d.done_text ? `DONE marker: ${d.done_text}` : null,
    d.queue_job ? `Started by the GPU queue (job ${d.queue_job}).` : null, found || null].filter(Boolean);
  $('notes').textContent = notes.join(' ');
}

// ---------------------------------------------------------------- render: E2 replay
// Arm colour = a fixed categorical slot per arm (never by rank); seed = line style.
const ARM_SLOT = { F: 1, FB: 2, SH: 3, OR: 4, ST: 5, CR: 6, FBX: 7 };
const SEED_DASH = ['', '7 4', '2 3', '10 3 2 3'];
function armColor(arm) { return `var(--s${ARM_SLOT[arm] || 1})`; }
function isReplay(d) {
  return d.kind === 'e2' && !!d.replay && !(d.stages || []).some((x) => x.state === 'current' && (x.key === 'base' || x.key === 'check'));
}
function renderReplay(d) {
  const card = $('replay-card');
  const rp = isReplay(d) ? d.replay : null;
  card.classList.toggle('hidden', !rp);
  if (!rp) return;
  const cur = rp.current;
  const tiles = [
    ['Runs done', `${fmtInt(rp.n_done)} / ${fmtInt(rp.n_planned)}`, `${fmtInt(rp.sessions_done)} of ${fmtInt(rp.sessions_total)} sessions`],
    ['Current run', cur ? cur.run : '-', cur ? (rp.roles[cur.arm] || '') : 'no run in progress'],
    ['Current session', cur && cur.session != null ? `S${cur.session}` : '-',
      cur && cur.session_started && d.status === 'running' ? `started ${fmtDur(d.now - cur.session_started)} ago` : ''],
    ['Sessions done in this run', cur ? `${cur.sessions_done} / ${cur.sessions_total}` : '-', cur ? `run started ${fmtTime(cur.t_start)}` : ''],
    ['Mean time per session', rp.mean_session_s != null ? fmtDur(rp.mean_session_s) : '-', 'all finished sessions'],
    ['Replay time left (estimate)', rp.eta_s != null ? fmtDur(rp.eta_s) : '-',
      rp.eta_at ? `ends about ${fmtTime(rp.eta_at)}` : (d.status === 'running' ? 'no estimate yet' : 'the job does not run')],
  ];
  const box = $('replay-tiles'); box.innerHTML = '';
  for (const [k, v, dd] of tiles) box.append(el('div', { class: 'tile' }, el('div', { class: 'k', text: k }), el('div', { class: 'v', text: v }), el('div', { class: 'd', text: dd })));
  $('replay-note').textContent = `${rp.eta_note} Run plan: ${rp.plan_source || 'no config found (24 runs assumed)'}.`;
  // user filter: one user at a time (U1 and U2 runs of the same arm and seed would look the same)
  const users = [...new Set(rp.runs.map((r) => r.user).filter(Boolean))].sort();
  if (!state.replayUser || !users.includes(state.replayUser)) state.replayUser = (cur && cur.run.split('-')[1]) || users[0];
  const fb = $('replay-user'); fb.innerHTML = '';
  fb.append(el('span', { class: 'muted', text: 'Simulated user:' }));
  for (const u of users) {
    const n = rp.runs.filter((r) => r.user === u && r.n_sessions).length;
    const b = el('button', { type: 'button', 'aria-pressed': String(u === state.replayUser), text: `${u} (${n} runs with data)` });
    b.addEventListener('click', () => { state.replayUser = u; renderReplay(state.data); });
    fb.append(b);
  }
  const runs = rp.runs.filter((r) => r.user === state.replayUser);
  // legend: every planned arm of this user (dimmed while it has no data) + the seed line styles
  const lg = $('replay-legend'); lg.innerHTML = '';
  const arms = [...new Set(runs.map((r) => r.arm))].sort((a, b) => (ARM_SLOT[a] || 99) - (ARM_SLOT[b] || 99));
  const sw = (color, dash) => {
    const v = s('svg', { viewBox: '0 0 26 10', 'aria-hidden': 'true' });
    v.append(s('line', { x1: 1, x2: 25, y1: 5, y2: 5, stroke: color, 'stroke-width': 2.5, 'stroke-dasharray': dash || '', 'stroke-linecap': 'round' }));
    return v;
  };
  for (const a of arms) {
    const has = runs.some((r) => r.arm === a && r.n_sessions);
    lg.append(el('span', { class: `item${has ? '' : ' off'}` }, sw(armColor(a)), `${a} ${rp.roles[a] || ''}${has ? '' : ' (no data yet)'}`));
  }
  const seeds = [...new Set(runs.map((r) => r.seed))].sort();
  lg.append(el('span', { class: 'sep', text: '|' }));
  for (const sd of seeds) lg.append(el('span', { class: 'item' }, sw('var(--text-2)', SEED_DASH[sd % SEED_DASH.length]), `seed ${sd}`));
  werChart($('chart-replay'), rp, runs.filter((r) => r.n_sessions), cur ? cur.run : null);
  // table: all runs in plan order
  const tb = document.querySelector('#replay-runs tbody'); tb.innerHTML = '';
  const WORD = { done: 'done', current: d.status === 'running' ? 'running' : 'paused', started: 'started', todo: 'not started' };
  for (const r of rp.runs) {
    const swc = el('span', { class: 'sw' }); swc.style.background = armColor(r.arm);
    tb.append(el('tr', { class: r.state },
      el('td', {}, swc, r.run), el('td', { text: `${r.arm}: ${r.role}` }), el('td', { text: r.user || '-' }),
      el('td', { class: 'num', text: r.seed != null ? String(r.seed) : '-' }), el('td', { text: WORD[r.state] || r.state }),
      el('td', { class: 'num', text: `${r.n_sessions} / ${rp.sessions_per_run}` }),
      el('td', { class: 'num', text: fmtNum(r.mean_wer, 3) }), el('td', { class: 'num', text: fmtNum(r.early_wer, 3) }),
      el('td', { class: 'num', text: fmtNum(r.late_wer, 3) }),
      el('td', { class: 'num', text: r.items != null ? `${fmtInt(r.commits)} / ${fmtInt(r.items)}` : '-' }),
      el('td', { class: `num${r.wrong ? ' no' : ''}`, text: r.wrong != null ? fmtInt(r.wrong) : '-' })));
  }
}
function werChart(host, rp, runs, curRun) {
  host.innerHTML = '';
  const pts = runs.flatMap((r) => r.sessions.filter((q) => q[1] != null));
  if (!pts.length) { host.append(el('div', { class: 'empty', text: 'No finished session for this user yet.' })); return; }
  const W = host.clientWidth || 600, H = host.clientHeight || 280;
  const m = { l: 44, r: 14, t: 18, b: 26 };
  const ss = rp.sessions; const x0 = Math.min(...ss), x1 = Math.max(...ss);
  const top = Math.max(...pts.map((q) => q[1])) * 1.06 || 1;
  const st0 = 10 ** Math.floor(Math.log10(top / 4));
  const step = [1, 2, 5, 10].map((k) => k * st0).find((v) => top / v <= 5);
  const b = Math.ceil(top / step) * step;
  const X = (v) => m.l + (v - x0) / (x1 - x0 || 1) * (W - m.l - m.r);
  const Y = (v) => H - m.b - v / b * (H - m.t - m.b);
  const svg = s('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': 'Word error rate by replay session, one line per run' });
  for (const [k, [lo, hi]] of Object.entries(rp.windows || {})) {
    const xa = X(Math.max(x0, lo - 0.5)), xb = X(Math.min(x1, hi + 0.5));
    svg.append(s('rect', { x: xa, y: m.t, width: xb - xa, height: H - m.t - m.b, class: 'band' }));
    const t = s('text', { x: (xa + xb) / 2, y: m.t - 5, 'text-anchor': 'middle' }); t.textContent = `${k} (S${lo}-S${hi})`; svg.append(t);
  }
  for (let i = 0; i * step <= b + 1e-9; i++) {
    const v = +(i * step).toPrecision(12);
    svg.append(s('line', { x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v), class: 'gridline' }));
    const t = s('text', { x: m.l - 6, y: Y(v) + 4, 'text-anchor': 'end' }); t.textContent = fmtNum(v, 2); svg.append(t);
  }
  svg.append(s('line', { x1: m.l, x2: W - m.r, y1: H - m.b, y2: H - m.b, class: 'axisline' }));
  const every = W < 500 ? 7 : (W < 800 ? 5 : 3);
  for (const si of ss) {
    if ((si - x0) % every && si !== x1) continue;
    if (si === x1 && (si - x0) % every && (si - x0) % every < every / 2) continue;  // avoid two labels side by side
    const t = s('text', { x: X(si), y: H - 8, 'text-anchor': 'middle' }); t.textContent = `S${si}`; svg.append(t);
  }
  for (const r of runs) {
    const p = r.sessions.filter((q) => q[1] != null);
    const col = armColor(r.arm), dash = SEED_DASH[(r.seed || 0) % SEED_DASH.length];
    if (p.length > 1) {
      svg.append(s('path', { d: p.map((q, i) => `${i ? 'L' : 'M'}${X(q[0]).toFixed(1)},${Y(q[1]).toFixed(1)}`).join(''),
        class: `rline${r.run === curRun ? ' cur' : ''}`, stroke: col, 'stroke-dasharray': dash }));
    }
    if (p.length === 1 || r.run === curRun) {
      const q = p[p.length - 1];
      svg.append(s('circle', { cx: X(q[0]), cy: Y(q[1]), r: 4, class: 'rdot', fill: col }));
    }
  }
  // hover: the nearest session; every run's value at that session
  const cross = s('line', { y1: m.t, y2: H - m.b, class: 'cross', visibility: 'hidden' });
  const rings = s('g', {});
  svg.append(cross, rings);
  const hit = s('rect', { x: m.l, y: m.t, width: W - m.l - m.r, height: H - m.t - m.b, fill: 'transparent' });
  svg.append(hit);
  hit.addEventListener('mousemove', (ev) => {
    const rc = svg.getBoundingClientRect();
    const xv = x0 + ((ev.clientX - rc.left) * (W / rc.width) - m.l) / (W - m.l - m.r) * (x1 - x0);
    const si = Math.max(x0, Math.min(x1, Math.round(xv)));
    const at = runs.map((r) => [r, r.sessions.find((q) => q[0] === si)]).filter(([, q]) => q && q[1] != null)
      .sort((a, c) => a[1][1] - c[1][1]);
    cross.setAttribute('x1', X(si)); cross.setAttribute('x2', X(si)); cross.setAttribute('visibility', 'visible');
    rings.innerHTML = '';
    for (const [r, q] of at) rings.append(s('circle', { cx: X(si), cy: Y(q[1]), r: 4, class: 'rdot', fill: armColor(r.arm) }));
    const rows = at.map(([r, q]) => `<span style="display:inline-block;width:8px;height:8px;border-radius:2px;background:${armColor(r.arm)}"></span> `
      + `${esc(r.run)}: WER ${fmtNum(q[1], 4)}, commits ${q[2]}/${q[3]}, wrong ${q[4]}${q[7] && q[7].length ? `, accepted ${esc(q[7].join(', '))}` : ''}`);
    showTip(`<strong>S${si}</strong><br>${rows.length ? rows.join('<br>') : 'no result yet'}`, ev.clientX, ev.clientY);
  });
  hit.addEventListener('mouseleave', () => { cross.setAttribute('visibility', 'hidden'); rings.innerHTML = ''; hideTip(); });
  host.append(svg);
}

// ---------------------------------------------------------------- render: charts
function renderCharts(d) {
  renderReplay(d);
  const tr = d.trainer;
  const tc = $('train-card');
  tc.classList.toggle('hidden', !tr);
  $('train-title').textContent = isReplay(d)
    ? `Base stage (finished ${d.replay.base_done_t ? fmtTime(d.replay.base_done_t) : '-'}): training loss` : 'Training loss';
  if (tr) {
    const m413 = d.kind === 'm413' || d.kind === 'e2';
    $('loss-note').textContent = m413 ? 'Lower is better. Mean CTC loss of the last 100 steps.' : 'Lower is better. Loss values as the job log gives them.';
    $('val-note').textContent = m413 ? 'Phoneme error rate (PER) on the held-out validation sentences. Lower is better.'
      : `Validation ${tr.val_label || 'metric'} as the job log gives it. Lower is better.`;
    const total = tr.total_steps;
    const loss = tr.train.map((r) => [r[1], r[2], r[0]]);
    lineChart($('chart-loss'), [{ points: loss, label: 'train loss' }], {
      log: true, xMax: total, xMin: 0, aria: 'Training loss by step', yFmt: (v) => fmtNum(v, 2),
      tip: (q) => `Step ${fmtInt(q[0])}<br>Loss ${fmtNum(q[1], 4)}<br>${fmtTime(q[2])}`,
    });
    const vl = tr.val_label || 'PER';
    lineChart($('chart-val'), [{ points: tr.val.map((r) => [r[1], r[2], r[0], r[3]]), dots: tr.val.length < 3 }], {
      xMax: total, xMin: 0, zero: true, aria: `Validation ${vl} by step`, yFmt: (v) => fmtNum(v, 2),
      empty: m413 ? 'No validation result yet (every 5 % of the steps).' : 'No validation record in the job log.',
      tip: (q) => `Step ${fmtInt(q[0])}<br>${esc(vl)} ${fmtNum(q[1], 4)}<br>val loss ${fmtNum(q[3], 2)}<br>${fmtTime(q[2])}`,
    });
    lineChart($('chart-sps'), [{ points: tr.train.map((r) => [r[1], r[4], r[0]]) }], {
      xMax: total, xMin: 0, zero: true, aria: 'Seconds per step', yFmt: (v) => fmtNum(v, 2),
      tip: (q) => `Step ${fmtInt(q[0])}<br>${fmtNum(q[1], 3)} s per step<br>${fmtTime(q[2])}`,
    });
    lineChart($('chart-lr'), [{ points: tr.train.map((r) => [r[1], r[3], r[0]]) }], {
      xMax: total, xMin: 0, zero: true, aria: 'Learning rate', yFmt: (v) => v.toExponential(0),
      tip: (q) => `Step ${fmtInt(q[0])}<br>LR ${q[1].toExponential(3)}`,
    });
  }
  const rc = $('runs-card');
  const hasRuns = (d.finished_runs && d.finished_runs.length) || d.current_run;
  rc.classList.toggle('hidden', !hasRuns);
  if (hasRuns) {
    const cr = d.current_run;
    $('cur-run-title').textContent = cr ? `${cr.t_end ? 'Last run' : 'Current run'}: ${cr.run} (train loss by step)` : 'Current run';
    lineChart($('chart-run'), [{ points: cr ? cr.curve.map((q) => [q[1], q[2], q[0], q[3]]) : [] }], {
      xMin: 0, xMax: cr ? cr.steps_total : null, aria: 'Loss of the current run', log: true, yFmt: (v) => fmtNum(v, 2),
      tip: (q) => `Step ${fmtInt(q[0])}<br>Loss ${fmtNum(q[1], 4)}<br>${fmtNum(q[3], 3)} s per step<br>${fmtTime(q[2])}`,
    });
    $('runs-note').textContent = `${(d.finished_runs || []).length} finished; ${d.trained_false || 0} not trained`;
    renderRuns(d.finished_runs || []);
  }
}
function renderRuns(rows) {
  const { k, dir } = state.sort;
  rows = rows.slice().sort((a, b) => {
    const x = a[k], y = b[k];
    if (x == null && y == null) return 0; if (x == null) return 1; if (y == null) return -1;
    return (x < y ? -1 : x > y ? 1 : 0) * dir;
  });
  const tb = document.querySelector('#runs tbody'); tb.innerHTML = '';
  for (const r of rows.slice(0, 400)) {
    tb.append(el('tr', {},
      el('td', { text: r.run }), el('td', { text: r.stage || '' }), el('td', { class: 'num', text: r.lr != null ? r.lr : '-' }),
      el('td', { class: 'num', text: fmtInt(r.steps_total) }), el('td', { class: 'num', text: fmtNum(r.final_loss, 4) }),
      el('td', { class: r.trained === false ? 'no' : '', text: r.trained == null ? '-' : (r.trained ? 'yes' : 'no') }),
      el('td', { class: 'num', text: fmtNum(r.val_cer, 4) }), el('td', { class: 'num', text: fmtNum(r.test_cer, 4) }),
      el('td', { text: fmtTime(r.t_end) })));
  }
}
document.querySelectorAll('#runs th').forEach((th) => th.addEventListener('click', () => {
  const k = th.dataset.k;
  state.sort = { k, dir: state.sort.k === k ? -state.sort.dir : 1 };
  if (state.data) renderRuns(state.data.finished_runs || []);
}));

// ---------------------------------------------------------------- model layers
function renderModel(mj) {
  const box = $('layers'); box.innerHTML = '';
  if (!mj) {
    $('model-note').textContent = '';
    box.append(el('p', { class: 'muted small', text: 'No layer diagram yet. The snapshot worker builds it from a checkpoint (first run about 20 s after the start).' }));
    return;
  }
  const ck = mj.checkpoint || {};
  $('model-note').textContent = `${fmtInt(mj.total_params)} parameters. Checkpoint ${ck.folder || ''}/${ck.file || ''}${ck.step != null ? `, step ${fmtInt(ck.step)}` : ''}.`;
  const maxP = Math.max(...mj.layers.map((l) => l.params));
  mj.layers.forEach((L, i) => {
    if (i) box.append(el('div', { class: 'arrow', text: '↓' }));
    const shapes = L.tensors.map((t) => `${t.name} [${t.shape.join(' x ')}]`).join('   ');
    const pb = el('div', { class: 'pbar' }, el('div'));
    pb.firstChild.style.width = `${Math.max(0.5, 100 * L.params / maxP)}%`;
    const b = el('button', { class: 'layer', type: 'button', 'data-key': L.key },
      el('span', { class: 'name', text: L.label + (L.io ? ` (${L.io})` : '') }),
      el('span', { class: 'desc', text: L.desc || '' }),
      el('span', { class: 'params', text: `${fmtInt(L.params)} params${L.params_trained === 0 ? ' (fixed)' : ''}` }),
      pb, el('span', { class: 'shape', text: shapes }));
    b.addEventListener('click', () => focusLayer(L.key));
    box.append(b);
  });
}
const MAP_KEY = { day_W: 'day', kern: 'day', out: 'out' };
function focusLayer(key) {
  let k = MAP_KEY[key] || key;
  const m = /^grus\.(\d+)$/.exec(key); if (m) k = `gru${m[1]}`;
  state.focus = k;
  document.querySelectorAll('.hm').forEach((h) => h.classList.toggle('focus', h.dataset.key === k));
  const t = document.querySelector(`.hm[data-key="${k}"]`);
  if (t) t.scrollIntoView({ behavior: 'smooth', block: 'center' });
}

// ---------------------------------------------------------------- activations
function b64bytes(b64) { const s0 = atob(b64); const u = new Uint8Array(s0.length); for (let i = 0; i < s0.length; i++) u[i] = s0.charCodeAt(i); return u; }
function lerp(a, b, t) { return a + (b - a) * t; }
function hex(h) { return [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)); }
function ramp(stops) {
  const c = stops.map(hex); const lut = new Uint8ClampedArray(256 * 3);
  for (let i = 0; i < 256; i++) {
    const x = i / 255 * (c.length - 1), j = Math.min(c.length - 2, Math.floor(x)), t = x - j;
    for (let k = 0; k < 3; k++) lut[i * 3 + k] = lerp(c[j][k], c[j + 1][k], t);
  }
  return lut;
}
function luts() {
  const dark = isDark();
  return {
    div: ramp(dark ? ['#84b9f3', '#2370cd', '#383838', '#c43a3b', '#f29a9a'] : ['#0e3d7e', '#519ced', '#efefef', '#ec4647', '#8c1c1d']),
    seq: ramp(dark ? ['#1c1c1c', '#1b64be', '#84b9f3', '#e6f0fd'] : ['#ffffff', '#9dc8f7', '#2370cd', '#0e3d7e']),
  };
}
function drawMap(canvas, map, lut) {
  const u = b64bytes(map.data);
  canvas.width = map.cols; canvas.height = map.rows;
  const ctx = canvas.getContext('2d');
  const img = ctx.createImageData(map.cols, map.rows);
  for (let i = 0; i < u.length; i++) { const v = u[i] * 3; img.data[i * 4] = lut[v]; img.data[i * 4 + 1] = lut[v + 1]; img.data[i * 4 + 2] = lut[v + 2]; img.data[i * 4 + 3] = 255; }
  ctx.putImageData(img, 0, 0);
  return u;
}
function scaleBar(lut, lo, hi) {
  const c = el('canvas'); c.width = 128; c.height = 1;
  const ctx = c.getContext('2d'); const img = ctx.createImageData(128, 1);
  for (let i = 0; i < 128; i++) { const v = Math.round(i / 127 * 255) * 3; img.data.set([lut[v], lut[v + 1], lut[v + 2], 255], i * 4); }
  ctx.putImageData(img, 0, 0);
  return el('div', { class: 'scale' }, el('span', { text: fmtNum(lo, 2) }), c, el('span', { text: fmtNum(hi, 2) }));
}
async function loadSnapshots() {
  if (!state.job) return;
  const idx = await getJSON(`/api/snapshots/${encodeURIComponent(state.job)}`);
  const list = (idx && idx.snapshots) || [];
  const atEnd = state.snapIdx < 0 || state.snapIdx >= state.snaps.length - 1;
  const changed = list.length !== state.snaps.length;
  state.snaps = list;
  const r = $('snap-range');
  r.max = Math.max(0, list.length - 1);
  if (!list.length) {
    state.snapIdx = -1;
    $('snap-label').textContent = '';
    $('heatmaps').innerHTML = '';
    $('decoded').textContent = 'No snapshot yet for this job. The worker takes one for the running job when a new checkpoint exists. Activations work for the look-ahead GRU decoder (M4-13 / E2) only; other models show the layer diagram only.';
    $('act-note').textContent = '';
    renderTrend();
    return;
  }
  if (atEnd && changed) state.snapIdx = list.length - 1;
  if (state.snapIdx < 0) state.snapIdx = list.length - 1;
  r.value = state.snapIdx;
  if (changed || !$('heatmaps').childElementCount) await drawSnapshot();
  renderTrend();
}
async function drawSnapshot() {
  const meta = state.snaps[state.snapIdx];
  if (!meta) return;
  let snap = state.snapCache.get(meta.file);
  if (!snap) {
    snap = await getJSON(`/api/snapshot/${encodeURIComponent(state.job)}/${encodeURIComponent(meta.file)}`);
    state.snapCache.set(meta.file, snap);
    if (state.snapCache.size > 40) state.snapCache.delete(state.snapCache.keys().next().value);
  }
  const ck = snap.checkpoint || {};
  $('snap-label').textContent = `Snapshot ${state.snapIdx + 1} of ${state.snaps.length}: ${ck.file || ''} at step ${fmtInt(ck.step)}, taken ${fmtTime(snap.time)}`;
  const c = meta.cost || {};
  $('act-note').textContent = c.cpu_s != null ? `Last snapshot cost: ${fmtNum(c.cpu_s, 1)} s CPU, ${fmtNum(c.wall_s, 1)} s wall` : '';
  const dec = snap.decoded || {};
  const dbox = $('decoded'); dbox.innerHTML = '';
  dbox.append(
    el('div', { class: 'row' }, el('strong', { text: 'Target sentence: ' }), dec.text || '(text not available)'),
    el('div', { class: 'row' }, el('strong', { text: 'Target phonemes: ' }), el('span', { class: 'ph', text: (dec.ref || []).join(' ') })),
    el('div', { class: 'row' }, el('strong', { text: 'Model output (greedy): ' }), el('span', { class: 'ph', text: (dec.hyp || []).join(' ') || '(nothing)' })),
    el('div', { class: 'row muted small', text: `Phoneme error rate on this one sentence: ${fmtNum(dec.per, 3)}. ${fmtInt(dec.bins)} input bins of 20 ms, ${fmtInt(dec.frames)} output steps. Validation item ${snap.sentence ? snap.sentence.item : ''} of session S${snap.sentence ? snap.sentence.session_index : ''}.` }));
  const L = luts();
  const host = $('heatmaps'); host.innerHTML = '';
  for (const layer of snap.layers || []) {
    const signed = layer.map.lo < 0;
    const lut = signed ? L.div : L.seq;
    const cv = el('canvas', { 'aria-label': `${layer.label} heat map` });
    const st = layer.stats || {};
    const statTxt = layer.key === 'out'
      ? `blank share ${fmtNum(st.blank_share, 3)}, mean top probability ${fmtNum(st.mean_max_prob, 3)}`
      : `mean ${fmtNum(st.mean, 3)}, sd ${fmtNum(st.std, 3)}, mean |x| ${fmtNum(st.mean_abs, 3)}${st.saturated != null ? `, saturated ${fmtNum(100 * st.saturated, 2)} %` : ''}, flat units ${fmtNum(100 * st.flat_units, 1)} %`;
    const m = layer.map;
    const rowsNote = m.unit_stride > 1 ? `every ${m.unit_stride}th of ${m.units_total} ${layer.unit}s` : `${m.units_total} ${layer.unit}s`;
    const box = el('div', { class: `hm${layer.key === 'out' ? ' out' : ''}${state.focus === layer.key ? ' focus' : ''}`, 'data-key': layer.key },
      el('h4', { text: layer.label }), el('div', { class: 'desc', text: `${layer.desc} Rows: ${rowsNote}. Columns: ${m.cols} time points of ${layer.time_ms * m.time_pool} ms.` }),
      cv, scaleBar(lut, m.lo, m.hi), el('div', { class: 'stats', text: statTxt }));
    host.append(box);
    const u = drawMap(cv, m, lut);
    cv.addEventListener('mousemove', (ev) => {
      const r = cv.getBoundingClientRect();
      const col = Math.min(m.cols - 1, Math.floor((ev.clientX - r.left) / r.width * m.cols));
      const row = Math.min(m.rows - 1, Math.floor((ev.clientY - r.top) / r.height * m.rows));
      const v = m.lo + u[row * m.cols + col] / 255 * (m.hi - m.lo);
      const name = layer.row_labels ? layer.row_labels[row] : `${layer.unit} ${row * m.unit_stride}`;
      showTip(`${esc(name)}<br>time ${fmtNum(col * layer.time_ms * m.time_pool / 1000, 2)} s<br>value ${fmtNum(v, 3)}`, ev.clientX, ev.clientY);
    });
    cv.addEventListener('mouseleave', hideTip);
  }
}
function renderTrend() {
  const t = $('trend'); const th = t.querySelector('thead'), tb = t.querySelector('tbody');
  th.innerHTML = ''; tb.innerHTML = '';
  const list = state.snaps;
  if (!list.length) return;
  const keys = Object.keys(list[list.length - 1].mean_abs || {}).filter((k) => k !== 'out');
  th.append(el('tr', {}, el('th', { text: 'Step' }), el('th', { class: 'num', text: 'PER (1 sentence)' }),
    ...keys.map((k) => el('th', { class: 'num', text: `${k} |x|` })), ...keys.filter((k) => k.startsWith('gru')).map((k) => el('th', { class: 'num', text: `${k} sat. %` }))));
  for (const s0 of list.slice(-60).reverse()) {
    tb.append(el('tr', {}, el('td', { text: fmtInt(s0.step) }), el('td', { class: 'num', text: fmtNum(s0.per, 3) }),
      ...keys.map((k) => el('td', { class: 'num', text: fmtNum((s0.mean_abs || {})[k], 3) })),
      ...keys.filter((k) => k.startsWith('gru')).map((k) => el('td', { class: 'num', text: fmtNum(100 * ((s0.saturated || {})[k] || 0), 2) }))));
  }
}
$('snap-range').addEventListener('input', (e) => { state.snapIdx = +e.target.value; drawSnapshot(); });
$('snap-prev').addEventListener('click', () => { if (state.snapIdx > 0) { state.snapIdx--; $('snap-range').value = state.snapIdx; drawSnapshot(); } });
$('snap-next').addEventListener('click', () => { if (state.snapIdx < state.snaps.length - 1) { state.snapIdx++; $('snap-range').value = state.snapIdx; drawSnapshot(); } });
$('snap-play').addEventListener('click', () => {
  if (state.playing) { clearInterval(state.playing); state.playing = null; $('snap-play').textContent = 'Play'; return; }
  if (state.snapIdx >= state.snaps.length - 1) state.snapIdx = -1;
  $('snap-play').textContent = 'Pause';
  state.playing = setInterval(() => {
    if (state.snapIdx >= state.snaps.length - 1) { clearInterval(state.playing); state.playing = null; $('snap-play').textContent = 'Play'; return; }
    state.snapIdx++; $('snap-range').value = state.snapIdx; drawSnapshot();
  }, 1200);
});

// ---------------------------------------------------------------- logs + footer
function renderLogs(d) {
  const q = (d.queue_lines || []).length ? `\n\n--- GPU queue log ---\n${d.queue_lines.join('\n')}` : '';
  $('log').textContent = ((d.log_lines || []).join('\n') || '(no job log)') + q;
  $('tlog-title').textContent = d.trainer_lines_title || 'Trainer log';
  const has = (d.trainer_lines || []).length;
  $('tlog').classList.toggle('hidden', !has); $('tlog-title').classList.toggle('hidden', !has);
  $('tlog').textContent = (d.trainer_lines || []).map((l) => (l.length > 400 ? l.slice(0, 400) + ' ...' : l)).join('\n');
  for (const p of [$('log'), $('tlog')]) p.scrollTop = p.scrollHeight;
}
async function renderFooter() {
  let w = {};
  try { w = await getJSON('/api/worker'); } catch (e) { /* ignore */ }
  const parts = [`Updated ${new Date().toLocaleTimeString()}.`];
  if (w && w.state) {
    parts.push(`Snapshot worker: ${w.state}${w.next ? `, next check ${fmtTime(w.next)}` : ''}, every ${w.every_min} min.`);
    const last = w.last && w.last.snapshot && w.last.snapshot.result;
    if (last) parts.push(`Last result: ${last.result}${last.cost ? ` (${fmtNum(last.cost.cpu_s, 1)} s CPU)` : ''}.`);
  } else parts.push('Snapshot worker: not running.');
  parts.push('Server: 127.0.0.1 only. The viewer only reads the job files; it never writes to a job folder.');
  $('footer').textContent = parts.join(' ');
}

// ---------------------------------------------------------------- main loop
async function refresh(full) {
  try {
    if (full || !state.job) await loadJobs();
    if (!state.job) { $('status').textContent = 'no job found'; return; }
    const d = await getJSON(`/api/job/${encodeURIComponent(state.job)}`);
    state.data = d;
    renderStatus(d); renderCharts(d); renderLogs(d);
    const mj = await getJSON(`/api/model/${encodeURIComponent(state.job)}`);
    const sig = mj ? mj.sig : null;
    if (sig !== state.modelSig || !state.modelSig) { state.modelSig = sig; renderModel(mj); }
    await loadSnapshots();
    await renderFooter();
  } catch (e) {
    $('status').textContent = 'server not reachable';
    $('status').className = 'pill failed';
  }
}
let tick = 0;
refresh(true);
setInterval(() => { tick++; refresh(tick % 6 === 0); }, POLL_MS);
let rz = null;
window.addEventListener('resize', () => { clearTimeout(rz); rz = setTimeout(() => state.data && renderCharts(state.data), 200); });
