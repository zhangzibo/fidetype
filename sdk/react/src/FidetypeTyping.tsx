import { useEffect, useId, useRef, useState, type KeyboardEvent, type ReactElement, type ReactNode } from "react";
import type { TypingFeedbackRecord } from "./typingFeedbackRecord.js";
import {
  entryText, useFidetypeDecisions, type DecisionInput, type FidetypeTypingState, type TypingEntry, type TypingFeedback,
} from "./useFidetypeDecisions.js";

export interface FidetypeTypingProps {
  /**
   * The state from `useFidetypeDecisions` (controlled use). If omitted, the component keeps its own state.
   * With `state`, the props `decisions` and `onFeedback` are ignored: give `onFeedback` to the hook instead.
   */
  state?: FidetypeTypingState;
  /**
   * Uncontrolled use: a list of decisions. On each change the component reads the items that it has not read
   * before (by object identity; a string by its value). A sliding window or a new list works. Items that leave
   * the list stay in the view. Ignored when `state` is given.
   */
  decisions?: readonly DecisionInput[];
  /** Uncontrolled use: called for each user action. */
  onFeedback?: (f: TypingFeedback) => void;
  /** Uncontrolled use: receive Python typing-page records. In controlled use, give this option to the hook. */
  onFeedbackRecord?: (record: TypingFeedbackRecord) => void;
  /** The heading. Default: "Your text". */
  label?: string;
  /** Show the score mark (`p_top1`). Default: true. */
  showScore?: boolean;
  /** Show the decoder's guesses (non-final decisions; never typed). Default: true. */
  showPreview?: boolean;
  /** Show the list of decisions with their actions. Default: true. */
  showEntries?: boolean;
  /** Let the user replace the text of an entry. Default: false. */
  showCorrection?: boolean;
  /** Extra class on the root element. */
  className?: string;
}

const BADGE: Record<string, { sym: string; word: string }> = {
  full: { sym: "✓", word: "Typed" },
  prefix: { sym: "◐", word: "Partial" },
  offer: { sym: "?", word: "Not sure: choose one" },
  withheld: { sym: "∅", word: "Not sure: nothing typed" },
};

function scoreMark(e: TypingEntry): ReactNode {
  if (e.score === null) return null;
  const prob = e.scoreSemantics === "calibrated_prob" || e.scoreSemantics === "uncalibrated_prob";
  const text = prob ? `${Math.round(e.score * 100)}%` : e.score.toFixed(2);
  const what = e.scoreSemantics === "calibrated_prob" ? "Calibrated confidence"
    : e.scoreSemantics === "uncalibrated_prob" ? "Confidence (not calibrated)" : "Score";
  return <span className="ft-score" title={`${what} (${e.scoreSemantics ?? "no semantics"})`}>{what}: {text}</span>;
}

function stateNote(e: TypingEntry): ReactNode {
  switch (e.state) {
    case "chosen": return "You chose this text.";
    case "accepted": return e.kind === "prefix" ? "You accepted it. The sentence ends here." : "You marked it as right.";
    case "vetoed": return "You removed it. Nothing typed.";
    case "dismissed": return "You dismissed it. Nothing typed.";
    case "corrected": return <>Your correction: <bdi>{entryText(e)}</bdi></>;
    default: return "";
  }
}

function composing(ev: KeyboardEvent): boolean {
  return ev.nativeEvent.isComposing || ev.nativeEvent.keyCode === 229;
}

function ActionButton({ id, label, onClick }: {
  id: number; label: string; onClick: () => void;
}): ReactElement {
  return (
    <button type="button" aria-label={`${label} for decision ${id}`} onClick={onClick}>
      {label}
    </button>
  );
}

