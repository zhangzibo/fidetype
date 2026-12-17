// Browser demo of @fidetype/react: the typing view in controlled mode, fed by scripted trust decisions.
// Open it with `npm run demo:browser` (after `npm run build`). Add ?play to the URL to play SCRIPT on a timer.
// The browser test (test/browser.test.mjs) drives it through window.ftDemo.
import { createElement as h, StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { FidetypeTyping, useFidetypeDecisions } from "@fidetype/react";

const base = { type: "trust_decision", session: "demo", score_semantics: "calibrated_prob" };
let seq = 0;
const td = (o) => ({ ...base, seq: ++seq, ...o });
/** Builders: each call makes a new decision object (with the next seq). */
const make = {
  commit: (u, text, extra = {}) => td({ utterance: u, is_final: true, action: "COMMIT", shown: [text], p_top1: 0.95, ...extra }),
  offer: (u, shown, action = "OFFER") => td({ utterance: u, is_final: true, action, shown, p_top1: 0.55 }),
  abstain: (u, shown = []) => td({ utterance: u, is_final: true, action: "ABSTAIN", shown, p_top1: 0.2 }),
  preview: (u, shown) => td({ utterance: u, is_final: false, action: "OFFER", shown, p_top1: 0.5 }),
};

/** The scripted sequence for ?play: one decision of each kind. */
const SCRIPT = [
  () => make.preview(1, ["hello word", "hello world"]),
  () => make.commit(1, "hello world", { p_top1: 0.98 }),
  () => make.offer(2, ["I need water", "I need a walk"]),
  () => make.commit(3, "please call my mother", { complete: false, n_words_committed: 2, n_words_top1: 4 }),
  () => make.abstain(4, ["a guess", "another guess"]),
];

const box = { state: null, feedback: [] };

function App() {
  const s = useFidetypeDecisions({
    onFeedback: (f) => box.feedback.push({ op: f.op, state: f.state, kind: f.kind, utterance: f.utterance,
      choice: f.choice ?? null, text: f.text ?? null }),
  });
  box.state = s;
  return h("main", null,
    h("h1", null, "Fidetype typing component demo"),
    h(FidetypeTyping, { state: s, showCorrection: new URLSearchParams(location.search).has("showCorrection") }),
    h("p", { "data-demo": "app-text", style: { overflowWrap: "anywhere" } }, "Text for your app: ", s.text || "(none)"));
}

window.ftDemo = {
  make,
  push: (d) => box.state.push(d),
  get text() { return box.state.text; },
  get ignored() { return box.state.ignored; },
  get entries() { return box.state.entries.map((e) => ({ id: e.id, kind: e.kind, state: e.state })); },
  get feedback() { return box.feedback.slice(); },
  get errors() { return window.__ftErrors.slice(); },
};

createRoot(document.getElementById("root")).render(h(StrictMode, null, h(App)));
window.ftDemo.ready = true;

if (new URLSearchParams(location.search).has("play")) {
  let i = 0;
  const timer = setInterval(() => { if (i < SCRIPT.length) box.state && box.state.push(SCRIPT[i++]()); else clearInterval(timer); }, 800);
}
