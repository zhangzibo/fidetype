import { useCallback, useEffect, useMemo, useReducer, useRef } from "react";
import { DecisionTracker, commitExtent, hasInvalidWordCount, type HandledDecision } from "@fidetype/sdk";
import { entryRecorder, newPageSession, PY_SPACE, type TypingFeedbackRecord } from "./typingFeedbackRecord.js";

/**
 * What the trust guard did with one sentence or phrase.
 * - "full": a final COMMIT of the whole sentence. It is in the text at once.
 * - "prefix": a final COMMIT of the first words only. The first words are in the text; the rest is not.
 * - "offer": a final OFFER, ASK or OFFER_WORDS with choices. Nothing is in the text until the user picks a choice.
 * - "withheld": a final ABSTAIN, or a decision that must not be typed. Nothing is in the text, and no candidate is shown.
 */
export type EntryKind = "full" | "prefix" | "offer" | "withheld";

/**
 * - "new": as the guard decided.
 * - "chosen": the user picked a choice of an offer.
 * - "accepted": the user marked a full commit as right, or ended a prefix commit after its words.
 * - "vetoed": the user removed a committed text.
 * - "dismissed": the user closed an offer or a withheld entry without text.
 */
export type EntryState = "new" | "chosen" | "accepted" | "vetoed" | "dismissed" | "corrected";

export interface TypingEntry {
  /** A local id (1, 2, 3, ...), unique in one hook instance. */
  id: number;
  kind: EntryKind;
  state: EntryState;
  /** The committed text (full and prefix commits). null for other kinds. */
  committed: string | null;
  /** The choices of an offer. Empty for other kinds: a withheld entry never shows candidates. */
  offered: string[];
  /** The index of the chosen choice, or null. */
  chosen: number | null;
  /** Replacement text supplied by the user. */
  correction?: string;
  /** `p_top1` of the decision, or null. */
  score: number | null;
  /** `score_semantics` of the decision ("calibrated_prob", "uncalibrated_prob", ...), or null. */
  scoreSemantics: string | null;
  /** Prefix commits: number of words typed and words in the top candidate, if known. */
  wordsCommitted: number | null;
  wordsTotal: number | null;
  /** Earlier states of this entry, oldest first. `undo` goes back one step. */
  history: { state: EntryState; chosen: number | null; correction?: string }[];
  /** The decision as the SDK handled it. */
  decision: HandledDecision;
}

/** A user action on an entry. The app can keep it as a label for later recalibration. */
export type FeedbackOp = "choose" | "accept" | "veto" | "dismiss" | "undo" | "correct";

/**
 * A feedback record for one user action. This is a record of this component, not an NTS event type.
 * `text` holds the user's text (the chosen text, or the text that the action removed or restored): treat it as private.
 */
export interface TypingFeedback {
  type: "fidetype.ui_feedback";
  op: FeedbackOp;
  entry: number;
  kind: EntryKind;
  /** The state after the action. */
  state: EntryState;
  session: string | null;
  utterance: number | null;
  seq: number | null;
  choice?: number;
  text?: string;
  /** Milliseconds since 1970 (Date.now()). */
  t: number;
}

/** One input: a raw trust_decision (JSON text or object), or a decision that the SDK already handled (for example from `DecisionSubscriber`). */
export type DecisionInput = string | Record<string, unknown> | HandledDecision;

export interface UseFidetypeDecisionsOptions {
  /** Called once for each user action. */
  onFeedback?: (f: TypingFeedback) => void;
  /** Opt in to Python typing-page records for new decisions and their subsequent actions. */
  onFeedbackRecord?: (record: TypingFeedbackRecord) => void;
  /** Called once for each input, with what the hook made of it (also for previews and invalid decisions). */
  onDecision?: (d: HandledDecision) => void;
  /**
   * A source of decisions: a function that starts it, calls `push` for each decision, and returns a stop function.
   * The hook reads it ONCE, when the component mounts, and stops it when the component unmounts. A new function
   * on a later render has no effect. To change the source, give the component a new `key`.
   * Example: `(push) => { const s = new DecisionSubscriber(url, { onDecision: push }); s.start(); return () => s.stop(); }`
   */
  source?: (push: (d: DecisionInput) => void) => (() => void) | void;
  /**
   * Keep at most this many entries; the oldest go first. The text of an entry that goes stays in `text`
   * (as typed at that time), but the entry can no longer be changed or undone. Default: no limit.
   */
  maxEntries?: number;
}

