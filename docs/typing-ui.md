# Typing page: see what the guard typed, and fix it

A local web page for the person who types. It shows the text that the trust guard typed, marks partial sentences, keeps the decoder's guesses apart, and lets the user accept, correct or delete each part.

**Status:** Alpha ([status levels](glossary.md#status-levels)). First version. It is not tested with users yet.

`fidetype ui` starts a small server on your computer and opens the page in your browser. The page works offline. The Collector input uses the optional `fidetype[ws]` package extra.

![The typing page with the demo source: typed text, partial sentences and one refusal](img/typing-ui-demo.png)

*The screenshot shows the demo source: made-up sentences and made-up decoder output. It contains no participant data.*

## Run it

```sh
fidetype ui                                              # demo: made-up decoder output, real trust guard
fidetype ui --p300-demo                                  # offline replay derived from public calibration EEG
fidetype ui --decisions run.decisions.jsonl              # replay a decision log
fidetype ui --decisions run.decisions.jsonl --follow     # replay, then wait for new lines
fidetype ui --collector                                  # read the local Collector's decisions
fidetype ui --stream s.nts.jsonl --guard my.guard.json   # an NTS input stream through a saved guard
fidetype ui --live --source synthetic                    # the live decoder (every option after --live goes to fidetype live)
```

The bundled P300 replay shows a commit and an offer derived from real calibration EEG. Both cards hide the original text and scores. Each represents an action observed for all three contributors. The intervals are for display. The illustrative guard has no fitted EEG risk control. The data notice credits bigP3BCI v1.0.0 (Mainsah et al., PhysioNet, CC BY 4.0) and describes the derivation. The installed package contains the log and notice, so replay needs no recording, model or download. [Data notice](../src/fidetype/typing_ui/p300_demo_data/NOTICE.md) · [Reproduction example](../examples/make_p300_typing_demo.py)

The page opens at `http://127.0.0.1:8780/` (another free port if 8780 is taken). Stop it with Ctrl+C.

| Option | What it does |
|---|---|
| (no source option) | **Demo.** Made-up sentences and made-up decoder output, no signal. The trust guard is real: the page calibrates a prefix guard on made-up data when it starts (about 5 s). You see all four kinds of decision |
| `--decisions FILE` | Replay a decision log: JSON Lines of `trust_decision` events, for example from `fidetype live --decisions-out` or the [Collector](collector.md). `--follow` waits for new lines, so another program can write the log while the page shows it |
| `--stream FILE --guard GUARD` | Replay an NTS input stream (`.jsonl` or `.npz`) through a saved trust guard. The rules are those of the Collector's `guard` processor. The decoder's hypotheses show as guesses until the guard decides |
| `--collector [PORT]` | Subscribe to `ws://127.0.0.1:8765/decisions`. Give the Collector port if it uses a different one |
| `--live ...` | Run [`fidetype live`](live-decode.md) inside the page: synthetic signal, LSL, BrainFlow / OpenBCI or a recording file, with its model and guard |
| `--speed S` | Replay speed: 1 = normal, 2 = twice as fast, 0 = as fast as possible |
| `--host`, `--port` | Address and port. The default address `127.0.0.1` lets only this computer open the page |
| `--allow-host NAME` | One more host name that a browser may use to open the page (repeat for more). See [limits](#limits) |
| `--no-browser` | Do not open the browser; open the printed address yourself |
| `--save-feedback FILE` | Save each decision and your action on it to a file on this computer, **with the text**. Off by default. See [Feedback file](#feedback-file) |
| `--check-rate P` | Now and then, ask you to copy-type a sentence (a check item), with probability `P` after each decision. Off by default (0). `--check-sentences FILE` gives your own sentences (one per line), `--check-seed N` fixes the random choice. Only with a live signal source (`--live --source lsl` or `brainflow`): the demo, a replay (`--decisions`, `--stream`) and a recording cannot react to the sentence, so the page refuses them (exit code 2). `--check-test-override` allows them for tests, but then the audit cannot use the items. See [Check items](#check-items-and-the-accept-audit) |

### Start with a user profile

Select a saved trust profile when starting the page from your own OS login.
The profile filename appears on the page. For example:

```console
fidetype ui --profile blue.json
fidetype ui --profile blue.json --decisions replay.jsonl --save-feedback actions.jsonl
fidetype ui --profile blue.json --stream input.jsonl
```

Use a JSON file saved by `fidetype.trust.personal.UserProfile.save`. A new
profile for the synthetic demo can be made with
`UserProfile.new("blue").save("blue.json")`. Stream and live decoding use the
selected profile's saved guard. The demo uses its synthetic guard. A collector
or a decision log already supplies decisions, so choose the feed for the
intended person.

On first start, the command creates a data folder under the current OS account's
local application data on Windows, or its home directory on Unix. The terminal
shows the folder. Put replay files in its `streams` subfolder. Use plain filenames
for streams, live recordings and feedback. Feedback is saved in `feedback` only
when requested. Profiles with different user hashes have separate folders.
Calibration revisions with the same user hash use the same folder.

The browser opens a private local launcher file. With `--no-browser`, open the
file shown in the terminal. Its link admits one session and expires when the
server stops. Keep the launcher, browser link, profile JSON and account files
private. Each running page has its own text, decisions and actions. To change
person, start the command with their profile. People sharing an OS login can
open that account's profiles. Use separate OS logins for access control.

### Connect a Collector

Install the WebSocket extra with `python -m pip install "fidetype[ws]"`. In the Collector configuration, add a WebSocket exporter and include its name in the decision pipeline's `exporters` list. This TOML section selects the default loopback port for a standalone exporter.

```toml
[exporters.typing]
type = "websocket"
```

Start the Collector with `fidetype collector --config your-config.toml`. In a second terminal, run `fidetype ui --collector`. An exporter that shares a WebSocket receiver uses that receiver's port. For the example configuration's optional standalone exporter on port 8766, run `fidetype ui --collector 8766`. For a short replay, set the standalone exporter's `linger_s` long enough for the page to connect. [Collector configuration](../examples/collector/collector.toml)

This input supports plain WebSocket on IPv4 loopback (`127.0.0.1`) with no bearer credential. For a Collector that requires TLS or a bearer token, keep those protections enabled. A local decision log from that Collector can be opened with `fidetype ui --decisions FILE --follow`.

The page first reads decisions still in the exporter's history, then follows new decisions. After a dropped connection it asks for the next sequence number. A preview shows guesses. A final prefix commit types only the committed words. If the Collector redacts the text before export, the page can show the decision but has no words to type.

To keep your corrections locally, run `fidetype ui --collector --save-feedback my.feedback.jsonl`. Feedback is off by default. The file contains your actions and the decisions they refer to. To join those labels to decoder scores later, also keep the matching input stream at the Collector. [Feedback file](#feedback-file)

## What the page shows

| On the page | Decision | In your text |
|---|---|---|
| **Typed** (green, ✓) | final `COMMIT` of the whole sentence (full commit) | yes, at once |
| **Partial** (amber, dashed line, "…") | final `COMMIT` of the first words only (prefix commit) | the first words, yes; the rest, no |
| **Not sure: choose one** (blue, ?) | final `OFFER`, `OFFER_WORDS` or `ASK` with choices | nothing, until you pick a choice |
| **Not sure: nothing typed** (grey, ∅) | final `ABSTAIN` (the guard refused) | nothing |
| **Decoder guesses (not typed)** | the running best guess in `--live`, preview decisions and decoder hypotheses | never |

The page never uses colour alone: each kind also has a word, a symbol and a border style.

With `--live`, the guess can change as key frames arrive. The guard decides what to type when the segment ends. The live guess clears then, or when the signal is interrupted. It stays out of saved feedback and the **Speak committed words** action. Screen readers get at most one guess update every two seconds.

**Decoder score (top choice)** shows the decision's `p_top1` value, including zero. If the decoder omits the score, the card shows “unavailable”. The guard's decision tells you whether any words were committed.

**A partial sentence.** A prefix guard ([trust guarantee, section 10b](trust-guarantee.md#10b-optional-certified-word-prefix-commits)) can commit the first words of a sentence when the whole sentence is not sure. These words carry the same guarantee as a full commit. But the sentence is not finished, and the guard did not type the rest. The page marks the part with a dashed line and "…", and the decision says, for example, "Partial: first 3 of 4 words. The rest was not sure". The page shows only the first `n_words_committed` words of `shown[0]`, never more, also when the event says `complete: true`. A count of 0 types nothing. A count that is not valid types nothing (see [Invalid word count](#full-and-prefix-commits-in-your-own-code)). The AAC bridge and `@fidetype/react` use the same rule.

**Why?** Each decision has a "Why?" button. It shows the guard's reason, for example `commit 3 of 4 words: learned prefix score 0.97 >= threshold 0.89`.

## What the user can do

| Action | Applies to | Result |
|---|---|---|
| **Accept as it is** | a partial sentence | the sentence ends after the typed words; the part is no longer partial |
| **Mark as right** | a typed sentence | the text does not change; with a [feedback file](#feedback-file), the sentence gets a "right" label |
| **1, 2, 3 …** (a choice) | choices | the chosen text is typed |
| **Correct** / **Finish the sentence** / **Type it myself** | every decision | your text replaces the part |
| **Speak committed words** | a full or partial commit whose words are still present | read those committed words aloud once with an offline voice |
| **Delete** / **Dismiss** | every decision | the part types nothing |
| **Undo** | an accepted, marked, corrected or deleted part | back to the guard's decision |
| **Pause** | replays and the demo | the replay waits (a live signal cannot wait, so live mode has no pause) |
| **Copy the text**, **Clear the page** | the whole text | copy to the clipboard; remove all parts |

The page keeps a log of the actions (part, action, time; no text) at `/api/log`. The text itself is at `/api/text`. To keep your actions as labelled data, use a [feedback file](#feedback-file).

**Speech.** Select **Speak committed words** on the decision you want to hear. For a partial sentence, it reads only the committed prefix. The page speaks only on request and selects a voice the browser identifies as installed locally. If none is available, it shows a message. Speech availability depends on the browser and the voices installed on your device.

**Correction keyboard.** Open a correction and select **On-screen keyboard**. The letter and punctuation keys insert at the cursor or replace the selection. **Space** inserts a space. **Backspace** deletes the selection or the character before the cursor. You can also type directly in the text box. Use **Save** to apply your change or **Cancel** to discard it. The keys support normal clicks, Tab and Space, switch controls that send those keys, and the page's optional [pointer dwell](#select-a-button-by-pointing).

## Feedback file

Your corrections are labels: they tell which text the guard got wrong, and what you meant. A later recalibration step can use them. With `--save-feedback FILE`, the page writes each decision and each of your actions to `FILE`.

```sh
fidetype ui --save-feedback my.feedback.jsonl --live --source synthetic --out my.nts.jsonl
python -m fidetype.typing_ui.feedback export my.feedback.jsonl --out my.calibration.jsonl
python -m fidetype.typing_ui.feedback summary my.feedback.jsonl
python -m fidetype.typing_ui.feedback_join my.calibration.jsonl --stream my.nts.jsonl --out my.joined.jsonl
```

With `--live`, the `fidetype live` option `--out FILE` keeps the NTS input stream with the decoder's scored n-best lists, and the decision log goes to `--decisions-out FILE` (default with `--out S.jsonl`: `S.decisions.jsonl`, as with `fidetype live`; `--decisions-out none` turns it off). If you save feedback without `--out`, the page warns at startup. It still saves your actions, but the [join](#join-the-rows-to-the-decoder-output) needs the scores from that same run.

(Put `--save-feedback` before `--live`: every option after `--live` goes to `fidetype live`.)

To try the join with the built-in demo, run the first command below, correct a sentence in the page, then stop the page. The terminal prints the path of a new `.demo.nts.jsonl` file beside the feedback file. Use that path in the last command in place of `DEMO_STREAM`.

```sh
fidetype ui --save-feedback demo.feedback.jsonl
python -m fidetype.typing_ui.feedback export demo.feedback.jsonl --out demo.labels.jsonl
python -m fidetype.typing_ui.feedback_join demo.labels.jsonl --stream DEMO_STREAM --out demo.joined.jsonl
```

Each demo run has its own stream, even if you repeat the same seed and append to the same feedback file. Repeat `--stream` for each run you want to join. The stream contains the demo's generated guesses and scores. Your corrections stay in the feedback file. This example exercises the score join. The demo uses a prefix guard, while the offline candidate check below requires sentence-level probability thresholds.

### Privacy

- **The file holds your text**: the text that the guard showed and the text that you typed.
- **Off by default.** Without `--save-feedback`, the page writes no file.
- **Local only.** The file is on your computer. The page has no code that sends it, and the server has no address that reads it. There is no telemetry.
- The page says at the top if it saves: "Saving: your text and your actions go to the file ... on this computer" or "Not saving".
- **File access.** On Linux and macOS, a new file gets mode 0600. Appending to an old file that others can read produces a warning. On Windows, choose a folder that only your account can read. New files inherit its access rights. The page reminds you to check access yourself because it does not inspect Windows access control lists. The writer rejects a reparse point, including a symbolic link or junction, at the final feedback filename. The containing directory must be one you trust.
- **Cloud folders.** If the file is in a folder that a sync tool uploads (OneDrive, Dropbox, iCloud, ...), that tool uploads the file and your text.
- Delete the feedback file when you do not need it. For a recorded demo, you can also delete its `.demo.nts.jsonl` stream.
- In the default JSON Lines format, each record is one line added at the end. After an interrupted write, the reader skips the incomplete last line. If a write fails, the page shows the number of lost records and the last error.

#### Encrypt feedback or set an expiry

Choose a new local file ending in `.ftfeedback`. Set either option or both before `--live`. For encryption, install the optional `fidetype[sign]` extra. Create a Fernet key once in a private, unsynced folder. This example creates a new file and refuses to overwrite an existing key. On Windows, restrict access to the folder first.

```shell
python -c "import os; from cryptography.fernet import Fernet; f = os.fdopen(os.open('feedback.key', os.O_CREAT|os.O_EXCL|os.O_WRONLY, 0o600), 'wb'); f.write(Fernet.generate_key()); f.close()"
fidetype ui --save-feedback run.ftfeedback --feedback-key-file feedback.key --feedback-retain-days 7
python -m fidetype.typing_ui.feedback summary run.ftfeedback --key-file feedback.key
python -m fidetype.typing_ui.feedback export run.ftfeedback --key-file feedback.key --out labels.jsonl
```

Each record, including shown text and corrections, is encrypted and authenticated before SQLite writes it. File size, record times and the retention period remain visible. Keep the key separate and safe. Anyone with both files can read the records. Losing the key prevents recovery. For later reads or appends to the encrypted file, you can set `FIDETYPE_FEEDBACK_KEY_FILE` to the key's path. Give live streams, decision logs and plaintext exports their own filenames. Existing JSON Lines files keep their original format and permissions.

The store remembers the retention period. Opening it for reading or writing, and each append, deletes decisions older than that many 24-hour periods along with all their revisions. A later correction cannot extend the decision's lifetime. An idle, closed file keeps its records until the next open. Readers therefore need write access. To change the period, supply a new positive number of days on the next run. Retention alone stores plaintext. Exports, backups, demo streams and live decoder logs have their own lifetimes and may contain plaintext.

### What a record holds

Each decision gets one record when it arrives and one more for each of your actions. The newest record supplies its label. In JSON Lines files, earlier lines stay in the file.

| Key | Meaning |
|---|---|
| `schema` | `fidetype.typing-feedback/0.1` |
| `page_session`, `entry`, `rev` | One random id per page run, the part number on the page, and the line number of this part (0 = as the guard decided) |
| `t` | Time of this line (Unix seconds) |
| `decision` | `kind` (`full`, `prefix`, `offer`, `abstain`), `action` (`COMMIT`, `OFFER`, ...), `session`, `seq`, `utterance`, `t`, `config_id`, `p_top1`, word counts of a prefix commit, `input` (the decision's input reference), `text_hidden` |
| `shown` | `committed` (the committed text), `choices` (offer choices), `guesses` (the decoder's guesses just before the decision) |
| `action` | `none`, `accepted`, `corrected`, `deleted`, `undone`, `chose_offer` (with `choice`), `typed_myself` |
| `final_text` | The text that this part adds to your text now |
| `label` | `truth`, `wrong`, `answer`, `source`, `channel`, `reliability` (next table) |
| `check` | Only for a [check item](#check-items-and-the-accept-audit): `id`, `prompt`, `truth` (the prompt), `source` (`prompted-truth`), `truth_wrong` (1 = the commit differs from the prompt), `link` (`sure` or `uncertain`, see [Check items](#check-items-and-the-accept-audit)), `lead_s`. `label` stays your own answer |

### How an action becomes a label

| Your action | On | True text | Wrong commit? | Reliability |
|---|---|---|---|---|
| Mark as right / Accept as it is | a full or prefix commit | the committed text | no | low: you can miss an error |
| Choose 1, 2, 3 … | choices | the chosen text | (no commit) | medium: you may pick a near match |
| Correct / Finish the sentence | a full or prefix commit | your text | yes if the commit differs from your text | high |
| Type it myself | choices, or nothing typed | your text | (no commit) | high |
| Delete | a full or prefix commit | unknown | yes | high (for "wrong" only) |
| Dismiss | choices, or nothing typed | unknown | (no commit) | none |
| Undo | anything | the label is removed | unknown | none |
| No action | a commit | unknown | unknown | none |

- For a **full commit**, the whole sentence must match. Changing `i need water` to either `I need water` or `i need water.` sets `wrong` to 1. Changing only the spacing leaves it at 0. The comparison trims whitespace and treats each run of whitespace as one space.
- For a **prefix commit**, the same rule applies only to the words already typed by the guard. If it typed `i need`, finishing with `i need water.` leaves `wrong` at 0. Changing the prefix to `I need` or `i need,` sets it to 1.
- We keep this exact match so saved feedback and the trust guard use the same definition of a wrong commit. The flag measures whether the text matched, regardless of how small the edit was. Both the calibration and audit exports keep the flag as `feedback_wrong`.
- `source` is `user-feedback`, and `answer` is `accept`, `correction` or `delete`. These are the names of the [label sources](trust-guarantee.md#10e-optional-the-bound-under-two-label-sources) tools (`fidetype.trust.label_sources`). A correction is near prompted truth: you typed the true text. An accept is weaker, because users miss errors. To bound how many errors users miss, check a part of the data against prompted truth (the audit-corrected bound of `label_sources`). The page does this with [check items](#check-items-and-the-accept-audit).

### Export to a calibration set

`python -m fidetype.typing_ui.feedback export` writes one JSON line per decision with a true text. By default it uses labels of `medium` or `high` reliability only:

| Key | Meaning |
|---|---|
| `decoder_output` | The n-best list that the page saw: the committed text, the choices and the guesses (texts only) |
| `text` | The true text, or `null` (only with `--include-unknown`) |
| `label_source`, `answer`, `channel`, `reliability` | From the label |
| `committed`, `feedback_wrong`, `truth_wrong` | 0/1/`null` labels in the input form of `python -m fidetype.trust.label_sources compare` (`truth_wrong` is `null` except for check items: no prompted truth) |
| `check_item`, `prompt`, `check_link` | The check item id, its sentence and its link (`sure` or `uncertain`), or `null`. A check-item row has the prompt as its `text`, `label_source` `prompted-truth` and reliability `high` |
| `committed_text`, `choices`, `kind`, `text_hidden` | What the page showed for the decision (the join checks these texts) |
| `ref` | `session`, `seq`, `utterance`, `t`, `config_id`, `input` of the decision (the join keys) |
| `export` | The export options that made the row |

Options:

- `--min-reliability high|medium|low` drops weaker labels. The default is `medium`, so accepts are left out. The calibration export refuses `low` (exit code 2) even when the [accept audit](#check-items-and-the-accept-audit) is informative. To inspect accepts, use `--audit`.
- `--check-items include|exclude|only` keeps (default), drops, or keeps only the check items.
- `--include-unknown` keeps decisions without a true text.
- `--audit` keeps every decision with every label. A commit that got no action stays in, with an unknown label. Use it to audit the data, and for the wrong-commit bound.
- `--silent-as-accept` reads a full sentence that you left alone as accepted (low reliability, so only with `--audit`). A partial sentence that you left alone stays unknown: you did not say that the sentence ends there.

**Choosing an offer.** The default export keeps your choice at `medium` reliability because you actively selected a candidate. The decoder limits the choices you see. If your intended text is missing or you overlook a difference, you may pick a near match. Calibration then treats the decoder's error as the intended text. Use **Type it myself** if none of the choices is exact.

To exclude chosen offers from calibration, use `--min-reliability high` or `export_calibration(path, min_reliability="high")`. This keeps corrections, text you typed yourself and prompted truth from check items.

**Warning: selection bias.** You act mostly on wrong decisions. A right sentence often gets no action. The default export drops decisions without a label and excludes accepted commits, even those you mark as right. Neither cutoff gives a random sample. The exported error rate is not the guard's error rate. To estimate it, check a random sample of decisions against prompted truth.

From Python:

```python
from fidetype.trust import calibrate
from fidetype.trust.label_sources import wrong_commit_bound
from fidetype.typing_ui.feedback import export_calibration, calibrate_args, feedback_labels

from fidetype.typing_ui.feedback_join import make_lookup, stream_source

rows = export_calibration("my.feedback.jsonl")                  # medium and high labels (the default)
lookup = make_lookup(stream_source("my.nts.jsonl"))             # the join: see below
inputs, texts = calibrate_args(rows, lookup=lookup)             # scored n-best lists and true texts
print(lookup.report()["join_rate"], lookup.report()["refused_by_reason"])
# null_inputs: your decoder's n-best output on null input (time-shuffled or no-signal recordings, about 100)
guard = calibrate(inputs, texts, input_kind="nbest", null_inputs=my_null_outputs)
committed, wrong = feedback_labels("my.feedback.jsonl")         # every decision, from the file itself
print(wrong_commit_bound(wrong, source="user-feedback"))
```

You supply the stream file and `my_null_outputs` (for example `stream_nbests("null.nts.jsonl")` of `fidetype.typing_ui.feedback_join`, from a `fidetype live --null` run or a no-signal recording). `calibrate()` needs at least 20 labelled utterances. Give `feedback_labels` the file, not default export rows. A default export leaves out deletes and commits without a label, so its bound is too optimistic. `feedback_labels` refuses such rows.

### Check items and the accept audit

Users miss errors. When you accept a sentence, the label says only that you did not see an error. So accepts never go to a guard calibration. Check items measure how many errors you miss. The accept audit is a measurement only: a passed audit does not add accepts to a calibration.

**What the page does.** With `--check-rate P` (for example `0.05`), the page now and then shows a box "Check sentence" with a short sentence. You type that sentence with your device. The first decision whose signal segment starts after the box appeared gets the check item. Its true text is the sentence, so it has a label from known truth (label source `prompted-truth`), as in a standard BCI calibration session. Then you accept, correct or delete the result as usual. The page does not show the sentence next to the result, because in daily use you also only remember what you meant. If you did not type the sentence, press **Skip this sentence**. Check items are off by default. Without `--save-feedback`, they are not kept.

Check items need a person who reacts to the box. So the page allows them only with a live signal source (`--live --source lsl` or `--live --source brainflow`). The demo, a replay (`--decisions`, `--stream`) and a recording (`--live --source file`, or `synthetic`) cannot react, and `fidetype ui` refuses them (exit code 2). In Python, `TypingServer` raises `ValueError`. `--check-test-override` (Python: `check_test_override=True`) allows them for tests. Then every link is `uncertain`, so the audit cannot use the items. An LSL outlet can replay a recording with current timestamps. The page therefore marks every LSL check link `uncertain`, even if the decision follows the prompt on time. The audit counts each such check commit as a possible missed error.

```sh
fidetype ui --save-feedback my.feedback.jsonl --check-rate 0.05 --live --source lsl --stream-name MyEMG --model my.model.json --guard my.guard.json --out s.jsonl
python -m fidetype.typing_ui.accept_audit my.feedback.jsonl                       # the audit report
```

**Link rule.** A check item must go to the decision that answers it, not to a sentence that you started before the box appeared. Each live decision has the start and end time of its signal segment (`input.t_start`, `input.t_end`, on the source clock). The page maps the source clock to its own clock with the smallest delay between a segment end and the arrival of its decision. This mapping can only put a segment start too late, never too early.

For local acquisition in Python, use the same monotonic clock for the session and the actual start and end of the input segment. For example, configure `TypingSession(clock=time.monotonic)` and pass `input_clock=time.monotonic` to `add_decision` for segments stamped with that clock. The page compares the acquisition start directly with the full-precision prompt time. This option requires timestamps taken at acquisition. Buffered arrival times, reconstructed timestamps and replay files cannot establish that timing. With ordinary arrival-based mapping, a link must clear both the original rounded cutoff and the full-precision cutoff to count as sure. LSL check links remain uncertain.

| Mapped segment start | Result |
|---|---|
| before the box appeared | The decision is free use. The check item waits for the next decision |
| at least `min_lead_s` (default 0.5 s) after the box appeared | link `sure` |
| less than `min_lead_s` after the box appeared, or no segment times, or `--check-test-override` | link `uncertain` |

An abstention or an offer with a `sure` link also uses up the check item, because it is the answer of the decoder to the sentence. **Clear** and **Pause** drop a waiting check item, because you can type something else in that time.

**Inspect saved check timing.** This demo assumes an existing, complete typing feedback JSONL file with generated entries. With Fidetype installed, run the [timing tool](../tools/typing/check_timing.py) from the root of a source checkout. Use only a trusted local file. Keep it private because it can contain typed text. The tool prints only aggregates and cannot read managed feedback stores.

```sh
python -I -B tools/typing/check_timing.py demo.feedback.jsonl
```

The report counts each `(page_session, entry)` once across revisions. It counts decisions, attached checks, `sure` and `uncertain` links, and checks with missing leads (`missing_lead`). For `lead_ms`, it pools signed leads from both link states and skips nulls. It reports the minimum, maximum and nearest-rank p50 and p95 (rank `ceil(p × n)` from 1, with `p` equal to 0.50 or 0.95). All four values are `null` if no leads remain.

The page saves segment start minus prompt time rounded to 0.1 ms. A recorded lead can still have an `uncertain` link. The tool preserves that link even if rounding puts the lead at the cutoff. This demo cannot measure actual screen delay or clock offsets and gives no evidence for changing the 0.5 s margin.

**What the audit computes** (`fidetype.typing_ui.accept_audit`):

| Value | Meaning |
|---|---|
| miss rate `m` | wrong commits that you accepted / all wrong commits, on the check items that are used (see below) |
| `miss.upper` | exact one-sided Clopper-Pearson upper bound of `m` at confidence 1 − δ/2 |
| `bound.upper` | `min(1, U / (1 − m_upper))`, where `U` is the bound from your feedback alone at confidence 1 − δ/2. The combined confidence of 1 − δ (default δ = 0.1) assumes the checks represent daily use. |
| `check_links` | Fraction of attached check items with an uncertain link (`uncertain_share`) and the fraction among committed check items (`uncertain_committed_share`). The report includes both numerators and denominators. An empty denominator gives `null`. Historical reports recomputed from feedback use the recorded links. |
| `bound.vacuous` | true if the bound is 1: the audit says nothing yet |
| `has_audit_data` | true if at least one check item with a `sure` link has your answer (accept, correct, delete) |
| `informative`, `problem` | true if the audit says enough (the rule below); else `problem` says why |

**How often does an explicit feedback label agree with the prompt?** The same audit command reports `label_agreement` from the exporter's audit-mode rows. For each full or prefix commit with a sure prompt link, it compares the latest explicit answer’s right/wrong label (`feedback_wrong`) with the prompt’s verdict on the committed words (`truth_wrong`). The fraction is `agreed / compared`. It is `null` when there are no comparable pairs. The `unknown` count covers all remaining prompted commits, including uncertain links, hidden text and missing or undone answers. Silence stays unknown for agreement even with `--silent-as-accept`. Offers, abstentions and ordinary unprompted decisions are outside this measure.

In a [generated typing-session example](../tests/test_feedback_label_quality.py), **3 of 5 comparable labels agreed (60%)**. Marking a right sentence as right, correcting a wrong sentence and completing a correct prefix all agreed. Accepting a wrong sentence and deleting a right one disagreed. There were 8 prompted commits in total. Three had unknown agreement because one had no answer, one had an uncertain link and one hid the text. This measures agreement on answered check items in that example. Daily-use label accuracy can differ.

The inputs are the exact inputs of `audit_corrected_bound` in [`fidetype.trust.label_sources`](trust-guarantee.md#10e-optional-the-bound-under-two-label-sources). Which check items are used:

- Only check items with a commit. An abstention or an offer has nothing to miss.
- A commit with an `uncertain` link, or with a hidden text (no `truth_wrong`), counts as a **wrong commit that you missed**. **Why not drop it:** a wrong link is not random. If the result of a sentence that you started earlier gets the check item, you correct it, and the audit sees a "caught error". That pushes `m` down. One more miss and one more trial can never lower the Clopper-Pearson bound, so this rule keeps the bound at least as high as the bound on the `sure` items alone. The cost: many such items make the bound wide.
- Without `--silent-as-accept`, a commit that you left alone counts as wrong in the bound `U`, and check items without your answer are dropped. The share of accepts among answered wrong commits is at least the share among all wrong commits, so the bound stays valid.
- With `--silent-as-accept`, a full commit that you left alone counts as an accept, so every committed check item is used. A partial commit that you left alone keeps no label, and a missing label on a wrong commit counts as a miss.

**Informative rule.** An audit is informative if all of these are true:

1. at least one answered check item with a `sure` link (`has_audit_data`);
2. at least `min_wrong` answered wrong commits on `sure` check items (default 5; `--min-wrong N`);
3. `bound.upper` < 1.

**Why the bound is descriptive only (2026-12-15).** When you copy a prompt, you can compare the output with the sentence on screen. In free typing you may miss more errors. Even an `informative` audit can then understate the error rate in daily use. To assess this copy effect, we need to compare missed errors on prompted and freely typed sentences for the same people in the same sessions.

An accept repeats the guard's own text as the intended text. An aggregate bound cannot tell which accepted sentences were wrong. Giving those labels less weight or limiting their number would still let the guard learn from its own errors. Under the decision of 2026-12-03, the audit therefore reports the bound without using it to admit, weight or cap accepts. Explicit and silent accepts stay out of normal guard calibration. A check item can still supply the prompt as the intended text, independently of your answer.

The page and command line have no audit override. By default, `export_calibration` refuses `min_reliability="low"` for calibration. `calibrate_args` and the feedback join reject low-reliability labels with text even if a row carries an audit summary.

Python reserves `unaudited_accepts=True` for tests and research. Only the Boolean `True` enables this override. Values such as `1`, `"true"` and `"false"` cannot enable it. The feedback join command refuses rows marked with that switch.

**Use unmodified feedback and exports.** Before filtering, the exporter checks the action, label source, answer and channel. Raising the reliability of an identifiable explicit or silent accept still leaves it at `low`. The calibration helper and feedback join check exported rows again. A check item can supply its recorded prompt as ground truth even when you accepted the displayed text. Selecting an offer remains a separate action at `medium` reliability.

These consistency checks cannot authenticate a file or detect every coordinated edit. The [offline candidate check](#check-a-candidate-guard-offline) also checks that the feedback label agrees with the recorded page action.

**Test on synthetic data.** A simulated user accepts a wrong commit with a known probability `m`. Each decision has segment times, so the link rule runs as with a live source. In 400 runs per setting, when check items behave like daily use, the upper bound of `m` covered the true `m` in 95.0 % to 100 % of runs (target 95 %), and the audit-corrected bound covered the true wrong-commit rate in 99.5 % to 100 % of runs (target 90 %). When 30 % of the check prompts appeared in the middle of a sentence, the earlier rule (the next decision gets the check item) made the upper bound of `m` cover in 0 % to 0.5 % of runs. The link rule above covered in 100 %, but the uncertain items made the bound wide (vacuous in 12 % to 88 % of runs). Results, also for the settings below: `experiments/2026-12-01-accept-audit/`.

**Limits. Read these before you trust the bound.**

- **Check items are not daily use.** People type differently when they copy a sentence. They also know the exact sentence, so they can find errors more easily. Then the miss rate on check items is lower than the miss rate in daily use, and the bound is too low. The bound is valid only if the check items are like a random part of your daily decisions. In the synthetic test, a user who missed half as many errors on check items (0.15 against 0.30) made the upper bound of the daily `m` fail in about 4 of 10 runs (coverage 0.60 to 0.62, target 0.95). The wrong-commit bound still covered in all those runs, but only because the feedback bound `U` had slack there: false deletes of right commits (5 % of right commits), and, without `--silent-as-accept`, commits left alone that count as wrong. In the tight setting (no false deletes, `--silent-as-accept`, 3 000 decisions), the same copy effect made the wrong-commit bound cover in only 55 % of runs (target 90 %). See the table in `experiments/2026-12-01-accept-audit/results.md`. Every audit report repeats this warning.
- **Many check items are needed.** The bound uses only check items with a wrong commit. With few of them, the bound is wide or 1, and the audit is not informative.
- **Timing.** The link rule needs segment times. It cannot see what you do between the box and the start of the segment. Skip the check item if you did not type the sentence.
- Check items take your time. A small rate (a few per hundred decisions) is usually enough over many days.

### Join the rows to the decoder output

A decision event does not carry the decoder's scores. So `decoder_output` in a row is a list of texts without scores. `calibrate()` can read it, but a guard calibrated on it is not useful: every text gets the same score. For a real recalibration, join each row to the decoder output that the decision came from. `fidetype.typing_ui.feedback_join` does this through the row's `ref` (`session`, `seq`, `utterance`, `input`).

Sources:

| Source | Builder | Gives |
|---|---|---|
| NTS input stream (`fidetype live --out`, the collector, `fidetype ui --live ... --out`) | `stream_source(path, ...)` | a scored n-best list (hypothesis records), or a `(T, V)` matrix (the frames of a segment) |
| Decision log (`--decisions-out`) | `decision_log_source(path, ...)` | a scored n-best list, only if each decision carries one under the key `nbest` |
| Stored n-best file (`fidetype.nbest-store/0.1`, one line per utterance, written with `store_record()`) | `nbest_store_source(path, ...)` | a scored n-best list |

Join keys, strongest first:

1. **Hash.** `input.hypothesis_sha256` (or `input.sha256`) equals the SHA-256 of the canonical JSON of the hypothesis record (sorted keys, compact separators, `ensure_ascii` false; not the raw line bytes). The join computes this hash from a record that it reads: a hypothesis record of a stream, the `hypothesis` of a stored n-best line, or a `hypothesis` that a decision carries. `hypothesis_id` and `stream_id`, if present, must agree too.
2. **Frames.** `input.frame_range` and `input.t_range`: the segment with the same number of frames and the same first and last frame times. Strong only with `input.stream_id`.
3. **Decision.** A decision of a decision log with the same `session`, `seq`, `utterance` and the same `input` as the row, when the decision carries no hypothesis record to hash. The join does not check the hash in `input`, so this key is weak.
4. **Recording and hypothesis IDs.** Each new recorded live run and feedback-enabled typing demo gets a fresh stream ID consisting of `fidetype-run-v1-` and 32 random hexadecimal digits. The stream header carries this ID in `meta["stream.id"]`. The decision and exported feedback carry it in `input.stream_id`, with `stream_id_kind` set to `recording`. When the hypothesis ID also matches, the join reports the strong key `recording+hypothesis`. Two runs can use the same display name and restart their hypothesis numbering.
5. **Older IDs.** An unmarked stream ID with a hypothesis ID still requires a shown-text check. The same rule applies to the session, sequence and utterance numbers of a stored n-best row without a hypothesis record.

The join is strict. A row is left out, and counted in the report by reason, if:

- it has no true text (`no_label`), or its `ref` gives no usable key (`no_ref`, `weak_key`, `unsupported_input`);
- it matches no decoder output (`no_match`), or more than one over all sources (`ambiguous`). The join never guesses. Give each output once: a stream and a stored n-best file with the same hypotheses make every row ambiguous;
- the texts that the page showed are not in the joined n-best list (`text_mismatch`): the committed text of a full sentence, the words of a partial sentence as the first words of an n-best text, and each choice of an offer;
- the page showed no text (an abstention, or a log without text) and the key is not strong (`no_text_check`). A `(T, V)` matrix also needs your `decode_fn` for the text check;
- the decoder output has no scores (`no_nbest`), or is of the other input kind (`kind_mismatch`; all inputs of one call have one kind, default `nbest`);
- the scored n-best list disagrees with the hypothesis record that its line carries (texts or scores), so the hash does not cover the scores (`record_mismatch`). This applies to a stored n-best line and to a decision that carries `hypothesis` and `nbest`.

The report gives the join rate (joined rows / rows with a true text), the counts by reason and by key, and the refused row ids. It holds no text. The command line writes the joined rows (the row, `decoder_input`, `input_kind` and `join`) and prints the report:

```sh
python -m fidetype.typing_ui.feedback_join my.calibration.jsonl --stream my.nts.jsonl --out my.joined.jsonl
```

Limits:

- The decision logs of `fidetype live` carry the texts (`shown`), not the scores. Use the stream file. Run `fidetype live` with `--out`: without it the decisions have no `stream_id`, and two runs with the same hypotheses (for example the same synthetic seed) make every row ambiguous.
- You can pass a collector JSON Lines file with several streams to `--stream`. Each stream must start with a header with a distinct `meta["stream.id"]` and end before the next header. Each feedback row needs the matching `ref.input.stream_id` and the usual hypothesis or frame reference.
- The collector writes input events without their receiver keys. The join skips a file if an input event falls outside a stream or a damaged record makes a boundary uncertain. A decision after a stream ends is allowed. In a multi-stream file, overlapping or incomplete streams and missing or repeated header IDs also prevent a join. Use `{session}` in the collector path to keep simultaneous streams in separate files.
- The join proves that the scores belong to the decision. It does not make the labels right, and it does not remove the selection bias above.

#### Older feedback with a missing hypothesis reference

Some early live decision logs and their feedback exports refer to the guard's internal hypothesis (for example, `u1`). If that ID names no hypothesis in the saved stream and the row has no hash of the saved hypothesis, those files cannot link the row to its original scores. With a stream ID, the stream join reports `no_match` for the missing hypothesis. Without a stream ID or hash, it reports `weak_key`. A decision log that saved only the text shown on the page cannot supply the missing scores.

**Compatibility decision (2026-12-08).** No best-effort join will be built for these broken references. Two hypotheses can show the same text with different scores, and sequence numbers can restart on each run. Choosing by text, time proximity or row order could assign another decision's scores to a correction. Leave these rows out of score-based recalibration. Older rows with a valid join key can still use the methods above.

#### Pair a typed correction with frame scores

From the repository root, run the [frame feedback example](../examples/join_frame_feedback.py) with Fidetype installed. It writes four generated CTC frames to a temporary stream. The example app shows `cat`, records a typed correction to `cap` and joins that correction to the original scores.

```sh
python examples/join_frame_feedback.py
```

For your app, pass the saved page feedback and its matching NTS JSON Lines stream to the Python join. Supply the decoder that produced the candidates on the page. Keep its vocabulary order, blank ID, beam settings and language model. In the example, `decode_frames` accepts a matrix of natural-log probabilities and returns a list of `(text, score)` pairs from the app's CTC beam search.

```python
from examples.join_frame_feedback import decode_frames  # replace with your app's decoder
from fidetype.typing_ui.feedback import export_calibration
from fidetype.typing_ui.feedback_join import join, stream_source

result = join(export_calibration("my.feedback.jsonl"), stream_source("my.frames.jsonl"),
              kind="logits", decode_fn=decode_frames)
print(result.report["joined"], result.report["refused_by_reason"])
for log_probs, intended_text in zip(result.inputs, result.texts):
    print(log_probs.shape)  # one (frames, vocabulary) matrix per matched label
```

The callback receives only the matched matrix. It must be able to decode every stream you pass with those settings. The join checks the text shown **before** the edit against the decoded candidates. A mismatch gives `text_mismatch` and leaves the row out. The typed correction can be absent from every candidate. In the example the joined pair is the original `(4, 28)` matrix and the label `cap`.

### Check a candidate guard offline

Save the page feedback and its original scored n-best stream for one complete, held-out typing session. Use a session that neither guard used for fitting or selection. Keep the guard that made the page decisions and a separately calibrated candidate for the same decoder. Supply a separate stream of that decoder's outputs on no-signal or time-shuffled input.

```sh
python -m fidetype.typing_ui.feedback_replay my.feedback.jsonl --stream my.nts.jsonl --null-stream null.nts.jsonl --champion current.guard.json --candidate candidate.guard.json
```

Both guards must use sentence-level probability thresholds, the same risk and confidence levels, and no additional offer gate. Replay matches each final hypothesis once by stream ID and hash, checks the shown text, and gives both guards the same scores. A missing or repeated match stops the check. Replay also stops if a final hypothesis record appears in both the check and null streams. The command reads the saved guards and evaluates the candidate in memory.

The update loop gets the latest action for each decision. Replay checks that each saved label agrees with the action that produced it. A typed correction supplies the intended text. Choosing an offer supplies a medium-reliability label. Deleting a full commit rejects that sentence and leaves the intended text unknown. Marking a commit as right, leaving it alone or undoing a correction also leaves the intended text unknown. A check prompt supplies independent truth only when its link is sure. With an uncertain link, replay uses the user's action alone. Unknown items stay in the check block.

The command prints aggregate JSON. `accepted` gives the update gate's decision after its risk, null-control and paired comparison checks. Read `block_commits` alongside it. An accepted calibration can commit zero times on this block. `known_text` counts items with intended text, and `rejection_only` counts items with only a rejected sentence. A completed check returns exit code 0 for either decision. An input error returns 2.

### NTS

NTS has no feedback event for the text profile. Its `intent_feedback` event is for the intent profile, and it must not carry free text. So the page writes its own record format, and it sends no NTS event. The nearest `intent_feedback` outcome of each action is in `fidetype.typing_ui.feedback.NTS_OUTCOME` (accept: `correct`, correct and delete: `wrong`, choose: `selected`, undo: `undone`). A text feedback event is a proposal for a later NTS version.

## Keyboard and screen readers

The page is for users of AAC (augmentative and alternative communication) too, so every control works without a mouse.

- **Tab** moves between controls. Every control is a normal button or text box, so switch access and screen readers find them.
- On a decision: **A** accept, **C** correct, **D** delete, **U** undo, **1** to **9** choose. Anywhere: **N** goes to the next decision that waits for you, **P** pauses or resumes. In a text box, **Enter** saves and **Esc** cancels.
- A screen reader hears each new decision in a polite live region, for example "Typed: yes please" or "Partial: first 2 of 3 words. The rest was not sure. Typed: more water". Errors use an alert region.
- Partial text has a hidden label for screen readers: "partial: the rest of this sentence is not typed".
- Buttons are at least 44 × 44 pixels. The page works at phone width (360 pixels) and in light and dark mode.

### Select a button by pointing

Turn on **Pointer dwell** at the top of the page. You can click it or use Tab and Space. Point at a button for one second to activate it once. An outline marks the pending selection. Move away before the second ends to cancel. Move off the button and back to select it again. If a new decision puts a different action under the pointer, move away and point at the intended action.

Turn **Pointer dwell** off with a click, with the keyboard, or by dwelling on the toggle. Each new page starts with dwell off. This mode uses the operating system's mouse pointer, including pointer movement from gaze software. The automated check uses a simulated pointer in a browser. Testing with an eye tracker and with users is still pending.

### Automated accessibility scan

CI scans the page with [axe-core](https://github.com/dequelabs/axe-core) (MPL-2.0) against the WCAG 2.2 level A and AA rules (axe tags `wcag2a`, `wcag2aa`, `wcag21aa`, `wcag22aa`). The scan runs in headless Chrome against the live page. It checks these states, in light and dark mode: an empty page; a page with one decision of each kind (typed, partial, choices, not sure); the correction form open, also with an error message; the page after accept and delete; and phone width (360 pixels). Any violation fails CI. No rule is turned off.

- The axe-core version is pinned in `tests/js/axe/package-lock.json`. `npm ci` checks its integrity hash. The scan script also checks the SHA-256 of `axe.min.js`.
- Run it on your computer: `npm ci --ignore-scripts --prefix tests/js/axe`, then `pytest tests/test_typing_ui.py -k wcag_scan`. You need Node 22 or later and Edge or Chrome.
- axe-core marks the decorative icons in the decision labels as "needs review" for colour contrast. Each icon has the same colour as its label text, and that text passes the scan.

Run `node --test tests/js/typing_page_accessibility.test.mjs` with Node 22 or later and an installed Edge or Chrome. It serves the typing page on loopback with generated cards. It checks the visible keyboard focus ring in light and dark mode. With 120 cards on screen, it opens a correction and adds eight newer cards. The draft, caret and visible focus must survive the update. The test also activates **Clear the page** by keyboard and checks both outcomes of the browser confirmation. Cancel keeps the cards and focus. Confirm sends one clear request.

**An automated scan finds only part of the WCAG failures.** It cannot tell if the spoken text makes sense, if the focus order is easy to follow, or if a switch user can do a task in a sensible time. The page is not yet tested by hand with screen readers or with switch access, and not with users. These tests need outside testers.

## Full and prefix commits in your own code

**Main rule: type at most the first `n_words_committed` words of `shown[0]`.** If `shown[0]` has more words than `n_words_committed`, type only the first `n_words_committed` words and show the commit as a prefix, also when the event says `complete: true`. Type nothing when the count is 0 or is not a valid word count (see below). The typing page, the AAC bridge and `@fidetype/react` follow this rule.

Every place that gives you a commit now says if it is **full** or a **prefix**. The mark is the boolean `complete`:

| Where | Field | Full commit | Prefix commit |
|---|---|---|---|
| `TrustResult` (Python) | `result.complete`, `result.is_prefix`, `result.extent` | `True`, `False`, `"full"` | `False`, `True`, `"prefix"` (and `result.n_words_committed`) |
| NTS `trust_decision` event, action `COMMIT` (every `TrustGuard` commit has the key) | key `complete` | `true`, with `n_words_committed` | `false`, with `n_words_committed` and `n_words_top1` |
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

1. A word count (`n_words_committed`, `n_words_top1`) that is set (not null) but is not a valid word count (an integer >= 0; for example `"5"`, `5.5`, `true`, NaN, infinity or `-1`): a prefix commit. Whole floats such as `5.0` are valid.
2. With `n_words_committed` and `n_words_top1` both valid: a prefix commit if `n_words_committed < n_words_top1`, else full.
3. Else, with `commit_unit` `"prefix"` (or any value other than `"sentence"`): a prefix commit. The guard commits word prefixes, so the sentence can be partial.
4. Else: a full commit. This was the meaning of every `COMMIT` before prefix commits existed.

Fail-safe rule: if the key `complete` is there but is not `true` or `false`, the helpers read a prefix commit. A streaming commit event (schema `fidetype.stream-commit-event/0.1`, no `action` key) or a streaming result is full only if it has `complete: true`. So an app never shows a sentence as finished when the guard did not certify the whole sentence.

**Invalid word count: withhold.** When a word count is set but is not valid (`fidetype.commits.has_invalid_word_count`, TypeScript `hasInvalidWordCount`), nobody knows how many words the guard committed. Type or send no words of that commit, even with `complete: true`. The AAC bridge, the typing page and `@fidetype/react` withhold it.

**No word count: the apps type the whole text.** A decision without `n_words_committed` (an older log, or another producer) is typed whole by the typing page, the AAC bridge, `@fidetype/react` and the SDK `DecisionTracker`. This is a choice for apps. The NTS 1.0 RC5 reference consumer is stricter: rule TD-16 withholds such a commit, and its conformance `acted` list holds null. TD-16 says a bridge SHOULD withhold too. Fidetype trust layers write the count on every final `COMMIT`, so both rules give the same text for their decisions.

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

- Without `--profile`, the page runs a single session without a login. Profile mode requires the default loopback address and the account-local launcher. Both modes use plain HTTP.
- With `--host 0.0.0.0` or a network address, **anyone on your network can open the page, read the text and change it**. The server does not stop them. Use it only on a network that you trust.
- Protection against other web sites: the server refuses a request from a page on another site (the `Origin` header), and a request whose `Host` header is not a name of this server (DNS rebinding). The allowed names are the loopback names (`127.0.0.1`, `localhost`, `::1`), the bound address, the names that you give with `--allow-host`, and, with `--host 0.0.0.0`, the host name and addresses of this computer. If you open the page by another name (for example a name in your router or a reverse proxy), add it with `--allow-host`, or the server answers 403.
- These checks do not protect against a person or a program on your network that sends requests directly. They only stop a web page in your browser from using the server.
- The live page keeps its current guard. You can save a [feedback file](#feedback-file) and [check a candidate guard offline](#check-a-candidate-guard-offline).
- The correction keyboard provides lowercase English letters, basic punctuation, Space and Backspace. The text box also accepts input from your device's keyboard.
- The demo uses made-up data. Its guard shows how the page looks; its numbers say nothing about a real decoder.

## See also

- [Trust guarantee](trust-guarantee.md): what a commit and a prefix commit promise.
- [Live decode](live-decode.md): `fidetype live` and its decision log.
- [Live demo](demo.md): watch the trust layer on recorded data (no editing).
- [AAC bridge](aac-bridge.md): send committed text to an AAC app (Asterics Grid).
- [Safe WPM](safe-wpm.md): how prefix commits count in the headline metric.
