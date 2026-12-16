# Fidetype launch drafts

**Hold all drafts for the owner.** Only the owner can decide to post or send them. No outreach is approved here.

Before use, check the [adoption plan](../../wiki/questions/roadmap-standard.md#p10-adoption-plan) and [contact waves](../../wiki/questions/partner-targets.md#order-of-contact). Verify the public demo and benchmark, get a fresh check of the README quickstart and confirm the paper milestone for the planned launch. Keep any later wave requirements, including a reply or public adopter before the AAC company approach. Recheck links and community rules on the day. Use only public organizational channels for direct notes.

## Community posts

### NeurotechX

How much of a decoder's score survives when you replace the signal with noise? Even the length of a recording can give away part of the answer.

Fidetype's [no-brain audit](https://zhangzibo.github.io/fidetype/docs/no-brain-audit.html) compares noise at the original duration with noise at another item's duration. If you work with EEG or EMG, what other clue would you remove before trusting the score?

### OpenBCI forum

Could a missed packet change which letters a decoder appears to get right? Fidetype reads OpenBCI GUI recordings and checks for jumps in the sample index. We're checking replay timing here. We haven't tested a live Cyton or Ganglion board.

For those who replay recordings, how do you check that markers still line up after a gap? Here's [what the reader handles](https://zhangzibo.github.io/fidetype/docs/device-support.html).

### BCI Society

Two decoders can make equally few wrong automatic entries. One might simply stay silent more often.

Fidetype's [benchmark](https://zhangzibo.github.io/fidetype/benchmark/) reports how often a decoder commits text and how often those commits are wrong. These are offline comparisons on public recordings. When reporting results for a new participant, which measure of withheld text would you want alongside accuracy?

### Hacker News

**Show HN: Fidetype – What does a neural text decoder type without a signal?**

Open the [browser demo](https://zhangzibo.github.io/fidetype/demo/) and press **Play**. Watch the grey previews and the text typed automatically. A simulated decoder can propose fluent words even with a flat input. The guard can type, offer a choice or wait.

The demo is synthetic. The [leaderboard](https://zhangzibo.github.io/fidetype/benchmark/leaderboard.html) covers offline tests on public recordings. What would you try to make the guard accept a bad guess?

### BCI or machine learning subreddit

**Can a decoder score well by guessing how long a sentence is?**

I'm working on Fidetype, an open-source toolkit for checking what a neural text decoder learns from the signal. One [audit control](https://zhangzibo.github.io/fidetype/docs/no-brain-audit.html) swaps in another trial's signal and context. Another keeps the original context and changes the duration of the noise input.

If a model still scores well on noise, what would you check before crediting the language model?

### Neurotech or accessibility Discord

Would you know which words a typing app had actually entered? Try **Show all** in this [simulated typing demo](https://zhangzibo.github.io/fidetype/demo/). Which cue would help you tell a suggestion from text the app already typed?

## Direct contact notes

### UC Davis Neuroprosthetics Lab

**Subject: Checking the Brain-to-Text '25 copy task**

Fidetype's [benchmark](https://zhangzibo.github.io/fidetype/benchmark/) groups copy-task trials by day when estimating uncertainty. Could you check whether that grouping captures the day-to-day changes a reader should consider? We'd like to flag any limits on interpreting this single-participant result.

### Stanford NPTL / BrainGate

**Subject: Reviewing the handwriting test split**

Our [handwriting benchmark](https://zhangzibo.github.io/fidetype/benchmark/) holds out the last three sessions. Does that split leave any repeated prompts that a language model could exploit? A pointer to the relevant public protocol section would help us explain what the score measures.

### Nokia Bell Labs

**Subject: Checking typing pauses in KT-sEMG**

Fidetype evaluates [KT-sEMG typing bursts](https://zhangzibo.github.io/fidetype/benchmark/). A pause might reveal a word boundary even when the muscle signal is uninformative. Which timing cues would you preserve in a control that replaces the muscle signal with noise?

### Toronto sEMG typing team

**Subject: Separating session changes from new typists**

Our [Toronto benchmark](https://zhangzibo.github.io/fidetype/benchmark/) groups composed sentences by participant for uncertainty estimates. We'd like to distinguish performance on another session from performance on someone the decoder has never seen. Which split would you recommend for that second question?

### Lab Streaming Layer maintainers

**Subject: Aligning a typing decision with its source signal**

Fidetype can send a decoder's decisions back over [Lab Streaming Layer](https://zhangzibo.github.io/fidetype/docs/lsl.html). We've tested the connection on one computer. For a decoder that emits NeuralTextStream, how would you check that a delayed decision still lines up with the right signal segment after clock correction across two computers?

### OpenBCI developers

**Subject: Checking the Ganglion sample index on replay**

Our [recording reader](https://zhangzibo.github.io/fidetype/docs/device-support.html) uses sample indices to detect gaps. We haven't verified the Ganglion index rule. Could you point us to a public example or specification showing the expected index sequence at rollover? We'd use it to design a synthetic replay test.

### AAC app developers

**Subject: Keeping suggestions out of spoken text**

Fidetype's [AAC bridge](https://zhangzibo.github.io/fidetype/docs/aac-bridge.html) passes committed text to a communication app and keeps unconfirmed choices out. We have a synthetic replay example. Testing with AAC users is still pending.

Would a replay with a suggestion followed by an automatic commit help you test your app? Where should the user confirm that they want the app to speak the text?
