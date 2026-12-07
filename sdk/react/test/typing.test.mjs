import "./setup.mjs";
import { test, afterEach } from "node:test";
import assert from "node:assert/strict";
import { createElement as h, useState } from "react";
import { render, screen, fireEvent, cleanup, act, within } from "@testing-library/react";
import { DecisionTracker } from "@fidetype/sdk";
import { FidetypeTyping, useFidetypeDecisions, commitExtent } from "../dist/index.js";

afterEach(() => cleanup());

test("optional correction saves only on request and undo restores the choice", () => {
  const { push, box, textEl } = setup({ showCorrection: true });
  push(offer(1, ["yes", "no"]));
  fireEvent.click(screen.getByRole("button", { name: /1 yes/ }));
  const input = screen.getByRole("textbox", { name: "Correction for decision 1" });
  fireEvent.change(input, { target: { value: " " } });
  fireEvent.click(screen.getByRole("button", { name: "Save correction" }));
  fireEvent.change(input, { target: { value: "yes  please" } });
  push(commit(2, "thanks"));
  fireEvent.keyDown(input, { key: "Enter", isComposing: true });
  assert.equal(box.feedback.length, 1);
  assert.equal(box.state.text, "yes thanks");
  fireEvent.keyDown(input, { key: "Enter" });
  assert.equal(textEl().textContent.trim(), "yes  please thanks");
  assert.deepEqual([box.feedback[1].op, box.feedback[1].entry, box.feedback[1].text], ["correct", 1, "yes  please"]);
  assert.equal(screen.getByRole("status").textContent, "Correction saved.");
  const card = input.closest("li");
  assert.equal(document.activeElement, card);
  assert.equal(input.value, "");
  fireEvent.change(input, { target: { value: "later" } });
  fireEvent.click(within(card).getByRole("button", { name: "Save correction" }));
  const undo = () => fireEvent.click(within(card).getByRole("button", { name: "Undo" }));
  undo();
  assert.equal(box.state.text, "yes  please thanks");
  undo();
  assert.equal(box.state.text, "yes thanks");
  assert.equal(box.state.entries[0].chosen, 0);
});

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
  assert.equal(screen.queryByRole("textbox"), null);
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
  assert.equal(box.state.entries[0].state, "accepted"); // undo goes back one step
  fireEvent.click(screen.getByRole("button", { name: "Undo" }));
  assert.equal(box.state.entries[0].state, "new");
  assert.equal(screen.queryByRole("button", { name: "Undo" }), null);
  assert.deepEqual(box.feedback.map((f) => [f.op, f.state, f.session, f.utterance]),
    [["accept", "accepted", "s", 1], ["veto", "vetoed", "s", 1], ["undo", "accepted", "s", 1], ["undo", "new", "s", 1]]);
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

// --- review fixes -------------------------------------------------------------------------------------------

test("a commit with an invalid word count is withheld: nothing typed", () => {
  const { push, box, container } = setup();
  const bad = ["2", 2.5, -1, true, Infinity, [2]];
  bad.forEach((k, i) => push(commit(i + 1, "please call my mother", { n_words_committed: k, n_words_top1: 4 })));
  push(commit(bad.length + 1, "turn on the light", { n_words_committed: 4, n_words_top1: "4" }));
  // even a complete: true mark does not make the unknown count safe to type
  push(commit(bad.length + 2, "open the door", { complete: true, n_words_committed: "3", n_words_top1: 3 }));
  assert.equal(box.state.text, "");
  assert.equal(box.state.entries.length, bad.length + 2);
  for (const e of box.state.entries) assert.equal(e.kind, "withheld");
  assert.doesNotMatch(container.textContent, /please call|turn on|open the door/);
  // a null count is absent: the commit is typed
  push(commit(bad.length + 3, "hello there", { n_words_committed: null }));
  assert.equal(box.state.text, "hello there");
});

test("a prefix commit types only n_words_committed words; 0 words types nothing", () => {
  const { push, box, container } = setup();
  push(commit(1, "please call my mother", { complete: false, n_words_committed: 2, n_words_top1: 4 }));
  assert.equal(box.state.text, "please call");
  assert.equal(box.state.entries[0].kind, "prefix");
  assert.doesNotMatch(container.textContent, /my mother/);
  // no complete mark, but fewer words committed than shown: cut, and partial
  push(commit(2, "go home now", { n_words_committed: 1 }));
  assert.equal(box.state.text, "please call go");
  assert.equal(box.state.entries[1].kind, "prefix");
  assert.equal(box.state.entries[1].wordsCommitted, 1);
  push(commit(3, "stop here", { n_words_committed: 0, n_words_top1: 2 }));
  assert.equal(box.state.entries[2].kind, "withheld");
  assert.equal(box.state.text, "please call go");
  assert.doesNotMatch(container.textContent, /stop here/);
});

