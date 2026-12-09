import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { fep0001, NtsWriter, StreamEventError, validateNtsStream } from "@fidetype/sdk";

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
