// A small app: a few trust decisions, the typing view, and the user's text.
// With a live decoder, replace DEMO with a DecisionSubscriber source (see the README).
import { StrictMode, useEffect } from "react";
import { createRoot } from "react-dom/client";
import { FidetypeTyping, useFidetypeDecisions } from "@fidetype/react";
import "@fidetype/react/styles.css";

const base = { type: "trust_decision", session: "demo", score_semantics: "calibrated_prob" };
const DEMO = [
  { ...base, seq: 1, utterance: 1, is_final: false, action: "OFFER", shown: ["hello word", "hello world"], p_top1: 0.6 },
  { ...base, seq: 2, utterance: 1, is_final: true, action: "COMMIT", shown: ["hello world"], p_top1: 0.98 },
  { ...base, seq: 3, utterance: 2, is_final: true, action: "OFFER", shown: ["I need water", "I need a walk"], p_top1: 0.55 },
  { ...base, seq: 4, utterance: 3, is_final: true, action: "COMMIT", shown: ["please call"], p_top1: 0.95,
    complete: false, n_words_committed: 2, n_words_top1: 4 },
  { ...base, seq: 5, utterance: 4, is_final: true, action: "ABSTAIN", shown: [], p_top1: 0.31 },
];

function App() {
  const typing = useFidetypeDecisions({ onFeedback: (f) => console.log("feedback", f.op, f.entry) });
  const { push } = typing;
  useEffect(() => {
    let i = 0;
    const timer = setInterval(() => {
      if (i < DEMO.length) push(DEMO[i++]);
      else clearInterval(timer);
    }, 800);
    return () => clearInterval(timer);
  }, [push]);
  return (
    <main style={{ maxWidth: "40rem", margin: "2rem auto", padding: "0 1rem" }}>
      <FidetypeTyping state={typing} />
      <p>Text for your app: {typing.text}</p>
    </main>
  );
}

const root = document.getElementById("root");
if (root) createRoot(root).render(<StrictMode><App /></StrictMode>);
