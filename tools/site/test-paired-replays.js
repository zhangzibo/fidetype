'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const md = require('./md');
const { pairedReplays, mdPages } = require('./build');

// In-memory format examples only. No recordings, replay calls or site writes.
const digest = 'a'.repeat(64);
const render = (raw, idle) => pairedReplays(file => ({
  'benchmark/site/paired-raw-replay.json': raw,
  'benchmark/site/paired-null-replay.json': idle,
})[file]);

function rawReport() {
  const metrics = {};
  for (const [key, median] of Object.entries({
    unguarded: 10, guarded: 12, paired_total_delta: 1, paired_policy_and_sink_delta: -0.25,
  })) {
    for (const q of [50, 95]) {
      const value = q === 50 ? median : median + 2;
      metrics[`${key}_p${q}_ms`] = { value, ci: [value - 1, value + 1] };
    }
  }
  return {
    source: 'user-supplied offline windows, origin unverified', research_only: true,
    model: 'emg2qwerty-p11-01', version: '1', readout: 'ctc-beam4-nbest4-noalign-v1',
    input_sha256: digest, profile_sha256: digest, weights_sha256: digest,
    window: { samples: 320, channels: 32, hz: 2000 }, trials_per_arm: 12,
    ci: { method: 'paired session bootstrap', sessions: 3, level: 0.95, draws: 2000, seed: 0 },
    metrics,
  };
}

function nullReport() {
  const point = value => ({ value, ci95: [value, value] });
  const rate = commits => ({ commits, per_window: point(commits / 8), per_exposure_hour: point(commits * 60) });
  return {
    source: 'recorded', condition: 'other_movement', sessions: 2, windows: 8, exposure_ms: 60000,
    input_sha256: digest, ci: { method: 'paired whole-session percentile bootstrap', draws: 2000, seed: 0 },
    rates: { unguarded: rate(2), guarded: rate(0), guarded_minus_unguarded: rate(-2) },
  };
}

test('absent reports leave only a link to the guide', () => {
  const html = render();
  assert.doesNotMatch(html, /<table/);
  assert.match(html, /href="\.\.\/docs\/paired-null-replay\.html"/);
  assert.ok(mdPages().some(p => p.out === 'docs/paired-null-replay.html'));
});

test('guide links to the comparison and both replay instructions', () => {
  const read = file => fs.readFileSync(path.join(__dirname, file), 'utf8');
  const { html } = md.render(read('../../docs/paired-null-replay.md'));
  assert.match(html, /benchmark\/#guard-comparison/);
  assert.match(read('templates/benchmark.html'), /id="guard-comparison"/);
  for (const id of ['raw-emg-decision-time', 'local-recording-derived-windows']) {
    assert.ok(html.includes(`href="#${id}"`) && html.includes(`id="${id}"`));
  }
});

test('raw EMG preserves both paired deltas and timing boundaries', () => {
  const html = render(rawReport());
  assert.match(html, /unverified/);
  assert.match(html, /excludes acquisition/);
  assert.ok(html.includes('Total difference</td><td>1.00 [0.00, 2.00]'));
  assert.ok(html.includes('Policy and delivery difference</td><td>-0.25 [-1.25, 0.75]'));
  assert.ok(html.includes('14.00 [13.00, 15.00]'));
  assert.doesNotMatch(html, /False activations/);
});

test('recorded condition uses exposure hours, percentage points and zero counts', () => {
  const html = render(undefined, nullReport());
  assert.match(html, /Other movement.*8 windows.*2 sessions.*60 seconds/);
  assert.ok(html.includes('Guarded</td><td>0</td><td>0.00 [0.00, 0.00]'));
  assert.ok(html.includes('-25.00 [-25.00, -25.00]</td><td>-120.00 [-120.00, -120.00]'));
  assert.doesNotMatch(html, /Offline raw EMG/);
});

test('only approved fields appear when both reports exist', () => {
  const raw = rawReport(), idle = nullReport();
  const marker = '<script>privateRow()</script>';
  raw.guard_config_id = marker;
  raw.rows = [{ text: marker }];
  idle.boundary = marker;
  idle.rates.unguarded.session_ids = [marker];
  const html = render(raw, idle);
  assert.equal(html.match(/<table>/g).length, 2);
  assert.doesNotMatch(html, /privateRow|<script|a{64}/);
});

test('reject generated modes, malformed intervals, invalid denominators and injected values', () => {
  for (const change of [
    raw => { raw.source = 'generated noise only, random toy crt-ctc weights, dummy calibration labels'; },
    (_, idle) => { idle.source = 'generated'; },
    raw => { raw.profile_sha256 = ''; },
    raw => { raw.metrics.guarded_p95_ms.ci = [5, 2]; },
    raw => { raw.metrics.guarded_p95_ms.value = 1; },
    raw => { raw.metrics.unguarded_p50_ms.value = Infinity; },
    raw => { raw.ci.sessions = '<img>'; },
    (_, idle) => { idle.condition = '<img>'; },
    (_, idle) => { idle.rates.guarded.per_window.ci95 = [0, '1']; },
    (_, idle) => { idle.rates.guarded_minus_unguarded.commits = 1; },
    (_, idle) => { idle.exposure_ms = 0; },
    (_, idle) => { idle.windows++; },
  ]) {
    const raw = rawReport(), idle = nullReport();
    change(raw, idle);
    assert.throws(() => render(raw, idle), /Invalid or unsupported paired replay aggregate/);
  }
});
