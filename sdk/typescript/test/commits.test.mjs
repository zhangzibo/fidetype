// commitExtent (full or prefix commit) on the shared vectors (Python parity: scripts/extent-parity.mjs).
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import * as sdk from "../dist/index.js";

const data = sdk.parseJson(readFileSync(new URL("./commit-extent-vectors.json", import.meta.url), "utf8"), { allowConstants: true });

test("commitExtent gives the expected extent on every shared vector", () => {
  assert.ok(data.vectors.length >= 50);
  for (const v of data.vectors) assert.equal(sdk.commitExtent(v.event), v.expected, v.id);
});

test("isPrefixCommit and isFullCommit follow commitExtent", () => {
  for (const v of data.vectors) {
    assert.equal(sdk.isPrefixCommit(v.event), v.expected === "prefix", v.id);
    assert.equal(sdk.isFullCommit(v.event), v.expected === "full", v.id);
  }
});

test("a count of infinity is not a valid word count: prefix (fail-safe), as in Python", () => {
  const ev = { type: "trust_decision", action: "COMMIT", is_final: true, n_words_committed: Infinity, n_words_top1: 3 };
  assert.equal(sdk.commitExtent(ev), "prefix");
  assert.equal(sdk.commitExtent({ ...ev, n_words_committed: 3, n_words_top1: -Infinity }), "prefix");
  assert.equal(sdk.commitExtent({ ...ev, commit_unit: "sentence" }), "prefix");
});

test("hasInvalidWordCount: a set count that is not a valid word count (withhold)", () => {
  const c = (extra) => ({ type: "trust_decision", action: "COMMIT", is_final: true, shown: ["a b c"], ...extra });
  for (const bad of ["2", 2.5, true, NaN, Infinity, -Infinity, -1, -1n, [2], { n: 2 }]) {
    assert.equal(sdk.hasInvalidWordCount(c({ n_words_committed: bad, n_words_top1: 3 })), true, String(bad));
    assert.equal(sdk.hasInvalidWordCount(c({ n_words_committed: 2, n_words_top1: bad })), true, String(bad));
  }
  assert.equal(sdk.hasInvalidWordCount(c({})), false);
  assert.equal(sdk.hasInvalidWordCount(c({ n_words_committed: null, n_words_top1: null })), false);
  assert.equal(sdk.hasInvalidWordCount(c({ n_words_committed: 2, n_words_top1: 3.0 })), false);
  assert.equal(sdk.hasInvalidWordCount(c({ n_words_committed: 2n, n_words_top1: 0 })), false);
  // every shared vector with an invalid count is a prefix commit
  for (const v of data.vectors) {
    if (v.expected !== null && sdk.hasInvalidWordCount(v.event) && v.event.complete === undefined) assert.equal(v.expected, "prefix", v.id);
  }
});

test("DecisionTracker sets extent on text COMMIT decisions only", () => {
  const t = new sdk.DecisionTracker();
  const base = { type: "trust_decision", session: "s", is_final: true, p_top1: 0.9, score_semantics: "calibrated_prob" };
  const full = t.push({ ...base, seq: 1, utterance: 1, action: "COMMIT", shown: ["hello there"] });
  assert.equal(full.kind, "commit");
  assert.equal(full.extent, "full");
  const pre = t.push({ ...base, seq: 2, utterance: 2, action: "COMMIT", shown: ["please call"], complete: false });
  assert.equal(pre.kind, "commit");
  assert.equal(pre.extent, "prefix");
  const off = t.push({ ...base, seq: 3, utterance: 3, action: "OFFER", shown: ["a", "b"] });
  assert.equal(off.extent, null);
  const prev = t.push({ ...base, seq: 4, utterance: 4, action: "COMMIT", shown: ["x"], is_final: false });
  assert.equal(prev.kind, "preview");
  assert.equal(prev.extent, null);
  assert.equal(t.push("not json").extent, null);
});

// --- review fixes: large counts, intent and control paths, finality ----------------------------------------

const BIG_PREFIX = '{"type": "trust_decision", "session": "s", "seq": 1, "utterance": 1, "is_final": true, "action": "COMMIT", '
  + '"shown": ["a b"], "p_top1": 0.9, "score_semantics": "calibrated_prob", '
  + '"n_words_committed": 9007199254740992, "n_words_top1": 9007199254740993}';

test("distinct counts above 2^53 that round to the same number are never a full commit", () => {
  // Python compares the exact integers: 9007199254740992 < 9007199254740993, a prefix commit.
  for (const ev of [JSON.parse(BIG_PREFIX), sdk.parseJson(BIG_PREFIX)]) {
    assert.equal(ev.n_words_committed, ev.n_words_top1); // the parser rounded both counts to 2^53
    assert.equal(sdk.commitExtent(ev), "prefix");
    assert.equal(sdk.isFullCommit(ev), false);
  }
  // NTS 1.0 RC5 (FEP-0013, TD-F2): a count above 2^53 - 1 is a format error, so the tracker refuses the decision.
  const d = new sdk.DecisionTracker().push(BIG_PREFIX);
  assert.equal(d.kind, "invalid");
  assert.equal(d.extent, null);
});

