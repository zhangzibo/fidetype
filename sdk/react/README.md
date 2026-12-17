# Fidetype React component (`@fidetype/react`)

A React component that shows what a Fidetype trust guard did with each sentence: typed it, offered choices, or typed nothing. Offered text goes into the user's text **only after the user picks it**. The component never puts words in the user's mouth.

**Status:** Alpha. Version 0.1.0. This package is not on npm yet. Build it from this folder.

> Part of [Fidetype](https://github.com/zhangzibo/fidetype/blob/main/README.md). The component reads decisions through the [TypeScript SDK](../typescript/README.md) (`@fidetype/sdk`).

## What it shows

| Decision | On the screen | In the user's text |
|---|---|---|
| final `COMMIT` of the whole sentence | **Typed** (✓) | yes, at once |
| final `COMMIT` of the first words only (`complete: false`, or `n_words_committed` smaller than the words in `shown[0]`) | **Partial** (◐, dashed line, "…") | only the first `n_words_committed` words; the rest, no. With `n_words_committed: 0`, nothing |
| final `OFFER`, `ASK` or `OFFER_WORDS` with choices | **Not sure: choose one** (?), one button for each choice | nothing, until the user picks a choice |
| final `ABSTAIN`, or a decision that the SDK does not forward | **Not sure: nothing typed** (∅) | nothing. The candidates are not shown |
| final `COMMIT` with a word count that is set but not valid (`n_words_committed` or `n_words_top1` is, for example, `"2"`, `2.5` or `-1`; `hasInvalidWordCount` in `@fidetype/sdk`) | **Not sure: nothing typed** (∅) | nothing (fail-safe: nobody knows how many words were committed) |
| `is_final: false` (the decoder is still working) | a list of guesses, apart from the text | never |

Each kind has a word, a symbol and a border style. The component never uses colour alone. Each decision also shows its score (`p_top1`) and what the score means (`score_semantics`).

## User actions

| Action | Applies to | Result |
|---|---|---|
| **1, 2, 3 …** (a choice) | an offer | the chosen text is typed |
| **Dismiss** | an offer, or a decision with nothing typed | nothing is typed |
| **Accept as it is** | a partial sentence | the sentence ends after the typed words |
| **Mark as right** | a typed sentence | no change to the text; a "right" label |
| **Remove** | a typed or partial sentence | the text is removed |
| **Save correction** | any decision when `showCorrection` is enabled | replace its contribution with the text the user entered |
| **Undo** | any action | back one step (for example, from removed to accepted), then to the guard's decision |

Each action calls `onFeedback` with one record (see [Feedback](#feedback)).

## Install and build

```bash
cd sdk/typescript && npm ci && npm run build   # the SDK first
cd ../react
npm ci
npm test        # build + tests (jsdom, and a real browser if one is found)
npm run build   # dist/ and dist/styles.css
npm run demo:browser   # a demo page on a local URL; add ?play to the URL to play sample decisions
```

The browser tests (`test/browser.test.mjs`) open the demo page in headless Edge or Chrome. They use real mouse clicks and key presses and scan representative states with axe-core for WCAG 2.2 level AA. Use Node 22 or newer and install axe-core once with `npm ci --ignore-scripts --prefix ../../tests/js/axe` from `sdk/react`. If a requirement is missing, the browser tests skip with a message. Set `FIDETYPE_REQUIRE_BROWSER=1` to require the browser tests and `FIDETYPE_BROWSER=<path>` to pick the browser.

Peer dependencies: `react` 18 or 19, and `@fidetype/sdk` 0.2 (the first SDK version with `commitExtent`; until 0.2.0 is on npm, build the SDK from `sdk/typescript`).

## Use

```tsx
import { FidetypeTyping, useFidetypeDecisions, type DecisionInput } from "@fidetype/react";
import { DecisionSubscriber } from "@fidetype/sdk";
import "@fidetype/react/styles.css";

const live = (push: (d: DecisionInput) => void) => {
  const sub = new DecisionSubscriber("ws://127.0.0.1:8765/decisions", { onDecision: push });
  sub.start();
  return () => sub.stop();
};

function Editor() {
  const typing = useFidetypeDecisions({ source: live, onFeedback: (f) => console.log(f.op) });
  return (
    <>
      <FidetypeTyping state={typing} />
      <textarea readOnly value={typing.text} />
    </>
  );
}
```

The hook reads `source` once, when the component mounts, and calls its stop function when the component unmounts. A new `source` function on a later render has no effect. To change the source, give the component a new `key`.

With `state`, `<FidetypeTyping>` ignores its own `onFeedback` and `decisions` props. Give `onFeedback` to the hook.

To enable corrections, use `<FidetypeTyping showCorrection ... />`. Tab to the labelled text box on a decision. Type a replacement and press Enter or choose **Save correction**. The live region announces the save and focus returns to that decision. Drafts stay local. Saving emits one feedback record with `op: "correct"` and the entered text. **Undo** restores the previous text.

A full example is in [examples/basic.tsx](examples/basic.tsx).

### Two ways to give decisions

| Way | How | When |
|---|---|---|
| Controlled | `const typing = useFidetypeDecisions(opts)`, then `<FidetypeTyping state={typing} />`. Call `typing.push(decision)`, or give `opts.source`. | Your app needs the text (`typing.text`) or the entries. |
| Uncontrolled | `<FidetypeTyping decisions={list} onFeedback={...} />`. On each change, the component reads only the items that it did not read before: objects by identity, strings by value. A sliding window and a new list both work. Items that leave the list stay in the view. | A quick view of a decision log. |

`push` accepts a `trust_decision` as JSON text or as an object. It also accepts a decision that the SDK already handled (`HandledDecision`, for example from `DecisionSubscriber`). All decisions go through the hook's own `DecisionTracker`, so the order rules apply. A decision for a sentence that already has a final decision is not used, when the decision has `session` and `utterance` keys. When either key is missing, a retried text COMMIT with the same `event_id` or input event digest is typed once. Distinct events can type the same words. The same object pushed twice is used once. A text COMMIT never types more words than `n_words_committed`.

### The hook

`useFidetypeDecisions(options)` returns:

| Field | Meaning |
|---|---|
| `entries` | one entry for each final text decision, oldest first: `kind` (`full`, `prefix`, `offer`, `withheld`), `state` (`new`, `chosen`, `accepted`, `vetoed`, `dismissed`, `corrected`), `committed`, `offered`, `chosen`, `score`, `scoreSemantics` |
| `text` | the user's text now (`frozenText` first, then the entries) |
| `frozenText` | the text of old entries that `maxEntries` removed. It does not change any more |
| `preview` | the newest guesses of the decoder (never typed) |
| `announcement` | the last message for screen readers |
| `ignored` | number of decisions that were not used (invalid, or of an unknown newer version) |
| `push`, `choose(id, i)`, `accept(id)`, `veto(id)`, `dismiss(id)`, `correct(id, text)`, `undo(id)`, `clear()` | input and actions. An action returns `false` if it does not apply |

Options: `onFeedback`, `onDecision` (each decision as the hook handled it), `source` (read once), `maxEntries`.

`maxEntries` limits the list of entries, not the text. When an old entry goes, its text at that time moves to `frozenText` and stays in `text`. The user can no longer change or undo that entry. An offer without a choice adds nothing.

The hook uses only the text profile. Intent and control decisions are not shown.

## Feedback

Each user action gives one record:

```json
{"type": "fidetype.ui_feedback", "op": "choose", "entry": 3, "kind": "offer", "state": "chosen",
 "session": "s", "utterance": 2, "seq": 7, "choice": 1, "text": "I need a walk", "t": 1764720000000}
```

`op` is `choose`, `accept`, `veto`, `dismiss`, `correct` or `undo`. This record is part of this component. It is not an NTS event type.

**Privacy:** `text` holds the user's text. The component sends nothing over the network. Your app decides where the records go.

### Export feedback for the Python typing tools

Set `onFeedbackRecord` on `<FidetypeTyping>` or, for controlled use, on `useFidetypeDecisions`. Configure it before the decisions arrive. It receives a `TypingFeedbackRecord` for each new entry at revision 0, then one revision per action on that entry. Each hook instance has its own `page_session`. The record captures the decision reference and the words shown when it arrived. Keep these records private. To save them locally, append `JSON.stringify(record) + "\n"` for each callback.

| User action | Typing-page action | Label |
|---|---|---|
| Choose | `chose_offer` | Chosen text, medium reliability |
| Mark as right or accept a prefix | `accepted` | Low reliability, excluded from calibration |
| Save correction | `corrected` for a commit, `typed_myself` for an offer or abstention | User text, high reliability. A prefix is right if its words start the corrected sentence |
| Remove or dismiss | `deleted` | A removed commit is wrong. Dismissing an offer or abstention gives no label |
| Undo | Action of the restored state, or `undone` at the original decision | Restores the previous label or clears it |

The Python exporter reads the latest revision per entry. The join needs the matching scored decoder output. For a local decision log carrying the scored n-best list, run:

```sh
python -m fidetype.typing_ui.feedback export feedback.jsonl --out labels.jsonl
python -m fidetype.typing_ui.feedback_join labels.jsonl --decisions decisions.jsonl --out joined.jsonl
```

The [typing-page feedback guide](../../docs/typing-ui.md) covers stream joins and refused rows. To run the generated-input interoperability test, set `FIDETYPE_PYTHON` to a Python executable with Fidetype installed. From this package, run `npm run build` followed by `node --test test/feedback-record.test.mjs`.

## Accessibility

The component aims at WCAG 2.2 level AA.

- A polite live region (`role="status"`, `aria-live="polite"`) announces each new decision and each action, for example "Typed: hello world" or "Not sure. 2 choices to choose from. Nothing typed."
- Actions use native buttons. Use <kbd>Tab</kbd> to move, and <kbd>Enter</kbd> or <kbd>Space</kbd> to press.
- While focus is in a choice group, press <kbd>1</kbd> through <kbd>9</kbd> to pick the matching choice or <kbd>Escape</kbd> to dismiss the offer.
- In the correction field, press <kbd>Escape</kbd> alone to clear the draft or <kbd>Enter</kbd> to save it.
- These shortcuts ignore repeated key presses from holding a key down and pause while you compose text with an input method editor (IME).
- After an action, the focus moves to the decision, so keyboard users keep their place.
- Buttons are at least 44 × 44 CSS pixels. Focus has a visible outline.
- A partial sentence has the text "(partial)" for screen readers, in addition to the dashed line.

## Styles and dark mode

`@fidetype/react/styles.css` is a small style sheet with no framework. All colours are CSS variables on `.ft-typing` (`--ft-bg`, `--ft-text`, `--ft-muted`, `--ft-line`, `--ft-focus`, `--ft-full`, `--ft-partial`, `--ft-offer`, `--ft-withheld`, and a `-bg` variant of each kind). Dark mode follows `prefers-color-scheme`. Set `data-theme="light"` or `data-theme="dark"` on the `<html>` element to force a theme. Set your own values of the variables to match your app.

## Limits

- The automatic tests use Chromium browsers only (Edge, Chrome). An automated scan finds only part of the WCAG failures: tests with screen readers and switch access are still to do.
- If a new decision moves a choice between mouse press and release, the click can miss. Click the choice again if it was not selected.


## Licence

Apache-2.0. See [LICENSE](LICENSE).
