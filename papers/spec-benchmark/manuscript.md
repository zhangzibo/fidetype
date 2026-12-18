# What character error rate leaves out when a decoder can offer text

*Technical manuscript draft · NeuralTextStream 0.1 and Fidetype benchmark tracks 0.2*

## Abstract

A neural text decoder can return the same sentence to two applications. One application may insert it immediately while the other asks the user to choose. How much can the frequency of wrong automatic insertions change when the first candidate stays fixed? We examined four archived score cards for 816 attempted-speech trials from one participant. All four policies had a pooled character error rate of 3.09%. Always inserting the first candidate produced 158 wrong commits. Three policies that could offer a choice produced 33 to 40 wrong commits and offered a choice on 411 to 452 trials. Among sentences committed automatically, 9.07% to 9.88% were wrong under those three policies. The distinction between errors per opportunity and errors per commit explains how a policy can fall below 5% on the former while exceeding it on the latter. The comparison concerns selection among fixed outputs. All four cards failed the overall decoder controls.

## 1. Research question

Character error rate (CER) measures the edits required to recover reference text. A single substitution in a long sentence contributes little to pooled CER. The same substitution can make an entire automatic insertion wrong. A policy can also defer that insertion while leaving the candidate unchanged.

We ask whether a reader can recover the frequency of wrong automatic insertions from CER alone on a fixed trial inventory. A second question concerns the cost of deferral. How many correct automatic insertions disappear when a policy reduces wrong commits? We use a descriptive comparison of archived outputs. We fit no policy and select no threshold from the test results.

## 2. From a stream to a scored action

The [specification index](../../spec/README.md) distinguishes the released NeuralTextStream (NTS) 0.1 specification from the 1.0 release candidate. We use the [0.1 specification](../../spec/neuraltextstream-v0.1.md), including its development extensions. The frame core represents distributions over a declared vocabulary. Section 3.5 describes a discrete decision with a label, time and score semantics. A strength score can express order without a probability interpretation. Section 3.6 describes ranked text hypotheses. A producer can identify a revision and indicate whether it considers the text final.

Finality answers whether the decoder may change the hypothesis. The application still needs a rule for acting on it. The [benchmark submission format](../../docs/benchmark-submission.md) associates each scored unit with a ranked list and an action. A commit inserts text automatically, an offer presents choices, and an abstention withholds text. The benchmark calls the last action a withhold in its decision counts. The [scorer](../../src/fidetype/benchmark/scoring.py) uses the first candidate for CER across all three actions.

These distinctions set the scope of the evidence. The cards identify their inputs as NTS-derived rows in the 0.2 submission format. Each records stream conformance as unchecked. An aggregate card cannot establish that an upstream stream respected revision ordering, that the score was well calibrated, or that an application actually delivered the text.

## 3. Materials and methods

### 3.1 Inventory and policy selection

We used the [attempted-speech copy track](../../docs/benchmark-tracks.md) from Brain-to-Text 2025. The [track definition](../../src/fidetype/benchmark/tracks.py) restricts the inventory to the 125,000-word vocabulary condition. Within each recording day, the first half in file order supplies calibration and the second half supplies evaluation. There were 812 calibration trials and 816 test trials across 14 days. The source data carry a [CC0 dedication](../../LICENSES/DATA.md). This analysis uses only aggregate results.

We included all four full-coverage entries for the published sentence output in the [0.2 results directory](../../benchmark/results/v0.2/). We excluded entries that decode a new sentence or cover a subset of trials. The [original comparison](../../experiments/2026-11-17-p6-02b-v02-entries/results.md) documents the input and control construction. In the [submission producer](../../experiments/2026-11-17-p6-02b-v02-entries/run.py), the function `rows_at` applies each threshold to shared outputs. It retains the first candidate on both branches. This code establishes the fixed-candidate comparison. Equal aggregate CER alone would allow different errors on different trials.

