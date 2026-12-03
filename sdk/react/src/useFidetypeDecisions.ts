import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { DecisionTracker, type HandledDecision } from "@fidetype/sdk";
import { commitExtent } from "./extent.js";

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
export type EntryState = "new" | "chosen" | "accepted" | "vetoed" | "dismissed";

export interface TypingEntry {
  /** A local id (1, 2, 3, ...), unique in one hook instance. */
  id: number;
  kind: EntryKind;
  state: EntryState;
  /** The committed text (full and prefix commits). null for other kinds and when the log omits the text. */
  committed: string | null;
  /** The choices of an offer. Empty for other kinds: a withheld entry never shows candidates. */
  offered: string[];
  /** The index of the chosen choice, or null. */
  chosen: number | null;
  /** `p_top1` of the decision, or null. */
  score: number | null;
  /** `score_semantics` of the decision ("calibrated_prob", "uncalibrated_prob", ...), or null. */
  scoreSemantics: string | null;
  /** Prefix commits: number of words committed and words in the top candidate, if the decision gives them. */
  wordsCommitted: number | null;
  wordsTotal: number | null;
  /** The decision as the SDK handled it. */
  decision: HandledDecision;
}

/** A user action on an entry. The app can keep it as a label for later recalibration. */
export type FeedbackOp = "choose" | "accept" | "veto" | "dismiss" | "undo";

/**
 * A feedback record for one user action. This is a record of this component, not an NTS event type.
 * `text` holds the user's text (the chosen text, or the text that the action removed): treat it as private.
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
  /** Called once for each input, with what the SDK made of it (also for previews and invalid decisions). */
  onDecision?: (d: HandledDecision) => void;
  /**
   * A source of decisions: a function that starts it, calls `push` for each decision, and returns a stop function.
   * Example: `(push) => { const s = new DecisionSubscriber(url, { onDecision: push }); s.start(); return () => s.stop(); }`
   */
  source?: (push: (d: DecisionInput) => void) => (() => void) | void;
  /** Keep at most this many entries (the oldest go first). Default: no limit. */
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
  /** The user's text: each entry's contribution, joined with a space. Offers add text only after a choice. */
  text: string;
  /** Candidates of the newest non-final decision (the decoder is still working). Never typed. */
  preview: string[];
  /** The last message for screen readers. */
  announcement: Announcement;
  /** Decisions that were not acted on (invalid, or of an unknown newer version). */
  ignored: number;
  push: (d: DecisionInput) => void;
  choose: (id: number, index: number) => boolean;
  accept: (id: number) => boolean;
  veto: (id: number) => boolean;
  dismiss: (id: number) => boolean;
  undo: (id: number) => boolean;
  /** Remove all entries (the tracker keeps its order checks). */
  clear: () => void;
}

