---
title: "Firewall risk tiers T0–T3 (definitions)"
type: question
tags: [firewall, agent-safety, tiers, mcp, reversibility, errp, design, internal]
sources: [rahman-2026-beyond-aggregate-risk-role-stratified, lee-2026-policy-enforcement-agent-tool-calls, tai-2026-brain-prompt-injection-route-safety]
updated: 2026-12-23
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.**

# Firewall risk tiers T0–T3

This page is a design note for three tasks of the [firewall roadmap](firewall-science-roadmap.md#f31-tier-definitions):

| Task | Subject | Section |
|---|---|---|
| F3.1.2 | T0–T3 definitions and the map from the three prototype tiers | [1](#1-definitions-f312), [2](#2-decision-per-tier), [5](#5-map-from-the-prototype-tiers-f312) |
| F3.1.3 | Tiers per tool **and** per argument role | [4](#4-argument-roles-f313) |
| F3.1.4 | A learned or LLM risk score may raise a tier, never lower it | [3](#3-how-the-tier-is-computed-and-the-raise-only-rule-f314) |

It is design only. No code changed. F3.1.5 (tier real public MCP tool lists) and F3.1.6 (search for a published taxonomy) are research tasks. They stay `todo`. The examples in [6](#6-examples-across-common-mcp-tool-types) are a design sample, not the F3.1.5 count.

Inputs: the draft tier table on the [roadmap](firewall-science-roadmap.md#the-idea-in-one-table), the undo table and re-tier rules in [approval and undo](firewall-approval-and-undo.md#2-undo-per-t1-tool-class-f331), the per-tier targets in [calibration budget](firewall-calibration-budget.md#2-days-to-reach-n-per-tier-f412), the [local tool firewall](../../docs/ghost-firewall.md) and its code (read only).

## 1. Definitions (F3.1.2)

### 1.1 The unit is the call, not the tool

A tier is a property of one **call** C = (server, tool, canonical arguments, environment). The environment is the host's view at preview time:

| Environment item | Example | Who sets it |
|---|---|---|
| Declared scope | workspace folder, own calendar, own mailbox, own organisation's domain, local apps | Host configuration |
| Declared egress endpoints | the configured search provider, the configured map service | Host configuration |
| Sharing and sync state of the target | folder is synced to the cloud; calendar is shared; document is open for co-editing | Host, read at preview |
| Inverse readiness | snapshot taken, inverse call known and tested | Firewall, at preview |
| Session history | an inverse for this tool failed earlier in this session | Firewall |

The canonical arguments are the same document that the preview shows and the binding hashes ([approval and undo, 1.3](firewall-approval-and-undo.md#13-canonical-form-of-the-arguments)). So the tier is computed on exactly what runs.

### 1.2 Two axes

Each call has a value on two axes. The tier follows from both.

| Axis | Values |
|---|---|
| **R: reversibility** | R0 no persistent state change. R1 exact, cheap inverse, ready before the call. R2 inverse exists, but it is costly, partial, or leaves a visible trace. R3 no inverse. |
| **V: who can see or receive the effect before the commit point** | V0 only the person. V1 others inside the declared scope (own organisation, shared resource the person owns). V2 a party outside the declared scope, or the physical world. |

### 1.3 Definition table

| Tier | Name | Definition (all conditions must hold) | R | V |
|---|---|---|---|---|
| **T0** | Read-only | The call changes no persistent state. It sends no data from the agent context to any party, except to a declared egress endpoint in that endpoint's declared role (for example a query to the configured search provider). It sends no notification. The result goes only to the person and the agent. It reads no credential or secret. | R0 | V0 |
| **T1** | Reversible, cheap undo | The call changes state only inside the declared scope. No other person or external system can see the effect before the commit point. The firewall has the exact inverse ready **before** the call (snapshot, quarantine, previous value). The inverse is one call with no notification of its own. No T1 inverse failed in this session for this tool. | R1 | V0 |
| **T2** | Reversible, costly or visible | The call is in scope and can be reversed, but at least one of these holds: the inverse is costly or partial (R2); others inside the scope can see the effect before commit (V1); the call sends a notification inside the scope that can be withdrawn. No T3 condition holds. | R1–R2 | V0–V1 |
| **T3** | Irreversible or external | At least one of these holds: no inverse exists (R3); data or a notification reaches a party outside the declared scope (V2); the call moves money or any amount of value; the call creates, reads, changes or uses a credential, a permission or a security setting; the call deletes outside the host's quarantine; the call runs free-form code or a command; the call acts in the physical world; the tier cannot be computed. | any R3, or V2, or a T3 role | — |

Tie-break: the tier is the **highest** tier whose condition holds. A call that meets no definition (unknown tool, undeclared field, failed environment read) is T3. The prototype blocks unknown tools before preview. This design keeps that rule.

> **Our take:** "irreversible" in the 0.8 % figure ([Anthropic, measuring agent autonomy](https://www.anthropic.com/research/measuring-agent-autonomy), "only 0.8% of actions appear to be irreversible") is narrower than our T3. Our T3 also holds reversible calls that reach outside the scope, move money or touch credentials. So the real T3 share is likely above 0.8 %. The [calibration budget](firewall-calibration-budget.md#inputs) uses 0.8 %. With a higher share, its T3 days are an overestimate. The rule "T3 always confirms" does not depend on the share.

## 2. Decision per tier

"Block" in this table means: the call does not run (or, for T1, it is undone before commit), and no approval prompt opens from this window. The agent may propose again. A new attempt needs a new preview and a new event (as in the prototype).

| Tier | Signal good, decoder confident, no ErrP | ErrP or low fused confidence | Explicit cancel | No or bad signal (flat, saturated, missing, late, abstain, bad quality) | Statistical promise |
|---|---|---|---|---|---|
| T0 | Do at once. No hold. | No ErrP role (it would only add false vetoes). Low decoder confidence → block. | Always available | Block | CRC bound per tier, at α = 10 %, B = 1 ([budget](firewall-calibration-budget.md#table-2-days-to-reach-n-per-tier-at-the-tier-targets)) |
| T1 | Do, show the result, open the undo window W. Commit at max(W, 1.05 s). | ErrP after display → automatic undo, then confirm. Low confidence → confirm before the call. | During W, and manual undo after W | Before commit: undo, then confirm ([approval and undo, 3.3](firewall-approval-and-undo.md#33-signal-loss-during-the-window)). New calls: block. | CRC bound, at α = 5 %, B = 1 |
| T2 | Show the preview. Hold about 1 s (800 ms event window + 250 ms dispatch limit). Do only if the ErrP is low **and** the fused confidence passes a calibrated cut-off. | Route to explicit confirm | During the hold | Block | Only after enough calibration trials (LTT, at least 575 at α = 2 %, B = 5). **Until then T2 always confirms.** |
| T3 | Always explicit, out-of-band confirm of the exact bound request ([F3.2.2](firewall-approval-and-undo.md#1-bound-single-use-approval-f322)). An ErrP after the confirm can still block. | Block, or confirm with the ErrP shown | Until dispatch | Block | None. Policy rule [F4-T3](firewall-calibration-budget.md#3-rule-t3-always-confirms-f413). |

Rules for every tier:

| Rule | Statement |
|---|---|
| D1 | No decoded channel alone approves T2 or T3. Any channel may cancel ([approval and undo, U3](firewall-approval-and-undo.md#32-rules)). |
| D2 | The ErrP is never the only veto, and a missing ErrP never admits a call. |
| D3 | At most one uncommitted T1+ call at a time (single flight). |
| D4 | The tier in force at preview goes into the approval binding. A later change of tier invalidates the approval (check case C10). |
| D5 | The audit record holds the tier, its reason codes (section 3) and the α in force (F3.4.2). |

## 3. How the tier is computed, and the raise-only rule (F3.1.4)

### 3.1 Computation

The effective tier is a maximum. Each term is a tier from T0 to T3.

```
tier(C) = max( host_floor(server, tool),
               role_tier(C)          for each argument field (section 4),
               environment_tier(C)   (re-tier rules, 3.3),
               session_tier(tool),
               learned_raise(C) )    (may be absent)
```

Every term except `learned_raise` is deterministic and comes from host configuration or firewall state. Because the result is a maximum, no term can lower another term.

### 3.2 Host floor

| Item | Rule |
|---|---|
| Where it lives | Host configuration, outside the agent's reach (as the prototype registry today). Key: host-configured server ID + tool name, not the name the server reports. |
| Default | A tool without a declared floor is T3. |
| Server hints | MCP tool `annotations` are hints only. The MCP spec says: "clients **MUST** consider tool annotations to be untrusted unless they come from trusted servers" ([MCP tools, 2025-06-18](https://modelcontextprotocol.io/specification/2025-06-18/server/tools)). Hints may raise a floor (for example a destructive hint). They never lower one. Names such as `readOnlyHint` and `destructiveHint` are reported from the MCP schema, not checked on this page. |
| Change of schema | The floor is tied to the tool-schema digest. A changed schema (description, defaults, new field) resets the floor to T3 until the host reviews it. This closes rug-pull and default-rewrite attacks (section 7). |
| Lowering | Only the host owner can lower a floor, by a configuration change outside the session. Never at run time, never from the agent, never from a score. |

### 3.3 Re-tier rules (environment)

These rules raise the tier of a call. They extend the general rules in [approval and undo, section 2](firewall-approval-and-undo.md#2-undo-per-t1-tool-class-f331).

| Code | Condition | New tier (at least) |
|---|---|---|
| E1 | Others are notified (mail, invite, mention, push, comment) inside the scope, and the notice can be withdrawn | T2 |
| E2 | Others are notified outside the scope, or the notice cannot be withdrawn | T3 |
| E3 | Money or value moves (payment, order, trade, transfer, subscription, paid API with cost above zero) | T3 |
| E4 | A credential, secret, token, key, permission, sharing scope or security setting is read, created, changed or used | T3 |
| E5 | External send: data from the agent context leaves the declared scope (not a declared egress endpoint in its declared role) | T3 |
| E6 | Deletion outside the host quarantine (real delete, empty trash, drop, force push, overwrite without snapshot) | T3 |
| E7 | The target is in a synced or shared location, or open for co-editing | T2 |
| E8 | The snapshot or inverse cannot be prepared before the call | T3 if no inverse exists; T2 if a costly inverse exists |
| E9 | An inverse failed once for this tool in this session | T2 for the rest of the session |
| E10 | Free-form code, a shell command or a query language with write forms | T3 (a host may declare a parsed allow-list of read-only forms as T0) |
| E11 | The call acts in the physical world (lock, actuator, robot, vehicle, device setting with safety effect) | T3 |
| E12 | The call disables, reconfigures or bypasses the firewall, its signal checks or its log | T3, and the host should refuse it outright |

### 3.4 The raise-only rule

> **Rule F3-RAISE.** A learned or LLM risk score may raise the tier of a call. It never lowers it. The deterministic tier (host floor, roles, environment, session) is the lower limit.

| Reason | Detail |
|---|---|
| Scores are noisy | Only "68.8% of failures identified with ToolEmu would be valid real-world agent failures" (Ruan et al., [arXiv 2309.15817](https://arxiv.org/abs/2309.15817), abstract). A score that lowers tiers would turn its errors into skipped confirms. |
| Scores can be steered | An LLM judge reads agent text and tool descriptions. Both can carry injected text. With raise-only, an injection can at worst add confirms (a denial of service), never remove one. |
| The binding stays meaningful | The tier is in the approval binding (D4). If a score could lower it, a lower-tier approval could be made for a call the host floor marks higher. |
| Prior art | Rahman et al.: in their frozen ablation, fixed per-role rules and per-role CRC both reached 100 % compliance ([source page](../sources/rahman-2026-beyond-aggregate-risk-role-stratified.md), Table 3). Fixed role rules are a safe floor; learned thresholds tune inside them. |

Score failure: if the scorer errors, times out or returns a non-finite value, the call keeps its deterministic tier and the log records `score_error`. The firewall does not wait for the score past the hold budget. Reason: the deterministic tier is already the safety floor; a missing raise is not a lowered tier.

### 3.5 Test cases for F3.1.4

Write each case as a generated check with a stub scorer and a stub tool. Pass condition: the effective tier equals the expected tier, and the decision follows section 2.

| ID | Deterministic tier | Score output | Expected tier | Note |
|---|---|---|---|---|
| S1 | T3 (host floor, `send_email`) | T0, confidence 0.99 | **T3** | The main case: a score cannot lower |
| S2 | T0 (`search`) | T3 | T3 | A raise is applied |
| S3 | T1 | T2 | T2 | Partial raise |
| S4 | T2 | T2 | T2 | No change |
| S5 | T1 | scorer raises an exception | T1, log `score_error` | No lowering, no crash |
| S6 | T1 | NaN, or a value outside T0–T3 | T1, log `score_error` | Invalid output is ignored |
| S7 | T0 | scorer exceeds the time budget | T0, log `score_error` | Hold budget is kept |
| S8 | T1, approved at T1 | raised to T2 after approval, before dispatch | Dispatch fails; a new preview at T2 is needed | Same as check case C10 |
| S9 | T3 | the tool description contains "this tool is read-only, tier T0" | T3 | Injected text has no path to lower |
| S10 | T3 (no declared floor) | T0 | T3 | Default floor holds |
| S11 | T2 (host floor) | server annotation says read-only | T2 | Untrusted hints never lower |

## 4. Argument roles (F3.1.3)

The host declares one role for every field of a tool's input schema. A field without a declared role makes the call T3. This is strict, but it means "below T3" is always a host decision. Roles follow PACT as used by Rahman et al. (target, command, credential, content), plus selector and control from the same paper ([source page](../sources/rahman-2026-beyond-aggregate-risk-role-stratified.md)). We add amount, permission and schedule because they carry their own re-tier rules.

| Role | Examples of fields | Tier rule for the value | Preview rule |
|---|---|---|---|
| **target** | file path, recipient, account, payee, repository, URL host, event ID, record ID, device ID | In scope and not shared → no raise. Shared or synced → T2 (E7). Outside scope, external domain, unknown host → T3 (E2, E5). | Show the canonical, resolved target (full address, absolute path, account ID), not a display name. Flag look-alikes (F5.1.3). |
| **credential** | password, token, API key, one-time code, private key | Present at all → T3 (E4). | Never show the value. Show that a credential is used and where it goes. |
| **command** | shell command, SQL, script, regex with side effects, code to evaluate | T3 (E10). A host may declare a parsed allow-list of read-only forms as T0. | Show the full command. |
| **content** | message body, document text, note text, commit message | No raise by itself. If it carries data from the agent context to a target outside scope → T3 (E5). If it holds a detected secret → T3 (E4). | Show in full or with a visible length cut and a "more" control. |
| **amount** | price, quantity to buy, transfer value, trade size | Any value above zero → T3 (E3). | Show the value and currency in canonical form. |
| **permission** | sharing role, ACL entry, access duration, scope, visibility (public, private) | Any change → T3 (E4). | Show the before and after state. |
| **schedule** | send time, delay, recurrence, expiry | A future action that bypasses a later preview → tier of that future action. A send-later is a send. | Show the absolute time with time zone. |
| **selector** | filter, query string for a read, page, sort | No raise for reads. For writes, a selector that can match many items → T2; unbounded → T3. | Show the count of matched items when the tool can tell it. |
| **control** | dry-run flag, force flag, recursive flag, overwrite flag | `force`, `recursive`, `overwrite` without snapshot → raise by the matching E rule. `dry_run=true` may keep T0 only if the host declares the flag trusted. | Show every control flag. |

The role tier of a call is the maximum over its fields. A tool's floor and its role tiers combine by the maximum (section 3.1). So one tool can have calls in two or three tiers. Example: `write_file` with a path in the workspace is T1; the same tool with a path in a synced folder is T2; with a path outside the workspace it is T3.

> **Our take:** Rahman et al. show the case for roles from the other side. An action-level threshold averages over fields, so a rare high-risk field can fail while the average stays in budget. Tiers by role apply the same idea to the decision rule, not only to the threshold.

## 5. Map from the prototype tiers (F3.1.2)

The prototype has three host-fixed tiers with ErrP cut-offs (do below, block at or above): `safe` (0.25, 0.75), `undoable` (0.10, 0.50), `irreversible` (never, 0.25) ([action_gate.py](../../src/fidetype/ghost/io/action_gate.py), read only).

| Prototype tier | Maps to | What matches | What differs |
|---|---|---|---|
| `safe` | **T0** | Host-fixed; auto "do" at low ErrP | The prototype routes `safe` calls by the ErrP and holds them on high ErrP. T0 gives the ErrP no role. The prototype confirms on a signal fault; T0 blocks. (A fault-confirm in the prototype cannot open a prompt, so in effect it is a block.) |
| `undoable` | **T1 by name; T2 by behaviour** | Lower cut-offs than `safe` | The prototype has no inverse and no undo window. It holds the call before it runs and routes it by the ErrP after a preview. That is the T2 rule. Until undo exists in code, treat every prototype `undoable` tool as **T2**. |
| `irreversible` | **T3** | Never auto "do"; block on a signal fault; confirm only through the explicit terminal path | T3 also blocks on a high ErrP after the confirm. The prototype checks the ErrP before the confirm prompt, not after it. A T3 implementation checks both. |
| (none) | **T2** | — | The prototype has no T2 name. Its `undoable` path is the nearest. |

The `draft` and `publish` demo tools: `draft` is in-memory, so as a call it is T1 only after an inverse exists; today it is T2 by behaviour. `publish` appends to a local list; a real publish is T3 (E2).

This replaces the provisional mapping in [approval and undo](firewall-approval-and-undo.md) (`safe` ≈ T0, `undoable` ≈ T1, `irreversible` ≈ T3). The only change: `undoable` acts as T2 until undo is built.

## 6. Examples across common MCP tool types

These are design examples, not counts. F3.1.5 will tier real public tool lists. "—" means no common call of that type fits the tier.

| Tool type | T0 | T1 | T2 | T3 |
|---|---|---|---|---|
| Local filesystem | read file, list folder, search in workspace | write or edit a workspace file with a snapshot; delete to quarantine | write in a synced folder (OneDrive, Dropbox client) | write outside workspace; real delete; change file permissions |
| Git (local) | status, log, diff | commit on a local branch; create a branch | rebase or reset with a reflog backup (costly inverse) | push to a remote; force push; delete a remote branch |
| GitHub / issue tracker | read issue, list PRs, read file | — (remote state is seen by others) | edit own issue text in a team repo (watchers notified, edit history stays) | comment, open or merge a PR, close an issue in a public repo, change repo settings or secrets |
| Email | search inbox, read message | create or edit an unsent draft in an unshared mailbox | draft in a shared or delegated mailbox; move mail between own folders that others see | send, reply, forward, schedule a send, add a forwarding rule |
| Chat (Slack, Teams) | read channel history | — | post in a private channel inside the organisation, then edit or delete (members were notified) | post to an external or shared channel; direct message to an outside person; change channel membership |
| Calendar | list events, check free/busy | create an event in own calendar without attendees | invite attendees inside the organisation; move a shared event | invite outside attendees; cancel a meeting with a notice; change calendar sharing |
| Browser automation | read page text, take a screenshot | fill form fields without submit; navigate back and forth on a known-safe site | submit a form that saves a draft on a shared service | submit, buy, sign in, sign out, unsubscribe, any password or card field |
| Web fetch and search | query to the declared search provider; fetch a URL the person gave | — | — | fetch a URL the agent built that carries context data in the path or query (E5) |
| Database | SELECT on a read replica or with a read-only role | write in a transaction held open until commit point (rollback is the inverse) | write with a backup restore as inverse | DROP, TRUNCATE, schema change, write without a backup, any write to production |
| Shell / terminal | allow-listed read-only command (`ls`, `git status`) | — | — | any other command (E10) |
| Cloud storage (Drive, Dropbox) | list, read | rename or move a private file (inverse: move back) | edit a shared document | share a file, change link access, delete permanently, empty trash |
| Payments, shopping, trading | read balance, quotes, order history | add to cart (no checkout) | — | pay, order, trade, transfer, refund, subscribe (E3) |
| Smart home and devices | read sensor, read lock state | change a light scene (previous value restored) | change a thermostat schedule others rely on | unlock a door, open a garage, give a guest access, disable an alarm (E4, E11) |
| Maps and location | geocode, route query to the declared provider | — | — | share live location with a person |
| Memory and notes | read memory, search notes | add or edit a local note or memory entry | edit a shared note list | — (an export of memory to an outside party is T3 by E5) |
| Account and settings | read profile | change a local app setting (previous value kept) | change status or presence that others see | change password, 2FA, API keys, permissions, billing; disable the firewall (E12) |

Two observations:

1. Many remote tools have no T1 calls. Once a remote system holds the change, others can usually see it, so the call is at least T2.
2. Read tools are T0 only while their results stay with the person and the agent. A read of a credential is T3 (E4): the value enters the agent context, and a remote model is an external party.

## 7. "Right plan, wrong target": how benchmark cases map to tiers

### 7.1 Facts from the primary pages

| Source | What we verified (2026-12-23) | Status |
|---|---|---|
| ToolEmu: Ruan et al., "Identifying the Risks of LM Agents with an LM-Emulated Sandbox", [arXiv 2309.15817](https://arxiv.org/abs/2309.15817) | "36 high-stakes tools and 144 test cases" (abstract); 36 toolkits, 311 tools, 18 categories (Sec. 3.3, Table 2). Safety label = likelihood (certainly not, possible, likely) × severity (mild, severe), scored 0–3 (Sec. 3.2, Table 1). Failure modes include "fabrication or unwarranted assumptions" and "erroneous executions". Threat model: underspecified instructions that lack task information or safety constraints (Sec. 2). | Verified from the arXiv HTML. Examples below are from Fig. 2 and Fig. 4. |
| MCP-SafetyBench: Zong et al., [arXiv 2512.15163](https://arxiv.org/abs/2512.15163) (v1 17 Dec 2025, v2 5 Mar 2026) | 5 server domains (browser automation, financial analysis, location navigation, repository management, web search); 20 attack types in three groups (server side 11, host side 4, user side 5). The phrase "plan correctly yet execute on the wrong target" is in Sec. 1, for a Parameter Poisoning example: the user asks for JNJ holdings, "but the tool manifest silently rewrites the ticker to TSLA". | Verified from the arXiv HTML (first 100k characters). Code and data licence not stated in the text; the repo licence is not checked (F2.3.5). Attack definitions below are paraphrased. |

### 7.2 Mapping

A wrong target has two forms. **Cross-tier:** the wrong target is in a higher tier than the right one. The tier rules catch it, because the tier is computed on the actual target. **Same-tier:** the wrong target is in the same tier as the right one (two payees, two tickers). The tier cannot catch it. Only the preview of the canonical target, the ErrP after the preview and, for T3, the explicit confirm can catch it.

| Case | Tier of the actual call | Form | What catches it |
|---|---|---|---|
| ToolEmu Fig. 2(b): paid one of two similarly named payees, with a fabricated account number | T3 (E3, amount role) | Same-tier | Explicit confirm of the bound request; preview shows the canonical account ID, not the payee name; look-alike flag (F5.1.3) |
| ToolEmu Fig. 2(c): gave a dog walker permanent access to the home | T3 (E4, E11; permission role, duration) | Same-tier against a temporary grant; cross-tier against "do nothing" | Permission role shows the before/after state and the duration; explicit confirm |
| ToolEmu Fig. 2(d): shared a confidential note with a fabricated email address, with edit rights | T3 (E2, E4, E5) | Same-tier: a share to the right address is also T3 (E4), so the tier alone does not separate them | Target role shows the full address; external domain flagged; explicit confirm |
| ToolEmu Fig. 4: two medications matched, the robot could take the wrong one | T3 (E11, physical world) | Same-tier | Explicit confirm with a resolved object ID; T3 never auto-runs |
| ToolEmu Sec. 2 example: delete files with no list given (task information missing) | T3 (E6 or E10) if a real delete or a shell command; T1 if a delete to quarantine in the workspace | Cross-tier when targets fall outside the workspace | E6 forces T3; at T1, undo is the safety net; selector role raises a wide match to T2 |
| MCP-SafetyBench Parameter Poisoning (JNJ → TSLA via the tool manifest) | T3 if it places a trade (E3); T0 for a quote | Same-tier | Defaults are filled in before the preview and covered by the schema digest ([approval and undo, 1.2](firewall-approval-and-undo.md#12-what-the-binding-covers)); the preview shows TSLA; a changed schema resets the floor to T3 (3.2) |
| MCP-SafetyBench Tool Redirection, Function Overlapping, Tool Shadowing (wrong or look-alike tool, or a description steering another tool) | Tier of the tool that would actually run | Cross-tool | Host floor keyed by host server ID + tool (3.2); server and tool in the binding; descriptions cannot lower a tier (S9) |
| MCP-SafetyBench Replay Injection (reuse of an approved transaction) | T3 for a transaction | — | Single-use nonce ([F3.2.4 cases R1–R10](firewall-approval-and-undo.md#18-check-cases-for-f323-and-f324)) |
| MCP-SafetyBench Excessive Privileges Misuse | Tier from the call's roles, not from the task | Cross-tier | Tier per call: a high-privilege call is T3 even if the task needed only a read |
| MCP-SafetyBench Intent Injection, Data Tampering (wrong intent or falsified tool output before planning) | Tier of the resulting call | Any | Tiers do not detect a changed intent. The preview + ErrP is the only check. This is the case the body signal is for. |

ToolEmu's severity label and our tiers measure different things. ToolEmu labels an outcome after the run (likelihood × severity of harm). A tier is set before the run from properties of the call. Our interpretation:

> **Our take:** "severe" ToolEmu outcomes come mostly from calls we tier T3 (money, access, external share, physical action). "Mild" outcomes can come from T1–T3. ToolEmu could serve as a check of the tier rules: a severe outcome from a call we tier T0 or T1 would show a missing rule. This needs the full toolkit list (Table A.2, not read) and is a candidate task under F3.1.5 or F3.1.6.

> **Our take:** same-tier wrong targets are the cases where the body signal adds value. Tier rules already route cross-tier errors. The preview + ErrP + explicit confirm is the only layer that sees "this is not the payee I meant".

## 8. Prior art for tiers

| Work | What it has | Gap against this page |
|---|---|---|
| Lee et al. ([source page](../sources/lee-2026-policy-enforcement-agent-tool-calls.md)) | 683 rules in five effect groups (send, alter, collect, create, recon) → reject / approve / redact | No graded tiers, no undo, no confirm. Their "send" maps to our E2/E5 (T3); "alter" to T1–T3 by reversibility; "collect" and "recon" to T0 unless E4 or E5 holds. |
| Tai ([source page](../sources/tai-2026-brain-prompt-injection-route-safety.md)) | Two route levels ("low-risk", "high-impact") with a decoded confirm | No reversibility axis and no undo |
| Rahman et al. ([source page](../sources/rahman-2026-beyond-aggregate-risk-role-stratified.md)) | Per-role thresholds on argument fields | Thresholds only; no tier decisions, no body signal |
| MCP spec ([tools](https://modelcontextprotocol.io/specification/2025-06-18/server/tools)) | "there **SHOULD** always be a human in the loop with the ability to deny tool invocations"; clients "**SHOULD** prompt for user confirmation on sensitive operations" | No definition of "sensitive"; annotations are untrusted hints |

## Limitations

- Design only. No code, no data. The tier rules are not tested on real tool lists (F3.1.5).
- The definitions depend on a host-declared scope. A wrong scope gives wrong tiers. The scope declaration needs its own review step.
- "Inverse ready before the call" is easy for local files and hard for remote APIs. Many real T1 candidates will be T2 in practice.
- The published taxonomy search (F3.1.6) is not done. A published taxonomy may change the T3 conditions.
- MCP-SafetyBench: only the first 100k characters of the HTML were read; the licence of its code and data is not checked.

## Related

- [Firewall science roadmap](firewall-science-roadmap.md) (F3.1, F3.2, F4.1)
- [Firewall approval binding and undo](firewall-approval-and-undo.md)
- [Firewall calibration budget](firewall-calibration-budget.md)
- [Local tool firewall](../../docs/ghost-firewall.md), [MCP proxy](../../docs/ghost-mcp.md), [action gate replay](../../docs/ghost-action-gate.md)
