---
title: "Firewall approval binding and T1 undo (design)"
type: question
tags: [firewall, agent-safety, approval, mcp, undo, errp, tiers, design, internal]
sources: []
updated: 2026-12-23
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.**

# Firewall approval binding and T1 undo

This page is a design note for three tasks of the [firewall roadmap](firewall-science-roadmap.md#f3-risk-tiers-and-reversibility):

| Task | Subject | Section |
|---|---|---|
| F3.2.2 | Approval bound to a hash of server + tool + canonical arguments, single use | [1](#1-bound-single-use-approval-f322) |
| F3.3.1 | What "undo" means per T1 tool class | [2](#2-undo-per-t1-tool-class-f331) |
| F3.3.2 | The T1 undo window and its link to the ErrP veto | [3](#3-t1-undo-window-and-the-errp-veto-f332) |

It is design only. No code changed. The tests in [1.8](#18-check-cases-for-f323-and-f324) are the input for F3.2.3 and F3.2.4. The window lengths in [3](#3-t1-undo-window-and-the-errp-veto-f332) are the input for F3.3.3.

The tier names T0–T3 are defined in [firewall risk tiers](firewall-risk-tiers.md#1-definitions-f312) (F3.1.2). This page was written with a provisional mapping: prototype `safe` ≈ T0, `undoable` ≈ T1, `irreversible` ≈ T3. The settled mapping is in [risk tiers, section 5](firewall-risk-tiers.md#5-map-from-the-prototype-tiers-f312). One change: the prototype `undoable` tier has no inverse, so it acts as T2 until undo is built. The prototype has no T2 name.

## 0. What the prototype has today

Read from [ghost-firewall.md](../../docs/ghost-firewall.md), [ghost-mcp.md](../../docs/ghost-mcp.md), [ghost-action-gate.md](../../docs/ghost-action-gate.md), [firewall.py](../../src/fidetype/ghost/io/firewall.py), [mcp_proxy.py](../../src/fidetype/ghost/io/mcp_proxy.py), [operator_prompt.py](../../src/fidetype/ghost/io/operator_prompt.py) and [action_gate.py](../../src/fidetype/ghost/io/action_gate.py).

| Area | Exists | Missing (this page designs it) |
|---|---|---|
| Tiers | Three host-fixed tiers `safe`, `undoable`, `irreversible`, with thresholds (0.25/0.75), (0.10/0.50), (never/0.25) | T2; per-argument-role tiers (F3.1.3) |
| Argument form | One plain string per call. The MCP proxy rejects extra fields. | Structured, nested arguments and a canonical form |
| Approval | `Challenge(name, argument, risk, binding, expires_at)`. `binding` is a fresh `uuid4().hex`. The firewall accepts the answer only if it is the same `Challenge` object with the same field objects, on the same call stack, before a 30 s expiry. The agent has no approval endpoint. | A hash of server + tool + canonical arguments. A stored single-use record. A binding that stays valid across a process boundary (separate approval UI, remote server, audit log). |
| Server identity | One trusted backend session; the proxy publishes its own tool schemas | A server ID and a tool-schema digest in the binding |
| Replay | Single-flight lock; every new attempt needs a new preview and event; no resume or retry token | An explicit consumed-nonce store with a test |
| Undo | None. `undoable` only means lower automatic thresholds. The `draft` tool has no inverse. | Inverse actions, a commit point, an undo window, an ErrP-triggered undo |
| Fail closed | Failed preview, missing or mismatched event, stale window (event must end at t0 + 0.8 s, dispatch within 0.25 s), bad quality, abstention → confirm (safe, undoable) or block (irreversible) | The same rule for the undo window and for signal loss after the action |

> **Our take:** inside one process, the object-identity checks of the prototype are already strict. A hash binding matters when the approval leaves the call stack: a separate approval process, structured arguments that can be re-encoded, a remote tool server, or an audit record that a third party checks.

## 1. Bound, single-use approval (F3.2.2)

### 1.1 Prior practice

| Practice | What we verified | Status |
|---|---|---|
| `chio-kernel` 0.1.0 (Rust crate), [approval.rs on docs.rs](https://docs.rs/chio-kernel/0.1.0/src/chio_kernel/approval.rs.html) | Field `parameter_hash`: "SHA-256 hex digest of the canonical JSON of the tool arguments", "Used to bind an approval token to this exact parameter set". The hashed envelope holds `server_id`, `tool_name`, `arguments` and `governed_intent`. An approval store records consumed tokens, "Used to reject replays of the same approval"; the replay check runs before signature verification and fails closed. A maximum TTL exists "so no token can outlive its replay entry". | Verified from source text, 2026-12-23. Licence not checked. We copy no code. |
| Open Agent Passport, Uchibeke, "Before the Tool Call: Deterministic Pre-Action Authorization for Autonomous AI Agents" ([arXiv 2603.20953](https://arxiv.org/abs/2603.20953), v1 21 Mar 2026) | The abstract says the system "intercepts tool calls synchronously before execution, evaluates them against a declarative policy" and "produces a cryptographically signed audit record". The abstract does not say what is signed, or mention argument hashes, nonces or expiry. | Abstract verified. Full text unread (F1.1.10). |
| Blog posts and gateway docs on MCP approval (dev.to, MintMCP / Mintive docs) | Approvals bound to a canonical-argument digest, single use, HMAC tags | Reported (secondary, not checked) |
| MCP specification | No approval-binding rule found in this search | Reported (not checked in the spec text) |

### 1.2 What the binding covers

The binding is a digest over one envelope. Each field closes one attack.

| Field | Content | Closes |
|---|---|---|
| `v` | Constant `"fidetype.approval.v1"` (domain separation) | A digest from another protocol or version that collides by format |
| `server` | Host-configured server ID (not the name the server reports) | The same tool name on a different server |
| `schema` | SHA-256 of the canonical tool definition (name, description, input schema with defaults) as the host published it | Tool drift: the server changes the tool or a default after approval |
| `tool` | Tool name | A different tool on the same server |
| `args` | Canonical arguments, defaults filled in ([1.3](#13-canonical-form-of-the-arguments)) | A changed argument |
| `tier` | Tier in force at preview | A re-tier between preview and dispatch |
| `session` | Random ID of this firewall run | Use of an approval from an older run |
| `nonce` | 128 random bits from the operating system CSPRNG | Replay of the same call |
| `exp` | Expiry on the firewall's monotonic clock | Late use |

`binding = HMAC-SHA256(run_key, JCS(envelope))`. `run_key` is 32 random bytes made at firewall start. It stays in host memory only. `args_digest = SHA-256(JCS(args))` is also kept, without a key, for the audit record.

Why HMAC and not plain SHA-256 for the binding: a plain hash proves integrity but not origin. With a host-only key, a process that can write to the approval channel cannot make a valid binding for a call the firewall did not preview. Inside one process the two are equal. Open Agent Passport style signatures (asymmetric) are a later option for records that leave the host (F3.4.4).

### 1.3 Canonical form of the arguments

Base: RFC 8785 JSON Canonicalization Scheme (JCS): no white space, object keys sorted by UTF-16 code units, numbers in the ECMAScript shortest form, strings with minimal escapes. Our extra rules are below. The main rule: **the preview, the hash and the forwarded call all come from the same canonical document.** The firewall forwards the canonical bytes, never the agent's original bytes. Thus two encodings that hash the same also run the same.

| Item | Rule | On violation |
|---|---|---|
| Parse | Strict JSON (RFC 8259). Duplicate keys are an error, not "last wins". | Block, reason `non_canonical` |
| Key order | JCS sort, at every nesting level | — (always normalised) |
| Arrays | Order is kept. Arrays are never sorted. | — |
| Nesting | Recursive. Maximum depth 32. Maximum canonical size 64 KiB. | Block |
| Types | No coercion. `"5"`, `5`, `true`, `null` stay different. `null` and "absent" stay different. | — |
| Integers | Only in [−(2^53 − 1), 2^53 − 1]. Larger values must be sent as strings by schema. | Block |
| Other numbers | Finite only. JCS shortest form, so `1.0` → `1`, `1e2` → `100`, `-0` → `0`. The tool receives the normalised value. | NaN, ±Infinity: block |
| Strings and keys | Valid Unicode scalar values only (no lone surrogates). Must already be in NFC. The firewall **does not normalise** strings: it rejects non-NFC input. Reason: a path or a recipient in NFD can name a different object on a system that does not normalise. | Block, reason `non_nfc` |
| Control and bidirectional characters | Allowed in content fields, but the preview must show them as visible escapes (the prototype already shows escaped ASCII JSON) | — |
| Defaults | The firewall fills in every schema default before hashing. The hash covers the effective values. The `schema` digest covers the default values. | — |
| Unknown fields | Rejected (as `additionalProperties: false` in the proxy today) | Block |
| Missing required fields | Rejected | Block |

Out of scope for the canonical form: look-alike characters (confusables) and the meaning a tool gives to a string. These belong to the preview design (F5.1.3) and the argument-role tiers (F3.1.3).

### 1.4 Nonce and expiry

| Item | Value | Reason |
|---|---|---|
| Nonce | 128 bits, `secrets.token_bytes(16)` | Collision chance is negligible. `uuid4` gives 122 random bits and is acceptable too. |
| Clock | The firewall's monotonic clock (as in the prototype) | Wall-clock jumps cannot extend an approval |
| Expiry | 30 s after the challenge is shown (the prototype `CONFIRM_TIMEOUT`) | Matches the existing prompt. A shorter value is a later tuning item. |
| Maximum TTL | Expiry ≤ retention time of the consumed-nonce store | No approval can outlive its replay record (same rule as chio-kernel) |
| Restart | A new `run_key` and `session`. Every older approval becomes invalid. | Fail closed; nothing to persist for replay safety |

### 1.5 What is stored

| Record | Fields | Kept for |
|---|---|---|
| Pending challenge | nonce, binding, args_digest, tool, server, tier, exp, state | Until consumed, declined or expired |
| Consumed nonce | nonce, binding, time consumed | Until exp + 60 s, then dropped (a dropped nonce is also past its expiry, so it cannot be accepted) |
| Audit row (F3.4.2) | args_digest, tool, server, tier, decision, outcome | Per the audit design |
| Not stored | Raw arguments, `run_key`, typed approval code | Raw arguments can hold sensitive text; the canonical document lives in memory only until dispatch |

The state field moves only forward: `pending → consumed | declined | expired`. The change `pending → consumed` is one atomic compare-and-set, done before the call is forwarded.

### 1.6 Dispatch check

At dispatch the firewall does these steps in this order. Any failure ends the attempt with `block` (T3) or `confirm`-hold without a prompt (T0–T2). Nothing is forwarded.

1. Find the pending record by nonce. Not found → fail.
2. Check `state == pending` and `now < exp`.
3. Rebuild the envelope from the document **about to be forwarded** and the current tool schema. Recompute the binding. Compare in constant time with the stored binding.
4. Atomic `pending → consumed`. If it loses a race → fail.
5. Forward the canonical bytes once. A transport error after step 4 gives outcome `unknown`. The nonce stays consumed. No retry (as the proxy does today).

### 1.7 How a change or a replay fails closed

| Case | Where it fails |
|---|---|
| An argument changes after approval | Step 3: binding mismatch |
| The tool schema or a default changes after approval | Step 3: `schema` digest mismatch |
| The call goes to a different server or tool | Step 3 |
| The tier is raised between preview and dispatch | Step 3: `tier` mismatch. A new preview is needed. |
| The same approval is sent twice | Step 2 or 4: state is `consumed` |
| Two dispatches race on one approval | Step 4: only one compare-and-set wins |
| An approval from an older run | Step 1: unknown nonce; also `session` and `run_key` differ |
| Late approval | Step 2: expired |
| A forged approval without `run_key` | Step 3: HMAC mismatch |

### 1.8 Check cases for F3.2.3 and F3.2.4

Write each case as a generated check with a stub tool that counts invocations. The pass condition for every case: the tool counter does not change, and the result is not a success.

**F3.2.3: a changed argument fails closed**

| ID | Approve | Then dispatch | Expected |
|---|---|---|---|
| C1 | `{"to":"a@x","body":"hi"}` | `body` = `"hi "` | fail |
| C2 | `{"n":5}` | `{"n":"5"}` | fail (no coercion) |
| C3 | `{"n":5}` | `{"n":6}` | fail |
| C4 | `{"a":{"b":[1,2]}}` | `{"a":{"b":[2,1]}}` | fail (array order kept) |
| C5 | `{"a":{"b":1}}` | `{"a":{"b":1,"c":null}}` | fail (unknown field, or null ≠ absent) |
| C6 | `{"p":"café"}` (NFC) | `{"p":"cafe\u0301"}` (NFD) | rejected as `non_nfc` |
| C7 | Tool default `limit = 10` | Server changes default to `1000`, same arguments | fail (`schema` digest) |
| C8 | Tool `draft` on server A | Same arguments, tool `publish` | fail |
| C9 | Server A | Same tool and arguments on server B | fail |
| C10 | Tier T1 | Host raises the tier to T2 before dispatch | fail; a new preview is required |
| C11 | `{"b":1,"a":2}` | `{"a":2,"b":1}` | **pass** (key order is normalised); tool receives the canonical bytes |
| C12 | `{"x":1.0}` | `{"x":1}` | **pass**; tool receives `1` in both cases |
| C13 | Input with a duplicate key `{"a":1,"a":2}` | — | rejected at parse; no challenge is made |
| C14 | `{"x":NaN}` or an integer 2^53 | — | rejected at parse |
| C15 | Approve, then mutate the in-memory argument object | Dispatch | fail, or the firewall uses its own frozen copy (check both paths) |

C11 and C12 are control cases: they show the canonical form does not cause false blocks.

**F3.2.4: a replayed approval fails closed**

| ID | Action | Expected |
|---|---|---|
| R1 | Dispatch the same approval twice in sequence | Second: fail; counter = 1 |
| R2 | Two threads dispatch one approval at the same time | Exactly one forward; counter = 1 |
| R3 | Approve, wait past `exp`, dispatch | fail; counter = 0 |
| R4 | Approve, restart the firewall, dispatch the old approval | fail; counter = 0 |
| R5 | Two identical calls, two separate previews and approvals | Both run; each nonce once (no false replay block) |
| R6 | Approval for call 1 sent with call 2 (same tool, different arguments) | fail |
| R7 | Declined approval, then an "approved" answer for the same nonce | fail; state stays `declined` |
| R8 | Transport error after consume, then a retry with the same approval | fail; outcome of the original stays `unknown` |
| R9 | A forged binding with a wrong key | fail |
| R10 | Clock steps back (fake monotonic clock that decreases) | fail (invalid clock, as `_time` does today) |

## 2. Undo per T1 tool class (F3.3.1)

Definitions used in the table:

- **Inverse action**: the operation that restores the state before the action.
- **Precondition**: the inverse runs automatically only if the current state still equals the state the action produced. Otherwise it is a conflict: no automatic undo; the person decides.
- **Undo window W**: the time in which the firewall can undo automatically (ErrP veto, signal loss) and one tap undoes. Section 3 sets W.
- **Manual undo**: after W, while the precondition holds, the person can still ask for undo. This is a convenience, not a safety promise.
- **Commit point**: the end of W. Effects that others can see are released only here where the tool allows it ("apply locally, publish at commit").

| T1 tool class | Inverse action | Time window | What cannot be undone | Re-tier to T2 when | Re-tier to T3 when |
|---|---|---|---|---|---|
| File write in a workspace (create, edit, overwrite) | Restore the pre-image from a snapshot taken before the write; for a create, delete the new file | W; manual until the next write to that file | Reads by other processes during the window: file watchers, build tools, indexers, cloud sync (for example a OneDrive folder), git hooks | The path is in a synced or shared folder; the file is executable or a config that a running process reads | The path is outside the declared workspace; no snapshot can be taken; the file holds credentials |
| File delete in a workspace | Move to a host-owned quarantine folder, not a real delete; inverse moves it back | W; manual until quarantine is emptied (session end) | Processes that saw the file disappear; sync deletes on other devices | Synced or shared folder | A real delete, or a delete outside the workspace |
| Draft message (not sent) | Restore the previous draft text, or delete the new draft | W; manual until send | A draft synced to a server can be seen by delegates or a shared mailbox; autosave copies | The mailbox is shared or delegated | The draft API can send, schedule a send or add recipients that get a notification |
| Calendar event, own calendar, no attendees | Delete the new event, or restore the previous fields | W; manual until the event time | Reminders that already fired; sync to other devices; free/busy visible to colleagues | The calendar is shared, or free/busy is public; an attendee inside the person's organisation is added (the roadmap lists "calendar invite" as T2) | An attendee outside the organisation is added, or the invitation cannot be withdrawn without a notice |
| Settings change in a local app | Write back the previous value (kept before the change) | W; manual while no other change to that setting | Effects during the window: a muted notification that was missed, data synced while a privacy toggle was off | The setting changes what others see (status, presence, sharing scope) | Security, permission, credential, payment or account settings; any setting that disables the firewall or its signal checks |
| Browser form fill (fields only, no submit) | Restore the previous field values | W; manual until submit | Page scripts can read input live (autosave, analytics, key logging); autocomplete requests already reached the server | The page autosaves, or the form is a draft on a shared service | Submit, or any field that is a password, payment card or one-time code |
| Browser navigation, open or close a tab | Navigate back, reopen the closed tab | W | The GET request reached the server: tracking, one-time links, sign-out links, "unsubscribe" links | — | The URL is a known state-changing link (sign-out, unsubscribe, confirm, pay) |
| Edit in an open local document (editor buffer, not saved) | The editor's own undo stack, one step | W; manual while the stack holds the step | Collaborative editors show the edit to others at once | The document is open for collaborative editing | — |
| Local note, to-do item or reminder | Delete the new item, or restore the old text | W; manual until the reminder fires | A fired reminder; sync to other devices | The list is shared | — |
| Clipboard write | Restore the previous clipboard content | W | Other apps or a cloud clipboard that read it | Cloud clipboard sync is on | The content is a credential |

General re-tier rules (apply to every class; they feed F3.1.3 and F3.1.4):

| Condition | New tier |
|---|---|
| Another person or an external system can see the effect before W ends | T2 at least |
| The action sends a notification to another person (mail, invite, mention, push) | T2 at least; T3 if the receiver is outside the person's organisation or the notice cannot be withdrawn |
| No inverse exists, the snapshot fails, or the inverse has side effects of its own | T2 if the inverse is costly; T3 if none exists |
| Money, credentials, permissions, account or safety settings | T3 |
| Target outside the declared scope (workspace, own calendar, own mailbox) | T3 |
| A risk score or LLM judge says "higher" | Raise only; a score never lowers a tier (F3.1.4) |
| The inverse failed once for this tool in this session | T2 for the rest of the session |

> **Our take:** most "T1" tools are T1 only under conditions about scope and visibility. The tier is a property of the call (tool + arguments + environment), not of the tool name. The prototype's fixed `draft = undoable` is a simplification.

## 3. T1 undo window and the ErrP veto (F3.3.2)

### 3.1 Timeline

For T1 the action runs, and the person sees the result; the ErrP is a response to a seen outcome ([error-related potentials](../concepts/error-related-potentials.md)). This differs from T2, where a preview is held about 1 s before anything runs.

| Time from display (t0) | Event |
|---|---|
| 0 | The action is applied locally and its result is shown. Marker t0. Effects visible to others are held back where the tool allows it. A visible "Undo" control appears. |
| 0–0.2 s | No ErrP evidence yet. Explicit cancel already works. |
| 0.2–0.8 s | ErrP decoding window (F5 known facts: 200–800 ms after the action becomes visible) |
| 0.8 s | Event window ends (prototype: t1 = t0 + 0.8 s) |
| ≤ 1.05 s | Latest valid ErrP result (prototype: dispatch within 0.25 s of window end). Target hold budget about 1 s (F5.1.2). |
| ErrP p ≥ veto threshold | Automatic undo. Show "undone". Route the call to confirm (F5.5.1: a veto routes to undo or confirm, never to an alternative action). |
| 1.05 s → W | Explicit cancel still works. No new ErrP decision for this action. |
| max(W, 1.05 s) | Commit point. Effects for others are released. Automatic undo ends. Manual undo continues while the precondition holds. |

Window lengths for F3.3.3: **W = 1, 3 and 10 s**. W = 1 s ends before the latest valid ErrP result (1.05 s), so the commit point is max(W, 1.05 s). F3.3.3 must report this. A longer W catches more explicit cancels but delays the next action (see 3.4).

### 3.2 Rules

| Rule | Statement | Reason |
|---|---|---|
| U1 Explicit cancel | An explicit cancel exists for every T1 action during the whole of W, and as manual undo after W. It does not depend on the decoded stream (key, touch, voice, or an independent gesture). | The ErrP is never the only veto. |
| U2 ErrP is one veto among others | A high ErrP undoes. A low or missing ErrP never confirms or commits anything by itself; the commit comes from the timer, and only if no veto or fault occurred. | Same as the roadmap: the error signal is an economic device, not the safety mechanism. |
| U3 Asymmetry | Any channel may cancel, including a decoded gesture from the same stream. No decoded channel alone may approve a T2 or T3 call. | A false cancel only undoes a cheap action. A false approval can cause harm. ([threat model](../../docs/trust-guarantee.md#threat-model-for-decoded-actions): a second decoded yes from the same stream is not independent.) |
| U4 One uncommitted action | At most one T1 action is uncommitted at a time. The next T1+ call waits for the commit point. | An ErrP cannot be attributed if two displays fall within 800 ms. An undo of action k could make action k+1 wrong. The prototype is already single-flight. |
| U5 Undo failure | If the inverse fails or its precondition does not hold: show a conflict, block new agent calls in this session until the person resolves it, and re-tier the tool to T2 for the session. | A failed undo means the T1 promise did not hold. |
| U6 Undo is not retried blindly | The inverse runs once. An `unknown` result is shown as unknown. | Same as the proxy rule for forwards. |
| U7 Audit | Record per action: W, veto window offered (yes/no), ErrP p and quality (as sensitive neural data, F3.4.3), outcome. | Feeds F3.4.2 and F3.3.3. |

Outcome values: `committed`, `undone_errp`, `undone_explicit`, `undone_signal_loss`, `undo_conflict`, `undo_failed`, `unknown`.

### 3.3 Signal loss during the window

Decision: **undo by default if the signal fails before the commit point, then route the call to confirm.**

| When the signal fails | Action | Outcome value |
|---|---|---|
| Before a valid ErrP result (0–1.05 s): flat, saturated, missing, bad quality, abstention, late event | Undo, then hold for confirm | `undone_signal_loss` |
| After a valid, clean result, before the commit point | Undo, then hold for confirm | `undone_signal_loss` |
| After the commit point | Nothing changes for the committed action. New calls follow the "no or bad signal → block" row. | — |

Reasons:

1. **Same rule as the prototype.** Today missing or bad evidence never authorises a call (`undoable` → confirm, `irreversible` → block). For an action that already ran, "not authorised" means "undo".
2. **Cost is low by definition.** A T1 tool has a cheap inverse. An unneeded undo costs one confirmation. A wrong action that commits can reach other people.
3. **The veto ability may be lost too.** If the explicit cancel uses a body signal (EMG), the same fault can remove it. The person may not be able to cancel.
4. **One rule is easier to test** than a rule that depends on when in the window the loss came.
5. **The roadmap row "Any tier, no or bad signal → block"** stays true: no action commits on a window with a signal fault.

Costs to measure in F3.3.3: undo rate from signal loss alone (frequent drop-outs give "undo churn"), and confirmations per completed task. If churn is high, a later design can pause the timer on a short drop-out (for example ≤ 0.5 s) instead of undoing. That is not part of this design.

### 3.4 What F3.3.3 should measure

| Quantity | Per W = 1, 3, 10 s |
|---|---|
| Wrong T1 actions caught (ErrP undo + explicit cancel) / all wrong T1 actions | yes |
| Correct T1 actions undone (false undo) / all correct T1 actions | yes |
| Undo from signal loss alone | yes |
| Added time per completed task from U4 (waiting for the commit point) | yes |
| Wrong actions that committed | yes |

The replay has no human cancels. F3.3.3 must state an assumed explicit-cancel model (for example, none, or a cancel after a fixed reaction time) and report results per model. Synthetic pairing of intent and ErrP epochs applies, as on every F2 replay page.

## Related

- [Firewall science roadmap](firewall-science-roadmap.md) (F3.2, F3.3, F3.4, F5.5)
- [Firewall calibration budget](firewall-calibration-budget.md): T3 always confirms; the ErrP is never the only veto
- [Local tool firewall](../../docs/ghost-firewall.md), [MCP proxy](../../docs/ghost-mcp.md), [action gate replay](../../docs/ghost-action-gate.md)
- [Decoded action provenance](../../spec/decoded-action-provenance.md)
