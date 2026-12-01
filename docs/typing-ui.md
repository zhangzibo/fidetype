# Typing page: see what the guard typed, and fix it

A local web page for the person who types. It shows the text that the trust guard typed, marks partial sentences, keeps the decoder's guesses apart, and lets the user accept, correct or delete each part.

**Status:** Alpha ([status levels](glossary.md#status-levels)). First version. It is not tested with users yet.

`fidetype ui` starts a small server on your computer and opens the page in your browser. The page works offline: it loads no file from the internet. It needs no extra package (Python standard library only).

![The typing page with the demo source: typed text, partial sentences and one refusal](img/typing-ui-demo.png)

*The screenshot shows the demo source: made-up sentences and made-up decoder output. It contains no participant data.*

## Run it

```sh
fidetype ui                                              # demo: made-up decoder output, real trust guard
fidetype ui --decisions run.decisions.jsonl              # replay a decision log
fidetype ui --decisions run.decisions.jsonl --follow     # replay, then wait for new lines
fidetype ui --stream s.nts.jsonl --guard my.guard.json   # an NTS input stream through a saved guard
fidetype ui --live --source synthetic                    # the live decoder (every option after --live goes to fidetype live)
```

The page opens at `http://127.0.0.1:8780/` (another free port if 8780 is taken). Stop it with Ctrl+C.

| Option | What it does |
|---|---|
| (no source option) | **Demo.** Made-up sentences and made-up decoder output, no signal. The trust guard is real: the page calibrates a prefix guard on made-up data when it starts (about 5 s). You see all four kinds of decision |
| `--decisions FILE` | Replay a decision log: JSON Lines of `trust_decision` events, for example from `fidetype live --decisions-out` or the [Collector](collector.md). `--follow` waits for new lines, so another program can write the log while the page shows it |
| `--stream FILE --guard GUARD` | Replay an NTS input stream (`.jsonl` or `.npz`) through a saved trust guard. The rules are those of the Collector's `guard` processor. The decoder's hypotheses show as guesses until the guard decides |
| `--live ...` | Run [`fidetype live`](live-decode.md) inside the page: synthetic signal, LSL, BrainFlow / OpenBCI or a recording file, with its model and guard |
| `--speed S` | Replay speed: 1 = normal, 2 = twice as fast, 0 = as fast as possible |
| `--host`, `--port` | Address and port. The default address `127.0.0.1` lets only this computer open the page |
| `--allow-host NAME` | One more host name that a browser may use to open the page (repeat for more). See [limits](#limits) |
| `--no-browser` | Do not open the browser; open the printed address yourself |

## What the page shows

| On the page | Decision | In your text |
|---|---|---|
| **Typed** (green, ✓) | final `COMMIT` of the whole sentence (full commit) | yes, at once |
| **Partial** (amber, dashed line, "…") | final `COMMIT` of the first words only (prefix commit) | the first words, yes; the rest, no |
| **Not sure: choose one** (blue, ?) | final `OFFER`, `OFFER_WORDS` or `ASK` with choices | nothing, until you pick a choice |
| **Not sure: nothing typed** (grey, ∅) | final `ABSTAIN` (the guard refused) | nothing |
| **Decoder guesses (not typed)** | decisions with `is_final = false`, and the decoder's hypotheses | never |

The page never uses colour alone: each kind also has a word, a symbol and a border style.

**A partial sentence.** A prefix guard ([trust guarantee, section 10b](trust-guarantee.md#10b-optional-certified-word-prefix-commits)) can commit the first words of a sentence when the whole sentence is not sure. These words carry the same guarantee as a full commit. But the sentence is not finished, and the guard did not type the rest. The page marks the part with a dashed line and "…", and the decision says, for example, "Partial: first 3 of 4 words. The rest was not sure".

**Why?** Each decision has a "Why?" button. It shows the guard's reason, for example `commit 3 of 4 words: learned prefix score 0.97 >= threshold 0.89`.

## What the user can do

| Action | Applies to | Result |
|---|---|---|
| **Accept as it is** | a partial sentence | the sentence ends after the typed words; the part is no longer partial |
| **1, 2, 3 …** (a choice) | choices | the chosen text is typed |
| **Correct** / **Finish the sentence** / **Type it myself** | every decision | your text replaces the part |
| **Delete** / **Dismiss** | every decision | the part types nothing |
| **Undo** | an accepted, corrected or deleted part | back to the guard's decision |
| **Pause** | replays and the demo | the replay waits (a live signal cannot wait, so live mode has no pause) |
| **Copy the text**, **Clear the page** | the whole text | copy to the clipboard; remove all parts |

The page keeps a log of the actions (part, action, time; no text) at `/api/log`. The text itself is at `/api/text`.

## Keyboard and screen readers

The page is for users of AAC (augmentative and alternative communication) too, so every control works without a mouse.

- **Tab** moves between controls. Every control is a normal button or text box, so switch access and screen readers find them.
- On a decision: **A** accept, **C** correct, **D** delete, **U** undo, **1** to **9** choose. Anywhere: **N** goes to the next decision that waits for you, **P** pauses or resumes. In a text box, **Enter** saves and **Esc** cancels.
- A screen reader hears each new decision in a polite live region, for example "Typed: yes please" or "Partial: first 2 of 3 words. The rest was not sure. Typed: more water". Errors use an alert region.
- Partial text has a hidden label for screen readers: "partial: the rest of this sentence is not typed".
- Buttons are at least 44 × 44 pixels. The page works at phone width (360 pixels) and in light and dark mode.

## Full and prefix commits in your own code

Every place that gives you a commit now says if it is **full** or a **prefix**. The mark is the boolean `complete`:

| Where | Field | Full commit | Prefix commit |
|---|---|---|---|
| `TrustResult` (Python) | `result.complete` | `True` | `False` (and `result.n_words_committed`) |
| NTS `trust_decision` event, action `COMMIT` | key `complete` | `true` | `false`, with `n_words_committed` and `n_words_top1` |
| `fidetype live` decision | `LiveDecision.complete`, `--json` key `complete`, text line `(partial: ...)` | `true` | `false` |
| Collector `guard` processor output | key `complete` on every `COMMIT`; counter `prefix_commits` | `true` | `false` |
| Streaming prefix guard results and events | `complete` | `true` | `false` |

Read the mark with one helper instead of by hand. It accepts all the objects above:

```python
from fidetype.commits import commit_extent, is_prefix_commit, mark_complete, describe_commit

r = guard.decide(x)
if commit_extent(r) == "prefix":          # "full", "prefix" or None (no commit)
    show_partial(r.text)                    # the first words only: mark the sentence as not finished
print(describe_commit(r))                   # "prefix commit (3 of 4 words)"
event = mark_complete(r.event)              # the decision event with "complete" set, ready to write or send
```

Rules for a decision that does not have the key (older decision logs, other producers):

1. With `n_words_committed` and `n_words_top1`: a prefix commit if `n_words_committed < n_words_top1`, else full.
2. Else, with `commit_unit` `"prefix"` (or any value other than `"sentence"`): a prefix commit. The guard commits word prefixes, so the sentence can be partial.
3. Else: a full commit. This was the meaning of every `COMMIT` before prefix commits existed.

Fail-safe rule: if the key `complete` is there but is not `true` or `false`, the helpers read a prefix commit. A streaming commit event (schema `fidetype.stream-commit-event/0.1`, no `action` key) or a streaming result is full only if it has `complete: true`. So an app never shows a sentence as finished when the guard did not certify the whole sentence.

A preview (`is_final = false`), an offer and an abstention have no extent (`None`). The NTS rule stays: a consumer acts only on final decisions.

## Use the page from Python

The page state has no web code, so you can drive it from your own program and serve it:

```python
from fidetype.commits import mark_complete
from fidetype.typing_ui.session import TypingSession
from fidetype.typing_ui.server import TypingServer

session = TypingSession()
server = TypingServer(session, port=0).start()     # no source: you add the decisions
print(server.url)
session.set_candidates(["i need", "i am"])          # the decoder's guesses (never typed)
session.add_decision(mark_complete(r.event), reason=r.reason)
print(session.text())                               # the user's text after their edits
server.stop()
```

## Limits

- One user, one page. The page has no login and no encryption (plain HTTP). Keep the default address `127.0.0.1`.
- With `--host 0.0.0.0` or a network address, **anyone on your network can open the page, read the text and change it**. The server does not stop them. Use it only on a network that you trust.
- Protection against other web sites: the server refuses a request from a page on another site (the `Origin` header), and a request whose `Host` header is not a name of this server (DNS rebinding). The allowed names are the loopback names (`127.0.0.1`, `localhost`, `::1`), the bound address, the names that you give with `--allow-host`, and, with `--host 0.0.0.0`, the host name and addresses of this computer. If you open the page by another name (for example a name in your router or a reverse proxy), add it with `--allow-host`, or the server answers 403.
- These checks do not protect against a person or a program on your network that sends requests directly. They only stop a web page in your browser from using the server.
- The page does not send your corrections back to the trust guard yet. The action log is there for that later step.
- In `--live` mode the page shows no decoder guesses while a segment is still open. It shows each decision when the segment ends.
- The page does not speak the text and has no on-screen keyboard. Use it next to your own AAC software.
- The demo uses made-up data. Its guard shows how the page looks; its numbers say nothing about a real decoder.

## See also

- [Trust guarantee](trust-guarantee.md): what a commit and a prefix commit promise.
- [Live decode](live-decode.md): `fidetype live` and its decision log.
- [Live demo](demo.md): watch the trust layer on recorded data (no editing).
- [AAC bridge](aac-bridge.md): send committed text to an AAC app (Asterics Grid).
- [Safe WPM](safe-wpm.md): how prefix commits count in the headline metric.
