# T12 v2 and the speed needed to beat the no-BCI reference

**Independently reviewed on 2026-12-17.** This is post-hoc arithmetic
on published aggregates at `5633c2c3`. It changes no study, card, ranking
or decision rule. No trial data or new model outputs enter the calculation.

**The current top choices cannot beat 4.003056 WPM by changing which
whole sentences the guard accepts.** Even free, perfect selection would
give at most 3.590386 WPM. The relevant decoder accuracy here is the
share of reference words in exactly correct top-choice sentences. It is
5.762% on this track. Beating the reference requires at least 6.561%,
even under optimistic assumptions. A usable guard may need much more.

## What the two cards identify

Use `safe_wpm_v02` in the [guard card](../../benchmark/results/v0.2/b2t24-t12__t12v2__guard.json)
and [always-commit card](../../benchmark/results/v0.2/b2t24-t12__t12v2__always-commit.json).
The [original comparison](../2026-11-16-p6-02-scorer/results.md) and
[input controls](results.md) establish that both policies use the same
top choices across 880 trials. Neither card has prefix commits.

| Policy | Commits | Exactly correct | Credited words | Evidence |
|---|---:|---:|---:|---|
| Track guard | 17 | 8 | 44 | Certified at alpha 0.05, delta 0.1. Both neural CER controls and the zero-input commit check passed. |
| Always commit | 880 | 61 | 317 | No certificate. The zero-input commit check failed. This row counts available exact matches only. |

The [scorer](../../src/fidetype/benchmark/safe_wpm.py) credits all words
of a correct complete sentence after normalization and none on a wrong
one. All trials contribute neural time, including offers. The guard's
44 words divided by 88.291333 neural minutes, 4.168421 correction minutes
and 0.681667 reading minutes combined give 0.472400 safe WPM. The reference
is the card's gaze-typing model, not a measured comparison with a user.

## Necessary decoder accuracy

Let T = 5297.48 neural seconds, R = 4.0030557677616505 reference WPM,
K = number of correct whole-sentence commits and W = their word count.
Assume one commit per selected trial. Under the adopted reading cost,
each such commit takes another 0.5 seconds plus 0.3 seconds per word.
Ignoring all wrong commits and their costs gives an upper bound.

```text
speed <= 60 W / (T + 0.5 K + 0.3 W)
speed > R requires W > R (T + 0.5 K) / (60 - 0.3 R)
```

- Any positive score requires K at least one. Thus at least **361 of
  5,502 words** must be in exact top choices. The decoder supplies only
  317, a shortfall of at least 44. This lower bound does not assume a
  particular sentence length distribution. It need not be attainable.
- At K = 61, beating R requires **363 words**. Selecting the observed
  61 exact sentences and rejecting every error would yield 3.507232 WPM.
  Even dropping all reading time gives only 60 × 317 / T = 3.590386 WPM.
  Neither hypothetical rate is a certificate.
- For a conditional sentence target, hold the mean length of exact
  sentences at L = 317 / 61 = 5.197 words and assume perfect selection.
  Then K must exceed R T / ((60 - 0.3 R) L - 0.5 R). The first integer
  above that threshold is **70 of 880 (7.955%)**, versus 61 of 880
  (6.932%) observed. This is a mean-length approximation. For actual
  integer totals at K = 70, 363 words fall short and 364 clear the
  arithmetic threshold. Use the full reference precision.

Longer exact sentences can lower the required count. Missed exact
sentences and accepted errors can raise the decoder requirement. The
aggregates cannot identify a unique sentence accuracy, CER or WER target
for a future certified guard. The bound excludes new top choices,
rescoring, partial credit and changes to the trial set or time budget.
The [400-trial prefix comparison](../2026-12-17-t12-prefix/results.md)
uses a different evaluation and cannot substitute for this track.

## Roadmap interpretation

The [P14-14 criterion](../../wiki/questions/roadmap-standard.md#p14-14-t12-safe-wpm-above-the-no-bci-reference)
first requires a stronger-decoder track entry with certification status,
alpha 0.05, controls and the reference. Its second sentence allows a
numerical explanation in place of exceeding the reference. I read that
alternative as applying to the speed outcome. The original T12 v2 entry
is the baseline named in the gap. This calculation explains its limit
but supplies no stronger entry or evidence about a new guard.

## Reproduce from the repository root

The following uses only the two public JSON files and the standard library.

```python
import json
import math
from pathlib import Path
def card(policy):
    path = Path(f"benchmark/results/v0.2/b2t24-t12__t12v2__{policy}.json")
    return json.loads(path.read_text(encoding="utf-8"))["safe_wpm_v02"]

a, g = card("always-commit"), card("guard")
assert a["n_commits"] == a["n_trials"] == g["n_trials"] == 880
for key in ("total_words", "minutes_neural", "no_bci_wpm"):
    assert a[key] == g[key]
assert a["n_prefix_commits"] == g["n_prefix_commits"] == 0
T, R = 60 * g["minutes_neural"], g["no_bci_wpm"]
r = g["reading_cost"]
b, c = r["read_s_per_commit"], r["read_s_per_word"]
W, K = a["committed_correct_words"], a["n_correct_commits"]
def speed(w, k):
    return 60 * w / (T + b*k + c*w)

def need(k):
    return math.floor(R * (T + b*k) / (60 - R*c)) + 1

L = W / K
k_min = math.floor(R*T / ((60 - R*c)*L - R*b)) + 1
print(need(70), speed(363, 70), speed(364, 70))
print(T, R, W, K, W/a["total_words"], K/a["n_trials"])
print(60*W/T, speed(W,K), need(1), need(K), need(1)/a["total_words"])
print(L, k_min, k_min/a["n_trials"], speed((k_min-1)*L,k_min-1), speed(k_min*L,k_min))
print(g["committed_correct_words"] / (T/60 + g["minutes_correction"] + r["minutes_reading"]))
```
