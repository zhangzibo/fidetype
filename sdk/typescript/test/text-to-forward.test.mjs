import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import { DecisionTracker, textToForward } from "../dist/index.js";

const event = {
  type: "trust_decision", action: "COMMIT", is_final: true,
  p_top1: 0.9, score_semantics: "calibrated_prob",
  session: "fixture", seq: 1, utterance: 1, shown: ["  one\u0085two\x1cthree!\t"],
};
const handle = (fields) => new DecisionTracker().push({ ...event, ...fields });

test("reusing the same input preserves each handling-time result", () => {
  const raw = { ...event, n_words_committed: 1 };
  const tracker = new DecisionTracker();
  const prefix = tracker.push(raw);
  Object.assign(raw, { seq: 2, utterance: 2, n_words_committed: "invalid" });
  const withheld = tracker.push(raw);
  delete raw.n_words_committed;
  Object.assign(raw, { seq: 3, utterance: 3, shown: ["replacement"] });
  const full = tracker.push(raw);
  assert.equal(textToForward(prefix), "one");
  assert.equal(textToForward(withheld), null);
  assert.equal(textToForward(full), "replacement");
});

test("replay marks only certified text for delivery", (t) => {
  const dir = mkdtempSync(join(tmpdir(), "sdk-replay-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const path = join(dir, "generated.jsonl");
  const rows = [1, 0].map((limit, i) => ({ ...event, seq: i + 1, utterance: i + 1,
    shown: ["first remainder"], n_words_committed: limit }));
  writeFileSync(path, rows.map(row => JSON.stringify(row)).join("\n") + "\n");
  const script = fileURLToPath(new URL("../examples/replay-decisions.mjs", import.meta.url));
  const output = execFileSync(process.execPath, [script, path], { encoding: "utf8", timeout: 5000 });
  const lines = output.trimEnd().split(/\r?\n/);
  assert.equal(lines.length, 2);
  assert.match(lines[0], /COMMIT  "first"  -> send to the output$/);
  assert.match(lines[1], /COMMIT  \(no text to send\)$/);
});

test("limits a commit by certified words and preserves untouched full text", () => {
  for (const complete of [false, true]) {
    assert.equal(textToForward(handle({ complete, n_words_committed: 2n })), "one two");
  }
  for (const fields of [{}, { n_words_committed: 3 }]) {
    assert.equal(textToForward(handle(fields)), event.shown[0]);
  }
  // NTS 1.0 RC5 (FEP-0013, TD-F2): a null count or a count above 2^53 - 1 is a format error.
  for (const limit of [null, 10n ** 30n]) {
    assert.equal(textToForward(handle({ n_words_committed: limit })), null);
  }
});

test("withholds invalid counts in either field, zero limits and blank text", () => {
  for (const field of ["n_words_committed", "n_words_top1"]) {
    for (const invalid of [false, "1", -1, 1.5, Infinity, NaN]) {
      assert.equal(textToForward(handle({ complete: true, [field]: invalid })), null);
    }
  }
  for (const limit of [0, 0n]) assert.equal(textToForward(handle({ n_words_committed: limit })), null);
  for (const shown of [[], [""], ["\x1e\u0085"]]) assert.equal(textToForward(handle({ shown })), null);
});

test("only forwards eligible text from the tracker", () => {
  for (const fields of [{ is_final: false }, { action: "OFFER" }]) {
    assert.equal(textToForward(handle(fields)), null);
  }
  const { shown, utterance, ...common } = event;
  const intent = new DecisionTracker().push({ ...common, profile: "intent", unit: 0,
    intent: "select", role: "action", risk_class: "safe", threshold: 0.5 });
  assert.equal(intent.forward, true);
  assert.equal(intent.committed, "select");
  assert.equal(textToForward(intent), null);
  const control = new DecisionTracker().push({ ...common, profile: "control", tick: 1, t: 0.02,
    state: "act", velocity: [1, 0], raw: [1, 0], gain: 1, units: "mm/s", reasons: ["ok"],
    reason: "ok", p_top1: null, authority: 1, engagement: 1, v_max: 400, ttl_s: 0.06 });
  assert.equal(control.forward, true);
  assert.equal(textToForward(control), null);
  const tracker = new DecisionTracker();
  assert.equal(textToForward(tracker.push(event)), event.shown[0]);
  const duplicate = tracker.push({ ...event, seq: 2 });
  assert.equal(duplicate.forward, false);
  assert.equal(textToForward(duplicate), null);
});