test("a first-word commit (word cap 1 of the Python guard) is shown as a 1-word prefix", () => {
  const { push, box, container } = setup();
  // the commit keys that the Python guard writes with max_commit_words=1 (sdk/typescript commit-extent vectors cap1-*)
  const cap = { commit_unit: "prefix", max_commit_words: 1, n_words_committed: 1 };
  push(commit(1, "we", { ...cap, n_words_top1: 4, complete: false }));
  assert.equal(box.state.text, "we");
  assert.equal(box.state.entries[0].kind, "prefix");
  assert.equal(box.state.entries[0].wordsCommitted, 1);
  assert.equal(box.state.entries[0].wordsTotal, 4);
  assert.equal(commitExtent(box.state.entries[0].decision.event), "prefix");
  // a 1-word sentence: the capped commit claims the whole sentence
  push(commit(2, "yes", { ...cap, n_words_top1: 1, complete: true }));
  assert.equal(box.state.entries[1].kind, "full");
  assert.equal(box.state.text, "we yes");
  push(commit(3, "hello,", { ...cap, n_words_top1: 2, complete: false }));
  assert.equal(box.state.entries[2].kind, "prefix");
  assert.equal(box.state.text, "we yes hello,");
  assert.match(container.textContent, /hello,/);
});

test("a bigint word count is valid: the commit is cut to it, even with complete: true", () => {
  const { push, box, container } = setup();
  push(commit(1, "turn on the light", { n_words_committed: 1n, n_words_top1: 1n, complete: true }));
  assert.equal(box.state.text, "turn");
  assert.equal(box.state.entries[0].kind, "prefix");
  assert.equal(box.state.entries[0].wordsCommitted, 1);
  assert.equal(box.state.entries[0].wordsTotal, 4); // the words of shown[0], not "1 of 1"
  assert.doesNotMatch(container.textContent, /on the light/);
  push(commit(2, "go home", { n_words_committed: 0n, n_words_top1: 2n }));
  assert.equal(box.state.entries[1].kind, "withheld");
  push(commit(3, "open the door", { n_words_committed: 2n, n_words_top1: 3 }));
  assert.equal(box.state.text, "turn open the");
  assert.equal(box.state.entries[2].wordsTotal, 3);
});

test("an unknown extent is read as a prefix, not a full sentence", () => {
  const { push, box } = setup();
  push(commit(1, "maybe this", { complete: "unknown" }));
  assert.equal(box.state.entries[0].kind, "prefix");
});

test("a push and a user action in one batch both survive", () => {
  const { push, box } = setup();
  push(offer(1, ["a", "b"]));
  const id = box.state.entries[0].id;
  act(() => {
    box.state.push(commit(2, "hello"));
    box.state.choose(id, 0);
    box.state.push(commit(3, "world"));
  });
  assert.equal(box.state.entries.length, 3);
  assert.equal(box.state.text, "a hello world");
  assert.equal(box.state.entries[0].state, "chosen");
});

test("maxEntries keeps the text of removed entries (frozen) and shows it", () => {
  const box = { state: null };
  function Harness() {
    box.state = useFidetypeDecisions({ maxEntries: 2 });
    return h(FidetypeTyping, { state: box.state });
  }
  const r = render(h(Harness));
  act(() => { box.state.push(commit(1, "one")); box.state.push(offer(2, ["two", "too"])); });
  act(() => { box.state.choose(box.state.entries[1].id, 0); });
  act(() => { box.state.push(commit(3, "three")); box.state.push(commit(4, "four")); });
  assert.equal(box.state.entries.length, 2);
  assert.equal(box.state.frozenText, "one two");
  assert.equal(box.state.text, "one two three four");
  assert.match(r.container.querySelector('[data-ft="text"]').textContent, /one two three four/);
  // an offer removed before a choice adds nothing
  act(() => { box.state.push(offer(5, ["x", "y"])); box.state.push(commit(6, "six")); box.state.push(commit(7, "seven")); });
  assert.equal(box.state.text, "one two three four six seven");
});

test("a retried unnumbered final types once and distinct events can type the same word", () => {
  const { push, box, textEl } = setup();
  const { session, ...fields } = base;
  const commit = { ...fields, action: "COMMIT", is_final: true, shown: ["again"] };
  const first = { ...commit, utterance: 0, seq: 0, input: { stream_id: "a", hypothesis_sha256: "a".repeat(64) } };
  push(JSON.stringify(first), new DecisionTracker().push(structuredClone(first)));
  assert.equal(textEl().textContent.trim(), "again");
  push({ ...first, input: { stream_id: "b", hypothesis_sha256: "b".repeat(64) } });
  assert.equal(textEl().textContent.trim(), "again again");
  push({ ...commit }, { ...commit });
  assert.equal(textEl().textContent.trim(), "again again again again");
  assert.equal(box.state.ignored, 1);
});