function CorrectionInput({ id, save }: { id: number; save: (text: string) => boolean }): ReactElement {
  const [draft, setDraft] = useState("");
  const submit = () => { if (save(draft)) setDraft(""); };
  return (
    <div className="ft-actions">
      <label>Correction for decision {id}{" "}
        <input type="text" dir="auto" value={draft} onChange={(ev) => setDraft(ev.target.value)}
          onKeyDown={(ev) => {
            if (composing(ev)) return;
            if (ev.key === "Enter") {
              // Even a repeat would otherwise submit an enclosing form.
              ev.preventDefault();
              ev.stopPropagation();
              if (!ev.repeat) submit();
            } else if (ev.key === "Escape" && draft && !ev.repeat &&
                       !ev.altKey && !ev.ctrlKey && !ev.metaKey && !ev.shiftKey) {
              ev.preventDefault();
              ev.stopPropagation();
              setDraft("");
            }
          }} />
      </label>
      <button type="button" aria-label={`Save correction for decision ${id}`} onClick={submit}
        onKeyDown={(ev) => {
          if (ev.key === "Enter" && ev.repeat && !composing(ev)) {
            ev.preventDefault();
            ev.stopPropagation();
          }
        }}>Save correction</button>
    </div>
  );
}

/**
 * The typing view: the user's text, the decoder's guesses (never typed), and one card per decision.
 * Offered text goes into the user's text only after the user picks a choice.
 */