export interface Announcement {
  /** Increases on each new message, so that the same text can be announced twice. */
  n: number;
  text: string;
}

export interface FidetypeTypingState {
  /** Entries, oldest first. */
  entries: TypingEntry[];
  /** The user's text: the frozen text of removed old entries, then each entry's contribution, joined with a space. */
  text: string;
  /** The text of entries that `maxEntries` removed. It does not change any more. */
  frozenText: string;
  /** Candidates of the newest non-final decision (the decoder is still working). Never typed. */
  preview: string[];
  /** The last message for screen readers. */
  announcement: Announcement;
  /** Decisions that were not acted on (invalid, duplicate, or of an unknown newer version). */
  ignored: number;
  push: (d: DecisionInput) => void;
  choose: (id: number, index: number) => boolean;
  accept: (id: number) => boolean;
  veto: (id: number) => boolean;
  dismiss: (id: number) => boolean;
  correct: (id: number, text: string) => boolean;
  undo: (id: number) => boolean;
  /** Remove all entries and the frozen text (the tracker keeps its order checks). */
  clear: () => void;
}

/** The text that one entry adds to the user's text now ("" = nothing). */
export function entryText(e: TypingEntry): string {
  if (e.state === "corrected") return e.correction ?? "";
  if (e.kind === "full" || e.kind === "prefix") return e.state === "vetoed" ? "" : e.committed ?? "";
  if (e.kind === "offer" && e.state === "chosen" && e.chosen !== null) return e.offered[e.chosen] ?? "";
  return "";
}

function isHandled(x: unknown): x is HandledDecision {
  if (typeof x !== "object" || x === null) return false;
  const o = x as Record<string, unknown>;
  return !("type" in o) && typeof o.kind === "string" && typeof o.forward === "boolean" && typeof o.event === "object";
}

const num = (x: unknown): number | null => (typeof x === "number" && Number.isFinite(x) ? x : null);
const int = (x: unknown): number | null => (typeof x === "number" && Number.isInteger(x) ? x : null);
/** A word count: an integer >= 0, also a `bigint` (as `asCount` in `@fidetype/sdk`), as a number; else null. */
const count = (x: unknown): number | null =>
  typeof x === "bigint" ? (x >= 0n ? Number(x) : null) : typeof x === "number" && Number.isInteger(x) && x >= 0 ? x : null;

/** Make an entry from a final text decision, or null if the decision is not shown as an entry. */
function toEntry(d: HandledDecision, id: number): TypingEntry | null {
  if (d.profile !== "text") return null;
  const ev = d.event;
  const base = {
    id, state: "new" as EntryState, committed: null, offered: [] as string[], chosen: null,
    score: num(ev.p_top1), scoreSemantics: typeof ev.score_semantics === "string" ? ev.score_semantics : null,
    wordsCommitted: null, wordsTotal: count(ev.n_words_top1), history: [], decision: d,
  };
  switch (d.kind) {
    case "commit": {
      // Only a decision that the SDK says may be forwarded is typed (rules 1, 3 and 9).
      if (!d.forward || d.committed === null) return { ...base, kind: "withheld" };
      // A word count that is set but not valid: nobody knows how many words were committed, so type none.
      if (hasInvalidWordCount(ev)) return { ...base, kind: "withheld", wordsTotal: null };
      let words = d.committed.split(PY_SPACE).filter((w) => w !== "");
      if (!words.length) return { ...base, kind: "withheld" };
      // An unknown extent is read as a prefix: never claim a whole sentence that the guard did not certify.
      let kind: EntryKind = commitExtent(ev) === "full" ? "full" : "prefix";
      let wordsTotal = base.wordsTotal;
      // Never type more words than the guard committed (as the reference AAC bridge does).
      const k = count(ev.n_words_committed);
      if (k !== null) {
        if (k < 1) return { ...base, kind: "withheld" };
        if (words.length > k) {
          // the label counts the words of shown[0], so it never says "first 1 of 1 words" for a cut
          wordsTotal = Math.max(wordsTotal ?? 0, words.length);
          words = words.slice(0, k);
          kind = "prefix";
        }
      }
      return { ...base, kind, committed: words.join(" "), wordsCommitted: kind === "prefix" ? words.length : null, wordsTotal };
    }
    case "offer":
    case "ask":
    case "offer_words":
      if (!d.offered.length) return { ...base, kind: "withheld" };
      return { ...base, kind: "offer", offered: [...d.offered] };
    case "abstain":
      return { ...base, kind: "withheld" };
    default:
      return null; // preview, invalid, unknown: never an entry
  }
}

