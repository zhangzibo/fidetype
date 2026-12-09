# AAC bridge: send committed text to an AAC app

The AAC bridge sends the text that the trust guard committed, and only that text, to an AAC (augmentative and alternative communication) app that runs as a separate program. The first supported app is [Asterics Grid](https://grid.asterics.eu/).

**Status:** Development ([status levels](glossary.md#status-levels); [maturity assessment](maturity-levels.md#6-assessment-beta-checks-today)). A live element in the published Asterics Grid app displayed synthetic commits from the replay demo in Edge. CI checks the bridge with a fake AAC app. Testing with AAC users is still pending.

```text
decoder -> trust guard -> decision log or /decisions channel -> AAC bridge -> http://127.0.0.1:8790/text -> AAC app
           (fidetype live, Collector)                            (own process)  (read-only, this computer)   (Asterics Grid live element)
```

The bridge is a small program of its own: `fidetype aac-bridge` (the same as `python -m fidetype.aac_bridge`). It needs no extra package for a decision log. For a `/decisions` WebSocket channel it needs the `ws` extra (`pip install "fidetype[ws]"`).

## What goes to the app

| Decision | Sent to the app | How |
|---|---|---|
| Final `COMMIT` of the whole sentence (full commit) | yes | `partial: false` |
| Final `COMMIT` of the first words only (prefix commit) | the committed words only | `partial: true`; `shown` ends with " …" |
| `OFFER`, `OFFER_WORDS`, `ASK` (choices) | **never** | the choices are guesses; only the user picks one, in the [typing page](typing-ui.md) |
| `ABSTAIN` (the guard refused) | **never** | |
| A preview (`is_final` is not `true`) and the decoder's hypotheses | **never** | |

More rules:

- The bridge reads the full or prefix mark with the same helper as every other part of Fidetype (`fidetype.commits`, see [full and prefix commits](typing-ui.md#full-and-prefix-commits-in-your-own-code)). If the mark is not clear, the bridge sends the text as partial.
- The bridge never sends more words than the guard committed (`n_words_committed`). If a decision has more words in its text than its count, the bridge cuts the text and marks it partial.
- The bridge never completes a partial sentence. The next commit is a new piece of text.
- `--refuse-research-only` drops each decision whose `input.research_only` is `true`, so a product build sends nothing that depends on non-commercial data. See [provenance and privacy](provenance-and-privacy.md).

## Which AAC app, and why

We read the documentation and the source code of five open-source AAC and text-entry apps (December 2026). We looked for a documented way for another program to give text to the app.

| App | Licence | Input from another program | Verdict |
|---|---|---|---|
| [Asterics Grid](https://github.com/asterics/Asterics-AAC) (now also called Asterics AAC; web) | AGPL-3.0 (docs CC BY-SA 4.0) | **Live elements.** A live element can poll an HTTP URL at a set interval, extract a value from the JSON answer, and show it. When the user selects the element, the app adds the value to its message bar; "Speak label" speaks it. Documented in its user guide (chapter "Live elements"). Its "AsTeRICS ARE" input option takes switch events, not text | **Chosen.** A documented, stable, read-only path. The app stays unchanged |
| [Cboard](https://github.com/cboard-org/cboard) (web) | GPL-3.0 (symbol sets: CC BY-SA 4.0, CC BY-NC-SA 4.0) | None found. Its URL parameters load boards from its own server. No message, WebSocket or plugin interface for text | Not usable without a change to Cboard |
| [OptiKey](https://github.com/OptiKey/OptiKey) (Windows) | GPL-3.0 | None for text. OptiKey is itself an on-screen keyboard that types into other apps. Plugins are .NET DLL files that run inside OptiKey (not a separate process). Command-line options select a keyboard only | Not usable as a target |
| [Dasher](https://gitlab.gnome.org/GNOME/dasher) (desktop) | GPL-2.0 | A socket input that takes pointer coordinates (X, Y), not text | Not usable for text |
| CoughDrop (web, server) | AGPL-3.0 (from a 2016 copy of the source code; we found the original repository no longer on GitHub) | Its server API is open but not documented, and needs an account on a hosted server | Not usable for a local bridge |

**Licences.** The bridge is Fidetype code (Apache-2.0). It contains no code from any of these apps, and it runs as a separate process. Asterics Grid stays unchanged: it reads the bridge's address with its own live-element feature, the same way it reads any web service. Fidetype does not copy, link or ship Asterics Grid. (This is our reading of the licences, not legal advice.)

## Run it

### Try it with made-up data (one command)

```sh
python examples/aac-bridge/demo.py
```

The demo calibrates the typing page's demo trust guard on made-up data, starts the bridge as a separate process, and writes one decision every 3 seconds to a decision log: full commits, prefix commits, offers and abstentions. The bridge serves `http://127.0.0.1:8790/text`. Set up Asterics Grid as in the next section and watch the live element change.

`python examples/aac-bridge/demo.py --check --interval 0` runs a self-test instead: a fake AAC app reads the bridge and the demo compares what it got with the committed text. CI runs this test.

### With a real decoder

For a recorded speech trial, configure the live element below in a local copy of Grid. From the checkout, run one command with its browser origin, a local B2T '25 published-output JSONL trial and a trust configuration:

```sh
python -I examples/aac-bridge/replay.py --trial /local/trial.jsonl --trust examples/collector/trust-example.json --allow-origin http://localhost:9095
```

The Collector reads the trial and applies the guard to its final word hypothesis. A separate bridge process reads the decision on the loopback WebSocket and serves committed words at `http://127.0.0.1:8790/text`. An offer or abstention leaves the tile empty. Replace the example origin with the address of your local Grid. This command disables the default hosted Grid origins. Ctrl+C stops both processes.

To use Python's open-source IDLE text editor instead of setting up Grid, use a Python installation with IDLE and Tk:

```sh
python -I examples/aac-bridge/replay.py --trial /local/trial.jsonl --trust examples/collector/trust-example.json --idle
```

This opens a new editable document in its own process. It reads the first committed segment from the bridge and leaves the document empty for an offer or abstention. Close the editor to stop the example. The WebSocket requires a fresh credential shared only with the bridge. The example trust configuration demonstrates delivery and has no calibrated risk bound. Keep recordings and screenshots containing a person's words private. The Grid screenshot below uses generated text.

```sh
# terminal 1: decode and write the decision log
fidetype live --source synthetic --decisions-out run.decisions.jsonl
# terminal 2: the bridge follows the log
fidetype aac-bridge --decisions run.decisions.jsonl --follow
```

Or read the `/decisions` WebSocket channel of `fidetype live` or of the [Collector](collector.md)'s `websocket` exporter:

```sh
fidetype live --source synthetic --publish ws://127.0.0.1:8766/decisions
fidetype aac-bridge --ws ws://127.0.0.1:8766/decisions
```

After a lost connection, the bridge connects again (0.5 s, then up to 5 s between tries). It resumes after the last decision that it read, so it sends no decision twice. If the server started again (a new run), the bridge reads the new run from its start.

| Option | What it does |
|---|---|
| `--decisions FILE` | Read a decision log (JSON Lines of `trust_decision` events) |
| `--follow` | With `--decisions`: wait for new lines, like `tail -f` |
| `--ws URL` | Read a `/decisions` channel (`ws://` or `wss://`) |
| `--token-env NAME` | With `--ws`: the environment variable that holds a bearer token. The bridge never prints the token |
| `--new-only` | Skip the decisions that exist when the bridge starts |
| `--host`, `--port` | Listen address and port. Default `127.0.0.1:8790` |
| `--allow-origin ORIGIN` | One more browser origin that may read the text, for example `http://localhost:9095` for a local copy of Asterics Grid (repeat for more) |
| `--no-default-origins` | Do not allow the hosted Asterics Grid addresses |
| `--allow-host NAME` | One more `Host` name that the server answers to |
| `--allow-remote` | Allow a listen address or a `--ws` host beyond this computer. The AAC listener then requires HTTPS and a reader token, including on loopback. |
| `--serve-token-env NAME` | Read the incoming AAC bearer token from this environment variable. |
| `--tls-cert FILE`, `--tls-key FILE` | PEM certificate chain and matching unencrypted private key for the AAC listener. |
| `--partial-marker TEXT` | What `shown` adds to a partial sentence. Default " …" |
| `--refuse-research-only`, `--unknown-licence pass\|refuse` | The licence filter (see above) |
| `--echo` | Print each text that goes out. The text is personal data: use it for tests only |
| `--windows-text PID` | Also insert new committed text into a selected Windows text field. Off by default. See below |
| `--exit-when-done`, `--linger S` | Stop when a file without `--follow` ends, after S seconds |

### Read committed text on a second device

Use an AAC client that can set an HTTP request header. Give the bridge a TLS certificate for its network name and a matching key readable only by the bridge account. The second device must trust the issuing CA. Set `AAC_READER_TOKEN` privately on the bridge host to a high-entropy bearer token and give the authorized reader that value over a private channel.

```sh
fidetype aac-bridge --decisions run.decisions.jsonl --follow --host 0.0.0.0 --allow-remote --allow-host bridge.example --serve-token-env AAC_READER_TOKEN --tls-cert bridge-chain.pem --tls-key bridge-key.pem
```

Replace `bridge.example` with the certificate's network name. On the second device, configure `https://bridge.example:8790/text` and set the request header `Authorization: Bearer <reader-token>`. Keep the token out of URLs, command lines and logs. The reader verifies the certificate and hostname. Missing or incorrect credentials return HTTP 401 before the bridge reads text, history or counters. To revoke the token, replace its environment value and restart the bridge.

For a browser client, use an HTTPS page. Add its exact origin with `--allow-origin` if required. A browser may send a preflight without a token. The preflight returns permissions only. The Grid live-element setup below covers local polling. For a second device, the client must support the Authorization header. When using a remote WebSocket as the decision source, use `wss://` and configure its separate credential with `--token-env`.

### Insert text into a Windows field

Open the intended app and find its process ID (PID) in Task Manager under **Details**. Choose an empty, writable field. Run the bridge with that PID, then focus the field within five seconds. For example, replace `1234` with the app's PID:

```sh
fidetype aac-bridge --decisions run.decisions.jsonl --follow --windows-text 1234
```

You can also use `--ws URL --windows-text PID`. Both the HTTP bridge and the Windows output start with new decisions. An existing file needs `--follow`. The bridge checks the foreground window, process and focused field at selection and before each insertion. If a check or delivery fails, Windows output stops. The HTTP bridge keeps running after a delivery failure. Restart the bridge to choose a field again. Ctrl+C stops the bridge.

Each insertion replaces the current selection or inserts at the caret. The field gets literal Unicode text, with one space between successive commits. A prefix contributes only its committed words. Use the HTTP `partial` flag if the app needs to display the extent. Whitespace within a commit becomes spaces. The bridge sends no keyboard shortcuts, Enter, Tab or clipboard paste. It does not submit the field. Use a field whose application behavior you trust.

During one run, the bridge inserts at most once per session and utterance number. For a decision without that pair it can use the linked hypothesis SHA-256 and stream ID, if present. It skips decisions with neither identity and never retries an uncertain delivery. The selected app can limit, change or store the text. Check the field before using the result.

This option supports standard Unicode Windows Edit and Rich Edit 2.0/4.1 fields. Password and read-only fields are excluded. A browser page or a custom-drawn editor may have no supported field. Compatibility with Cboard, OptiKey and Dasher has not been verified. The bridge addresses the selected field directly with the Windows [EM_REPLACESEL message](https://learn.microsoft.com/en-us/windows/win32/controls/em-replacesel).

## Set up Asterics Grid

Do these steps once, in the grid editor of Asterics Grid (version of November 2026). The names of the fields can change in other versions.

1. Start the bridge (see above).
2. Open [grid.asterics.eu](https://grid.asterics.eu/). For local use, choose **Use Asterics AAC without registration**. Edit a grid and choose **more → New → New live element**.
3. On the **Live data** tab, set **Display mode** to **Action result** and **Action type** to **HTTP action**.
4. Set the HTTP request: URL `http://127.0.0.1:8790/text`, method `GET`, **HTTP Accept Header** `application/json`. Do **not** turn on **Use CORS proxy**: the proxy is on the internet, so your text would leave your computer.
5. Set **Extract mode** to **Extract from JSON** and **Selector** to `shown`. (Use `text` if you do not want the " …" mark of a partial sentence in your message bar.)
6. Set **Update interval** to `1` (seconds).
7. Optional: give the element the label `{0}` (the value only), and add the action **Speak label**.
8. Click **OK**, then **Editing off** to return to the board. Allow the page to access loopback devices if the browser asks. The live element updates when the bridge has committed text.

![Asterics AAC board with a fixed Replay tile and a blue live tile reading “more water …”.](img/aac-bridge-grid.png)

In this synthetic replay, the live tile displayed the full commit **how are you**, then the prefix **more water …**. Both matched the bridge’s `shown` field. The ellipsis marks a partial commit.

When the user selects the element, Asterics Grid adds the shown text to its message bar. The user decides what to say; the bridge never speaks or sends a message by itself.

To read recent commits, add a second live element with the same settings. Set its URL to `http://127.0.0.1:8790/history` and its JSON selector to `shown`. It displays up to five segments, oldest first. A bullet separates commits, and each prefix keeps its partial marker. For example, two commits can appear as **I need … • Yes please**. Selecting this element adds the whole displayed history to the message bar. Select the `/text` element to add just the newest commit.

**Browsers and local addresses.** Asterics Grid runs on an `https://` page and reads `http://127.0.0.1`. Current Chrome, Edge and Firefox allow this, because `127.0.0.1` is this computer. Newer browser versions can ask you to allow access to the local network: allow it for the Asterics Grid page. If your browser blocks the request, use the plain-HTTP copy `http://grid.asterics-foundation.org/` (the bridge allows it by default), or run Asterics Grid on your own computer and start the bridge with `--allow-origin http://localhost:PORT`.

## Save a correction on this computer

You can edit or clear Grid’s message bar as you compose a message. The live element above only reads the bridge with `GET`. Deleting a word in Grid changes the message bar. It sends Fidetype no decision ID, correction or deletion. Grid also supports configurable HTTP actions, but the bridge has no endpoint that accepts edits. [Grid’s guide to element actions](https://www.asterics.eu/manuals/asterics-grid/08_actions.html#collect-element-action)

To tell Fidetype what you meant, open its typing page alongside Grid. Use the same decision log that the bridge follows. Choose a private local folder outside cloud sync for the feedback file, which contains the displayed text and your edits. Saving feedback is opt-in.

```sh
fidetype ui --decisions run.decisions.jsonl --follow --save-feedback my.feedback.jsonl
```

On the typing page, find the original commit, even if you added several commits to Grid at once. Choose **Correct** (or **Finish the sentence** for a prefix), enter the words you meant and select **Save**. To reject the commit without supplying replacement words, choose **Delete**. Its intended text then stays unknown. If you leave the decision alone, its correctness stays unknown too. These actions record feedback for that decision on your computer. Edit the message in Grid separately if you want to change what it says. [Typing page feedback and offline use](typing-ui.md#feedback-file)

## The interface for other apps

The read-only JSON interface uses HTTP on loopback by default. Remote readers use HTTPS and authenticate each request.

| Request | Answer |
|---|---|
| `GET /text` | The newest committed text |
| `GET /history` | `shown` contains up to the five most recent committed segments. It is empty before the first commit. `seq` is the newest commit number. |
| `GET /segments?after=N&wait=S` | Every kept text with `seq > N` (the last 1000). Waits up to S seconds (max 20) for a new one. `missed` counts texts that are no longer kept |
| `GET /healthz` | Status and counters. No text |

Fields of a text (schema `fidetype.aac-bridge/0.1`):

| Field | Meaning |
|---|---|
| `seq` | 1, 2, 3, ... one number per committed text. In `/text`: the number of texts so far (0 = none yet) |
| `text` | The committed words |
| `partial` | `true`: a prefix commit. The sentence is not finished, and the rest was not sure. Show this to the user |
| `shown` | `text`, plus " …" if `partial` |
| `n_words` | The number of committed words |
| `n_words_top1` | Partial texts only: the number of words in the guard's best guess for the whole sentence |
| `hypothesis_id` | The id of the decoder hypothesis, if the decision has one |

An app that reads `/segments` must show a partial text as not finished. It must not join it with the next text as if the two were one sentence.

## Limits

- The default loopback listener permits programs on the same computer to read committed text without a token. In remote mode, possession of the reader token grants access to all read endpoints.
- The `Host` check (against DNS rebinding) and the `Origin` check stop other web pages in your browser from reading the text. They do not stop another program on your computer.
- Asterics Grid polls at the chosen update interval (1 s or more). If more than five commits arrive between polls, the history element shows the last five.
- If the user selects the live element two times, the text goes into the message bar two times.
- The default bridge serves HTTP only. Windows text output requires a separate opt-in each time you run it.
- The Grid check used headless Edge 158, a temporary offline profile and the published Grid files from November 2026. Other browsers and device setups still need checks.
- A change in Asterics Grid can change the field names above.

## See also

- [Typing page](typing-ui.md): see, accept, correct or delete what the guard typed.
- [Live decode](live-decode.md): `fidetype live`, its decision log and `--publish`.
- [Collector](collector.md): the `websocket` and `jsonl` exporters.
- [Trust guarantee](trust-guarantee.md): what a commit and a prefix commit promise.
- Code: [`src/fidetype/aac_bridge/`](../src/fidetype/aac_bridge/), demo: [`examples/aac-bridge/demo.py`](../examples/aac-bridge/demo.py), tests: [`tests/test_aac_bridge.py`](../tests/test_aac_bridge.py).
