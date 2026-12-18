// Unit tests of the core (browser-safe) API. Run: npm test (after npm run build).
import { test } from "node:test";
import assert from "node:assert/strict";
import { deflateRawSync } from "node:zlib";
import { createHash } from "node:crypto";
import { execFileSync } from "node:child_process";
import { cpSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { createRequire } from "node:module";
import * as sdk from "../dist/index.js";
import "./local-corrections.test.mjs";

const enc = new TextEncoder();

test("README writer quick start compiles and emits a complete stream", () => {
  const readme = readFileSync(new URL("../README.md", import.meta.url), "utf8");
  const example = readme.match(/### Write a stream\s+```ts\r?\n([\s\S]*?)\r?\n```/);
  assert.ok(example, "expected the typed writer example in the guide");
  const dir = mkdtempSync(join(tmpdir(), "fidetype-writer-guide-"));
  try {
    const pkg = join(dir, "node_modules", "@fidetype", "sdk");
    mkdirSync(pkg, { recursive: true });
    cpSync(new URL("../package.json", import.meta.url), join(pkg, "package.json"));
    cpSync(new URL("../dist/", import.meta.url), join(pkg, "dist"), { recursive: true });
    const source = "const rowOf28Probabilities = Array<number>(28).fill(1 / 28);\n" +
      example[1] + '\nconsole.log(JSON.stringify(lines.map(line => JSON.parse(line).type)));\n';
    writeFileSync(join(dir, "guide.mts"), source);
    writeFileSync(join(dir, "sparse.mts"), [
      'import type { RawStream } from "@fidetype/sdk";',
      'const frame: RawStream["sparseFrames"][number] = { line: 2, top_ids: [], top_log_probs: [], rest_log_prob: 0 };',
    ].join("\n"));
    const tsc = createRequire(import.meta.url).resolve("typescript/bin/tsc");
    execFileSync(process.execPath, [tsc, "--strict", "--target", "ES2022", "--module", "NodeNext",
      "--skipLibCheck", "guide.mts", "sparse.mts"], { cwd: dir });
    const stdout = execFileSync(process.execPath, ["guide.mjs"], { cwd: dir, encoding: "utf8" });
    assert.deepEqual(JSON.parse(stdout), ["header", "frame", "hypothesis", "segment_end", "end"]);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});

test("parseJson keeps the int / float difference of Python", () => {
  const v = sdk.parseJson('{"seq": 1, "unit": 1.0, "big": 1e3, "arr": [2, 2.0]}');
  assert.equal(sdk.isIntAt(v, "seq"), true);
  assert.equal(sdk.isIntAt(v, "unit"), false);
  assert.equal(sdk.isIntAt(v, "big"), false);
  assert.equal(sdk.isIntAt(v.arr, 0), true);
  assert.equal(sdk.isIntAt(v.arr, 1), false);
});

test("parseJson rejects NaN, Infinity, a BOM and trailing data", () => {
  for (const bad of ["NaN", '{"a": Infinity}', "[-Infinity]", "\ufeff{}", "{} x", "01", '{"a": 1,}', "'a'"]) {
    assert.throws(() => sdk.parseJson(bad), sdk.JsonParseError, bad);
  }
  assert.equal(Number.isNaN(sdk.parseJson("NaN", { allowConstants: true })), true);
});

test("parseJson keeps a __proto__ key as a plain own key", () => {
  const v = sdk.parseJson('{"__proto__": {"x": 1}}');
  assert.deepEqual(Object.keys(v), ["__proto__"]);
  assert.equal({}.x, undefined);
});

test("pyLines splits as Python str.splitlines()", () => {
  assert.deepEqual(sdk.pyLines("a\r\nb\rc\nd\u2028e\x85f\n"), ["a", "b", "c", "d", "e", "f"]);
  assert.deepEqual(sdk.pyLines(""), []);
});

test("inflateRaw decodes zlib raw deflate output", () => {
  const data = new Uint8Array(70000);
  for (let i = 0; i < data.length; i++) data[i] = (i * 7 + (i >> 5)) % 251;
  for (const level of [0, 1, 6, 9]) {
    const z = deflateRawSync(data, { level });
    assert.deepEqual(sdk.inflateRaw(new Uint8Array(z), data.length), data, `level ${level}`);
  }
});

test("sha256Hex matches node:crypto", () => {
  for (const s of ["", "abc", "a".repeat(55), "a".repeat(56), "a".repeat(200)]) {
    assert.equal(sdk.sha256Hex(enc.encode(s)), createHash("sha256").update(s).digest("hex"));
  }
});

function row(V, hot, p = 0.9) {
  return Array.from({ length: V }, (_, i) => (i === hot ? p : (1 - p) / (V - 1)));
}

test("NtsWriter output is accepted by the reference consumer", () => {
  const text = sdk.toJsonl({ source: "unit-test", frame_period: 0.04, meta: { "device.modality": "emg", "decoder.causal": true, "data.derived": true, language: "en" } }, (w) => {
    w.frame(0.0, { probs: row(28, 1) });
    w.frame(0.04, { logits: Array.from({ length: 28 }, (_, i) => (i === 2 ? 5 : 0)) });
    w.hypothesis([{ text: "ab", score: -1.0, char_confidences: [0.9, 0.8] }, ["a", -2]], { isFinal: true });
    w.segmentEnd(0.05);
  });
  const c = sdk.loadStream("x.jsonl", enc.encode(text));
  assert.equal(c.summary.n_frames, 2);
  assert.equal(c.summary.vocab_size, 28);
  assert.equal(c.summary.ignored_events, 1); // segment_end is not a v0.1 event kind
  assert.equal(c.summary.events, 1);
  const chk = sdk.checkStream("x.jsonl", enc.encode(text), "trust-ready");
  assert.equal(chk.ok, true, JSON.stringify(chk.failures));
  assert.equal(chk.level, "trust-ready");
  // The FEP-0001 profile accepts it too.
  assert.equal(sdk.fep0001.consume("x.jsonl", enc.encode(text)).segments, 1);
});

test("NtsWriter preserves finite log scores when six-decimal scaling overflows", () => {
  const text = sdk.toJsonl({ source: "generated", vocab: ["_", "a", "b", "c"] }, (w) => {
    w.frame(0, { logProbs: [0, -1e303, -Number.MAX_VALUE, -Infinity] });
  });
  const frame = JSON.parse(text.split("\n")[1]);
  assert.deepEqual(frame.log_probs, [0, -1e303, -Number.MAX_VALUE, null]);
});

test("NtsWriter preserves dense normalization in JSON and float32 at both limits", () => {
  const near = -Math.log(2) + 0.0009999;
  const text = sdk.toJsonl({ source: "generated", vocab: ["_", "a"] }, (w) => {
    assert.throws(() => w.frame(0, { logProbs: [0.0010001, -Infinity] }), /does not sum/);
    w.frame(0, { logProbs: [near, near] });
    w.frame(1, { logProbs: [0.001, -Infinity] });
    w.frame(2, { logProbs: [-0.001, -Infinity] });
    w.frame(3, { probs: [0.5, 0.5] });
  });
  const validator = new sdk.StreamValidator();
  const lines = text.trimEnd().split("\n");
  for (const line of lines) validator.push(line);
  const rows = lines.map(JSON.parse).filter((e) => e.type === "frame").map((e) => e.log_probs);
  assert.deepEqual(rows[0], [near, near]);
  assert.deepEqual(rows[3], [-0.693147, -0.693147]);
  const bytes = enc.encode(text);
  assert.equal(sdk.checkStream("frames.jsonl", bytes, "core").ok, true);
  const data = sdk.loadStream("frames.jsonl", bytes).logProbs.data;
  for (const [i, value] of [[1, 0.001], [2, -0.001]]) {
    assert.equal(rows[i][1], null);
    assert.equal(data[2 * i + 1], -Infinity);
    assert.ok(Math.abs(data[2 * i] - value) <= 5e-7);
  }
});

test("NtsWriter accepts only defined signal quality units", () => {
  const lines = [];
  const w = new sdk.NtsWriter((line) => lines.push(JSON.parse(line)), { source: "generated" });
  for (const unit of ["unknown", "", "INDEX", null]) {
    assert.throws(() => w.signalQuality(0, 0.5, unit), /unit/);
  }
  assert.throws(() => w.signalQuality(0, 2), /index/);
  w.signalQuality(0, 0.5);
  w.signalQuality(1, -5, "snr_db");
  w.signalQuality(2, 100, "impedance_ohm");
  w.signalQuality(3, 2, "other");
  assert.deepEqual(lines.slice(1).map((e) => e.unit), ["index", "snr_db", "impedance_ohm", "other"]);
});

test("NtsWriter keeps the default hypothesis sequence and skips occupied ids", () => {
  const ids = [];
  const w = new sdk.NtsWriter((line) => {
    const e = JSON.parse(line);
    if (e.type === "hypothesis") ids.push(e.id);
  }, { source: "generated" });
  const send = (id) => w.hypothesis(["a"], { isFinal: true, id });
  assert.equal(send("h2"), "h2");
  assert.equal(send(), "h3");
  assert.throws(() => send("h2"), /already used/);
  assert.equal(send(), "h4");
  assert.equal(send("custom"), "custom");
  assert.equal(send(), "h5");
  assert.deepEqual(ids, ["h2", "h3", "h4", "custom", "h5"]);
});

test("NtsWriter shares serialized hypothesis ids across raw and typed writes", () => {
  const raw = (id) => ({
    type: "hypothesis", id, is_final: true, score_semantics: "none", nbest: [{ text: "a", score: 0 }],
  });
  const ids = [];
  const w = new sdk.NtsWriter((line) => {
    const event = JSON.parse(line);
    if (event.type !== "hypothesis") return;
    assert.throws(() => w.event(raw(event.id)), /already used/);
    ids.push(event.id);
  }, { source: "generated" });
  const send = (id) => w.hypothesis(["a"], { isFinal: true, id });
  w.event(raw("h2"));
  assert.equal(send(), "h3");
  assert.throws(() => send("h2"), /already used/);
  assert.throws(() => w.event(raw("h3")), /already used/);
  assert.throws(() => w.event({ ...raw("free"), toJSON: () => raw("h2") }), /already used/);
  let calls = 0;
  w.event({ ...raw("h2"), toJSON: () => raw(++calls === 1 ? "h4" : "wrong") });
  assert.equal(calls, 1);
  assert.throws(() => send("h4"), /already used/);
  assert.equal(send(), "h5");
  assert.equal(send("free"), "free");
  assert.deepEqual(ids, ["h2", "h3", "h4", "h5", "free"]);
});

test("NtsWriter reserves hypothesis ids during callbacks and releases failed writes", () => {
  const failure = new Error("sink failed");
  const delivered = [];
  const send = (id) => w.hypothesis(["a"], { isFinal: true, id });
  let fail = true;
  const w = new sdk.NtsWriter((line) => {
    const e = JSON.parse(line);
    if (e.type !== "hypothesis") return;
    assert.throws(() => send(e.id), /already used/);
    if (fail) throw failure;
    delivered.push(e.id);
  }, { source: "generated" });
  assert.throws(() => send(), (err) => err === failure);
  assert.throws(() => send("custom"), (err) => err === failure);
  fail = false;
  assert.equal(send(), "h1");
  assert.equal(send("custom"), "custom");
  assert.throws(() => send("custom"), /already used/);
  assert.deepEqual(delivered, ["h1", "custom"]);
});

test("NtsWriter refuses terminal writes until all nonterminal sink calls return", () => {
  const delivered = [];
  const w = new sdk.NtsWriter((line) => {
    const { type } = JSON.parse(line);
    if (type === "hypothesis") {
      assert.throws(() => w.end(), /delivery/);
      w.signalQuality(0, 0.5);
      assert.throws(() => w.event({ type: "end" }), /delivery/);
    }
    if (type === "signal_quality") {
      assert.throws(() => w.event({ type: "custom", toJSON: () => ({ type: "end" }) }), /delivery/);
    }
    delivered.push(type);
  }, { source: "generated" });
  w.hypothesis(["a"], { isFinal: true });
  w.end();
  assert.deepEqual(delivered, ["header", "signal_quality", "hypothesis", "end"]);
});

test("NtsWriter releases the delivery guard when a nested end aborts the sink", () => {
  const delivered = [];
  const w = new sdk.NtsWriter((line) => {
    const { type } = JSON.parse(line);
    if (type === "hypothesis") w.end();
    delivered.push(type);
  }, { source: "generated" });
  assert.throws(() => w.hypothesis(["a"], { isFinal: true }), /delivery/);
  w.end();
  assert.deepEqual(delivered, ["header", "end"]);
});

test("NtsWriter closes during end delivery and retries a failed end", () => {
  const failure = new Error("sink failed");
  const delivered = [];
  let attempts = 0;
  const w = new sdk.NtsWriter((line) => {
    const { type } = JSON.parse(line);
    if (type === "end") {
      attempts++;
      assert.ok(attempts <= 2);
      w.end();
      assert.throws(() => w.segmentEnd(), /ended/);
      assert.throws(() => w.event({ type: "custom" }), /ended/);
      assert.throws(() => w.hypothesis(["a"], { isFinal: true }), /ended/);
      if (attempts === 1) throw failure;
    }
    delivered.push(type);
  }, { source: "generated" });
  assert.throws(() => w.end(), (err) => err === failure);
  w.segmentEnd();
  w.end();
  w.end();
  assert.throws(() => w.signalQuality(0, 0.5), /ended/);
  assert.equal(attempts, 2);
  assert.deepEqual(delivered, ["header", "segment_end", "end"]);
});

test("NtsWriter uses the serialized type for raw end events", () => {
  for (const end of [{ type: "end" }, { type: "custom", toJSON: () => ({ type: "end" }) }]) {
    const types = [];
    const w = new sdk.NtsWriter((line) => {
      const { type } = JSON.parse(line);
      types.push(type);
      if (type === "end") {
        assert.equal(types.length, 3);
        w.end();
        assert.throws(() => w.segmentEnd(), /ended/);
      }
    }, { source: "generated" });
    w.event({ type: "end", toJSON: () => ({ type: "segment_end" }) });
    w.event(end);
    w.end();
    assert.throws(() => w.event({ type: "custom" }), /ended/);
    assert.deepEqual(types, ["header", "segment_end", "end"]);
  }
});

test("NtsWriter blocks reentrant frames and allows retry after sink failure", () => {
  const times = [];
  const failure = new Error("sink failed");
  let fail = true;
  const frame = (t) => w.frame(t, { probs: [1, 0] });
  const w = new sdk.NtsWriter((line) => {
    const event = JSON.parse(line);
    if (event.type !== "frame") return;
    if (fail) throw failure;
    times.push(event.t);
    if (times.length === 1) {
      assert.throws(() => frame(1.0000000004), /reentrant/);
      assert.throws(() => frame(2), /reentrant/);
    }
  }, { source: "s", vocab: ["_", "a"] });
  assert.throws(() => frame(1.0000000001), (err) => err === failure);
  assert.equal(w.nFrames, 0);
  fail = false;
  frame(1.0000000001);
  frame(2);
  assert.throws(() => frame(1.5), /increase strictly/);
  assert.deepEqual(times, [1, 2]);
  assert.equal(w.nFrames, 2);
});

test("NtsWriter checks serialized frame times before output", () => {
  const lines = [];
  const w = new sdk.NtsWriter((line) => lines.push(line), { source: "s", vocab: ["_", "a"] });
  const frame = (t) => w.frame(t, { probs: [1, 0] });
  frame(1.0000000001);
  assert.throws(() => frame(1.0000000004), /increase strictly/);
  assert.throws(() => frame(Number.MAX_VALUE), /finite/);
  frame(1.0000000006);
  assert.equal(w.nFrames, 2);
  assert.deepEqual(lines.slice(1), [
    '{"type":"frame","t":1,"log_probs":[0,null]}',
    '{"type":"frame","t":1.000000001,"log_probs":[0,null]}',
  ]);
});

test("NtsWriter refuses bad input", () => {
  const w = new sdk.NtsWriter(() => {}, { source: "s" });
  assert.throws(() => w.frame(0, { probs: row(28, 1, 0.5).map((x) => x * 2) }), /sum to 1/);
  w.frame(0, { probs: row(28, 1) });
  assert.throws(() => w.frame(0, { probs: row(28, 1) }), /increase strictly/);
  assert.throws(() => w.hypothesis([{ text: "ab", char_confidences: [0.5] }], { isFinal: true }), /char_confidences/);
  w.end();
  assert.throws(() => w.segmentEnd(), /ended/);
});

// The same hypothesis-only stream in the Python, TypeScript and Rust writer tests (Python bytes; same events and key order, HDR-12).
const EMPTY_VOCAB_LINES = [
  "{\"type\": \"header\", \"spec_version\": \"0.1\", \"vocab\": [], \"vocab_type\": \"char\", \"blank_id\": null, \"source\": \"t\", \"clock_domain\": \"trial\", \"meta\": {}}",
  "{\"type\": \"hypothesis\", \"id\": \"u1\", \"is_final\": true, \"score_semantics\": \"none\", \"nbest\": [{\"text\": \"hello\", \"score\": -1.5}], \"t_start\": 0.5, \"t_end\": 1.25}",
  "{\"type\": \"segment_end\", \"t\": 1.25, \"unit\": \"utterance\"}",
  "{\"type\": \"end\"}",
];

test("NtsWriter: empty vocab gives a hypothesis-only stream and refuses frames (HDR-12)", () => {
  const lines = [];
  const w = new sdk.NtsWriter((l) => lines.push(l), { source: "t", vocab: [], blank_id: null, extraHeader: { clock_domain: "trial" } });
  w.hypothesis([["hello", -1.5]], { isFinal: true, id: "u1", tStart: 0.5, tEnd: 1.25 });
  w.segmentEnd(1.25, "utterance");
  assert.throws(() => w.frame(0, { logProbs: [] }), /HDR-12/);
  assert.throws(() => w.frame(0, { probs: [] }), /HDR-12/);
  assert.throws(() => w.frame(0, { logits: [] }), /HDR-12/);
  assert.throws(() => w.event({ type: "frame", t: 0, log_probs: [] }), /HDR-12/);
  assert.throws(() => w.event({ type: "frame", t: 0, top_ids: [], top_log_probs: [], rest_log_prob: 0 }), /HDR-12/);
  assert.throws(() => w.segmentEnd(undefined, "sentence"), /unit/);
  w.end();
  // Same events, values and key order as Python (TypeScript writes compact JSON).
  const norm = (l) => JSON.stringify(JSON.parse(l));
  assert.deepEqual(lines.map(norm), EMPTY_VOCAB_LINES.map(norm));
  const chk = sdk.checkStream("x.jsonl", enc.encode(lines.join("\n") + "\n"));
  assert.equal(chk.ok, true, JSON.stringify(chk.failures));
});

test("NtsWriter: empty vocab refusals", () => {
  assert.throws(() => new sdk.NtsWriter(() => {}, { source: "t", vocab: [] }), /blank_id must be null/);
  assert.throws(() => new sdk.NtsWriter(() => {}, { source: "t", vocab: ["a", "a"], blank_id: null }), /unique/);
  assert.throws(() => new sdk.NtsWriter(() => {}, { source: "t", vocab: [], blank_id: null, extraHeader: { vocab: ["a"] } }), /extraHeader must not set 'vocab'/);
});

test("loadStream rejects with the failing clause", () => {
  const bad = '{"type":"header","spec_version":"0.2","vocab":["a","b"],"vocab_type":"char","blank_id":null}\n';
  assert.throws(() => sdk.loadStream("x.jsonl", enc.encode(bad)), (e) => e instanceof sdk.StreamRejected && e.checkId === "NTS-VERSION");
});

test("spec_version: 0.1 and 1.<minor> are accepted, other values refused (NTS 1.0 RC2, VER-3 / VER-5)", () => {
  for (const v of ["0.1", "1.0", "1.3", "1.10"]) assert.ok(sdk.isSupportedSpecVersion(v), v);
  for (const v of ["2.0", "1.0.0", "01.0", "1.01", "0.2", "1.", "1", "", 1.0, null]) assert.ok(!sdk.isSupportedSpecVersion(v), String(v));
  const v = new sdk.StreamValidator();
  assert.equal(v.push({ type: "header", spec_version: "1.0", vocab: ["a", "b"], vocab_type: "char", blank_id: null }).kind, "header");
  assert.throws(() => new sdk.StreamValidator().push({ type: "header", spec_version: "2.0", vocab: ["a"], vocab_type: "char", blank_id: null }), /spec_version/);
});

test("StreamValidator checks events one at a time", () => {
  const v = new sdk.StreamValidator();
  assert.throws(() => v.push({ type: "frame", t: 0, log_probs: [0] }), /before the header/);
  assert.equal(v.push({ type: "header", spec_version: "0.1", vocab: ["a", "b"], vocab_type: "char", blank_id: null }).kind, "header");
  assert.equal(v.push('{"type":"frame","t":0,"log_probs":[0, null]}').kind, "frame");
  assert.throws(() => v.push({ type: "frame", t: 0, log_probs: [0, null] }), /does not increase/);
  assert.throws(() => v.push({ type: "frame", t: 1, log_probs: [0, 0] }), /log-sum-exp/);
  assert.throws(() => v.push({ type: "hypothesis", id: "h", is_final: true, nbest: [{ text: "a", score: null }] }), /finite numeric score/);
  assert.equal(v.push({ type: "acme.x" }).kind, "ignored");
  assert.equal(v.push({ type: "end" }).kind, "end");
  assert.equal(v.push({ type: "frame", t: 9, log_probs: "junk" }).kind, "ignored"); // after end (spec 10, A5)
});

test("StreamValidator: trust_decision in an input stream is refused (TD-4, TD-14; spec/conformance/streaming/td-input.json)", async () => {
  const { readFileSync } = await import("node:fs");
  const { fileURLToPath } = await import("node:url");
  const path = fileURLToPath(new URL("../../../spec/conformance/streaming/td-input.json", import.meta.url));
  const doc = JSON.parse(readFileSync(path, "utf-8"));
  assert.ok(doc.cases.length >= 6);
  for (const c of doc.cases) {
    const v = new sdk.StreamValidator();
    const got = [];
    for (const ev of c.events) {
      try {
        got.push(v.push(JSON.stringify(ev)).kind === "ignored" ? "ignore" : "accept");
      } catch (e) {
        assert.ok(e instanceof sdk.StreamEventError, c.id);
        got.push(/TD-4/.test(e.message) ? "refuse" : "refuse-header");
      }
    }
    assert.deepEqual(got, c.expected, c.id);
  }
  assert.ok(sdk.TD_INPUT_MESSAGE.includes("TD-4"));
});

test("GEN-7 file tail is counted without parsing", () => {
  const text = sdk.toJsonl({ source: "gen7" }, (w) => w.frame(0, { probs: row(28, 1) }));
  const header = text.split("\n")[0];
  const tail = text + "\n" + header + "\r\n   \n{bad";
  const raw = sdk.readJsonlRaw(enc.encode(tail));
  assert.ok(raw.parsed && raw.hasEnd);
  assert.equal(raw.linesAfterEnd, 2);
  assert.equal(sdk.loadStream("x.jsonl", enc.encode(tail)).summary.n_frames, 1);
  assert.deepEqual(sdk.parseNtsText(tail), sdk.parseNtsText(text));
  const bad = header + "\n{bad\n" + text;
  assert.throws(() => sdk.parseNtsText(bad), /line 2/);
  assert.throws(() => sdk.loadStream("x.jsonl", enc.encode(bad)), sdk.StreamRejected);
});

test("GEN-7 invalid UTF-8 is ignored only after end", async () => {
  const text = sdk.toJsonl({ source: "gen7" }, (w) => w.frame(0, { probs: row(28, 1) }));
  const bytes = Uint8Array.of(...enc.encode(text + "\r\n"), 255, 10);
  assert.equal(sdk.loadStream("x.jsonl", bytes).summary.n_frames, 1);
  assert.deepEqual(sdk.parseNtsText(bytes), sdk.parseNtsText(text));
  const kinds = [];
  for await (const e of sdk.readNtsEvents([bytes])) kinds.push(e.type);
  assert.deepEqual(kinds, ["header", "frame", "end"]);
  const bad = Uint8Array.of(255, 10, ...bytes);
  assert.throws(() => sdk.loadStream("x.jsonl", bad), sdk.StreamRejected);
  assert.throws(() => sdk.parseNtsText(bad), TypeError);
  await assert.rejects(sdk.readNtsEvents([bad]).next(), TypeError);
});

test("GEN-7 only CR, LF and CRLF end file records", async () => {
  const label = "a\u2028b\u2029c\u0085d";
  const text = sdk.toJsonl({ source: "gen7" }, (w) => w.frame(0, { probs: row(28, 1) })).trimEnd();
  for (const sep of ["\r", "\n", "\r\n"]) {
    const input = text.replace("gen7", label).split("\n").join(sep) + sep + "{bad";
    assert.ok(input.includes(label));
    assert.equal(sdk.loadStream("x.jsonl", enc.encode(input)).summary.n_frames, 1);
    assert.deepEqual(sdk.parseNtsText(input), sdk.parseNtsText(enc.encode(input)));
    const events = [];
    for await (const e of sdk.readNtsEvents([enc.encode(input)])) events.push(e);
    assert.deepEqual(events, sdk.parseNtsText(input));
  }
  for (const sep of ["\u2028", "\u2029", "\u0085", "\v"]) {
    const prefix = text + sep;
    assert.throws(() => sdk.parseNtsText(prefix + "{bad"), sdk.StreamEventError);
    for (const bad of [enc.encode(prefix + "{bad"), Uint8Array.of(...enc.encode(prefix), 255)]) {
      assert.throws(() => sdk.parseNtsText(bad));
      assert.throws(() => sdk.loadStream("x.jsonl", bad), sdk.StreamRejected);
    }
  }
});

test("GEN-7 incomplete UTF-8 cannot cross a nonempty text chunk", async () => {
  const text = sdk.toJsonl({ source: "gen7" }, (w) => w.frame(0, { probs: row(28, 1) })).trimEnd();
  const beforeEnd = text.lastIndexOf("\n") + 1;
  async function validate(chunks) {
    const kinds = [];
    for await (const r of sdk.validateNtsStream(chunks)) kinds.push(r.result.kind);
    return kinds;
  }
  for (const cut of [beforeEnd, text.length]) {
    const bytes = enc.encode(text.slice(0, cut));
    const rest = text.slice(cut) + "\n";
    await assert.rejects(validate([Uint8Array.of(...bytes, 0xc3), rest]), TypeError);
    assert.deepEqual(await validate([bytes, rest]), ["header", "frame", "end"]);
  }
  const split = enc.encode(text.replace("gen7", "\u00e9"));
  const cut = split.indexOf(0xc3) + 1;
  assert.ok(cut > 0);
  assert.deepEqual(await validate([split.slice(0, cut), "", split.slice(cut)]), ["header", "frame", "end"]);
});

test("GEN-7 event readers reset before end and stop at end", async () => {
  const text = sdk.toJsonl({ source: "gen7" }, (w) => w.frame(0, { probs: row(28, 1) }));
  const first = text.split("\n").slice(0, 2).join("\n");
  const input = first + "\n" + text + "\n" + first + "\n{bad\n";
  const kinds = [];
  async function* chunks() {
    yield enc.encode(input);
    assert.fail("read past end");
  }
  for await (const r of sdk.validateNtsStream(chunks())) kinds.push(r.result.kind);
  assert.deepEqual(kinds, ["header", "frame", "header", "frame", "end"]);
  assert.deepEqual(sdk.parseNtsText(input).map(e => e.type), kinds);
  assert.throws(() => sdk.loadStream("x.jsonl", enc.encode(first + "\n" + text)), sdk.StreamRejected);
  await assert.rejects(async () => {
    for await (const _ of sdk.readNtsEvents([first + "\n{bad\n" + text])) { /* drain */ }
  }, /line 3/);
});

test("readNtsEvents splits lines across chunk borders (UTF-8 too)", async () => {
  const text = '{"type":"header","spec_version":"0.1","vocab":["é","b"],"vocab_type":"char","blank_id":null}\r\n{"type":"end"}\n';
  const bytes = enc.encode(text);
  const cut = text.indexOf("é") + 1; // inside the 2-byte character
  async function* chunks() {
    yield bytes.slice(0, cut);
    yield bytes.slice(cut, cut + 70);
    yield bytes.slice(cut + 70);
  }
  const evs = [];
  for await (const e of sdk.readNtsEvents(chunks())) evs.push(e);
  assert.equal(evs.length, 2);
  assert.equal(evs[0].vocab[0], "é");
  const results = [];
  for await (const r of sdk.validateNtsStream([text])) results.push(r.result.kind);
  assert.deepEqual(results, ["header", "end"]);
});

test("readLines reads a web ReadableStream", async () => {
  const rs = new ReadableStream({
    start(c) {
      c.enqueue(enc.encode('{"type":"end"}\r'));
      c.enqueue(enc.encode('\n{"type":"x"}'));
      c.close();
    },
  });
  const lines = [];
  for await (const l of sdk.readLines(rs)) lines.push(l);
  assert.deepEqual(lines, ['{"type":"end"}', '{"type":"x"}']);
});

const td = (o) => ({ type: "trust_decision", session: "u1", seq: 0, utterance: 0, is_final: true, action: "COMMIT", shown: ["ab"], p_top1: 0.93, score_semantics: "calibrated_prob", ...o });

test("Decision profile types and unknown strings follow the decision version", () => {
  const wire = (event) => enc.encode(JSON.stringify(event));
  const name = "decisions.jsonl";
  for (const version of [undefined, "0.1", "1.0", "1.1"]) {
    // NTS 1.0 RC5 TD-16: the consumer types the text only with a word count.
    const event = td({ n_words_committed: 1, ...(version === undefined ? {} : { spec_version: version }) });
    for (const text of [event, { ...event, profile: "text" }]) {
      assert.deepEqual(sdk.fep0001.consume(name, wire(text)).acted, ["ab"]);
    }
    for (const profile of [null, false, 1, [], {}]) {
      const bytes = wire({ ...event, profile });
      assert.throws(() => sdk.fep0001.consume(name, bytes), (e) =>
        e.checkId === "FEP1-TD-FORMAT" && e.message.includes("line 1: profile must be a string"));
    }
    const unknown = { ...event, profile: "gesture" };
    const newer = version === "1.1";
    for (const checker of [sdk.fep0003, sdk.fep0005]) {
      if (newer) checker.consume(name, wire(unknown));
      else assert.throws(() => checker.consume(name, wire(unknown)), sdk.StreamRejected);
    }
    const [decision] = sdk.handleDecisions([unknown]);
    assert.equal(decision.kind, newer ? "unknown" : "invalid");
    assert.equal(decision.forward, false);
    assert.equal(decision.committed, null);
    if (newer) {
      assert.equal(decision.profile, "gesture");
      assert.deepEqual(sdk.fep0001.consume(name, wire(unknown)).acted, []);
    }
  }
});

test("DecisionTracker: act only on final COMMIT (rule 1)", () => {
  const out = sdk.handleDecisions([
    td({ seq: 0, is_final: false, action: "COMMIT" }),
    td({ seq: 1 }),
    td({ seq: 2, utterance: 1, action: "OFFER", shown: ["cd", "ce"] }),
    td({ seq: 3, utterance: 2, action: "ABSTAIN", shown: [] }),
  ]);
  assert.deepEqual(out.map((d) => d.kind), ["preview", "commit", "offer", "abstain"]);
  assert.deepEqual(out.map((d) => d.forward), [false, true, false, false]);
  assert.equal(out[1].committed, "ab");
  assert.deepEqual(out[2].offered, ["cd", "ce"]);
  assert.ok(out.every((d) => !d.errors.length));
});

test("DecisionTracker forwards retried unnumbered text once per event identity", () => {
  const { seq, session, utterance, ...commit } = td({ shown: ["again"] });
  const hash = "ab".repeat(32);
  const event = { ...commit, input: { stream_id: "a", hypothesis_sha256: hash } };
  const decisions = sdk.handleDecisions([
    { ...event, is_final: false },
    { ...event, shown: [" "] },
    JSON.stringify(event),
    { ...commit, input: { stream_id: "a", sha256: hash } },
    { ...commit, input: { stream_id: "b", hypothesis_sha256: hash } },
    { ...event, event_id: "one" },
    { ...event, event_id: "two" },
    { ...event, event_id: "one" },
    { ...event, event_id: "one", session: "other" },
    { ...commit, input: { hypothesis_sha256: "bad" } },
    { ...commit, input: { hypothesis_sha256: "bad" } },
    { ...event, utterance: 0 },
    { ...event, utterance: 1 },
    { ...event, utterance: 1, seq: 0, event_id: "run-b" },
    { ...event, utterance: 1, seq: 0, event_id: "run-b" },
  ]);
  assert.deepEqual(decisions.map(d => d.forward), [false, false, true, false, true, true, true, false, true, true, true, true, true, true, false]);
  for (const retry of [decisions[3], decisions[7]]) {
    assert.equal(retry.kind, "invalid");
    assert.equal(retry.committed, null);
    assert.equal(retry.extent, null);
    assert.match(retry.errors.join(" "), /same event identity/);
  }
});

test("DecisionTracker retains the one-final rule when both keys are present", () => {
  const common = { event_id: "reused", input: { sha256: "a".repeat(64) } };
  const out = sdk.handleDecisions([td(common), td({ ...common, seq: 1, utterance: 1 }),
    td({ event_id: "different", seq: 2, utterance: 1 })]);
  assert.deepEqual(out.map(d => d.forward), [true, true, false]);
});

test("DecisionTracker: FEP-0001 rule 9 warning on an empty final COMMIT", () => {
  const [d] = sdk.handleDecisions([td({ shown: ["  "] })]);
  assert.equal(d.kind, "commit");
  assert.equal(d.forward, false);
  assert.match(d.warnings[0], /rule 9/);
  assert.equal(sdk.emptyCommitWarning(td({ shown: ["ab"] })), null);
  assert.equal(sdk.emptyCommitWarning(td({ shown: [""], is_final: false })), null); // a preview: rule 1 already forbids acting
  assert.match(sdk.emptyCommitWarning(td({ shown: [""], reason: "gate off" })), /reason: gate off/);
});

test("DecisionTracker: TD-12 drops blank candidates; a warning for 1.x decisions only", () => {
  const out = sdk.handleDecisions([
    td({ seq: 0, action: "OFFER", shown: ["", "ab", " \u00a0"], spec_version: "1.0" }),
    td({ seq: 1, utterance: 1, action: "ASK", shown: ["\t"], spec_version: "1.0" }),
    td({ seq: 2, utterance: 2, action: "OFFER", shown: ["", "cd"] }), // 0.1 rules: no warning, still dropped
    td({ seq: 3, utterance: 3, action: "OFFER_WORDS", shown: ["ef"], spec_version: "1.0" }),
  ]);
  assert.deepEqual(out.map((d) => d.offered), [["ab"], [], ["cd"], ["ef"]]);
  assert.deepEqual(out.map((d) => d.warnings.length), [1, 1, 0, 0]);
  assert.match(out[0].warnings[0], /TD-12/);
  assert.match(out[0].warnings[0], /2 blank candidate/);
  assert.ok(out.every((d) => !d.errors.length && !d.forward));
  assert.equal(sdk.blankCandidateWarning(td({ action: "OFFER", shown: ["ab"], spec_version: "1.0" })), null);
  assert.equal(sdk.blankCandidateWarning(td({ action: "OFFER", shown: [""], spec_version: "0.1" })), null);
  // the fep-0001 consumer accepts with a warning (advisory check FEP1-TD-SHOWN), and its summary drops the blank texts
  const log = [td({ action: "OFFER", shown: ["ab", ""], spec_version: "1.0" })].map((e) => JSON.stringify(e)).join("\n") + "\n";
  const rep = sdk.fep0001.checkFile("x.jsonl", enc.encode(log));
  const c = rep.checks.find((r) => r.id === "FEP1-TD-SHOWN");
  assert.equal(c.status, "fail");
  assert.equal(c.level, "advisory");
  const sum = sdk.fep0001.consume("x.jsonl", enc.encode(log));
  assert.deepEqual(sum.offered, [["ab"]]);
  assert.equal(sum.advisories, 1);
});

test("DecisionTracker: order and format errors (rules 5-8)", () => {
  const out = sdk.handleDecisions([td({ seq: 0 }), td({ seq: 1, action: "OFFER" }), td({ seq: 1, utterance: 1 }), td({ seq: 5, utterance: 2, shown: [] }), td({ seq: 6, utterance: 3, set_size: 1.0 })]);
  assert.match(out[1].errors.join(), /after its final one/);
  assert.match(out[2].errors.join(), /does not increase/);
  assert.match(out[3].errors.join(), /rule 8/);
  assert.equal(out[4].kind, "commit"); // 1.0 from an object literal is an integer in JavaScript
  const parsed = sdk.handleDecisions(['{"type":"trust_decision","is_final":true,"action":"COMMIT","shown":["a"],"p_top1":0.9,"score_semantics":"calibrated_prob","set_size":1.0}']);
  assert.match(parsed[0].errors.join(), /set_size/); // 1.0 in JSON text is a float, as in Python
});

test("DecisionTracker: intent decisions (FEP-0003)", () => {
  const out = sdk.handleDecisions([
    { type: "trust_decision", profile: "intent", session: "s", seq: 0, unit: 0, is_final: true, action: "OFFER", offered: ["intent.call"], p_top1: 0.6, score_semantics: "calibrated_prob", confirm_required: true },
    { type: "trust_decision", profile: "intent", session: "s", seq: 1, unit: 1, is_final: true, action: "COMMIT", intent: "intent.call", risk_class: "irreversible", confirmation_of: 0, p_top1: 0.97, score_semantics: "calibrated_prob" },
  ]);
  assert.deepEqual(out.map((d) => d.kind), ["offer", "commit"]);
  assert.equal(out[1].committed, "intent.call");
  assert.equal(out[1].forward, true);
});

const cd = (o) => ({ type: "trust_decision", profile: "control", session: "c", seq: 0, tick: 0, is_final: true, action: "COMMIT", state: "attenuate", velocity: [30, -9], raw: [40, -12], gain: 0.75, units: "mm/s", reasons: ["shrunk"], p_top1: null, score_semantics: "none", engagement: 1, v_max: 400, ttl_s: 0.06, ...o });
const hold = (o) => cd({ action: "ABSTAIN", state: "hold", velocity: [0, 0], gain: 0, reasons: ["uncertain"], ...o });
const click = (o) => ({ type: "trust_decision", profile: "intent", session: "c", seq: 0, unit: 0, is_final: true, action: "COMMIT", intent: "intent.click", risk_class: "undoable", p_top1: 0.97, score_semantics: "calibrated_prob", ...o });

test("DecisionTracker: control decisions (CTL-T1 … T5, acted list = moving ticks)", () => {
  const out = sdk.handleDecisions([
    hold({ seq: 0, tick: 0, reasons: ["not_engaged"], engagement: 0 }),
    cd({ seq: 1, tick: 1 }),
    hold({ seq: 2, tick: 1, reasons: ["stale_input"] }), // a HOLD may repeat the last tick
    cd({ seq: 3, tick: 2, state: "act", gain: 1, velocity: [40, -12], reasons: ["ok"] }),
    hold({ seq: 4, tick: 2, state: "stop", reasons: ["disengaged"] }),
  ]);
  assert.deepEqual(out.map((d) => d.errors), [[], [], [], [], []]);
  assert.deepEqual(out.map((d) => d.kind), ["abstain", "commit", "abstain", "commit", "abstain"]);
  assert.deepEqual(out.map((d) => d.profile), ["control", "control", "control", "control", "control"]);
  assert.deepEqual(out.filter((d) => d.forward).map((d) => d.tick), [1, 2]);
  assert.ok(out.every((d) => d.committed === null && d.offered.length === 0));
});

test("DecisionTracker: control order errors (seq over all profiles, ticks, one move per tick)", () => {
  const t = new sdk.DecisionTracker();
  assert.deepEqual(t.push(cd({ seq: 0, tick: 4 })).errors, []);
  const twice = t.push(cd({ seq: 1, tick: 4 }));
  assert.equal(twice.kind, "invalid");
  assert.equal(twice.forward, false);
  assert.match(twice.errors.join(), /second moving decision for tick 4/);
  assert.match(t.push(hold({ seq: 2, tick: 3 })).errors.join(), /tick 3 goes back/);
  assert.match(t.push(click({ seq: 2 })).errors.join(), /seq 2 does not increase/); // seq is shared with the intent profile
  const p = sdk.handleDecisions([cd({ is_final: false })])[0];
  assert.equal(p.kind, "invalid");
  assert.match(p.errors.join(), /MUST be final/);
});

test("DecisionTracker: control safety (CTL-S1, S3, S5)", () => {
  const out = sdk.handleDecisions([
    hold({ seq: 0, tick: 0, velocity: [3, 0] }),
    cd({ seq: 1, tick: 1, velocity: [400, 300], raw: [400, 300], gain: 1, state: "act" }),
    hold({ seq: 2, tick: 1, state: "stop", reasons: ["disengaged"] }),
    cd({ seq: 3, tick: 2 }),
    cd({ seq: 4, tick: 3, engagement: 2 }),
  ]);
  assert.match(out[0].errors.join(), /non-zero velocity/);
  assert.match(out[1].errors.join(), /above v_max/);
  assert.match(out[3].errors.join(), /motion after a stop without a new engagement/);
  assert.deepEqual(out[4].errors, []);
  assert.equal(out[4].forward, true);
});

test("DecisionTracker: CTL-S7 no intent COMMIT while the control is not engaged", () => {
  const before = sdk.handleDecisions([hold({ seq: 0, reasons: ["not_engaged"], engagement: 0 }), click({ seq: 1 })]);
  assert.equal(before[1].kind, "invalid");
  assert.equal(before[1].forward, false);
  assert.match(before[1].errors.join(), /not engaged \(rule 7\)/);
  const stopped = sdk.handleDecisions([cd({ seq: 0 }), hold({ seq: 1, state: "stop", reasons: ["disengaged"] }), click({ seq: 2 })]);
  assert.match(stopped[2].errors.join(), /not engaged/);
  const engaged = sdk.handleDecisions([cd({ seq: 0 }), click({ seq: 1 })]);
  assert.deepEqual(engaged[1].errors, []);
  assert.equal(engaged[1].committed, "intent.click");
  const reengaged = sdk.handleDecisions([hold({ seq: 0, state: "stop", reasons: ["disengaged"] }), hold({ seq: 1, tick: 1, engagement: 2 }), click({ seq: 2 })]);
  assert.deepEqual(reengaged[2].errors, []);
  // Only past decisions count: no control decision yet in the session, no CTL-S7 check.
  assert.deepEqual(sdk.handleDecisions([click({ seq: 0 }), hold({ seq: 1, reasons: ["not_engaged"], engagement: 0 })])[0].errors, []);
  // Another session is not affected.
  assert.deepEqual(sdk.handleDecisions([hold({ seq: 0, reasons: ["not_engaged"], engagement: 0 }), click({ seq: 1, session: "other" })])[1].errors, []);
});

test("fep0005.safetyErrors: CTL-S7 before the first engage and after a stop", () => {
  const notEng = hold({ seq: 0, reasons: ["not_engaged"], engagement: 0 });
  assert.match(sdk.fep0005.safetyErrors([notEng, click({ seq: 1 })]).join(), /not engaged \(rule 7\)/);
  assert.deepEqual(sdk.fep0005.safetyErrors([cd({ seq: 0 }), click({ seq: 1 })]), []);
  assert.deepEqual(sdk.fep0005.engagedAfter(hold({ state: "stop", engagement: 3 }), null), [false, 3]);
  assert.deepEqual(sdk.fep0005.engagedAfter(hold({ engagement: 3 }), 3), [false, 3]);
  assert.deepEqual(sdk.fep0005.engagedAfter(hold({ engagement: 4 }), 3), [true, null]);
  assert.deepEqual(sdk.fep0005.engagedAfter(hold({ engagement: 1, reasons: ["disengaged"] }), null), [false, null]);
});

test("validateSchema: the supported keywords", () => {
  const s = { type: "object", required: ["a"], properties: { a: { type: "integer", minimum: 0 }, b: { enum: ["x", null] } }, if: { properties: { a: { const: 1 } } }, then: { required: ["b"] } };
  assert.equal(sdk.validateSchema({ a: 2 }, s).length, 0);
  assert.equal(sdk.validateSchema({ a: 1 }, s).length, 1);
  assert.equal(sdk.validateSchema({ a: -1, b: "y" }, s).length, 2);
  assert.throws(() => sdk.validateSchema(1, { format: "date" }), /unsupported/);
});

test("validateEventSchema dispatches by type and profile", () => {
  assert.equal(sdk.schemaKeyFor({ type: "trust_decision", profile: "intent" }), "fep-0003/intent-trust-decision");
  assert.equal(sdk.validateEventSchema({ type: "acme.unknown" }).length, 0);
  assert.ok(sdk.validateEventSchema(td({ shown: [] })).some((e) => e.path === "/shown"));
  assert.ok(sdk.validateEventSchema({ type: "header", spec_version: "0.1", vocab: [], vocab_type: "char", blank_id: null, decode_declaration: { decoder: "" } })
    .some((e) => e.path === "/decode_declaration/decoder"));
});

test("frameRow: sparse rest counts once without changing full-width decoder values", () => {
  const header = { type: "header", spec_version: "1.0", vocab: ["_", "a"], vocab_type: "char", blank_id: 0 };
  const half = Math.log(0.5);
  const sparse = { type: "frame", t: 1, top_ids: [1, 0], top_log_probs: [half, null], rest_log_prob: half };
  const dense = { ...sparse, t: 0, log_probs: [0, null], rest_log_prob: 0 };
  const allRest = { ...sparse, t: 2, top_log_probs: [null, null], rest_log_prob: 0 };
  const partial = { ...sparse, t: 3, top_ids: [], top_log_probs: [], rest_log_prob: 0 };
  const bytes = (...frames) => enc.encode([header, ...frames, { type: "end" }]
    .map(x => JSON.stringify(x)).join("\n\n") + "\n");
  const load = (...frames) => sdk.loadStream("frames.jsonl", bytes(...frames));
  const v = new sdk.StreamValidator();
  v.push(header);
  assert.deepEqual([...v.push(dense).row], [0, -Infinity]);
  for (const bad of [{ ...sparse, top_log_probs: [0, null] }, { ...sparse, rest_log_prob: null }]) {
    assert.throws(() => v.push(bad), /log-sum-exp/);
    assert.throws(() => load(dense, bad), sdk.StreamRejected);
  }
  assert.deepEqual([...v.push(sparse).row], [-Infinity, half]);
  assert.deepEqual([...v.push(allRest).row], [-Infinity, -Infinity]);
  assert.deepEqual([...v.push(partial).row], [half, half]);
  const mixed = bytes(dense, { type: "segment_end" }, sparse, allRest, partial);
  const raw = sdk.readJsonlRaw(mixed);
  const expected = [0, -Infinity, -Infinity, half, -Infinity, -Infinity, half, half].map(Math.fround);
  assert.deepEqual([...sdk.loadStream("frames.jsonl", mixed).logProbs.data], expected);
  assert.deepEqual([...sdk.consumeRaw(raw).logProbs.data], expected);
  // Legacy callers without row positions still get dense normalization, never a guessed index.
  delete raw.sparseFrames[0].row;
  assert.throws(() => sdk.consumeRaw(raw), sdk.StreamRejected);
  assert.throws(() => sdk.frameRow(partial, 0), sdk.StreamEventError);
});

test("frameRow: a dense frame with sparse keys (RC4 amendment, G-13 a, option A2)", () => {
  const dense = { type: "frame", t: 0, log_probs: [Math.log(0.5), Math.log(0.5)] };
  const row = sdk.frameRow({ ...dense, top_ids: [0], top_log_probs: [null], rest_log_prob: -3 }, 2);
  assert.equal(row.length, 2);
  for (const bad of [{ top_ids: "0" }, { top_ids: [1, 1] }, { top_ids: [-1] }, { top_log_probs: ["x"] }, { rest_log_prob: "-inf" }]) {
    assert.throws(() => sdk.frameRow({ ...dense, ...bad }, 2), /dense frame/);
  }
});

test("parseJson reads numbers of any length; integer literals stop at 4300 digits, as in Python", () => {
  assert.equal(sdk.parseJson("1".repeat(500)), Infinity);
  assert.equal(sdk.parseJson("[" + "1".repeat(500) + ".5, 2]")[1], 2);
  assert.equal(sdk.parseJson("-" + "1".repeat(4300)), -Infinity);
  assert.equal(sdk.parseJson("1".repeat(5000) + ".5"), Infinity);
  assert.equal(sdk.parseJson("1".repeat(5000) + "e1"), Infinity);
  assert.throws(() => sdk.parseJson("1".repeat(4301)), sdk.JsonParseError);
  assert.throws(() => sdk.parseJson("-" + "1".repeat(4301)), sdk.JsonParseError);
  assert.equal(sdk.parseJson('{"a": 12, "b": 3.5}').b, 3.5);
});