test("a count that is not a safe integer gives prefix (fail-safe), whatever the other count", () => {
  const c = (k, m) => ({ type: "trust_decision", action: "COMMIT", is_final: true, n_words_committed: k, n_words_top1: m });
  const big = Number.MAX_SAFE_INTEGER + 1;
  for (const [k, m] of [[big, big], [big, 3], [3, big], [-big, -big], [1e300, 1e300], [Number.MAX_SAFE_INTEGER + 2, big]]) {
    assert.equal(sdk.commitExtent(c(k, m)), "prefix", `${k} ${m}`);
  }
  // the largest safe integers still compare exactly
  assert.equal(sdk.commitExtent(c(Number.MAX_SAFE_INTEGER, Number.MAX_SAFE_INTEGER)), "full");
  assert.equal(sdk.commitExtent(c(Number.MAX_SAFE_INTEGER - 1, Number.MAX_SAFE_INTEGER)), "prefix");
  // a single large count is not compared (the other one is missing): the next rules apply, as in Python
  assert.equal(sdk.commitExtent({ ...c(big, 3), n_words_top1: undefined }), "full");
  // float literals are floats in Python too: the same value, compared exactly (parity); integer literals are rounded
  const lit = (k, m) => sdk.parseJson(`{"type": "trust_decision", "action": "COMMIT", "is_final": true, "n_words_committed": ${k}, "n_words_top1": ${m}}`);
  assert.equal(sdk.commitExtent(lit("1e300", "1e300")), "full");
  assert.equal(sdk.commitExtent(lit("1e20", "1e21")), "prefix");
  assert.equal(sdk.commitExtent(lit("100000000000000000000", "100000000000000000000")), "prefix");
  assert.equal(sdk.commitExtent(lit("1e20", "100000000000000000000")), "prefix");
  // a complete mark comes first: the counts are not read
  assert.equal(sdk.commitExtent({ ...c(big, big), complete: true }), "full");
});

test("intent and control decisions have no extent, even with text-commit fields", () => {
  const extra = { complete: true, n_words_committed: 2, n_words_top1: 2, commit_unit: "sentence" };
  const intent = { type: "trust_decision", profile: "intent", session: "u", seq: 1, unit: 0, is_final: true, action: "COMMIT",
    p_top1: 0.97, score_semantics: "calibrated_prob", risk_class: "safe", threshold: 0.5, intent: "intent.stop", role: "action" };
  const control = { type: "trust_decision", profile: "control", session: "c", seq: 1, tick: 1, t: 0.02, is_final: true,
    action: "COMMIT", state: "act", velocity: [40.0, -12.0], raw: [40.0, -12.0], gain: 1.0, units: "mm/s", reasons: ["ok"],
    reason: "ok", p_top1: null, score_semantics: "calibrated_prob", authority: 1.0, engagement: 1, v_max: 400.0, ttl_s: 0.06 };
  for (const ev of [intent, control, { ...intent, ...extra }, { ...control, ...extra }]) {
    assert.equal(sdk.commitExtent(ev), null, ev.profile);
    assert.equal(sdk.isFullCommit(ev), false);
    assert.equal(sdk.isPrefixCommit(ev), false);
  }
  const ti = new sdk.DecisionTracker();
  const di = ti.push({ ...intent, ...extra });
  assert.equal(di.kind, "commit");
  assert.equal(di.forward, true);
  assert.equal(di.committed, "intent.stop");
  assert.equal(di.extent, null);
  const tc = new sdk.DecisionTracker();
  const dc = tc.push({ ...control, ...extra });
  assert.equal(dc.kind, "commit");
  assert.equal(dc.tick, 1);
  assert.equal(dc.extent, null);
});

test("on every intent and control decision log vector, extent is set only on accepted final text COMMITs", () => {
  const root = new URL("../../../spec/conformance/", import.meta.url);
  let intentCommits = 0, controlCommits = 0, textCommits = 0;
  for (const dir of ["fep-0003", "fep-0005"]) {
    for (const f of readdirSync(new URL(dir + "/", root)).filter((x) => x.endsWith(".jsonl"))) {
      const t = new sdk.DecisionTracker();
      for (const line of readFileSync(new URL(`${dir}/${f}`, root), "utf8").split("\n")) {
        if (!line.trim()) continue;
        let ev;
        try { ev = JSON.parse(line); } catch { continue; }
        if (!ev || ev.type !== "trust_decision") continue;
        const d = t.push(line);
        if (d.kind === "commit" && d.profile === "intent") intentCommits++;
        if (d.kind === "commit" && d.profile === "control") controlCommits++;
        if (d.kind === "commit" && d.profile === "text") {
          textCommits++;
          assert.equal(d.extent, sdk.commitExtent(d.event), `${dir}/${f}`);
          assert.notEqual(d.extent, null, `${dir}/${f}`);
        } else {
          assert.equal(d.extent, null, `${dir}/${f} seq ${ev.seq}: ${d.profile} ${d.kind}`);
        }
      }
    }
  }
  assert.ok(intentCommits > 0 && controlCommits > 0 && textCommits > 0, `${intentCommits} ${controlCommits} ${textCommits}`);
});

