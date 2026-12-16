import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { fep0001, NtsWriter, parseJson, StreamEventError, validateNtsStream } from "@fidetype/sdk";

test("writer checks hypothesis revisions and spans before emitting or reserving an id", () => {
  const lines = [];
  const writer = new NtsWriter(line => lines.push(line), { source: "generated", vocab: [], blank_id: null });
  const item = { text: "a", score: 0 };
  const base = { type: "hypothesis", id: "h1", is_final: true, score_semantics: "none" };
  for (const [revisionOf, spans] of [
    [3, []], [false, []], [null, null], [null, {}], [null, Array(1)], [null, [null]], [null, [[]]],
    ...[{ char_start: -1 }, { char_end: false }, { char_start: 1.5 }, parseJson('{"char_end":1.0}'),
      { char_start: 2 ** 53 }, { char_end: 2 ** 53 }, { t_start: "0" }, { t_end: null },
      { score: Infinity }, { score: true }].map(span => ["h0", [{}, span]]),
  ]) {
    const nbest = [item, { ...item, spans }];
    assert.throws(() => writer.hypothesis(nbest, { isFinal: true, revisionOf }), RangeError);
    assert.throws(() => writer.event({ ...base, nbest, revision_of: revisionOf }), RangeError);
    assert.equal(lines.length, 1);
  }
  const spans = [{}, { char_start: 0, char_end: 2 ** 53 - 1, t_start: 0, t_end: 0.5, score: -1, extra: true }];
  const nbest = [{ ...item, spans }, { ...item, spans: [] }, { ...item, spans: undefined }];
  assert.equal(writer.hypothesis(nbest, { isFinal: true, revisionOf: null }), "h1");
  const next = { ...base, id: "h2", nbest, revision_of: "h1" };
  writer.event(next);
  assert.deepEqual(lines.slice(1), [JSON.stringify({ ...base, nbest, revision_of: null }), JSON.stringify(next)]);
});

for (const method of ["hypothesis", "event"]) {
  test(`writer ${method} validates the serialized span and emits that exact line once`, () => {
    const lines = [];
    const writer = new NtsWriter(line => lines.push(line), { source: "generated", vocab: [], blank_id: null });
    const base = { type: "hypothesis", id: "h1", is_final: true, score_semantics: "none" };
    function send(span) {
      const nbest = [{ text: "a", score: 0, spans: [span] }];
      if (method === "hypothesis") return writer.hypothesis(nbest, { isFinal: true });
      writer.event({ ...base, nbest });
    }
    let calls = 0;
    for (const span of [new Date(0), Object(1), Object(false), Object("a"),
      { toJSON() { calls++; return { char_start: -1 }; } }]) {
      assert.throws(() => send(span), /spans/);
      assert.equal(lines.length, 1);
    }
    assert.equal(calls, 1);
    calls = 0;
    const valid = { char_start: 0, char_end: 1, extra: true };
    const result = send({ toJSON() { return ++calls === 1 ? valid : null; } });
    assert.equal(calls, 1);
    if (method === "hypothesis") assert.equal(result, "h1");
    assert.deepEqual(lines.slice(1), [
      JSON.stringify({ ...base, nbest: [{ text: "a", score: 0, spans: [valid] }] }),
    ]);
  });
}

async function live(bytes) {
  const hypotheses = [];
  for await (const { event, result } of validateNtsStream([bytes])) {
    if (result.kind === "hypothesis") hypotheses.push(event);
  }
  return hypotheses;
}

function fileEvidence(bytes) {
  return fep0001.checkFile("capture.jsonl", bytes).checks.find(check => check.id === "FEP1-EVIDENCE").status;
}

test("live consumer and file profile agree on the published evidence vectors", async () => {
  for (const [name, valid] of [
    ["f07-evidence-valid", true], ["f12-logp-positive", false], ["f13-logp-string", false],
  ]) {
    const bytes = readFileSync(new URL(`../../../spec/conformance/fep-0001/${name}.jsonl`, import.meta.url));
    assert.equal(fileEvidence(bytes), valid ? "pass" : "fail", name);
    if (valid) assert.equal((await live(bytes)).length, 2);
    else await assert.rejects(live(bytes), StreamEventError);
  }
});

test("writer refuses invalid evidence before emission or consuming the hypothesis id", async () => {
  const lines = [];
  const writer = new NtsWriter(line => lines.push(line), { source: "generated", vocab: [], blank_id: null });
  const options = { id: "h1", isFinal: false };
  const text = "a\u{1f642}";
  for (const fields of [
    { logp_acoustic: 0.1 }, { logp_lm: null }, { logp_lm: Infinity }, { logp_lm: "0" },
    { char_confidences: null }, { char_confidences: [0.5] }, { char_confidences: [0.5, "1"] },
    { char_confidences: Array(2) },
  ]) {
    assert.throws(() => writer.hypothesis([{ text, ...fields }], options), RangeError);
    assert.equal(lines.length, 1);
  }
  const item = { text, score: 0, char_confidences: [0, 1], logp_acoustic: -1.25, logp_lm: 0 };
  writer.hypothesis([item], options);
  writer.hypothesis([{ text, score: 0, logp_lm: undefined }], { id: "h2", revisionOf: "h1", isFinal: true });
  writer.end();
  const bytes = new TextEncoder().encode(lines.join("\n"));
  assert.equal(fileEvidence(bytes), "pass");
  const [first, revision] = await live(bytes);
  assert.deepEqual(first.nbest, [item]);
  assert.deepEqual(revision.nbest, [{ text, score: 0 }]);
  assert.equal(revision.revision_of, first.id);
});

test("file and live consumers share the established log-probability tolerance", async () => {
  for (const [value, valid] of [[1e-9, true], [1.01e-9, false], [null, false]]) {
    const lines = [];
    const writer = new NtsWriter(line => lines.push(line), { source: "generated", vocab: [], blank_id: null });
    writer.event({ type: "hypothesis", id: "h", is_final: true, score_semantics: "none",
      nbest: [{ text: "x", score: 0, logp_lm: value }] });
    writer.end();
    const bytes = new TextEncoder().encode(lines.join("\n"));
    assert.equal(fileEvidence(bytes), valid ? "pass" : "fail");
    if (valid) assert.equal((await live(bytes)).length, 1);
    else await assert.rejects(live(bytes), StreamEventError);
  }
});
