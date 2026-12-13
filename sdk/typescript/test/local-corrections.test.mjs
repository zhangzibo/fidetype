import assert from "node:assert/strict";
import test from "node:test";
import { runInNewContext } from "node:vm";
import { webcrypto } from "node:crypto";
import { LocalCorrections, decodeCorrection, encodeCorrection, parseJson } from "@fidetype/sdk";
import { LocalCorrections as NodeCorrections } from "@fidetype/sdk/node";

const scope = { session: "fixture", destination: "dialog", purpose: "review", retentionSeconds: 30, consent: true };
const event = { type: "trust_decision", is_final: true, action: "COMMIT", shown: ["A B"],
                session: "fixture", spec_version: "1.0", score_semantics: "none", p_top1: null };
const enc = new TextEncoder();
const dec = new TextDecoder();
const target = "0123456789abcdef".repeat(2);

for (const [name, Sink] of [["browser", LocalCorrections], ["node", NodeCorrections]]) {
  test(name + " public correction API binds delivered occurrences and grants by identity", () => {
    // Supply browser Web Crypto when running browser fixtures under Node 18.
    const original = Object.getOwnPropertyDescriptor(globalThis, "crypto");
    Object.defineProperty(globalThis, "crypto", { configurable: true, value: name === "browser" ? webcrypto : undefined });
    const sink = new Sink();
    const g = sink.enable(scope);
    try {
      assert.ok(Object.isFrozen(g));
      const before = JSON.stringify(event);
      const a = sink.delivered(g, "receipt-a", event, "A B");
      const b = sink.delivered(g, "receipt-b", event, "A B");
      assert.match(a, /^[0-9a-f]{32}$/);
      assert.notEqual(a, b);
      assert.equal(sink.delivered(g, "receipt-a", event, "A B"), a);
      assert.throws(() => sink.delivered(g, "receipt-a", {...event, shown:["C"]}, "C"), /^Error: occurrence_conflict$/);
      assert.throws(() => sink.submit(g, a, "C", true), /submission_not_confirmed/);
      assert.equal(sink.present(g, a), "A B");
      assert.throws(() => sink.submit(g, a, "C", false), /submission_not_confirmed/);
      assert.equal(sink.read(g, a), null);
      const label = " \u03a9\n\ud83c\udf32\t";
      assert.equal(sink.submit(g, a, label, true), true);
      assert.equal(sink.receive(g, enc.encode(JSON.stringify({replacement:label, target_id:a,
        type:"fidetype.text_correction"}) + "\r\n")), false);
      assert.throws(() => sink.submit(g, a, "changed", true), /replacement_conflict/);
      assert.deepEqual(decodeCorrection(sink.read(g, a)), [a, label]);
      assert.equal(sink.read(g, b), null);
      assert.throws(() => sink.read({...g}, a), /inactive_grant/);
      const next = sink.enable({...scope, destination:"second dialog"});
      sink.revoke(g);
      assert.throws(() => sink.read(g, a), /inactive_grant/);
      assert.throws(() => sink.receive(next, encodeCorrection(a, label)), /unknown_target/);
      sink.revoke(next);
      assert.throws(() => sink.delivered(next, "new", event, "A B"), /inactive_grant/);
      assert.equal(JSON.stringify(event), before);
    } finally {
      sink.revoke(g);
      if (original) Object.defineProperty(globalThis, "crypto", original);
      else delete globalThis.crypto;
    }
  });
}

test("binding eligibility runs on creation and replay", () => {
  const sink = new NodeCorrections(), g = sink.enable(scope);
  const id = sink.delivered(g, "existing", event, "A B");
  for (const delta of [{action:"OFFER"}, {is_final:false}, {profile:"intent"}, {session:"other"},
    {complete:false}, {complete:null}, {n_words_committed:1}, {commit_unit:"prefix"},
    {complete:true, n_words_top1:3}, {shown:["A B", 3]}, {spec_version:"2.0"},
    {p_top1:2}, {ws_seq:0}, {lsl:null}, {ws:[]}, {seq:2**53}, {t_decoded:4, t_emitted:3},
    {t_source:Infinity}, {t_signal_start:false}, {schema:"fidetype.stream-commit-event/0.1"}]) {
    for (const key of ["existing", "new"]) assert.equal(sink.delivered(g, key, {...event, ...delta}, "A B"), null);
  }
  const floatSeq = parseJson(JSON.stringify(event).replace("{", '{"ws_seq":1.0,'));
  assert.equal(sink.delivered(g, "existing", floatSeq, "A B"), null);
  assert.equal(sink.delivered(g, "existing", event, "other"), null);
  assert.equal(sink.delivered(g, "existing", {...event, set_size:2**53-1, t_decoded:2, t_emitted:2}, "A B"), id);
  sink.revoke(g);
});

