import "./setup.mjs";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { test, afterEach } from "node:test";
import { createElement as h } from "react";
import { render, within, fireEvent, cleanup } from "@testing-library/react";
import { FidetypeTyping } from "../dist/index.js";

afterEach(cleanup);

function example() {
  // Sorted keys and integer scores give the same canonical hypothesis bytes in JS and Python.
  const hypothesis = { id: "u1", nbest: [{ score: -1, text: "turn left" }], type: "hypothesis" };
  const input = { kind: "hypothesis", hypothesis_sha256: createHash("sha256").update(JSON.stringify(hypothesis)).digest("hex") };
  const first = { type: "trust_decision", session: "s", utterance: 1, seq: 1, is_final: true,
    action: "COMMIT", shown: ["turn left"], p_top1: 0.9, score_semantics: "calibrated_prob", input,
    hypothesis, nbest: hypothesis.nbest };
  const second = { ...first, seq: 2, utterance: 2, action: "OFFER", shown: ["green", "blue"] };
  const rows = [], events = [];
  const r = render(h(FidetypeTyping, { decisions: [first, second], showCorrection: true,
    onFeedbackRecord: row => rows.push(row), onFeedback: f => events.push(f) }));
  const card = id => within(r.container.querySelector(`[data-ft-entry="${id}"]`));
  const click = (id, label) => {
    const name = typeof label === "string" ? `${label} for decision ${id}` : label;
    fireEvent.click(card(id).getByRole("button", { name }));
  };
  click(1, "Mark as right");
  click(1, "Remove");
  click(1, "Undo");
  fireEvent.change(card(1).getByRole("textbox"), { target: { value: "turn  right" } });
  click(1, "Save correction");
  click(2, /2 blue/);
  click(2, "Undo");
  click(2, "Dismiss");
  return { first, rows, events };
}

test("the public component emits typing-page revisions with the original decision reference", () => {
  const { rows, first, events } = example();
  assert.equal(new Set(rows.map(r => r.page_session)).size, 1);
  const a = rows.filter(r => r.entry === 1), b = rows.filter(r => r.entry === 2);
  assert.deepEqual(a.map(r => [r.rev, r.action, r.label.reliability]), [
    [0, "none", "none"], [1, "accepted", "low"], [2, "deleted", "high"],
    [3, "accepted", "low"], [4, "corrected", "high"],
  ]);
  assert.deepEqual(b.map(r => [r.action, r.choice, r.label.wrong]),
    [["none", null, 0], ["chose_offer", 1, 0], ["undone", null, 0], ["deleted", null, 0]]);
  assert.deepEqual(a[4].decision.input, first.input);
  assert.equal(a[4].label.truth, "turn right");
  assert.equal(a[4].label.wrong, 1);
  assert.equal(a[4].final_text, "turn  right");
  assert.equal(events.length, rows.length - 2);
  assert.equal(b[3].label.answer, null);
  cleanup();
  assert.notEqual(example().rows[0].page_session, a[0].page_session);
});

test("prefix and withheld corrections use the original shown words and decision reference", () => {
  const records = [];
  const prefix = { type: "trust_decision", session: "test", seq: 1, utterance: 1, action: "COMMIT", is_final: true,
    p_top1: 0.9, score_semantics: "calibrated_prob", n_words_committed: 1, shown: ["go home"], input: { stream_id: "original" } };
  const abstain = { ...prefix, seq: 2, utterance: 2, action: "ABSTAIN", shown: ["hidden"] };
  const r = render(h(FidetypeTyping, { decisions: [prefix, abstain], showCorrection: true,
    onFeedbackRecord: record => records.push(record) }));
  records[0].decision.input.stream_id = "consumer change";
  prefix.input.stream_id = "source change";
  function save(id, text) {
    const card = within(r.container.querySelector(`[data-ft-entry="${id}"]`));
    fireEvent.change(card.getByRole("textbox"), { target: { value: text } });
    fireEvent.click(card.getByRole("button", { name: `Save correction for decision ${id}` }));
    return records.at(-1);
  }
  const extended = save(1, "go now");
  assert.equal(extended.label.wrong, 0);
  assert.equal(extended.shown.committed, "go");
  assert.equal(extended.decision.input.stream_id, "original");
  assert.equal(save(1, "gone").label.wrong, 1);
  const typed = save(2, "hello");
  assert.equal(typed.action, "typed_myself");
  assert.equal(typed.decision.kind, "abstain");
  assert.equal(typed.label.wrong, 0);
  assert.deepEqual(typed.shown, { committed: null, choices: [], guesses: [] });
});

test("Python exports the current component labels and joins the correction to a scored decision log",
  { skip: !process.env.FIDETYPE_PYTHON && "set FIDETYPE_PYTHON to a Python with fidetype installed" }, () => {
    const { rows, first } = example();
    const python = `
import json, sys, tempfile
from pathlib import Path
from fidetype.typing_ui.feedback import export_calibration, label_for
from fidetype.typing_ui.feedback_join import decision_log_source, join
fixture = json.load(sys.stdin)
for r in fixture["rows"]:
    assert r["label"] == label_for(r["decision"]["kind"], r["action"], committed=r["shown"]["committed"],
        choices=r["shown"]["choices"], text=r["final_text"], choice=r["choice"])
with tempfile.TemporaryDirectory() as directory:
    labels = Path(directory) / "feedback.jsonl"
    log = Path(directory) / "decisions.jsonl"
    labels.write_text("".join(json.dumps(r) + "\\n" for r in fixture["rows"]), encoding="utf-8")
    log.write_text(json.dumps(fixture["first"]) + "\\n", encoding="utf-8")
    current = export_calibration(labels)
    result = join(current, decision_log_source(log))
    assert len(current) == 1 and result.texts == ["turn right"], result.report
    assert result.inputs == [fixture["first"]["nbest"]], result.inputs
    assert result.report["joined_by_key"] == {"hash": 1}, result.report
`;
    const p = spawnSync(process.env.FIDETYPE_PYTHON, ["-I", "-B", "-c", python], {
      input: JSON.stringify({ rows, first }), encoding: "utf8",
      env: { ...process.env, HIP_VISIBLE_DEVICES: "-1", CUDA_VISIBLE_DEVICES: "-1", OMP_NUM_THREADS: "1" },
    });
    assert.ifError(p.error);
    assert.equal(p.status, 0, p.stderr);
  });