function describe(e: TypingEntry): string {
  switch (e.kind) {
    case "full": return `Typed: ${e.committed ?? ""}`;
    case "prefix": return `Partial, the rest was not sure. Typed: ${e.committed ?? ""}`;
    case "offer": return `Not sure. ${e.offered.length} ${e.offered.length === 1 ? "choice" : "choices"} to choose from. Nothing typed.`;
    default: return "Not sure. Nothing typed.";
  }
}

/** The whole state. One canonical copy lives in a ref; every input and action reads and writes it at once. */
interface Model {
  entries: TypingEntry[];
  frozen: string[];
  preview: string[];
  announcement: Announcement;
  ignored: number;
}

const EMPTY: Model = { entries: [], frozen: [], preview: [], announcement: { n: 0, text: "" }, ignored: 0 };

/**
 * Keep the typing state for a stream of trust decisions. Each final decision becomes an entry.
 * A COMMIT goes into the text. An offer goes into the text only after `choose`. A withheld entry never adds text.
 */
export function useFidetypeDecisions(options: UseFidetypeDecisionsOptions = {}): FidetypeTypingState {
  const tracker = useRef<DecisionTracker | null>(null);
  if (tracker.current === null) tracker.current = new DecisionTracker();
  const seen = useRef(new WeakSet<object>());
  const nextId = useRef(1);
  const pageSession = useRef<string | null>(null);
  const recorders = useRef(new WeakMap<HandledDecision, ReturnType<typeof entryRecorder>>());
  const opts = useRef(options);
  opts.current = options;
  const model = useRef<Model>(EMPTY);
  const [, render] = useReducer((n: number) => n + 1, 0);

  /** Replace the model and render again. Calls in one batch see each other's changes. */
  const update = useCallback((f: (m: Model) => Model) => {
    model.current = f(model.current);
    render();
  }, []);
  const said = (m: Model, text: string): Announcement => ({ n: m.announcement.n + 1, text });

  const push = useCallback((input: DecisionInput) => {
    let d: HandledDecision;
    const t = tracker.current as DecisionTracker;
    if (isHandled(input)) {
      // A decision handled elsewhere still goes through this hook's tracker: its order and one-final checks
      // drop a decision that arrives twice. A decision that the other tracker rejected stays rejected.
      const again = seen.current.has(input.event);
      d = input.kind === "invalid" || input.kind === "unknown" || again ? input : t.push(input.event);
      if (again) d = { ...input, kind: "invalid", forward: false, errors: ["the same decision object was pushed twice"] };
      else seen.current.add(input.event);
    } else if (typeof input === "object" && input !== null && seen.current.has(input)) {
      d = { event: input, kind: "invalid", profile: "text", committed: null, tick: null, offered: [], forward: false,
        errors: ["the same decision object was pushed twice"], warnings: [] };
    } else {
      if (typeof input === "object" && input !== null) seen.current.add(input);
      d = t.push(input as string | Record<string, unknown>);
    }
    opts.current.onDecision?.(d);
    if (d.kind === "preview") {
      if (d.profile === "text") update((m) => ({ ...m, preview: [...d.offered] }));
      return;
    }
    if (d.kind === "invalid" || d.kind === "unknown") {
      update((m) => ({ ...m, ignored: m.ignored + 1 }));
      return;
    }
    const e = toEntry(d, nextId.current);
    if (!e) return;
    nextId.current++;
    const emit = opts.current.onFeedbackRecord;
    const recorder = emit ? entryRecorder(pageSession.current ??= newPageSession(), e, model.current.preview) : undefined;
    if (recorder) recorders.current.set(d, recorder);
    update((m) => {
      let entries = [...m.entries, e];
      let frozen = m.frozen;
      const max = opts.current.maxEntries;
      if (max && max > 0 && entries.length > max) {
        const gone = entries.slice(0, entries.length - max);
        frozen = [...frozen, ...gone.map(entryText).filter((s) => s !== "")];
        entries = entries.slice(entries.length - max);
      }
      return { ...m, entries, frozen, preview: [], announcement: said(m, describe(e)) };
    });
    if (recorder && emit) emit(recorder(e, entryText(e)));
  }, [update]);

  /** Apply a state change to one entry if `allowed`; emit feedback and an announcement. */
  const act = useCallback((id: number, op: FeedbackOp, allowed: (e: TypingEntry) => boolean,
    change: (e: TypingEntry) => Partial<TypingEntry>, say: (before: TypingEntry, after: TypingEntry) => string,
    choice?: number): boolean => {
    const e = model.current.entries.find((x) => x.id === id);
    if (!e || !allowed(e)) return false;
    const after: TypingEntry = { ...e, ...change(e) };
    update((m) => ({ ...m, entries: m.entries.map((x) => (x.id === id ? after : x)), announcement: said(m, say(e, after)) }));
    const text = entryText(after) || entryText(e);
    const d = e.decision.event;
    const f: TypingFeedback = {
      type: "fidetype.ui_feedback", op, entry: id, kind: e.kind, state: after.state,
      session: typeof d.session === "string" ? d.session : null, utterance: int(d.utterance), seq: int(d.seq), t: Date.now(),
    };
    if (choice !== undefined) f.choice = choice;
    if (text) f.text = text;
    const recorder = recorders.current.get(e.decision);
    if (recorder) opts.current.onFeedbackRecord?.(recorder(after, entryText(after), op === "undo"));
    opts.current.onFeedback?.(f);
    return true;
  }, [update]);

  const step = (e: TypingEntry, state: EntryState, chosen: number | null = e.chosen): Partial<TypingEntry> =>
    ({ state, chosen, history: [...e.history, { state: e.state, chosen: e.chosen, correction: e.correction }] });

  const choose = useCallback((id: number, index: number) => act(id, "choose",
    (e) => e.kind === "offer" && e.state === "new" && Number.isInteger(index) && index >= 0 && index < e.offered.length,
    (e) => step(e, "chosen", index), (_b, a) => `Chosen and typed: ${entryText(a)}`, index), [act]);
  const accept = useCallback((id: number) => act(id, "accept",
    (e) => (e.kind === "full" || e.kind === "prefix") && e.state === "new",
    (e) => step(e, "accepted"), (b) => (b.kind === "prefix" ? "Accepted as it is. The sentence ends here." : "Marked as right.")), [act]);
  const veto = useCallback((id: number) => act(id, "veto",
    (e) => (e.kind === "full" || e.kind === "prefix") && (e.state === "new" || e.state === "accepted"),
    (e) => step(e, "vetoed"), () => "Removed from your text."), [act]);
  const dismiss = useCallback((id: number) => act(id, "dismiss",
    (e) => (e.kind === "offer" || e.kind === "withheld") && e.state === "new",
    (e) => step(e, "dismissed"), () => "Dismissed. Nothing typed."), [act]);
  const correct = useCallback((id: number, text: string) => act(id, "correct",
    () => text.split(PY_SPACE).some(Boolean),
    (e) => ({ ...step(e, "corrected", null), correction: text }), () => "Correction saved."), [act]);
  const undo = useCallback((id: number) => act(id, "undo", (e) => e.history.length > 0,
    (e) => { const p = e.history[e.history.length - 1]; return { ...p, history: e.history.slice(0, -1) }; },
    (_b, a) => (a.state === "new" ? `Undone. ${describe(a)}` : `Undone. Back to: ${a.state}.`)), [act]);
  const clear = useCallback(() => update((m) => ({ ...m, entries: [], frozen: [], preview: [], announcement: said(m, "Cleared.") })), [update]);

  // The source is read once, on mount (see the option's comment).
  const source = useRef(options.source);
  useEffect(() => {
    const start = source.current;
    if (!start) return undefined;
    const stop = start(push);
    return typeof stop === "function" ? stop : undefined;
  }, [push]);

  const m = model.current;
  const text = useMemo(() => [...m.frozen, ...m.entries.map(entryText)].filter((s) => s !== "").join(" "), [m.frozen, m.entries]);
  const frozenText = useMemo(() => m.frozen.join(" "), [m.frozen]);
  return {
    entries: m.entries, text, frozenText, preview: m.preview, announcement: m.announcement, ignored: m.ignored,
    push, choose, accept, veto, dismiss, correct, undo, clear,
  };
}
