import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { readStateEvent, writeStateEvent } from "../dist/ghost.js";

const vectors = new URL("../../../spec/conformance/ghost/state-events.json", import.meta.url);
const { valid, invalid } = JSON.parse(readFileSync(vectors, "utf8"));
const base = valid[0];

function roundTrip(event) {
  const parsed = readStateEvent(JSON.stringify(event));
  assert.deepEqual(parsed, event);
  const text = writeStateEvent(parsed);
  assert.deepEqual(JSON.parse(text), event);
  assert.deepEqual(readStateEvent(text), event);
}

function reject(event) {
  assert.throws(() => readStateEvent(JSON.stringify(event)), TypeError);
  assert.throws(() => writeStateEvent(event), TypeError);
}

test("event strings must contain Unicode scalars", () => {
  reject({ ...base, provenance: { ["\ud800"]: "test" } });
  reject({ ...base, model: "\udfff" });
  roundTrip({ ...base, provenance: { ["\u{1f600}"]: "test" } });
});

test("StateEvent v1 round-trips every shared valid vector", () => {
  assert.ok(valid.length);
  valid.forEach(roundTrip);
});

test("both directions reject every shared invalid vector", () => {
  assert.ok(invalid.length);
  invalid.forEach(reject);
});

test("all fields are required and extra fields are forbidden", () => {
  for (const key of Object.keys(base)) {
    const partial = { ...base };
    delete partial[key];
    reject(partial);
    reject({ ...partial, other: base[key] });
    assert.throws(() => writeStateEvent(Object.assign(Object.create(base), partial)), TypeError);
  }
  reject({ ...base, ["__proto__"]: "extra" });
  assert.throws(() => writeStateEvent({ ...base, extra: undefined }), TypeError);
});

test("provenance keys are data, including prototype names and toJSON", () => {
  const provenance = {
    ["__proto__"]: "literal", constructor: "c", toString: "s", hasOwnProperty: "h",
    toJSON: "j", "": "Ω\n",
  };
  roundTrip({ ...base, provenance });
  reject({ ...base, provenance: { ["__proto__"]: {} } });
});

test("equal boundaries, repeated sources and an independent emission time are valid", () => {
  roundTrip({
    ...base, t0: -1, t1: -1, t_emit: -2, sources: ["emg", "ai", "emg"],
    abstain: true, p: 1, calibration_id: "", model: "", model_version: "",
  });
});

test("no coercion, unknown names or invalid containers", () => {
  for (const event of [null, [], "event", 1, false]) reject(event);
  for (const change of [
    { contract: "2" }, { state: "constructor" }, { p: -0.1 }, { p: "0.5" },
    { abstain: "false" }, { calibration_id: 1 }, { model_version: false },
    { sources: "eeg" }, { sources: ["eeg", "unknown"] }, { sources: [true] },
    { provenance: null }, { provenance: [] }, { provenance: { nested: {} } },
  ]) reject({ ...base, ...change });
});

test("nonfinite numbers and overflow fail in every numeric field", () => {
  for (const key of ["p", "t0", "t1", "t_emit"]) {
    const text = JSON.stringify({ ...base, [key]: "number" });
    for (const token of ["1e400", "-1e400", "NaN", "Infinity", "-Infinity"]) {
      assert.throws(() => readStateEvent(text.replace('"number"', token)));
      assert.throws(() => writeStateEvent({ ...base, [key]: Number(token) }), TypeError);
    }
    reject({ ...base, [key]: false });
  }
});

test("reader rejects malformed JSON, trailing input and duplicate keys", () => {
  const text = JSON.stringify(base);
  assert.throws(() => readStateEvent(base), TypeError);
  for (const bad of [
    "{", text + text, '{"contract":"1",' + text.slice(1),
    JSON.stringify({ ...base, provenance: "pairs" }).replace('"pairs"', '{"a":"x","\\u0061":"y"}'),
  ]) assert.throws(() => readStateEvent(bad), SyntaxError);
});

test("writer refuses values JSON.stringify would drop or transform", () => {
  for (const change of [
    { sources: Array(1) }, { sources: Object.assign(["eeg"], { toJSON: () => [] }) },
    { provenance: new Map() }, { provenance: { [Symbol()]: "value" } },
    { provenance: { key: undefined } }, { provenance: { toJSON: () => ({}) } },
    { toJSON: () => ({}) },
  ]) assert.throws(() => writeStateEvent({ ...base, ...change }), TypeError);
});