export function FidetypeTyping(props: FidetypeTypingProps): ReactElement {
  const own = useFidetypeDecisions({ onFeedback: props.onFeedback, onFeedbackRecord: props.onFeedbackRecord });
  const s = props.state ?? own;
  const uid = useId();
  const readObjects = useRef(new WeakSet<object>());
  const readTexts = useRef(new Set<string>());
  const decisions = props.state ? undefined : props.decisions;
  useEffect(() => {
    if (!decisions) return;
    for (const d of decisions) {
      if (typeof d === "string") {
        if (readTexts.current.has(d)) continue;
        readTexts.current.add(d);
      } else {
        if (readObjects.current.has(d)) continue;
        readObjects.current.add(d);
      }
      own.push(d);
    }
  }, [decisions, own.push]);

  // After an action the buttons change. Move the focus to the entry, so that keyboard users do not lose their place.
  const [focusId, setFocusId] = useState<number | null>(null);
  const cards = useRef(new Map<number, HTMLLIElement>());
  useEffect(() => {
    if (focusId === null) return;
    cards.current.get(focusId)?.focus();
    setFocusId(null);
  }, [focusId]);
  const run = (id: number, f: () => boolean) => {
    const applied = f();
    if (applied) setFocusId(id);
    return applied;
  };

  const onOfferKey = (e: TypingEntry) => (ev: KeyboardEvent<HTMLElement>) => {
    if (composing(ev) || ev.repeat || ev.altKey || ev.ctrlKey || ev.metaKey) return;
    const n = Number(ev.key);
    if (Number.isInteger(n) && n >= 1 && n <= Math.min(9, e.offered.length)) {
      ev.preventDefault();
      ev.stopPropagation();
      run(e.id, () => s.choose(e.id, n - 1));
    } else if (ev.key === "Escape") {
      ev.preventDefault();
      ev.stopPropagation();
      run(e.id, () => s.dismiss(e.id));
    }
  };

  const showScore = props.showScore ?? true;
  const label = props.label ?? "Your text";
  const shown = [...s.entries].reverse(); // newest first

  return (
    <section className={`ft-typing${props.className ? ` ${props.className}` : ""}`} aria-labelledby={`${uid}-h`}>
      <h2 id={`${uid}-h`} className="ft-h">{label}</h2>
      <p className="ft-text" data-ft="text">
        {s.frozenText ? <span className="ft-seg ft-frozen"><bdi>{s.frozenText}</bdi>{" "}</span> : null}
        {s.entries.map((e) => {
          const t = entryText(e);
          if (!t) return null;
          return (
            <span key={e.id} className={`ft-seg ft-seg-${e.kind}${e.kind === "prefix" && e.state === "new" ? " ft-partial" : ""}`}>
              <bdi>{t}</bdi>
              {e.kind === "prefix" && e.state === "new" ? <><span aria-hidden="true">{"…"}</span><span className="ft-sr-only"> (partial)</span></> : null}
              {" "}
            </span>
          );
        })}
        {s.text === "" ? <span className="ft-empty">Nothing typed yet.</span> : null}
      </p>
      <div className="ft-sr-only" role="status" aria-live="polite" aria-atomic="true" data-ft="announce">
        <bdi key={s.announcement.n}>{s.announcement.text}</bdi>
      </div>
      {(props.showPreview ?? true) && s.preview.length ? (
        <div className="ft-preview" data-ft="preview">
          <p className="ft-muted">The decoder is still working. These guesses are not checked and not typed.</p>
          <ul>{s.preview.map((p, i) => <li key={i}><bdi>{p}</bdi></li>)}</ul>
        </div>
      ) : null}
      {(props.showEntries ?? true) && shown.length ? (
        <ol className="ft-entries" aria-label="Decisions, newest first">
          {shown.map((e) => {
            const b = BADGE[e.kind];
            const note = stateNote(e);
            return (
              <li key={e.id} className={`ft-card ft-${e.kind} ft-state-${e.state}`} tabIndex={-1} data-ft-entry={e.id}
                ref={(el) => { if (el) cards.current.set(e.id, el); else cards.current.delete(e.id); }}
                aria-labelledby={`${uid}-b${e.id}`}>
                <div className="ft-head">
                  <span className="ft-badge" id={`${uid}-b${e.id}`}><span aria-hidden="true">{b.sym}</span> {b.word}</span>
                  {showScore ? scoreMark(e) : null}
                </div>
                {e.kind === "full" || e.kind === "prefix" ? (
                  <p className={`ft-ctext${e.state === "vetoed" ? " ft-removed" : ""}`}>
                    {e.state === "vetoed" ? <del><bdi>{e.committed}</bdi></del> : <bdi>{e.committed}</bdi>}
                    {e.kind === "prefix" && e.state === "new" ? <span aria-hidden="true">{"…"}</span> : null}
                  </p>
                ) : null}
                {e.kind === "prefix" && e.state === "new" ? (
                  <p className="ft-muted">
                    {e.wordsCommitted !== null && e.wordsTotal !== null
                      ? `First ${e.wordsCommitted} of ${e.wordsTotal} words. The rest was not sure and is not typed.`
                      : "Only the first words. The rest was not sure and is not typed."}
                  </p>
                ) : null}
                {e.kind === "offer" && e.state === "new" ? (
                  <div role="group" aria-label={`Choices for decision ${e.id}. Press a number key to choose.`} className="ft-choices" onKeyDown={onOfferKey(e)}>
                    {e.offered.map((o, i) => (
                      <button type="button" key={i} className="ft-choice" onClick={() => run(e.id, () => s.choose(e.id, i))}
                        aria-keyshortcuts={i < 9 ? String(i + 1) : undefined}>
                        <span className="ft-num" dir="ltr">{i + 1}</span> <bdi>{o}</bdi>
                      </button>
                    ))}
                  </div>
                ) : null}
                {e.kind === "offer" && e.state === "chosen" ? <p className="ft-ctext"><bdi>{entryText(e)}</bdi></p> : null}
                {e.kind === "withheld" && e.state === "new" ? (
                  <p className="ft-muted">The guard was not sure, so it typed nothing.</p>
                ) : null}
                {note ? <p className="ft-muted">{note}</p> : null}
                {props.showCorrection && <CorrectionInput id={e.id} save={(text) => run(e.id, () => s.correct(e.id, text))} />}
                <div className="ft-actions">
                  {(e.kind === "full" || e.kind === "prefix") && e.state === "new" ? (
                    <ActionButton id={e.id} label={e.kind === "prefix" ? "Accept as it is" : "Mark as right"}
                      onClick={() => run(e.id, () => s.accept(e.id))} />
                  ) : null}
                  {(e.kind === "full" || e.kind === "prefix") && (e.state === "new" || e.state === "accepted") ? (
                    <ActionButton id={e.id} label="Remove" onClick={() => run(e.id, () => s.veto(e.id))} />
                  ) : null}
                  {(e.kind === "offer" || e.kind === "withheld") && e.state === "new" ? (
                    <ActionButton id={e.id} label="Dismiss" onClick={() => run(e.id, () => s.dismiss(e.id))} />
                  ) : null}
                  {e.state !== "new" ? (
                    <ActionButton id={e.id} label="Undo" onClick={() => run(e.id, () => s.undo(e.id))} />
                  ) : null}
                </div>
              </li>
            );
          })}
        </ol>
      ) : null}
    </section>
  );
}