/** The text that one entry adds to the user's text now ("" = nothing). */
export function entryText(e: TypingEntry): string {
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

/** Make an entry from a final text decision, or null if the decision is not shown as an entry. */
function toEntry(d: HandledDecision, id: number): TypingEntry | null {
  if (d.profile !== "text") return null;
  const ev = d.event;
  const base = {
    id, state: "new" as EntryState, committed: null, offered: [] as string[], chosen: null,
    score: num(ev.p_top1), scoreSemantics: typeof ev.score_semantics === "string" ? ev.score_semantics : null,
    wordsCommitted: null, wordsTotal: null, decision: d,
  };
  switch (d.kind) {
    case "commit": {
      // Only a decision that the SDK says may be forwarded is typed (rules 1, 3 and 9).
      if (!d.forward || d.committed === null) return { ...base, kind: "withheld" };
      const kind = commitExtent(ev) === "prefix" ? "prefix" : "full";
      return { ...base, kind, committed: d.committed, wordsCommitted: int(ev.n_words_committed), wordsTotal: int(ev.n_words_top1) };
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
    case "full": return e.committed === null ? "Typed (text not logged)." : `Typed: ${e.committed}`;
    case "prefix": return `Partial, the rest was not sure. Typed: ${e.committed ?? ""}`;
    case "offer": return `Not sure. ${e.offered.length} ${e.offered.length === 1 ? "choice" : "choices"} to choose from. Nothing typed.`;
    default: return "Not sure. Nothing typed.";
  }
}

/**
 * Keep the typing state for a stream of trust decisions. Each final decision becomes an entry.
 * A COMMIT goes into the text. An offer goes into the text only after `choose`. A withheld entry never adds text.
 */
export function useFidetypeDecisions(options: UseFidetypeDecisionsOptions = {}): FidetypeTypingState {
  const tracker = useRef<DecisionTracker | null>(null);
  if (tracker.current === null) tracker.current = new DecisionTracker();
  const nextId = useRef(1);
  const opts = useRef(options);
  opts.current = options;
  const [entries, setEntries] = useState<TypingEntry[]>([]);
  const entriesRef = useRef(entries);
  entriesRef.current = entries;
  const [preview, setPreview] = useState<string[]>([]);
  const [announcement, setAnnouncement] = useState<Announcement>({ n: 0, text: "" });
  const [ignored, setIgnored] = useState(0);

  const announce = useCallback((text: string) => setAnnouncement((a) => ({ n: a.n + 1, text })), []);

  const push = useCallback((input: DecisionInput) => {
    const d = isHandled(input) ? input : (tracker.current as DecisionTracker).push(input as string | Record<string, unknown>);
    opts.current.onDecision?.(d);
    if (d.kind === "preview") {
      if (d.profile === "text") setPreview([...d.offered]);
      return;
    }
    if (d.kind === "invalid" || d.kind === "unknown") {
      setIgnored((n) => n + 1);
      return;
    }
    const e = toEntry(d, nextId.current);
    if (!e) return;
    nextId.current++;
    setPreview([]);
    setEntries((xs) => {
      const all = [...xs, e];
      const max = opts.current.maxEntries;
      return max && max > 0 && all.length > max ? all.slice(all.length - max) : all;
    });
    announce(describe(e));
  }, [announce]);

  /** Apply a state change to one entry if `allowed`; emit feedback and an announcement. */
  const act = useCallback((id: number, op: FeedbackOp, allowed: (e: TypingEntry) => boolean,
    change: (e: TypingEntry) => Partial<TypingEntry>, say: (before: TypingEntry, after: TypingEntry) => string,
    choice?: number): boolean => {
    const e = entriesRef.current.find((x) => x.id === id);
    if (!e || !allowed(e)) return false;
    const after: TypingEntry = { ...e, ...change(e) };
    const next = entriesRef.current.map((x) => (x.id === id ? after : x));
    entriesRef.current = next; // two actions in one event handler see each other
    setEntries(next);
    const text = op === "undo" || op === "veto" || op === "dismiss" ? entryText(e) || entryText(after) : entryText(after);
    const d = e.decision.event;
    const f: TypingFeedback = {
      type: "fidetype.ui_feedback", op, entry: id, kind: e.kind, state: after.state,
      session: typeof d.session === "string" ? d.session : null, utterance: int(d.utterance), seq: int(d.seq), t: Date.now(),
    };
    if (choice !== undefined) f.choice = choice;
    if (text) f.text = text;
    opts.current.onFeedback?.(f);
    announce(say(e, after));
    return true;
  }, [announce]);

  const choose = useCallback((id: number, index: number) => act(id, "choose",
    (e) => e.kind === "offer" && e.state === "new" && Number.isInteger(index) && index >= 0 && index < e.offered.length,
    () => ({ state: "chosen", chosen: index }), (_b, a) => `Chosen and typed: ${entryText(a)}`, index), [act]);
  const accept = useCallback((id: number) => act(id, "accept",
    (e) => (e.kind === "full" || e.kind === "prefix") && e.state === "new",
    () => ({ state: "accepted" }), (b) => (b.kind === "prefix" ? "Accepted as it is. The sentence ends here." : "Marked as right.")), [act]);
  const veto = useCallback((id: number) => act(id, "veto",
    (e) => (e.kind === "full" || e.kind === "prefix") && (e.state === "new" || e.state === "accepted"),
    () => ({ state: "vetoed" }), () => "Removed from your text."), [act]);
  const dismiss = useCallback((id: number) => act(id, "dismiss",
    (e) => (e.kind === "offer" || e.kind === "withheld") && e.state === "new",
    () => ({ state: "dismissed" }), () => "Dismissed. Nothing typed."), [act]);
  const undo = useCallback((id: number) => act(id, "undo", (e) => e.state !== "new",
    () => ({ state: "new", chosen: null }), (_b, a) => `Undone. ${describe(a)}`), [act]);
  const clear = useCallback(() => { entriesRef.current = []; setEntries([]); setPreview([]); announce("Cleared."); }, [announce]);

  const source = options.source;
  useEffect(() => {
    if (!source) return undefined;
    const stop = source(push);
    return typeof stop === "function" ? stop : undefined;
  }, [source, push]);

  const text = useMemo(() => entries.map(entryText).filter((s) => s !== "").join(" "), [entries]);
  return { entries, text, preview, announcement, ignored, push, choose, accept, veto, dismiss, undo, clear };
}