test("strict private UTF-8 lines and diagnostic privacy", () => {
  const label = "\ud83c\udf32".repeat(1024);
  const line = encodeCorrection(target, label);
  assert.deepEqual(decodeCorrection(line), [target, label]);
  for (const value of ["", "\ud800", "\udc00", label+"x"]) {
    assert.throws(() => encodeCorrection(target, value), /^Error: invalid_replacement$/);
  }
  const good = dec.decode(encodeCorrection(target, "private-fixture"));
  for (const bad of [good + good, good+"\n", "\ufeff"+good, good.replace("{", '{"other":0,'),
    good.replace("{", '{"repl\\u0061cement":"private-fixture",'), good.replace(target, target.toUpperCase()),
    good.replace("private-fixture", "\\ud800")]) {
    assert.throws(() => decodeCorrection(enc.encode(bad)), /^Error: invalid_(record|replacement|target)$/);
  }
  assert.throws(() => decodeCorrection(new Uint8Array([0xff])), /^Error: invalid_record$/);
});

test("candidate lists must be dense on creation and replay", () => {
  const sink = new NodeCorrections(), grant = sink.enable(scope);
  try {
    const dense = {...event, shown: ["A B", "C"]};
    const sparse = {...event, shown: new Array(2)};
    sparse.shown[0] = "A B";
    const prior = sink.delivered(grant, "existing", dense, "A B");
    assert.match(prior, /^[0-9a-f]{32}$/);
    assert.equal(sink.delivered(grant, "new", sparse, "A B"), null);
    assert.equal(sink.delivered(grant, "existing", sparse, "A B"), null);
    assert.equal(sink.delivered(grant, "existing", dense, "A B"), prior);
    assert.match(sink.delivered(grant, "new", dense, "A B"), /^[0-9a-f]{32}$/);
  } finally { sink.revoke(grant); }
});

test("private codec accepts Uint8Array views across realms and rejects other brands", () => {
  const bytes = encodeCorrection(target, "multi-byte: Ω");
  const foreign = runInNewContext("Uint8Array.from([0, ...bytes, 0]).subarray(1, -1)", { bytes });
  assert.equal(foreign instanceof Uint8Array, false);
  assert.deepEqual(decodeCorrection(foreign), [target, "multi-byte: Ω"]);
  const spoof = new Int8Array(bytes.buffer);
  Object.defineProperty(spoof, Symbol.toStringTag, {value:"Uint8Array"});
  for (const wrong of [spoof, new Uint8ClampedArray(bytes), new DataView(bytes.buffer), bytes.buffer, [...bytes]]) {
    assert.throws(() => decodeCorrection(wrong), /^Error: invalid_record$/);
  }
});

test("disabled, replaced and expired grants cannot authorize pending operations", () => {
  const sink = new NodeCorrections();
  assert.throws(() => sink.present(null, target), /inactive_grant/);
  for (const bad of [{consent:1}, {destination:" "}, {retentionSeconds:Infinity}, {retentionSeconds:0}]) {
    assert.throws(() => sink.enable({...scope, ...bad}), /invalid_grant/);
  }
  const g = sink.enable(scope);
  const a = sink.delivered(g, "a", event, "A B");
  const original = Date.now;
  try {
    Date.now = () => original() + 31000;
    assert.throws(() => sink.read(g, a), /inactive_grant/);
  } finally { Date.now = original; }
  assert.throws(() => sink.receive(g, encodeCorrection(a,"retry")), /inactive_grant/);
});

test("random collision retries and revocation during allocation", () => {
  const ids = [1, 1, 2];
  class Fixture extends LocalCorrections {
    randomTargetBytes() {
      if (!ids.length) this.revoke(grant);
      return new Uint8Array(16).fill(ids.shift());
    }
  }
  const sink = new Fixture(), grant = sink.enable(scope);
  assert.equal(sink.delivered(grant, "a", event, "A B"), "01".repeat(16));
  assert.equal(sink.delivered(grant, "b", event, "A B"), "02".repeat(16));
  assert.throws(() => sink.delivered(grant, "c", event, "A B"), /inactive_grant/);
});

test("idle expiry clears the current grant and stale timers leave a replacement grant alone", () => {
  const schedule = globalThis.setTimeout, clock = Date.now;
  const callbacks = [];
  globalThis.setTimeout = fn => { callbacks.push(fn); return 1; };
  const sink = new NodeCorrections();
  try {
    sink.enable(scope);
    const grant = sink.enable(scope);
    callbacks[0]();
    const id = sink.delivered(grant, "receipt", event, "A B");
    sink.receive(grant, encodeCorrection(id, "label"));
    Date.now = () => clock() + 31000;
    callbacks[1]();
    Date.now = clock;
    assert.throws(() => sink.present(grant, id), /inactive_grant/);
  } finally { Date.now = clock; globalThis.setTimeout = schedule; }
});

test("browser allocation fails closed without secure randomness", () => {
  const original = Object.getOwnPropertyDescriptor(globalThis, "crypto");
  Object.defineProperty(globalThis, "crypto", { configurable:true, value:undefined });
  const sink = new LocalCorrections(), grant = sink.enable(scope);
  try {
    assert.throws(() => sink.delivered(grant, "receipt", event, "A B"), /^Error: random_unavailable$/);
  } finally {
    sink.revoke(grant);
    if (original) Object.defineProperty(globalThis, "crypto", original);
    else delete globalThis.crypto;
  }
});
