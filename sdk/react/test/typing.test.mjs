import "./setup.mjs";
import { test, afterEach } from "node:test";
import assert from "node:assert/strict";
import { createElement as h } from "react";
import { render, screen, fireEvent, cleanup, act, within } from "@testing-library/react";
import { DecisionTracker } from "@fidetype/sdk";
import { FidetypeTyping, useFidetypeDecisions, commitExtent } from "../dist/index.js";

afterEach(() => cleanup());

const base = { type: "trust_decision", session: "s", score_semantics: "calibrated_prob", p_top1: 0.9 };
let seq = 0;
const td = (o) => ({ ...base, seq: ++seq, ...o });
const commit = (u, text, extra = {}) => td({ utterance: u, is_final: true, action: "COMMIT", shown: [text], ...extra });
const offer = (u, shown, action = "OFFER") => td({ utterance: u, is_final: true, action, shown, p_top1: 0.5 });
const abstain = (u, shown = []) => td({ utterance: u, is_final: true, action: "ABSTAIN", shown, p_top1: 0.2 });

/** Render the component in controlled mode; return the live hook state and the feedback list. */
function setup(props = {}) {
  const box = { state: null, feedback: [] };
  function Harness() {
    const s = useFidetypeDecisions({ onFeedback: (f) => box.feedback.push(f) });
    box.state = s;
    return h(FidetypeTyping, { state: s, ...props });
  }
  const r = render(h(Harness));
  const push = (...evs) => act(() => { for (const e of evs) box.state.push(e); });
  const textEl = () => r.container.querySelector('[data-ft="text"]');
  return { ...r, box, push, textEl };
}

test("a commit is typed at once and announced in a polite live region", () => {
  const { push, textEl, box } = setup();
  push(commit(1, "hello world"));
  assert.match(textEl().textContent, /hello world/);
  assert.equal(box.state.text, "hello world");
  const live = screen.getByRole("status");
  assert.equal(live.getAttribute("aria-live"), "polite");
  assert.equal(live.getAttribute("aria-atomic"), "true");
  assert.equal(live.textContent, "Typed: hello world");
  push(commit(2, "good morning"));
  assert.equal(live.textContent, "Typed: good morning");
  assert.equal(box.state.text, "hello world good morning");
});

test("an offer is never typed without a user click", () => {
  const { push, textEl, box, container } = setup();
  push(offer(1, ["I need water", "I need a walk"]));
  assert.doesNotMatch(textEl().textContent, /need/);
  assert.equal(box.state.text, "");
  assert.match(screen.getByRole("status").textContent, /2 choices/);
  // later decisions do not type the offer either
  push(commit(2, "thanks"), abstain(3));
  assert.equal(box.state.text, "thanks");
  assert.doesNotMatch(textEl().textContent, /need/);
  assert.equal(box.feedback.length, 0);
  const group = within(container).getByRole("group");
  fireEvent.click(within(group).getByRole("button", { name: /I need a walk/ }));
  assert.equal(box.state.text, "I need a walk thanks");
  assert.match(textEl().textContent, /I need a walk/);
  assert.doesNotMatch(textEl().textContent, /water/);
  assert.equal(box.feedback.length, 1);
  assert.equal(box.feedback[0].op, "choose");
  assert.equal(box.feedback[0].choice, 1);
  assert.equal(box.feedback[0].text, "I need a walk");
  assert.match(screen.getByRole("status").textContent, /Chosen and typed: I need a walk/);
});

test("ASK and OFFER_WORDS also wait for a choice; an offer with no choice is withheld", () => {
  const { push, box } = setup();
  push(offer(1, ["yes", "no"], "ASK"), offer(2, ["cat", "cap"], "OFFER_WORDS"), offer(3, ["  "]));
  assert.equal(box.state.text, "");
  assert.deepEqual(box.state.entries.map((e) => e.kind), ["offer", "offer", "withheld"]);
});

test("a withheld decision shows no text, not even its candidates", () => {
  const { push, container, box } = setup();
  push(td({ utterance: 1, is_final: false, action: "OFFER", shown: ["secret guess"] }));
  assert.match(container.textContent, /secret guess/); // a preview is shown as a guess, apart from the text
  assert.doesNotMatch(container.querySelector('[data-ft="text"]').textContent, /secret guess/);
  push(abstain(1, ["secret guess", "other guess"]));
  assert.doesNotMatch(container.textContent, /secret guess|other guess/);
  assert.equal(box.state.text, "");
  assert.match(container.textContent, /Not sure: nothing typed/);
  assert.match(container.textContent, /Nothing typed yet/);
  assert.equal(screen.getByRole("status").textContent, "Not sure. Nothing typed.");
});

test("a commit that the SDK does not forward is withheld (blank text, invalid order)", () => {
  const { push, box, container } = setup();
  push(commit(1, "   "));
  assert.equal(box.state.text, "");
  assert.equal(box.state.entries[0].kind, "withheld");
  // seq goes back: invalid, never typed
  push({ ...base, seq: 0, utterance: 2, is_final: true, action: "COMMIT", shown: ["bad order"] });
  assert.equal(box.state.ignored, 1);
  assert.doesNotMatch(container.textContent, /bad order/);
});