test("a handled decision pushed twice is typed once", () => {
  const { push, box } = setup();
  const t = new DecisionTracker();
  const d = t.push(commit(1, "dup"));
  push(d, d);
  assert.equal(box.state.text, "dup");
  // a copy of the same decision (new object, same session and utterance) is also dropped
  push({ ...d, event: { ...d.event } });
  assert.equal(box.state.text, "dup");
  assert.equal(box.state.ignored, 2);
  // a raw object without keys, pushed twice
  const ev = { type: "trust_decision", is_final: true, action: "COMMIT", shown: ["again"], p_top1: 0.9, score_semantics: "calibrated_prob" };
  push(ev, ev);
  assert.equal(box.state.text, "dup again");
});

test("an inline source starts once and stops on unmount", () => {
  let starts = 0;
  let stops = 0;
  let bump;
  function Harness() {
    const [n, setN] = useState(0);
    bump = setN;
    const s = useFidetypeDecisions({ source: (p) => { starts++; p(commit(100 + starts, "from source")); return () => { stops++; }; } });
    return h("div", null, s.text, n);
  }
  const r = render(h(Harness));
  act(() => bump(1));
  act(() => bump(2));
  assert.equal(starts, 1);
  r.unmount();
  assert.equal(stops, 1);
});

test("uncontrolled: a sliding window and a replaced list read each new item once", () => {
  let set;
  const a = commit(1, "w1"), b = commit(2, "w2"), c = commit(3, "w3"), d = commit(4, "w4");
  function U() {
    const [l, sl] = useState([a, b]);
    set = sl;
    return h(FidetypeTyping, { decisions: l });
  }
  const r = render(h(U));
  const text = () => r.container.querySelector('[data-ft="text"]').textContent;
  act(() => set([b, c])); // same length, one new item
  assert.match(text(), /w1 w2 w3/);
  act(() => set([d])); // a shorter new list
  assert.match(text(), /w1 w2 w3 w4/);
  assert.doesNotMatch(text(), /w1.*w1|w2.*w2/);
  act(() => set([d, d])); // the same object again: not read again
  assert.doesNotMatch(text(), /w4.*w4/);
});

test("the live region gets a new node per message, so a repeated message is read again", () => {
  const { push } = setup();
  push(abstain(1));
  const first = screen.getByRole("status").firstElementChild;
  push(abstain(2));
  const second = screen.getByRole("status").firstElementChild;
  assert.equal(second.textContent, "Not sure. Nothing typed.");
  assert.notEqual(first, second);
});

test("number keys and Escape do not reach the app's own key handlers", () => {
  let outer = 0;
  const box = { state: null };
  function Harness() {
    box.state = useFidetypeDecisions();
    return h("div", { onKeyDown: () => { outer++; } }, h(FidetypeTyping, { state: box.state }));
  }
  const r = render(h(Harness));
  act(() => { box.state.push(offer(1, ["a", "b"])); box.state.push(offer(2, ["c", "d"])); });
  const groups = within(r.container).getAllByRole("group");
  fireEvent.keyDown(groups[0], { key: "Escape" });
  fireEvent.keyDown(groups[1], { key: "1" });
  assert.equal(outer, 0);
  fireEvent.keyDown(within(r.container).getAllByRole("button")[0], { key: "x" });
  assert.equal(outer, 1);
});

test("words are counted with the Python white-space set", () => {
  const { push, box } = setup();
  push(commit(1, "call\x1fmom now", { n_words_committed: 1 }));
  assert.equal(box.state.text, "call");
  push(commit(2, "a　b c", { n_words_committed: 2 }));
  assert.equal(box.state.text, "call a b");
});

test("large word counts that round to the same number are shown as a prefix, never a full sentence", () => {
  const { push, box } = setup();
  // Python: 9007199254740992 < 9007199254740993, a prefix commit; JavaScript rounds both to 2^53.
  push(JSON.stringify(commit(1, "please call")).replace("}", ', "n_words_committed": 9007199254740992, "n_words_top1": 9007199254740993}'));
  assert.equal(box.state.entries[0].kind, "prefix");
  assert.equal(commitExtent(JSON.parse('{"type": "trust_decision", "action": "COMMIT", "is_final": true, "n_words_committed": 9007199254740992, "n_words_top1": 9007199254740993}')), "prefix");
});

test("intent and control decisions make no typing entry and type nothing", () => {
  const { push, box } = setup();
  push(
    td({ profile: "intent", unit: 0, is_final: true, action: "COMMIT", p_top1: 0.97, risk_class: "safe", threshold: 0.5, intent: "intent.stop", role: "action", complete: true }),
    td({ profile: "control", tick: 0, t: 0.02, is_final: true, action: "COMMIT", state: "act", velocity: [40.0, -12.0], raw: [40.0, -12.0], gain: 1.0, units: "mm/s", reasons: ["ok"], reason: "ok", p_top1: null, authority: 1.0, engagement: 1, v_max: 400.0, ttl_s: 0.06, complete: true }),
    commit(1, "hello"),
  );
  assert.equal(box.state.text, "hello");
  assert.equal(box.state.entries.length, 1);
  assert.equal(box.state.entries[0].kind, "full");
  assert.equal(commitExtent({ type: "trust_decision", profile: "control", action: "COMMIT", is_final: true, complete: true }), null);
});
