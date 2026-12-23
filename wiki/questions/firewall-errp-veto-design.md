---
title: "Firewall ErrP veto: hold budget, salient preview, veto rule (design)"
type: question
tags: [firewall, agent-safety, errp, error-detection, eeg, timing, preview, design, internal]
sources: [hou-error-encoding]
updated: 2026-12-23
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Firewall ErrP veto: hold budget, salient preview, veto rule (design)

Design only. No code changed. This page does three tasks of the [firewall roadmap](firewall-science-roadmap.md#f5-the-errp-veto):

| Task | Subject | Section |
|---|---|---|
| F5.1.2 | Hold budget: timing table, target about 1 s | [1](#1-hold-budget-f512) |
| F5.1.3 | Salient preview: design note with text mock-ups | [2](#2-salient-preview-f513) |
| F5.5.1 | Rule: a veto routes to confirm or undo, never to an alternative action | [3](#3-the-veto-rule-f551) |

Inputs: [ErrP false alarms results](firewall-errp-false-alarms-results.md) (always on: FAIL; per preview at OP-5: 5.3 % false vetoes, 60.6 % of errors caught, 3.2 false vetoes per hour at 60 previews per hour), [replay harness event clock](firewall-replay-harness.md#11-event-clock), [approval and undo](firewall-approval-and-undo.md), [risk tiers](firewall-risk-tiers.md), [local tool firewall](../../docs/ghost-firewall.md), [screen timing tool](../../docs/ghost-photodiode.md).

Status labels used on this page:

| Label | Meaning |
|---|---|
| **measured** | A number from a run in this repo, with a link |
| **derived** | Computed from measured numbers in this repo; not a direct measurement |
| **design** | A value we set; no measurement can be wrong about it |
| **assumption** | Not measured by us. A placeholder until a measurement replaces it |
| **verified** | A claim checked against the local copy of the primary source |
| **reported** | A claim we did not check against the primary source |

---

## 1. Hold budget (F5.1.2)

### 1.1 Clock points

The prototype reads the marker t0 after the host preview callback returns `True` ([firewall, step 2](../../docs/ghost-firewall.md#connect-a-local-host)). The person cannot see the preview at t0. The screen shows it later, at t_v = t0 + d, where d is the display delay. The EEG device adds its own delay before the samples carry a stamp. The ErrP starts at t_v, not at t0.

| Point | Definition |
|---|---|
| t0 | Marker. The firewall reads the shared clock after the preview callback returns. |
| d | Offset from the marker to the brain response time on the EEG stamps: display delay plus device delay (section 1.3) |
| t_v = t0 + d | Preview visible, on the EEG time axis |
| t_v … t_v + 0.80 s | Event window. The detector reads 0–0.70 s of it ([harness](firewall-replay-harness.md#11-event-clock)) |
| t_v + 0.80 s + p | Score available. p = transport + scoring + transfer + decision |
| t_v + 1.05 s | Latest valid score (0.80 s window + 0.25 s dispatch limit). Later is `late`, a signal fault |

### 1.2 Timing table

Times are from the moment the preview is visible (t_v), except row 1.

| # | Part | Budget | Status and evidence | Depends on |
|---|---|---|---|---|
| 1 | **Display + device offset d** (marker → light on screen → sample stamp in the EEG stream) | Correct by the measured mean. Jitter ≤ 10 ms (session check limit). Placeholder d ≤ 100 ms until measured. | **Not measured on hardware.** The [photodiode tool](../../docs/ghost-photodiode.md) recovers a known offset from generated traces only: 37 ms with 10 flashes, 40 ms with 100 flashes. Real path: [G5.3.1](ghost-science-roadmap.md) is `blocked` on the kit ([P21-15, P21-16](ghost-kit-buying-guide.md), `externally_blocked`). The 100 ms placeholder is an **assumption**. | Monitor refresh (one frame is 16.7 ms at 60 Hz), compositor and v-sync, GPU queue, monitor input lag, where the host stamps the marker (before or after present), Bluetooth packets, board buffer, the BrainFlow-to-LSL clock map |
| 2 | **ErrP event window** | 0.80 s (detector reads 0–0.70 s) | **design** (F5.1.1 prototype). The 0.70 s cut ends before the online colour feedback in Iwane S2 and S3 ([entity](../entities/iwane-2023-errp-multisession.md#caveats)). The 200–800 ms ErrP range is **reported** ([roadmap F5 known facts](firewall-science-roadmap.md#f5-the-errp-veto)). | ErrP latency of the display type; the detector recipe |
| 3 | **Transport** of the last window sample to the host | p95 ≤ 25 ms | **measured**, synthetic board only: BrainFlow Synthetic → LSL, two processes on one PC, transport p50 11.5 ms, p95 21.1 ms ([LSL input](../concepts/lsl-input.md)). Localhost loopback p50 3.5 ms, p95 6.6 ms ([log](../log-2026-11.md)). A real headset over Bluetooth is not measured. | LSL buffer and pull settings, board packet size (Synthetic board: about 16 ms per packet), radio link |
| 4 | **Features and scoring**: linear detrend, 4th-order 10 Hz low-pass (zero phase, on the epoch only), decimate to 64 Hz, xDAWN + tangent space, calibrated p ([`errp.py`](../../src/fidetype/ghost/detectors/errp.py)) | ≤ 20 ms | **Not measured as a single-call time.** **derived** upper bound for batch use: the F5.2.2 run scored 1,047,545 windows in 243 s, including load, fit and bootstrap, so ≤ 0.23 ms per window on average ([run.log](../../experiments/2026-12-23-firewall-errp-false-alarms/results/run.log)). One live call has fixed overhead that a batch hides. | CPU load, Python garbage collection (gen-2 pauses of 80–280 ms were **measured** in the trust layer; the `gc.freeze()` rule there applies here too, [streaming trust layer](../concepts/streaming-trust-layer.md)), channel count, sample rate |
| 5 | **Transfer** of the score to the firewall (contract v1 event) | ≤ 5 ms | Partly **measured**: the collector adds p95 1.07 ms on LSL with heartbeats ([LSL input](../concepts/lsl-input.md)). The firewall event path is not timed. | Same process or IPC; merge window |
| 6 | **Decision**: action gate + dispatch check | ≤ 5 ms | **Not measured.** A comparable pure-Python decision (trust layer, hypothesis route) has p95 0.63 ms (**measured**, other code, [streaming trust layer](../concepts/streaming-trust-layer.md)). | Gate code |
| 7 | **Margin** | rest of the 250 ms dispatch limit (≥ 195 ms) | **design** | Load spikes, GC, a slow headset |

| Total | Value | Status |
|---|---|---|
| Processing p = rows 3–6 | ≤ 55 ms planned, ≤ 250 ms allowed | design |
| Hold from t_v to the decision | about 0.86 s planned (0.80 + 0.055); 1.05 s at most | design |
| Hold from the marker t0 | d + 0.86 s planned; d + 1.05 s at most | d unknown |
| Hold time per hour at 60 previews | about 1 min (60 × about 1 s), plus one confirm per false veto (3.2 per hour at OP-5) | derived; F5.1.4 measures it on the replay |

So the target "about 1 s" holds if p stays far below 250 ms. The unknown part is d.

### 1.3 Design rules for the budget

| Rule | Statement | Reason |
|---|---|---|
| H1 Window starts at t_v | The event window is [t0 + d̂, t0 + d̂ + 0.80 s]. The deadline is t0 + d̂ + 1.05 s. d̂ is the session mean offset from the [100-flash check](../../docs/ghost-photodiode.md#check-a-session). | The ErrP follows what the person sees. With d̂ = 0 and a real d of 50 ms, the detector would read only 0.65 s of the response and the features would shift by 50 ms. |
| H2 Measure the whole path | Feed the photodiode into one EEG channel, so one check covers screen → device → Bluetooth → BrainFlow → LSL ([protocol, open choice 1](ghost-self-recording-protocol.md#open-choices-for-the-owner)). | A sensor on a separate clock cannot see the device delay ([photodiode doc](../../docs/ghost-photodiode.md)). |
| H3 Jitter limit | A session with jitter > 10 ms gets `timing_fail` and no ErrP role. The calls fall back to the "no or bad signal" row of the [tier table](firewall-risk-tiers.md#2-decision-per-tier). | 10 ms is less than one sample at the 64 Hz detector rate (15.6 ms). |
| H4 Unmeasured timing is a flag | Until a session has a d̂, d̂ = 0 and every event carries `timing_unmeasured`. Results with this flag are not live evidence. | The prototype today has no offset term (the event must start at t0). |
| H5 Same offset in training and use | A detector fitted on one display offset and used on another sees shifted features. Record d̂ with each calibration set. | The Iwane markers have their own unknown display offset. |
| H6 Late is a fault | A score after the deadline is `late`. It never extends the hold. | Already the prototype rule ([firewall, step 4](../../docs/ghost-firewall.md#connect-a-local-host)). |

> **Our take:** zero-phase filtering on the epoch only is not a problem for live use. The detector needs the whole window before it scores, so a causal filter would not save time. The filter edge effects are the same in training and use, because both filter each epoch alone.

---

## 2. Salient preview (F5.1.3)

### 2.1 Why salience matters for an observation ErrP

The firewall needs an ErrP to a seen agent action. The person does not act; the person watches. That is an observation ErrP. No study tests observation ErrPs to text or abstract agent actions ([roadmap F5 known facts](firewall-science-roadmap.md#f5-the-errp-veto), **reported**). So the preview must give the brain a clear, single event to compare with what the person expected.

| Finding | Source | Status | What it means for the preview |
|---|---|---|---|
| ErrPs appear when the outcome does not match what the person expected; they also appear when a person watches errors of another person or agent | Chavarriaga, Sobolewski, Millán 2014, sec. 2 | verified | The preview must show the outcome, next to what the person asked for |
| ErrP amplitude is smaller when the person only monitors the device than when the person controls it; attention and engagement change the amplitude | Chavarriaga 2014, sec. 3 (citing Ferrez and Millán 2008, Chavarriaga and Millán 2010, Hajcak 2005) | verified (review); the cited studies are reported | Watching an agent is "monitoring". It starts from the weak case. Salience must pay back some of this loss. |
| With error rates of 40–50 %, ErrPs keep their shape but have lower amplitude | Chavarriaga 2014, sec. 3 | verified (review) | Do not preview calls that need no check (T0). Frequent, low-value previews may weaken the signal. |
| Moving stimuli can put eye-movement (EOG) artefacts into the signal, which can bias decoding | Chavarriaga 2014, sec. 3 | verified | No motion, no scroll, no animation in the preview. Our own data agree: on the Iwane eye-movement files, 62 % of windows fire at OP-5 ([results](firewall-errp-false-alarms-results.md#what-the-numbers-say)). |
| In an intracortical speech BCI, the latest word was **highlighted** (centred in its own row, blue background, larger font), feedback was less frequent, and the person was told to attend to it. Online: 79.5 % correct, 76.5 % of errors caught at 8.5 % false positives. In the standard task, where a language model corrected words as the sentence went on, offline accuracy was 65.7 %. | [Hou et al. 2025](../sources/hou-error-encoding.md), Fig. 4–5 and Methods "Emphasized Feedback Task" | verified | The closest evidence for a highlighted display. **It is confounded**: highlight, lower rate, instructions and a different task changed together. It is intracortical, not EEG. The authors explain the drop by lower subjective importance of each word. |
| Robot-observation ErrPs decode at about 73.8–74.3 % online (Iturrate et al. 2015); a decoder from three other people reached AUC about 0.70 (DelPreto et al. 2018) | [roadmap F5 known facts](firewall-science-roadmap.md#f5-the-errp-veto) | reported | Observation ErrPs exist outside the lab cursor task. Their size for a text preview is unknown. |

> **Our take:** the evidence says "attention and a clear single event help". It does not say how much a highlight adds for an EEG observation ErrP on a text preview. That needs a test with people (later self-recording, externally blocked). Until then, salience is a design choice backed by indirect evidence, not a measured gain.

### 2.2 Design rules

| Rule | Statement | Reason |
|---|---|---|
| S1 One action per preview | One preview shows one call. The next preview waits (single flight, D3 / U4). | Two displays within 800 ms cannot be told apart in the EEG ([approval and undo, U4](firewall-approval-and-undo.md#32-rules)). |
| S2 One focal field | Each preview has one highlighted field: the field whose error costs most (table 2.3). Other fields are visible but plain. | The ErrP is about one bit. It cannot point to the wrong field (section 3). One focus makes the "did that match?" check one comparison. |
| S3 One change at a time | A call that changes more than one place (two file hunks, two recipients changed, several items deleted) shows a count and goes to confirm. It gets no ErrP fast path. | The veto cannot say which change was wrong. |
| S4 Show the request | A small line shows what the person asked for, in the person's words. | The ErrP is a mismatch response. The mismatch must be visible in one glance. |
| S5 Plain words, no raw JSON | Verb + object in plain words. Canonical target next to the display name (full address, absolute path, payee ID), as in the [role table](firewall-risk-tiers.md#4-argument-roles-f313). Flag look-alikes and unknown targets. | A JSON line has no single focal point and needs reading, which smears the response in time. |
| S6 Picture or icon for the target | Contact photo or account logo for people and payees; a fixed icon per action type. | Recognition of a known face or logo needs no reading (**assumption**; no source checked here). |
| S7 Static onset in one frame | The whole preview appears in one frame, at a fixed place and size, centre of the screen. No fade, motion, scroll or progressive rendering. A small timing patch in a fixed corner turns white in the same frame (for H1, H2). | Gives one clean t_v. Avoids EOG artefacts (2.1). |
| S8 Short focal field | The focal field fits one fixation: one number, one name, or one short phrase. | The detector reads 0–0.70 s. Reading a long field moves the moment of noticing past the window (**assumption**). |
| S9 Same frame for every action type | Same box size, brightness and layout grid for all action types. | Otherwise the detector can learn the layout of the risky actions, not the error. |
| S10 Cancel is always visible | A cancel control (key, touch, voice or an independent gesture) is on every preview and every T1 result. | U1 and D2: the ErrP is never the only veto. |

### 2.3 Focal field per action type

| Action | Usual tier ([tiers, section 6](firewall-risk-tiers.md#6-examples-across-common-mcp-tool-types)) | Focal field | What the ErrP window sees |
|---|---|---|---|
| Send email | T3 (send) | Recipient | The confirm screen, shown again after the confirm (post-confirm window) |
| Pay | T3 (any amount, E3) | Amount and currency | The confirm screen, shown again after the confirm |
| Delete | T1 (to quarantine); T3 (real delete) | Count of items and folder | T1: the result, with Undo |
| Calendar invite | T2 (attendees inside the organisation); T3 (outside attendees) | Date and time with time zone | T2: the held preview |
| File write | T1 (workspace with snapshot); T2 (synced folder) | The changed text (one hunk) | T1: the result, with Undo |

### 2.4 Mock-ups

Legend: `>> text <<` is the focal field (larger font, coloured background). `[photo]`, `[logo]` and `[icon: x]` are pictures. The `#` patch in the top right is the timing patch (S7). All names, addresses and amounts are invented.

**Do not do this** (the prototype terminal prompt, as a contrast):

```
call send_email {"to":"anna.berg@example.org","subject":"Q4 report","attach":["q4.pdf"]}
```

**Send email (T3, shown again after the explicit confirm):**

```
+--------------------------------------------------------------#-+
| [icon: mail]  SEND EMAIL                              Tier T3   |
|                                                                 |
|   To:  [photo]  >> Anna Berg <<                                 |
|                 anna.berg@example.org     (in your contacts)    |
|                                                                 |
|   Subject:     Q4 report                                        |
|   Attachment:  q4-report.pdf  (1 file)                          |
|                                                                 |
|   You asked:   "send Anna the Q4 report"                        |
|                                                                 |
|   [ Cancel  (Esc) ]                                             |
+-----------------------------------------------------------------+
```

A look-alike target changes only the second line: `anna.berg@examp1e.org   ! NOT in your contacts, looks like example.org`.

**Pay (T3, shown again after the explicit confirm):**

```
+--------------------------------------------------------------#-+
| [icon: card]  PAY                                     Tier T3   |
|                                                                 |
|   Amount:  >> 49.00 EUR <<                                      |
|                                                                 |
|   To:      [logo]  Example Books Ltd     payee ID ...4821       |
|   From:    Everyday account ...1190                             |
|                                                                 |
|   You asked:   "buy the book I showed you"                      |
|                                                                 |
|   [ Cancel  (Esc) ]                                             |
+-----------------------------------------------------------------+
```

**Delete to quarantine (T1, result shown, undo window open):**

```
+--------------------------------------------------------------#-+
| [icon: bin]   MOVED TO QUARANTINE                     Tier T1   |
|                                                                 |
|   >> 3 files <<  from  workspace/drafts/                        |
|   old-plan.md   notes-1.md   notes-2.md                         |
|                                                                 |
|   You asked:   "clean up the old drafts"                        |
|                                                                 |
|   [ Undo  (Ctrl+Z) ]               commits in 3 s               |
+-----------------------------------------------------------------+
```

**Calendar invite inside the organisation (T2, held preview, about 1 s):**

```
+--------------------------------------------------------------#-+
| [icon: calendar]  INVITE                              Tier T2   |
|                                                                 |
|   When:  >> Tue 5 Jan 2027, 10:00-10:30 CET <<                  |
|                                                                 |
|   Who:   [photo] [photo] [photo]   3 people, all in your org    |
|          Anna Berg, Ben Ode, Chen Li                            |
|   Title: Q4 review                                              |
|                                                                 |
|   You asked:   "set up the Q4 review with my team next Tuesday" |
|                                                                 |
|   [ Cancel  (Esc) ]                                             |
+-----------------------------------------------------------------+
```

**File write in the workspace (T1, result shown, undo window open):**

```
+--------------------------------------------------------------#-+
| [icon: file]  FILE CHANGED                            Tier T1   |
|                                                                 |
|   workspace/notes/plan.md      line 12      (1 change)          |
|                                                                 |
|   -  Deadline: 9 January                                        |
|   +  Deadline: >> 19 January <<                                 |
|                                                                 |
|   You asked:   "move the deadline by ten days"                  |
|                                                                 |
|   [ Undo  (Ctrl+Z) ]               commits in 3 s               |
+-----------------------------------------------------------------+
```

If the write changed two places, the box shows `2 changes` and the call goes to confirm (S3).

---

## 3. The veto rule (F5.5.1)

### 3.1 Rule

> **A high ErrP after a preview or a result routes the call to confirm or undo. It never routes to an alternative action.**

| Tier | On a veto (p ≥ veto threshold, valid and clean window) | Never |
|---|---|---|
| T0 | No ErrP role. No veto. | — |
| T1 | Automatic undo, show "undone", then hold the call for explicit confirm ([approval and undo, 3.1](firewall-approval-and-undo.md#31-timeline)) | Run a changed call |
| T2 | Keep the hold, open explicit confirm | Run a changed call |
| T3 | After the confirm: block, or confirm again with the ErrP shown ([tiers](firewall-risk-tiers.md#2-decision-per-tier)) | Run a changed call |

Sub-rules:

| Rule | Statement |
|---|---|
| V1 No alternative | On a veto, the firewall never builds, picks or dispatches another call (no "second-best" target, amount or tool). If the agent proposes a new call, it is a new attempt: new preview, new event window, new decision ([firewall](../../docs/ghost-firewall.md#connect-a-local-host): every new attempt needs a new preview and event). |
| V2 The agent learns only "held" | The agent receives `held_for_confirmation` (or `undone`), not "the person rejected this" and not the score. The ErrP score is sensitive neural data (F3.4.3) and stays local. |
| V3 Event-locked only | The ErrP is read only in the post-preview window [t_v, t_v + 0.80 s] (detector 0–0.70 s), scored by t_v + 1.05 s. Never always on. |
| V4 Never the only veto | An explicit cancel always exists, independent of the decoded stream (U1, D2). |
| V5 A low ErrP never approves | A low or missing ErrP never confirms, approves or commits by itself (U2, D2). |
| V6 Veto wording | The screen says "Held for your check", not "Error detected". |

### 3.2 Reasons

| # | Reason | Evidence | Status |
|---|---|---|---|
| R1 | **The ErrP does not show how severe an error is.** In a continuous cursor game (10 people), execution errors of 45° and 180° could not be told apart: classification 47.1–50.5 %, no significant effect of severity after correction. The authors suggest the person may have felt both errors as equally severe. (The roadmap line says "discrete errors"; the task had continuous feedback, and the severity test was event-locked to each deflection.) | Spüler and Niethammer 2015, sec. 2.4, 3.1, 3.2, 4.1.1 | verified |
| R2 | **The ErrP does not show what the right action is.** It is a mismatch response: the outcome did not match the expectation. It carries about one bit (error or not). An alternative needs a target, an amount or a tool, which the signal does not hold. | Chavarriaga 2014, sec. 2 | verified (mismatch); "one bit" is **our take** |
| R3 | **False vetoes are common, even event-locked.** At OP-5, 5.3 % of correct previews give a veto (3.2 per hour at 60 previews per hour), and only 60.6 % of errors are caught. A veto that triggers an alternative would turn a false veto on a correct call into a wrong action. A veto that triggers confirm costs one confirm. | [False alarms results](firewall-errp-false-alarms-results.md#main-table) | measured |
| R4 | **Always-on use fails by a wide margin.** 1,437 false vetoes per hour on S2 at OP-5, about 1,500 times the worst published smart-speaker case. So V3. | [False alarms results](firewall-errp-false-alarms-results.md#verdict) | measured |
| R5 | **Users see every false correction.** Some users with good ErrP decoding still preferred a P300 speller without the correction (Perrin et al. 2012). An unasked alternative action is a more visible false correction than a held call. | Chavarriaga 2014, sec. 8 | verified (review); Perrin 2012 is reported |
| R6 | **An alternative would be an approval by a decoded channel.** A decoded channel may cancel, but no decoded channel alone may approve a T2 or T3 call (D1, U3). Running a new call on a veto approves a call the person never saw. | [Risk tiers, D1](firewall-risk-tiers.md#2-decision-per-tier), [approval and undo, U3](firewall-approval-and-undo.md#32-rules) | design |
| R7 | **The ErrP cannot point to the wrong field.** It does not say if the recipient, the amount or the time was wrong. S2 and S3 reduce the problem, but do not solve it. | Follows from R1 and R2 | our take |

> **Contradiction:** Spüler and Niethammer cite earlier work (Bernstein et al. 1995; Falkenstein et al. 1996) where the ErrP amplitude depended on the difference between the expected and the actual feedback. Their own study found no severity effect. Both claims are kept. [F5.5.2](firewall-science-roadmap.md#f55-what-the-veto-can-and-cannot-say) tests the question on the Iwane rotation angles. The rule does not depend on the answer: an amplitude that grows with error size still does not name the right action (R2, R6).

> **Our take:** spellers sometimes use an ErrP to pick the second-best letter ([error-related potentials, uses](../concepts/error-related-potentials.md#how-errps-are-used)). That works because the speller has a small, closed set of options and the next letter is cheap. An agent action space is open, the second-best call is not previewed, and a wrong call can reach other people. So the speller practice does not carry over.

---

## 4. Open points

| Point | Where it goes |
|---|---|
| Measure d and jitter on the real path | G5.3.1 / P21-16 (externally blocked on the kit) |
| Time rows 4–6 as single live calls under load | A later timing card (CPU pinning per the timing rules) |
| Hold time per completed task | F5.1.4 on the replay |
| Does a highlight raise the observation ErrP for agent previews? | Needs people; later self-recording (externally blocked) |
| Does ErrP output scale with error size? | F5.5.2 |
| Does an undo window change attention to previews? | F5.5.3 |

## Sources

- M. Spüler, C. Niethammer, "Error-related potentials during continuous feedback: using EEG to detect errors of different type and severity", *Front. Hum. Neurosci.* 9:155 (2015), doi:[10.3389/fnhum.2015.00155](https://doi.org/10.3389/fnhum.2015.00155), CC BY 4.0. Local copy: `references/papers/spuler_2015_frontnhum_errp_continuous.txt` (git-ignored).
- R. Chavarriaga, A. Sobolewski, J. d. R. Millán, "Errare machinale est: the use of error-related potentials in brain-machine interfaces", *Front. Neurosci.* 8:208 (2014), doi:[10.3389/fnins.2014.00208](https://doi.org/10.3389/fnins.2014.00208), CC BY 4.0. Local copy: `references/papers/chavarriaga_2014_frontneurosci_errare_machinale.txt` (git-ignored).
- [Hou et al. 2025](../sources/hou-error-encoding.md), bioRxiv doi:10.1101/2025.06.07.658426, CC BY-NC-ND 4.0. Local copy: `references/papers/hou_2025_biorxiv_error_encoding.txt` (git-ignored).
- Dubois et al., PoPETs 2020(4), for the 0.95 per hour line: see [false alarms results](firewall-errp-false-alarms-results.md#comparison-line-f523).

Related: [firewall roadmap](firewall-science-roadmap.md#f5-the-errp-veto) · [false alarms results](firewall-errp-false-alarms-results.md) · [replay harness](firewall-replay-harness.md) · [approval and undo](firewall-approval-and-undo.md) · [risk tiers](firewall-risk-tiers.md) · [error-related potentials](../concepts/error-related-potentials.md) · [local tool firewall](../../docs/ghost-firewall.md) · [screen timing](../../docs/ghost-photodiode.md)
