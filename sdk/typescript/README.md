# Fidetype TypeScript SDK (`@fidetype/sdk`)

The TypeScript SDK reads, writes and checks NeuralTextStream (NTS) in Node and in the browser, with no runtime dependencies.

**Status:** Alpha ([status levels](https://github.com/zhangzibo/fidetype/blob/main/docs/glossary.md#status-levels))

[Versions and deprecation](https://github.com/zhangzibo/fidetype/blob/main/docs/versioning.md)

> Part of [Fidetype](https://github.com/zhangzibo/fidetype/blob/main/README.md). Status: NTS 1.0 is a draft RC ([RC5](https://github.com/zhangzibo/fidetype/blob/main/spec/nts-1.0-rc5.md)); this SDK is at version 0.2.0 (from 0.1.0: `npm install @fidetype/sdk`). All three SDKs side by side: [docs/sdks.md](https://github.com/zhangzibo/fidetype/blob/main/docs/sdks.md).

TypeScript SDK for **NeuralTextStream (NTS) v0.1** and the draft FEP profiles. It works in Node (>= 18) and in the browser (ESM). The core has **zero runtime dependencies** and no Node API.

| Part | What it does |
|---|---|
| Writer | `NtsWriter`, `toJsonl`: write NTS JSON Lines (header, frames, hypotheses, `segment_end`, `end`). Each event is checked before it is written. |
| Reader | `parseNtsText`, `readNtsEvents`, `validateNtsStream`: read a whole text or a live byte stream (`fetch` body, Node file stream). |
| Reference consumer | `loadStream(name, bytes)`: accept or reject a `.jsonl` or `.npz` file with the core rules of the Python reference (`fidetype.conformance.io.load_stream`). |
| Checks | `checkStream`: all v0.1 checks with levels `core`, `trust-ready`, `provenance`, `advisory` (61 of the 62 checks that `fidetype conformance list` prints; the 62nd, `NTS-LEAK-TRUTH`, runs only with a truth text (`--truth`) and is Python only). `StreamValidator`: event-by-event checks for live streams. |
| Schemas | `validateEventSchema`: structural check against `spec/schemas/`. The TypeScript types (`NtsHeader`, `Fep0001TrustDecision`, ...) are generated from the same schemas. |
| Decisions | `DecisionTracker`, `isFinalCommit`, `committedText`, `emptyCommitWarning`: what a consumer may do with each `trust_decision` (COMMIT / OFFER / ASK / ABSTAIN; text, intent and control profiles). `commitExtent` (and `HandledDecision.extent`): a full commit (the whole sentence) or a prefix commit (only its first words), as Python `fidetype.commits.commit_extent`. |
| Conformance | `runVectors`: run the golden vectors in `spec/conformance/` (the same files as the Python suite) for every profile. |

## Where it lives and why

The SDK is in `sdk/typescript/`. The repo root is the Python package (`pyproject.toml`, `src/fidetype/`). A separate top-level `sdk/` folder keeps the Python packaging unchanged and gives one place for the other reference SDKs (for example `sdk/rust/`). The SDK reads the spec files in place (`spec/schemas/`, `spec/conformance/`), so there is one copy of each.

## Quick start

```bash
cd sdk/typescript
npm ci            # dev tools only: typescript, @types/node
npm run build     # schema drift check + compile to dist/
npm test          # unit tests + golden vectors
npm run conformance
```

From 0.1.0: `npm install @fidetype/sdk` (release rules: [docs/RELEASING.md](https://github.com/zhangzibo/fidetype/blob/main/docs/RELEASING.md)). For development, use a clone; in another local project: `npm install ../path/to/sdk/typescript`.

The package is **ESM only** (`import`, not `require`, on Node 18-20). Entry points: `@fidetype/sdk` (browser-safe core) and `@fidetype/sdk/node` (file helpers and the conformance runner). The npm tarball contains only `dist/` (`.js` + `.d.ts`), `bin/`, `README.md`, `CHANGELOG.md` and `LICENSE`. It does not contain the golden vectors: outside the repository, run `fidetype-ts conformance --vectors DIR` with `spec/conformance/` of a checkout. Changes: [CHANGELOG.md](https://github.com/zhangzibo/fidetype/blob/main/sdk/typescript/CHANGELOG.md).

## Examples

### Write a stream

```ts
import { NtsWriter } from "@fidetype/sdk";

const lines: string[] = [];
const w = new NtsWriter((line) => lines.push(line), {
  source: "acme-decoder",
  frame_period: 0.04,
  meta: { "device.modality": "emg", "decoder.causal": true, "data.derived": true, language: "en" },
});
w.frame(0.0, { probs: rowOf28Probabilities });   // or { logProbs } or { logits }
w.hypothesis([{ text: "hi", score: -1.2, char_confidences: [0.9, 0.7] }], { isFinal: true });
w.segmentEnd(0.5);
w.end();
```

### Read and check a stream

```ts
import { loadStream, checkStream, StreamRejected } from "@fidetype/sdk";

try {
  const s = loadStream("stream.jsonl", bytes);       // Uint8Array; ".npz" also works
  console.log(s.summary.n_frames, s.summary.vocab_type);
} catch (e) {
  if (e instanceof StreamRejected) console.log("rejected:", e.checkId, e.clause);
}
const report = checkStream("stream.jsonl", bytes, "trust-ready");
console.log(report.ok, report.level);                // level reached: core / trust-ready / provenance
```

Live stream in the browser:

```ts
import { validateNtsStream } from "@fidetype/sdk";

const res = await fetch("/live.jsonl");
for await (const { event, result } of validateNtsStream(res.body!)) {
  if (result.kind === "frame") draw(result.t, result.row);   // throws StreamEventError at the first bad event
}
```

### Act on trust decisions

```ts
import { DecisionTracker, textToForward } from "@fidetype/sdk";

const tracker = new DecisionTracker();
for (const ev of decisionEvents) {
  const d = tracker.push(ev);
  const text = textToForward(d);
  if (text !== null) output.type(text);
  else if (d.kind === "offer") ui.showChoices(d.offered);
  for (const w of d.warnings) console.warn(w);           // for example FEP-0001 rule 9
  for (const e of d.errors) console.error(e);            // rules 5-8: order, one final per utterance
}
```

Rules that the tracker applies (FEP-0001 section 3):

| Rule | Tracker behaviour |
|---|---|
| 1. Do not act on `is_final = false` | `kind = "preview"`, `forward = false` |
| 3. Forward only a final COMMIT (or a user selection after OFFER) | `forward = true` only for a final COMMIT |
| 5-7. `seq` increases; one final decision per (session, utterance) or (session, unit); nothing after it | an entry in `errors` |
| 8. A COMMIT with `shown` has at least one text | an entry in `errors` |
| 9 (SHOULD). No final COMMIT with an empty or white-space text | an entry in `warnings`, `forward = false` |

#### When a commit is final

For a final text COMMIT missing `session` or `utterance`, the tracker can recognize a retry by a producer's nonblank string `event_id`. If that ID is absent, it uses the input event digest in `input.hypothesis_sha256` or `input.sha256` (64 hexadecimal characters). The key includes the session and input stream ID when supplied. Reuse these fields on retry. With no stable identity, equal words can represent separate commits.

A commit is **final** when the event has `type = "trust_decision"`, `action = "COMMIT"` and `is_final = true` (`isFinalCommit`). Only a final commit may change the user's text. The tracker then gives `kind = "commit"`.

| Event | `kind` | `forward` | `extent` |
|---|---|---|---|
| Text COMMIT, `is_final = true`, no errors | `"commit"` | `true` if the committed text is not empty | `"full"` or `"prefix"` |
| Text COMMIT, `is_final = false` (a preview) | `"preview"` | `false` | `null` |
| Text COMMIT with errors (for example a second final decision for the same utterance) | `"invalid"` | `false` | `null` |
| Intent COMMIT, `is_final = true` | `"commit"` | `true` unless a value is unknown | `null` |
| Control COMMIT, `is_final = true` | `"commit"` (a move at `tick`) | `true` on a valid move | `null` |
| OFFER, ASK, OFFER_WORDS, ABSTAIN | `"offer"`, `"ask"`, `"offer_words"`, `"abstain"` | `false` | `null` |

- **A prefix commit is final too.** Its words are certified and do not change. The words after the prefix were not certified, and the guard did not type them. Show the sentence as not finished.
- **Use `d.extent`, not `commitExtent(d.event)`, to decide what to show.** `commitExtent` follows the Python reference: it reads an event with no `is_final` key as final (older logs). The tracker sets `extent` only on a final text COMMIT that it accepts.
- **What `commitExtent` guarantees.** It never gives `"full"` where the Python reference gives `"prefix"`. It does not prove that a sentence is complete: the rules are those of the Python reference, in this order.

  | Event | Result |
  |---|---|
  | `complete` is `true` / `false` | `"full"` / `"prefix"` |
  | `complete` is set but is not a boolean | `"prefix"` (fail-safe) |
  | Streaming commit event without `complete: true` | `"prefix"` (fail-safe) |
  | `n_words_committed` or `n_words_top1` is set (not null) but is not a valid word count: a string such as `"5"`, a fraction such as `5.5`, NaN, infinity, a negative number, a boolean, an array or an object | `"prefix"` (fail-safe) |
  | `n_words_committed` and `n_words_top1` both valid word counts (integers >= 0: a whole `number`, also a float literal such as `4.0`, or a `bigint`) | `"prefix"` if fewer words were committed, else `"full"` |
  | `commit_unit` set and not `"sentence"` | `"prefix"` |
  | None of the above (no mark, at most one count, no `commit_unit`) | `"full"`: the meaning of a COMMIT before prefix commits existed |

  **Sending text.** Use `textToForward(d)` with the decision returned by the tracker. It returns at most the first `n_words_committed` words, even with `complete: true`. It preserves the original string when the full text fits. A zero limit, an invalid value in either word count, a blank output, or a decision ineligible for text forwarding returns `null`.

  One difference from Python: an integer count above 2^53 - 1 is rounded by JSON parsing, so two different counts can look equal. Such a count gives `"prefix"`; Python compares the exact values. Counts written as float literals (for example `1e300`) are floats in Python too: when the event comes from `parseJson`, which records float literals, they compare as in Python. An event from `JSON.parse` has no such record, so there every count above 2^53 - 1 gives `"prefix"`. So the TypeScript result can be `"prefix"` where Python gives `"full"`, never the other way.

Example program (decision log or NTS input stream):

```bash
node examples/replay-decisions.mjs                     # default: spec/conformance/fep-0001/f25-log-two-sessions.jsonl
node examples/replay-decisions.mjs path/to/decisions.jsonl
```

### Command line

```bash
node bin/fidetype-ts.mjs conformance                   # all profiles in spec/conformance/
node bin/fidetype-ts.mjs validate stream.npz --level provenance
node bin/fidetype-ts.mjs decisions decisions.jsonl
node bin/fidetype-ts.mjs consume --profile fep-0001 file.jsonl   # exit 0 = accept
```

`consume` follows the external-consumer contract of the Python suite. So the Python suite can test this SDK directly:

```bash
python -m fidetype.conformance consumer --cmd "node sdk/typescript/bin/fidetype-ts.mjs consume {path}"
python -m fidetype.conformance consumer --profile fep-0002 --cmd "node sdk/typescript/bin/fidetype-ts.mjs consume --profile fep-0002 {path}"
```

## Conformance and parity with Python

| Profile | Vectors | TypeScript | Same verdict as Python |
|---|---|---|---|
| `v0.1` (NPZ + JSON Lines) | 104 | 104/104 pass | 104/104 |
| `fep-0001` streaming trust events | 66 | 66/66 pass | 66/66 |
| `fep-0002` NTS over LSL (scenarios) | 37 | 37/37 pass | 37/37 |
| `fep-0003` intent events | 51 | 51/51 pass | 51/51 |
| `fep-0004` NTS over WebSocket (scenarios) | 44 | 44/44 pass | 44/44 (Rust too) |
| `fep-0005` control events | 56 | 56/56 pass | 56/56 (Rust too) |

NTS 1.0 RC2 (2026-11-14): profile `fep-0005` (`fep0005.checkFile`, `fep0005.consume`; module `src/profiles/fep0005.ts`) is a port of the Python control profile and of the validators of `fidetype.trust.control`. For a decision log, `consume` returns `moving_ticks` (the "acted" list of control COMMITs, spec 6.4), `acted_intents` and `acted_texts`. Python = TypeScript = Rust on all 279 vectors; seeds 1-6 at `--n 30` give 44,196 mutants (fep-0005: 7,560), all with the Python verdict.

Since 2026-11-14, `DecisionTracker` tracks control decisions (`profile = "control"`). It checks CTL-T1 … T5 (format; `seq` over all profiles; ticks do not go back; one move per input tick; a HOLD may repeat a tick) and the log checks CTL-S1 … S7, with the same code as the profile `fep-0005` (`ControlSafety`). A control decision has kind commit (move) or abstain, `tick` set, `committed` null; `forward` is true on a valid control COMMIT, so the forwarded ticks are the "acted" list (6.4). An intent COMMIT while the last control decision of its session shows a control that is not engaged is invalid (CTL-S7). The tracker sees only past decisions. On every `fep-0005` decision-log vector the tracker finds an error exactly on the reject vectors and forwards exactly the expected moving ticks. CTL-S7 (2026-11-14): the profile `fep-0005` now refuses an intent COMMIT while the control is not engaged: before the first engage (the last control decision has `engagement` 0 or the reason `not_engaged` / `disengaged`) and after a stop until a higher `engagement`. Before, it refused it only after a stop. Python = TypeScript = Rust on 281/281 vectors (new E20 reject, E21 accept) and on 44,556 mutants (seeds 1-6, `--n 30`; fep-0005 7,920).

NTS 1.0 RC2 (2026-11-14): the reader accepts a header `spec_version` of `"0.1"`, `"1.0"` or `"1.<minor>"` (`isSupportedSpecVersion`, exported); the writer still writes `"0.1"`. Seeds 1-6 at `--n 30` (36,636 mutants) give the Python verdict in TypeScript and Rust.

- `npm run extent-parity` compares `commitExtent` with Python `fidetype.commits.commit_extent` on the shared vectors `test/commit-extent-vectors.json`.
- `npm run cross-check` runs the Python reference consumer and the TypeScript consumer on every vector and compares the verdict (accept / reject) and the "ok" result (verdict and expected values). It needs a Python with the `fidetype` package (the repo `.venv`, or `FIDETYPE_PYTHON`).
- `npm run fuzz -- --n 30` mutates the JSON and JSON Lines vectors (fixed seed) and compares the verdicts on the mutants. Seeds 1-6 (about 4,070 mutants each, 24,396 in total) give identical verdicts. CI runs seeds 1-3.
- Both scripts take `--rust BIN` (or `$FIDETYPE_RUST_BIN`): they then also run the Rust SDK CLI (`sdk/rust`) on the same files and require its verdict to match. A later fix closed the 4 TypeScript gaps that this three-way fuzz found (the last three FEP-0002 rows of the table below, and the `blank_id` null fix in Python).

Rules that matter for identical verdicts:

| Python behaviour | How the SDK copies it |
|---|---|
| `1.0` is a float, so it is not an integer (`seq`, `unit`, `set_size`, `blank_id`, ...) | The JSON parser records numbers written as float literals (`isIntAt`). |
| `NaN` / `Infinity` tokens are not JSON | Rejected (except where Python uses plain `json.loads`: LSL marker strings and scenarios). |
| Lines split with `str.splitlines()` | `pyLines` splits on the same characters. |
| `char_confidences` counts Unicode code points | Code points, not UTF-16 units. |
| The NumPy stream stores `log_probs` as float32 and checks again | `loadStream` rounds to float32 and checks the rows again. |
| FEP-0002: `zip(samples, stamps)` iterates string-stream samples only after the empty-timestamps check | `pull` iterates the raw samples after that check. |
| FEP-0002: `dict(consumer_settings or {})` | `pyDict`: a falsy value gives `{}`, a list of pairs is mapped, other values are rejected. |
| FEP-0002: `int(round(x))` for the gap length: half to even; an error for inf / NaN | `pyRoundInt`. |

### FEP-0002 note

FEP-0002 vectors are LSL scenarios. The Python reference plays them through its LSL adapter and its trust layer. The SDK ports the LSL binding logic (stream infos, clock correction, order, gaps, reconnect, markers) and uses a **structural model** of the trust layer: the same event checks and the same decision counts (`decisions`, `final_decisions`, `aborted_utterances`). It does not decode and it does not apply a trust policy. So the SDK can check an FEP-0002 producer, but it is not a TypeScript trust layer.

## Schemas are the single source of truth

- The schemas are in `spec/schemas/` (draft 2020-12): `nts-v0.1/` (header, frame, decision, hypothesis, pointer, signal_quality, end), `fep-0001/` (segment_end, n-best item, decode_declaration, trust_decision), `fep-0003/` and `fep-0005/`.
- `npm run gen:schemas` writes `src/schemas.generated.ts` (the schemas, embedded for the browser) and `src/types.generated.ts` (the types).
- `npm run check:schemas` fails if the generated files differ from the schemas. `npm run build` runs it first, and CI runs it.
- A test checks that every event of every accepted JSON Lines vector is valid under its schema, and that the structural reject vectors break their schema. So a schema cannot drift from the Python verdicts without a test failure.
- The schemas are structural. Rules across fields or events (normalisation, order, one final decision per utterance, safety rules of FEP-0003 and FEP-0005) are in the validators, as in Python.

## Browser use

- `dist/index.js` and its imports use only standard web APIs (`TextDecoder`, `ReadableStream`, `Uint8Array`). The core is compiled without Node types, and `npm run check:browser` scans the build.
- Load it as an ES module over HTTP (`<script type="module">`). Browsers do not load ES modules from `file://` pages. A headless Edge run of all 167 vectors (NPZ included) passed.
- Node-only helpers (file reading, profile folders) are in `@fidetype/sdk/node` (`dist/node.js`).
- **WebSocket (FEP-0004).** `DecisionSubscriber` subscribes to the `/decisions` path of `fidetype ws run`. It checks the `ws_seq` order, resubscribes with `from_seq` on a gap or a lost connection, and tells you per decision what to do (`forward` = act on it; only final COMMIT). `subscribeEvents` reads the `/events` tap. It uses the global `WebSocket` (browsers, Node >= 22) or the constructor you pass. Example page: `examples/ws-browser/index.html` (`fidetype ws run --serve-example`).

## Dependencies and licences

| Package | Kind | Version (pinned) | Licence |
|---|---|---|---|
| (none) | runtime | - | - |
| `typescript` | dev | 5.9.3 | Apache-2.0 |
| `@types/node` (and its dependency `undici-types`) | dev | 18.19.130 | MIT |

The SDK has its own small JSON Schema validator, DEFLATE decoder, NPY reader and SHA-256, so it needs no runtime package. The SDK is Apache-2.0, as the repository.

## Private local text corrections

The optional `LocalCorrections` API starts disabled. Use it in the application that delivers text. In a secure browser context import it from `@fidetype/sdk`. In Node, including Node 18, import the same class from `@fidetype/sdk/node` to use the native cryptographic random generator.

```ts
import { LocalCorrections } from "@fidetype/sdk";

const corrections = new LocalCorrections();
// In the consent handler, after showing the session, destination, purpose and retention:
const grant = corrections.enable({
  session: currentSession, destination: "Correction dialog", purpose: "Local review",
  retentionSeconds: 300, consent: personExplicitlyAgreed,
});

// After a successful insertion, use its stable receipt and the exact delivered text.
const target = corrections.delivered(grant, insertionReceipt, decision, insertedText);
if (target !== null) {
  // In the correction dialog, show this complete segment to the person.
  const segment = corrections.present(grant, target);
  const answer = await askForCompleteReplacement(segment);
  if (answer.submitted) corrections.submit(grant, target, answer.replacement, true);
}

// In the opt-out or session-end handler:
corrections.revoke(grant);
```

Keep the grant and receipt map inside the authorized host. Reuse the receipt on delivery retries and assign separate receipts to distinct insertions, including identical words. A partial commit, a preview or a mismatch with the inserted text yields no target. Ordinary edits, undo and keystrokes do not submit feedback.

`read(grant, target)` returns a new UTF-8 JSON line after submission. `receive(grant, bytes)` applies a private line once. An identical retry returns `false`; a conflicting replacement raises `CorrectionError`. The first label stays in place. `encodeCorrection` and `decodeCorrection` are stateless wire helpers. The authorized sink checks the grant and target on each use.

Scope changes require a new explicit grant. Revocation and expiry discard the SDK's in-memory bindings and labels. The host must clear its dialog, retained copies and pending callbacks too. Keep returned bytes, grant handles and targets out of ordinary NTS logs, telemetry and transports. This API creates no storage or network connection. [Local text correction convention](https://github.com/zhangzibo/fidetype/blob/main/spec/feps/0011-local-text-corrections.md)

## Open items

- **npm publishing.** Releases from 0.1.0 on are on npm. A maintainer publishes each release. `npm pack` and a clean install pass in CI (job `packaging`). Versioning, the release checklist and trusted publishing: [docs/RELEASING.md](https://github.com/zhangzibo/fidetype/blob/main/docs/RELEASING.md).
- Optional: an IIFE bundle for the offline demo (`demo/index.html` works from `file://`, which cannot load ES modules).
- FEP-0002: a full TypeScript trust layer (decoding and policy) is not part of this SDK.
- The parity fuzz mutates JSON vectors only, not NPZ files.
