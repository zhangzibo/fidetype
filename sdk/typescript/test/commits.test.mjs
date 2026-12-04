// commitExtent (full or prefix commit) on the shared vectors (Python parity: scripts/extent-parity.mjs).
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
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

test("a count of infinity is not an integer (Python raises here)", () => {
  const ev = { type: "trust_decision", action: "COMMIT", is_final: true, n_words_committed: Infinity, n_words_top1: 3 };
  assert.equal(sdk.commitExtent(ev), "full");
  assert.equal(sdk.commitExtent({ ...ev, commit_unit: "prefix" }), "prefix");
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
