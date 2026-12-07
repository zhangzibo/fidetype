import type { TypingEntry } from "./useFidetypeDecisions.js";

/** Python str.split() whitespace, shared with the typing view. */
export const PY_SPACE = /[\t\n\v\f\r \x1c-\x1f\x85\xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+/;
const normalize = (s: string) => s.split(PY_SPACE).filter(Boolean).join(" ");

type Action = "none" | "undone" | "accepted" | "chose_offer" | "corrected" | "typed_myself" | "deleted";
interface Label {
  answer: "accept" | "correction" | "delete" | null;
  channel: string;
  reliability: "high" | "medium" | "low" | "none";
  source: "user-feedback" | null;
  truth: string | null;
  wrong: 0 | 1 | null;
}

function labelFor(action: Action, committed: string | null, prefix: boolean, text: string): Label {
  const truth = normalize(text);
  switch (action) {
    case "accepted":
      return { answer: "accept", channel: "explicit-accept", reliability: "low", source: "user-feedback", truth, wrong: 0 };
    case "chose_offer":
      return { answer: "accept", channel: "offer-choice", reliability: "medium", source: "user-feedback", truth, wrong: 0 };
    case "corrected":
    case "typed_myself": {
      const right = committed === null || truth === committed || (prefix && truth.startsWith(committed + " "));
      return { answer: "correction", channel: committed === null ? "typed-myself" : "correction",
        reliability: "high", source: "user-feedback", truth, wrong: right ? 0 : 1 };
    }
    case "deleted":
      return committed === null
        ? { answer: null, channel: "delete", reliability: "none", source: null, truth: null, wrong: 0 }
        : { answer: "delete", channel: "delete", reliability: "high", source: "user-feedback", truth: null, wrong: 1 };
    default:
      return { answer: null, channel: action === "undone" ? "undone" : "no-action", reliability: "none",
        source: null, truth: null, wrong: committed === null ? 0 : null };
  }
}

function actionFor(entry: TypingEntry, undo: boolean): Action {
  switch (entry.state) {
    case "new": return undo ? "undone" : "none";
    case "corrected": return entry.committed === null ? "typed_myself" : "corrected";
    case "chosen": return "chose_offer";
    case "accepted": return "accepted";
    case "dismissed":
    case "vetoed": return "deleted";
  }
}

export function newPageSession(): string {
  return Array.from(crypto.getRandomValues(new Uint8Array(16)), b => b.toString(16).padStart(2, "0")).join("");
}

// Keep a private snapshot of the original join key. An input that JSON cannot represent
// exactly cannot identify a decision in a Python log.
function inputJson(input: unknown): string {
  if (!input || typeof input !== "object" || Array.isArray(input)) return "null";
  try {
    return JSON.stringify(input, (_key, value: unknown) => {
      if (typeof value === "undefined" || typeof value === "function" || typeof value === "symbol"
          || (typeof value === "number" && (!Number.isFinite(value) || (Number.isInteger(value) && !Number.isSafeInteger(value))))) {
        throw new TypeError("unrepresentable input");
      }
      return value;
    });
  } catch {
    return "null";
  }
}

/** Capture what was shown when the decision arrived, before actions can change the entry. */
export function entryRecorder(pageSession: string, entry: TypingEntry, preview: string[]) {
  const ev = entry.decision.event;
  const input = inputJson(ev.input);
  const received = Date.now() / 1000;
  const committed = entry.committed;
  const choices = [...entry.offered];
  const guesses = [...preview];
  const decision = {
    kind: entry.kind === "withheld" ? "abstain" : entry.kind, action: String(ev.action),
    session: typeof ev.session === "string" ? ev.session : null,
    seq: typeof ev.seq === "number" ? ev.seq : null, utterance: typeof ev.utterance === "number" ? ev.utterance : null,
    t: typeof ev.t === "number" && Number.isFinite(ev.t) ? ev.t : null, received,
    config_id: typeof ev.config_id === "string" ? ev.config_id : null, p_top1: entry.score,
    n_words_committed: committed === null ? null : committed.split(" ").length,
    n_words_top1: committed === null ? null : entry.wordsTotal,
    text_hidden: !("shown" in ev) && ["COMMIT", "ASK", "OFFER", "OFFER_WORDS"].includes(String(ev.action)),
  };
  let rev = 0;
  return (current: TypingEntry, text: string, undo = false) => {
    const action = actionFor(current, undo);
    return {
      schema: "fidetype.typing-feedback/0.1" as const, page_session: pageSession, entry: entry.id, rev: rev++,
      t: Date.now() / 1000, decision: { ...decision, input: JSON.parse(input) as Record<string, unknown> | null },
      shown: { committed, choices: [...choices], guesses: [...guesses] }, action,
      choice: action === "chose_offer" ? current.chosen : null, final_text: text,
      label: labelFor(action, committed, entry.kind === "prefix", text),
    };
  };
}

/** One JSON Lines record accepted by the Python typing-page feedback reader. */
export type TypingFeedbackRecord = ReturnType<ReturnType<typeof entryRecorder>>;