The baseline always commits the first candidate. The three gates use a [shared commit score](../../experiments/2026-11-17-p6-02b-v02-entries/run.py#L121-L143). Each [commits when the score equals or exceeds its threshold](../../experiments/2026-11-17-p6-02b-v02-entries/run.py#L157-L169). Below threshold, every fallback in these test data was an offer. The [policy inputs](../../experiments/2026-11-17-p6-02b-v02-entries/run.py#L252-L269) identify the original fitted gate as `lam_old`. The producer reused that threshold without retuning. The [published-output settings and reproduction check](../../experiments/2026-11-17-p6-02b-v02-entries/results.md#L18-L25) give thresholds of 0.6717 for conformal risk control (CRC) and 0.72 for Learn then Test (LTT).

The original gate carries no formal risk guarantee. The [calibration analysis](../../experiments/2026-11-11-m2-13-conformal/results.md#L37-L41) defines two distinct claims under their respective assumptions. CRC targets an expected marginal wrong-commit risk of at most 0.05, averaging over calibration samples and a new trial. LTT targets a probability of at least 0.90 over calibration samples that the selected rule's wrong-commit risk is at most 0.05. Both claims use all opportunities as the denominator.

The [chronological comparison](../../experiments/2026-11-11-m2-13-conformal/results.md#L77-L87) reports more errors later in the day at the same confidence and treats the earlier-to-later split as nonexchangeable. It also distinguishes the original gate (0.0441 wrong commits per trial) from a separate plug-in retune (0.0490). The 36 wrong commits in the table below come from the original gate. The observed rates are descriptive. [Neither guarantee is established for this split](../../experiments/2026-11-11-m2-13-conformal/results.md#L17-L20).

### 3.2 Estimands

Let $N$ be the number of scored trials, $C$ the number of committed sentences and $W$ the number of wrong commits. Each trial contributes one action. We consider complete sentences throughout. A commit is wrong if the normalized sentence differs from the normalized reference. Pooled CER is the sum of character edit distances between first candidates and references divided by the total number of reference characters.

For $C > 0$, the following identity separates the frequency of acting from the error rate conditional on acting.

$$
\frac{W}{N} = \frac{C}{N}\,\frac{W}{C}.
$$

If the policy never commits, the left side is zero and the conditional error rate is undefined. Correct automatic insertions equal $C-W$. In these entries every commit uses the same first candidate and every other action is an offer. Subtracting each policy's wrong and correct commit counts from the corresponding baseline counts therefore gives the numbers of incorrect and correct first candidates diverted to offers. This calculation requires no assumption about the user's response to an offer.

We report the cards' 95% percentile intervals from 2,000 bootstrap draws over recording days with seed zero. The scorer resamples days and pools the resulting trial counts. The intervals describe each policy separately. We do not estimate uncertainty for policy differences from the separate endpoints.

## 4. Results

Each row links to its source card. Rates are percentages. Brackets contain 95% intervals. All four cards cover the same 816 trials and report zero withholds.

| Policy | Commits | Offers | Wrong commits | Wrong per trial (%) | Wrong among commits (%) |
|---|---:|---:|---:|---:|---:|
| [Always commit](../../benchmark/results/v0.2/b2t25-t15__published__always-commit.json) | 816 | 0 | 158 | 19.36 [14.55, 25.36] | 19.36 [14.55, 25.36] |
| [Original fitted gate](../../benchmark/results/v0.2/b2t25-t15__published__trust.json) | 386 | 430 | 36 | 4.41 [2.76, 6.70] | 9.33 [5.76, 14.22] |
| [CRC](../../benchmark/results/v0.2/b2t25-t15__published__crc.json) | 405 | 411 | 40 | 4.90 [3.03, 7.30] | 9.88 [6.09, 14.85] |
| [LTT](../../benchmark/results/v0.2/b2t25-t15__published__ltt.json) | 364 | 452 | 33 | 4.04 [2.43, 6.30] | 9.07 [5.41, 14.19] |

CER was 3.09% [2.17, 4.14] in every row. The baseline committed 658 correct sentences. The original fitted gate committed 350, CRC committed 365 and LTT committed 331. Under CRC, the 411 offers therefore included 118 incorrect first candidates and 293 correct ones. Under LTT, the corresponding counts were 125 and 327. A reader who saw only the reduction in wrong commits would miss the larger change in correct automatic insertions.

The CRC and LTT cards both flag a day with 9 wrong commits in 50 trials (18%). Both pooled estimates fall below 5%, and both pooled intervals extend above 5%. The day bootstrap intervals quantify variation across the observed days. They cannot establish either [calibration guarantee](../../docs/trust-guarantee.md). A pooled target supplies no per-day ceiling.

## 5. Controls and limits

The producer kept the published sentence fixed while permuting the score frames or supplying near-uniform scores to the gate. Consequently, both CER control gaps were zero under every policy. The baseline committed on every near-uniform trial. The other three policies committed on none. They passed the null-commit check, yet all four entries carry the overall status `scored: controls failed`. The controls can reveal a gate response to altered scores. They cannot show how the original decoder would behave on absent neural input.

The denominator is a prompted sentence opportunity. These cards cannot estimate false activations per hour of idle recording. An offer also leaves the eventual selection, correction effort and completion time unresolved. The archive covers one participant and 14 recording days. Resampling those days cannot quantify variation across people. No comparison here establishes an advantage for a policy in live use.

## 6. Reproducing the aggregate comparison

The four linked cards at repository revision `836b6979` contain the inputs to the table. Their `rerun` blocks identify scorer version 0.2 and the same [split manifest](../../src/fidetype/benchmark/splits/tracks-v0.2/b2t25-t15.json). The following audit uses the Python standard library from the repository root. It reads the four score cards only. It prints each policy's action counts, wrong count, two error rates with intervals, CER with its interval and correct commit count.

```python
import json
from pathlib import Path

root = Path("benchmark/results/v0.2")
digests = set()
for policy in ("always-commit", "trust", "crc", "ltt"):
    path = root / f"b2t25-t15__published__{policy}.json"
    card = json.loads(path.read_text(encoding="utf-8"))
    digests.add(card["rerun"]["track"]["digest"])
    d, m = card["decisions"], card["metrics"]
    n, c = d["n_units"], d["commit"]
    assert n == card["coverage"]["n_covered"] == 816
    assert c + d["offer"] == n and d["withhold"] == 0
    w = round(n * m["wrong_commit_rate"]["value"])
    assert abs(w / n - m["wrong_commit_rate"]["value"]) < 1e-12
    assert abs(w / c - m["error_among_commits"]["value"]) < 1e-12

    def percent(key):
        x = m[key]
        lo, hi = x["ci"]
        return f"{100*x['value']:.2f} [{100*lo:.2f}, {100*hi:.2f}]"

    print(policy, c, d["offer"], w, percent("wrong_commit_rate"),
          percent("error_among_commits"), percent("cer"), c - w)
assert len(digests) == 1
```

This audit checks the published arithmetic. To recompute the intervals one would need the original unit outputs, cluster assignments and reference text. The cards identify the reproduction level as `rescore`. The [submission guide](../../docs/benchmark-submission.md) describes local truth preparation and scoring. The aggregate files alone cannot reconstruct the decoder or validate the trial assignments.

## 7. Conclusion

On this inventory, one CER corresponded to four distinct wrong-commit rates. A useful comparison needs the action counts and both error denominators alongside the candidate metric. The action counts reveal how often the system deferred correct text. The control results identify which part of the system the comparison could test. Together they support a narrow conclusion about selecting fixed sentences for automatic insertion.