test("keyboard: number keys choose, Escape dismisses, focus stays on the entry", () => {
  const { push, container, box } = setup();
  push(offer(1, ["alpha", "beta", "gamma"]), offer(2, ["delta", "epsilon"]));
  const groups = within(container).getAllByRole("group"); // newest first
  const buttons = within(groups[1]).getAllByRole("button");
  assert.equal(buttons[1].getAttribute("aria-keyshortcuts"), "2");
  assert.equal(buttons[0].tagName, "BUTTON"); // native buttons: Tab and Enter / Space work
  buttons[0].focus();
  fireEvent.keyDown(buttons[0], { key: "2" });
  assert.equal(box.state.text, "beta");
  assert.equal(document.activeElement.getAttribute("data-ft-entry"), String(box.state.entries[0].id));
  // a key outside the range does nothing
  const g2 = within(container).getByRole("group");
  fireEvent.keyDown(g2, { key: "7" });
  assert.equal(box.state.entries[1].state, "new");
  fireEvent.keyDown(g2, { key: "Escape" });
  assert.equal(box.state.entries[1].state, "dismissed");
  assert.equal(box.state.text, "beta");
  assert.deepEqual(box.feedback.map((f) => f.op), ["choose", "dismiss"]);
});

test("a prefix commit is marked partial; accept, remove and undo give feedback", () => {
  const { push, container, box } = setup();
  push(commit(1, "please call", { complete: false, n_words_committed: 2, n_words_top1: 4 }));
  const e = box.state.entries[0];
  assert.equal(e.kind, "prefix");
  assert.ok(container.querySelector(".ft-partial"));
  assert.match(container.textContent, /First 2 of 4 words/);
  assert.match(container.textContent, /\(partial\)/);
  assert.equal(box.state.text, "please call");
  fireEvent.click(screen.getByRole("button", { name: "Accept as it is" }));
  assert.equal(box.state.entries[0].state, "accepted");
  assert.equal(container.querySelector(".ft-partial"), null);
  fireEvent.click(screen.getByRole("button", { name: "Remove" }));
  assert.equal(box.state.text, "");
  fireEvent.click(screen.getByRole("button", { name: "Undo" }));
  assert.equal(box.state.text, "please call");
  assert.equal(box.state.entries[0].state, "new");
  assert.deepEqual(box.feedback.map((f) => [f.op, f.state, f.session, f.utterance]),
    [["accept", "accepted", "s", 1], ["veto", "vetoed", "s", 1], ["undo", "new", "s", 1]]);
  assert.equal(box.feedback[1].text, "please call");
});

test("the score mark shows p_top1 with its meaning", () => {
  const { push, container } = setup();
  push(commit(1, "hi", { p_top1: 0.97 }));
  assert.match(container.querySelector(".ft-score").textContent, /Calibrated confidence: 97%/);
});

test("uncontrolled: the decisions prop is read as an append-only list", () => {
  const fb = [];
  const evs = [commit(1, "one")];
  const r = render(h(FidetypeTyping, { decisions: evs, onFeedback: (f) => fb.push(f) }));
  const text = () => r.container.querySelector('[data-ft="text"]').textContent;
  assert.match(text(), /one/);
  r.rerender(h(FidetypeTyping, { decisions: [...evs, offer(2, ["two", "too"])], onFeedback: (f) => fb.push(f) }));
  assert.doesNotMatch(text(), /two|too/);
  fireEvent.click(screen.getByRole("button", { name: /too/ }));
  assert.match(text(), /one\s+too/);
  assert.equal(fb[0].op, "choose");
});

test("decisions that the SDK already handled (DecisionSubscriber) are accepted", () => {
  const { push, box } = setup();
  const t = new DecisionTracker();
  push(t.push(commit(1, "from subscriber")), t.push(offer(2, ["a", "b"])));
  assert.equal(box.state.text, "from subscriber");
  assert.equal(box.state.entries[1].kind, "offer");
});

test("commitExtent follows the reference rules", () => {
  const c = (o) => ({ type: "trust_decision", action: "COMMIT", is_final: true, ...o });
  assert.equal(commitExtent(c({})), "full");
  assert.equal(commitExtent(c({ complete: true })), "full");
  assert.equal(commitExtent(c({ complete: false })), "prefix");
  assert.equal(commitExtent(c({ complete: "yes" })), "prefix");
  assert.equal(commitExtent(c({ n_words_committed: 2, n_words_top1: 3 })), "prefix");
  assert.equal(commitExtent(c({ n_words_committed: 3, n_words_top1: 3 })), "full");
  assert.equal(commitExtent(c({ commit_unit: "prefix" })), "prefix");
  assert.equal(commitExtent(c({ commit_unit: "sentence" })), "full");
  assert.equal(commitExtent(c({ action: "OFFER" })), null);
  assert.equal(commitExtent(c({ profile: "intent" })), null);
});