test("finality: only an accepted final COMMIT has an extent", () => {
  const base = { type: "trust_decision", session: "s", p_top1: 0.9, score_semantics: "calibrated_prob", action: "COMMIT" };
  const t = new sdk.DecisionTracker();
  // no is_final key: commitExtent reads it as final (Python, older logs), but the tracker does not act on it
  const noFinal = { ...base, seq: 1, utterance: 1, shown: ["hi"] };
  assert.equal(sdk.commitExtent(noFinal), "full");
  assert.equal(sdk.isFinalCommit(noFinal), false);
  const d1 = t.push(noFinal);
  assert.equal(d1.forward, false);
  assert.equal(d1.extent, null);
  // a prefix commit is final: it is forwarded, with extent "prefix"
  const d2 = t.push({ ...base, seq: 2, utterance: 2, is_final: true, shown: ["please call"], complete: false });
  assert.equal(d2.forward, true);
  assert.equal(d2.extent, "prefix");
  // a second final decision for the same utterance is invalid: no extent
  const d3 = t.push({ ...base, seq: 3, utterance: 2, is_final: true, shown: ["please call me"], complete: true });
  assert.equal(d3.kind, "invalid");
  assert.equal(d3.forward, false);
  assert.equal(d3.extent, null);
});

test("bigint counts are exact integers (Python int), also mixed with numbers", () => {
  const c = (k, m) => ({ type: "trust_decision", action: "COMMIT", is_final: true, n_words_committed: k, n_words_top1: m });
  assert.equal(sdk.commitExtent(c(3n, 5n)), "prefix");
  assert.equal(sdk.commitExtent(c(5n, 5n)), "full");
  assert.equal(sdk.commitExtent(c(3n, 5)), "prefix");
  assert.equal(sdk.commitExtent(c(3, 5n)), "prefix");
  assert.equal(sdk.commitExtent(c(5n, 5)), "full");
  // exact above 2^53: 2^53 < 2^53 + 1
  assert.equal(sdk.commitExtent(c(9007199254740992n, 9007199254740993n)), "prefix");
  assert.equal(sdk.commitExtent(c(9007199254740993n, 9007199254740993n)), "full");
  assert.equal(sdk.commitExtent(c(9007199254740992n, Number.MAX_SAFE_INTEGER + 1)), "prefix"); // the number may be rounded
  // a bigint with a rounded number: the number is not exact (fail-safe)
  assert.equal(sdk.commitExtent(c(9007199254740993n, Number.MAX_SAFE_INTEGER + 1)), "prefix");
  assert.equal(sdk.isPrefixCommit(c(3n, 5n)), true);
});

test("a present count that is not a valid word count gives prefix (fail-safe), as in Python", () => {
  const c = (k, m, extra = {}) => ({ type: "trust_decision", action: "COMMIT", is_final: true, n_words_committed: k, n_words_top1: m, ...extra });
  for (const bad of ["5", 5.5, true, false, NaN, Infinity, -1, -1n, [5], { n: 5 }]) {
    assert.equal(sdk.commitExtent(c(5, bad)), "prefix", `top1 ${String(bad)}`);
    assert.equal(sdk.commitExtent(c(bad, 5)), "prefix", `committed ${String(bad)}`);
    assert.equal(sdk.commitExtent(c(5, bad, { commit_unit: "sentence" })), "prefix", `unit sentence ${String(bad)}`);
    const alone = { type: "trust_decision", action: "COMMIT", is_final: true, n_words_top1: bad };
    assert.equal(sdk.commitExtent(alone), "prefix", `alone ${String(bad)}`);
    // the complete mark comes first
    assert.equal(sdk.commitExtent(c(5, bad, { complete: true })), "full", `complete ${String(bad)}`);
  }
  // missing or null counts are absent: the next rule applies
  assert.equal(sdk.commitExtent(c(null, null)), "full");
  assert.equal(sdk.commitExtent(c(5, undefined)), "full");
  assert.equal(sdk.commitExtent(c(5, null, { commit_unit: "prefix" })), "prefix");
  // whole floats and zero are valid counts
  assert.equal(sdk.commitExtent(c(5.0, 5)), "full");
  assert.equal(sdk.commitExtent(c(-0, 0)), "full");
  assert.equal(sdk.commitExtent(c(0n, 1)), "prefix");
});
