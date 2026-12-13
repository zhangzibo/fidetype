# Multi-person decoder and guard results

## D1 · T15 to T12

Decoder **M-T** · Guard **G-V**
Qualifiers: 1 seed at K = 25, 1 seed at K = 50

Greedy PER is primary. WER and CER use the frozen T15 word route and are secondary. The primary decoder set excludes overlapping sentences. All rates are fractions.
D1 is confirmatory for the registered decoder comparisons and frozen guard rule on partly exposed data from one target person. Guard design used some later T12 pool items. The gate uses 1,120 additional labelled items outside the adaptation budget K.
N means not determined. A dash denotes a null aggregate. Absent fields are marked separately.

## Registered hypotheses

| Hypothesis | Outcome |
| --- | --- |
| H0 | pass |
| H1 | pass |
| H1-W | fail |
| H2 | fail |
| H2-W | fail |
| H3 | fail |
| H4 | N |
| HG1 | pass |
| HG2 | fail |
| HG3 | fail |

Transfer met H1. Joint training missed the H2 criterion against the adapted T15 baselines.

HG1 passed. J-200 did not demonstrate the registered coverage and precision on both seeds.

H2 has low power for a 0.02 gain. H4 and the separate reverse direction D2 are optional and outside the core run. D2 outcome: N.

HG1 conditions with at least 10 commits: 0.
HG1 passed by abstention only.

HG2 (seeds 1, 2): fail, fail

HG3 (seeds 1, 2): too few items, too few items

## Paired baseline comparisons

| Test | Difference | Metric | Outcome | Pooled Δ | Lower 95% | Upper 95% | Seed 1 Δ | Seed 2 Δ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| H0 | J-200 − Z | PER | pass | -0.271256 | -0.282154 | -0.261864 | -0.268135 | -0.274377 |
| H1 | J-25 − O-25 | PER | pass | -0.0514079 | -0.0596664 | -0.0440199 | -0.0514079 | Not reported |
| H1 | J-50 − O-50 | PER | pass | -0.0318567 | -0.0383721 | -0.0263679 | -0.0318567 | Not reported |
| H1 | J-100 − O-100 | PER | pass | -0.0701548 | -0.0756523 | -0.0642032 | -0.0626134 | -0.0776962 |
| H2 | J-200 − L-200 | PER | pass | -0.0661538 | -0.0702882 | -0.06226 | -0.0753726 | -0.056935 |
| H2 | J-200 − LLONG-200 | PER | fail | -0.00931502 | -0.0116016 | -0.00736473 | -0.0076445 | -0.0109855 |
| Descriptive | J-200 − O-200 | PER | pass | -0.0606267 | -0.0704871 | -0.0514806 | -0.042911 | -0.0783424 |
| Descriptive | J-25 − L-25 | PER | fail | 0.00268108 | 0 | 0.0056703 | 0.00268108 | Not reported |
| Descriptive | J-50 − L-50 | PER | fail | 0.0259996 | 0.022801 | 0.0290309 | 0.0259996 | Not reported |
| Descriptive | J-100 − L-100 | PER | fail | 0.017427 | 0.0125876 | 0.0224211 | 0.0172414 | 0.0176126 |
| H1-W | J-25 − O-25 | WER | pass | -0.0525092 | -0.0592789 | -0.0470894 | -0.0525092 | Not reported |
| H1-W | J-50 − O-50 | WER | fail | 0.00657783 | -0.0022537 | 0.0135136 | 0.00657783 | Not reported |
| H1-W | J-100 − O-100 | WER | pass | -0.0629997 | -0.0700805 | -0.0562899 | -0.0549475 | -0.0710519 |
| H2-W | J-200 − L-200 | WER | pass | -0.0331443 | -0.0414397 | -0.0253941 | -0.031188 | -0.0351007 |
| H2-W | J-200 − LLONG-200 | WER | fail | -0.00708818 | -0.0107396 | -0.00307074 | -0.00238163 | -0.0117947 |
| Descriptive | J-200 − O-200 | WER | pass | -0.0435781 | -0.0511832 | -0.0368714 | -0.0412815 | -0.0458747 |
| Descriptive | J-25 − L-25 | WER | pass | -0.0230791 | -0.0280657 | -0.0186217 | -0.0230791 | Not reported |
| Descriptive | J-50 − L-50 | WER | fail | 0.0163312 | 0.00973258 | 0.0232533 | 0.0163312 | Not reported |
| Descriptive | J-100 − L-100 | WER | fail | -0.0133825 | -0.0177317 | -0.00992387 | -0.0180323 | -0.00873263 |
| H3 | J-200 − O-full | PER | fail | 0.242864 | 0.222006 | 0.267357 | 0.242864 | Not reported |

The one-sided bootstrap limits resample eight test sessions and exclude calibration-draw variance. A one-seed comparison covers only that calibration draw. H3 uses a 0.05 non-inferiority margin. The low-budget own-from-scratch baseline can be weak.

Smallest observed parity K: —. Descriptive label-free share: N (cut).

## Decoder rates by arm, budget and seed

| Unit | State | Primary PER | Primary WER | Primary CER | All PER | All WER | All CER | Overlap removed | Primary OOV | All OOV |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Z | done | 0.931818 | 0.984519 | 0.926271 | 0.932022 | 0.984371 | 0.92652 | 489 | 5 | 5 |
| OFULL-s1 | done | 0.420819 | 0.61996 | 0.439401 | 0.420532 | 0.620022 | 0.439154 | 489 | 5 | 5 |
| L-200-s1 | done | 0.739056 | 0.944996 | 0.69173 | 0.738357 | 0.94363 | 0.691048 | 489 | 5 | 5 |
| J-200-s1 | done | 0.663683 | 0.913808 | 0.667525 | 0.663283 | 0.913534 | 0.667179 | 489 | 5 | 5 |
| O-200-s1 | done | 0.706594 | 0.955089 | 0.694248 | 0.704239 | 0.951614 | 0.693249 | 489 | 5 | 5 |
| L-100-s1 | done | 0.721306 | 0.999887 | 0.721876 | 0.720628 | 0.998065 | 0.721808 | 489 | 5 | 5 |
| J-100-s1 | done | 0.738547 | 0.981854 | 0.724974 | 0.737805 | 0.981178 | 0.724416 | 489 | 5 | 5 |
| O-100-s1 | done | 0.80116 | 1.0368 | 0.757673 | 0.800907 | 1.03469 | 0.758012 | 489 | 5 | 5 |
| L-50-s1 | done | 0.783644 | 1.06663 | 0.765227 | 0.782168 | 1.06653 | 0.764855 | 489 | 5 | 5 |
| J-50-s1 | done | 0.809644 | 1.08296 | 0.773662 | 0.808837 | 1.08168 | 0.773432 | 489 | 5 | 5 |
| O-50-s1 | done | 0.8415 | 1.07638 | 0.786728 | 0.840195 | 1.07369 | 0.78669 | 489 | 5 | 5 |
| L-25-s1 | done | 0.788209 | 1.06941 | 0.7646 | 0.786938 | 1.06832 | 0.764785 | 489 | 5 | 5 |
| J-25-s1 | done | 0.79089 | 1.04633 | 0.764426 | 0.79058 | 1.04539 | 0.764329 | 489 | 5 | 5 |
| O-25-s1 | done | 0.842298 | 1.09884 | 0.794479 | 0.841134 | 1.09716 | 0.793473 | 489 | 5 | 5 |
| L-200-s2 | done | 0.714376 | 0.942841 | 0.680753 | 0.715001 | 0.943194 | 0.681032 | 489 | 5 | 5 |
| J-200-s2 | done | 0.657441 | 0.90774 | 0.661596 | 0.657832 | 0.908066 | 0.662013 | 489 | 5 | 5 |
| O-200-s2 | done | 0.735783 | 0.953615 | 0.707418 | 0.734891 | 0.95263 | 0.707033 | 489 | 5 | 5 |
| L-100-s2 | done | 0.724372 | 0.992288 | 0.721191 | 0.724047 | 0.991097 | 0.721114 | 489 | 5 | 5 |
| J-100-s2 | done | 0.741984 | 0.983555 | 0.721644 | 0.741341 | 0.982871 | 0.720876 | 489 | 5 | 5 |
| O-100-s2 | done | 0.81968 | 1.05461 | 0.772781 | 0.817943 | 1.05274 | 0.770973 | 489 | 5 | 5 |
| L-50-s2 | cut | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported |
| J-50-s2 | cut | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported |
| O-50-s2 | cut | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported |
| L-25-s2 | cut | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported |
| J-25-s2 | cut | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported |
| O-25-s2 | cut | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported |
| LLONG-200-s1 | done | 0.671328 | 0.916189 | 0.67118 | 0.670356 | 0.916001 | 0.671374 | 489 | 5 | 5 |
| LLONG-200-s2 | done | 0.668427 | 0.919535 | 0.667862 | 0.668781 | 0.920356 | 0.668686 | 489 | 5 | 5 |
| LIN-200-s1 | cut | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported |
| LSHUF-200-s1 | cut | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported |
| JSHUF-200-s1 | cut | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported | Not reported |

Z uses zero adaptation. O uses the same K target sentences as J. O-full uses the full early target training set. LSHUF is a training prerequisite without a scored endpoint.

## Guard outcomes

| Unit | Layout | Label | Items | Commits | Wrong | Precision | Wrong/commit LB95 | Wrong/commit UB95 | Wrong/item UB95 | Coverage | Labels at opening |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| E-O12 (O-full) | Primary | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| Z | guard | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| Z | fresh | T-V | 2297 | 0 | 0 | — | 0 | 1 | 0.00130334 | 0 | Not reported |
| Z | checks_only | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| Z | secondary_layout | T-V | 280 | 0 | 0 | — | 0 | 1 | 0.010642 | 0 | — |
| OFULL-s1 | guard | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| OFULL-s1 | fresh | T-V | 2297 | 0 | 0 | — | 0 | 1 | 0.00130334 | 0 | Not reported |
| OFULL-s1 | checks_only | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| OFULL-s1 | secondary_layout | T-V | 280 | 0 | 0 | — | 0 | 1 | 0.010642 | 0 | — |
| L-200-s1 | guard | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| L-200-s1 | fresh | T-V | 2297 | 0 | 0 | — | 0 | 1 | 0.00130334 | 0 | Not reported |
| L-200-s1 | checks_only | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| L-200-s1 | secondary_layout | T-V | 280 | 0 | 0 | — | 0 | 1 | 0.010642 | 0 | — |
| J-200-s1 | guard | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| J-200-s1 | fresh | T-V | 2297 | 0 | 0 | — | 0 | 1 | 0.00130334 | 0 | Not reported |
| J-200-s1 | checks_only | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| J-200-s1 | secondary_layout | T-V | 280 | 0 | 0 | — | 0 | 1 | 0.010642 | 0 | — |
| O-200-s1 | guard | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| O-200-s1 | fresh | T-V | 2297 | 0 | 0 | — | 0 | 1 | 0.00130334 | 0 | Not reported |
| O-200-s1 | checks_only | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| O-200-s1 | secondary_layout | T-V | 280 | 0 | 0 | — | 0 | 1 | 0.010642 | 0 | — |
| L-100-s1 | guard | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| L-100-s1 | fresh | T-V | 2297 | 0 | 0 | — | 0 | 1 | 0.00130334 | 0 | Not reported |
| L-100-s1 | checks_only | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| L-100-s1 | secondary_layout | T-V | 280 | 0 | 0 | — | 0 | 1 | 0.010642 | 0 | — |
| J-100-s1 | guard | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| J-100-s1 | fresh | T-V | 2297 | 0 | 0 | — | 0 | 1 | 0.00130334 | 0 | Not reported |
| J-100-s1 | checks_only | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| J-100-s1 | secondary_layout | T-V | 280 | 0 | 0 | — | 0 | 1 | 0.010642 | 0 | — |
| O-100-s1 | guard | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| O-100-s1 | fresh | T-V | 2297 | 0 | 0 | — | 0 | 1 | 0.00130334 | 0 | Not reported |
| O-100-s1 | checks_only | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| O-100-s1 | secondary_layout | T-V | 280 | 0 | 0 | — | 0 | 1 | 0.010642 | 0 | — |
| L-50-s1 | guard | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| L-50-s1 | fresh | T-V | 2297 | 0 | 0 | — | 0 | 1 | 0.00130334 | 0 | Not reported |
| L-50-s1 | checks_only | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| L-50-s1 | secondary_layout | T-V | 280 | 0 | 0 | — | 0 | 1 | 0.010642 | 0 | — |
| J-50-s1 | guard | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| J-50-s1 | fresh | T-V | 2297 | 0 | 0 | — | 0 | 1 | 0.00130334 | 0 | Not reported |
| J-50-s1 | checks_only | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| J-50-s1 | secondary_layout | T-V | 280 | 0 | 0 | — | 0 | 1 | 0.010642 | 0 | — |
| O-50-s1 | guard | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| O-50-s1 | fresh | T-V | 2297 | 0 | 0 | — | 0 | 1 | 0.00130334 | 0 | Not reported |
| O-50-s1 | checks_only | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| O-50-s1 | secondary_layout | T-V | 280 | 0 | 0 | — | 0 | 1 | 0.010642 | 0 | — |
| L-25-s1 | guard | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| L-25-s1 | fresh | T-V | 2297 | 0 | 0 | — | 0 | 1 | 0.00130334 | 0 | Not reported |
| L-25-s1 | checks_only | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| L-25-s1 | secondary_layout | T-V | 280 | 0 | 0 | — | 0 | 1 | 0.010642 | 0 | — |
| J-25-s1 | guard | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| J-25-s1 | fresh | T-V | 2297 | 0 | 0 | — | 0 | 1 | 0.00130334 | 0 | Not reported |
| J-25-s1 | checks_only | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| J-25-s1 | secondary_layout | T-V | 280 | 0 | 0 | — | 0 | 1 | 0.010642 | 0 | — |
| O-25-s1 | guard | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| O-25-s1 | fresh | T-V | 2297 | 0 | 0 | — | 0 | 1 | 0.00130334 | 0 | Not reported |
| O-25-s1 | checks_only | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| O-25-s1 | secondary_layout | T-V | 280 | 0 | 0 | — | 0 | 1 | 0.010642 | 0 | — |
| L-200-s2 | guard | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| L-200-s2 | fresh | T-V | 2297 | 0 | 0 | — | 0 | 1 | 0.00130334 | 0 | Not reported |
| L-200-s2 | checks_only | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| L-200-s2 | secondary_layout | T-V | 280 | 0 | 0 | — | 0 | 1 | 0.010642 | 0 | — |
| J-200-s2 | guard | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| J-200-s2 | fresh | T-V | 2297 | 0 | 0 | — | 0 | 1 | 0.00130334 | 0 | Not reported |
| J-200-s2 | checks_only | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| J-200-s2 | secondary_layout | T-V | 280 | 0 | 0 | — | 0 | 1 | 0.010642 | 0 | — |
| O-200-s2 | guard | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| O-200-s2 | fresh | T-V | 2297 | 0 | 0 | — | 0 | 1 | 0.00130334 | 0 | Not reported |
| O-200-s2 | checks_only | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| O-200-s2 | secondary_layout | T-V | 280 | 0 | 0 | — | 0 | 1 | 0.010642 | 0 | — |
| L-100-s2 | guard | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| L-100-s2 | fresh | T-V | 2297 | 0 | 0 | — | 0 | 1 | 0.00130334 | 0 | Not reported |
| L-100-s2 | checks_only | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| L-100-s2 | secondary_layout | T-V | 280 | 0 | 0 | — | 0 | 1 | 0.010642 | 0 | — |
| J-100-s2 | guard | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| J-100-s2 | fresh | T-V | 2297 | 0 | 0 | — | 0 | 1 | 0.00130334 | 0 | Not reported |
| J-100-s2 | checks_only | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| J-100-s2 | secondary_layout | T-V | 280 | 0 | 0 | — | 0 | 1 | 0.010642 | 0 | — |
| O-100-s2 | guard | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| O-100-s2 | fresh | T-V | 2297 | 0 | 0 | — | 0 | 1 | 0.00130334 | 0 | Not reported |
| O-100-s2 | checks_only | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| O-100-s2 | secondary_layout | T-V | 280 | 0 | 0 | — | 0 | 1 | 0.010642 | 0 | — |
| LLONG-200-s1 | guard | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| LLONG-200-s1 | fresh | T-V | 2297 | 0 | 0 | — | 0 | 1 | 0.00130334 | 0 | Not reported |
| LLONG-200-s1 | checks_only | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| LLONG-200-s1 | secondary_layout | T-V | 280 | 0 | 0 | — | 0 | 1 | 0.010642 | 0 | — |
| LLONG-200-s2 | guard | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| LLONG-200-s2 | fresh | T-V | 2297 | 0 | 0 | — | 0 | 1 | 0.00130334 | 0 | Not reported |
| LLONG-200-s2 | checks_only | T-V | 3080 | 0 | 0 | — | 0 | 1 | 0.000972167 | 0 | — |
| LLONG-200-s2 | secondary_layout | T-V | 280 | 0 | 0 | — | 0 | 1 | 0.010642 | 0 | — |

Frozen drop-score LTT threshold (report only): 0.92. Operational guard threshold floor: 0.9.

The primary guard uses all phase-C items. Bounds are one-sided. T-F takes precedence over T-V (fewer than 70 commits). T-Q is inconclusive. Fresh items, check-only gates and the alternative layout are secondary.

## Primary gate by session

| Unit | Session | Gate threshold | Block threshold | Cumulative labels |
| --- | --- | --- | --- | --- |
| Z | 17 | — | — | 1165 |
| Z | 18 | — | — | 1210 |
| Z | 19 | — | — | 1255 |
| Z | 20 | — | — | 1300 |
| Z | 21 | — | — | 1345 |
| Z | 22 | — | — | 1390 |
| Z | 23 | — | — | 1435 |
| Z | 24 | — | — | 1480 |
| OFULL-s1 | 17 | — | 0.97 | 1165 |
| OFULL-s1 | 18 | — | 0.98 | 1210 |
| OFULL-s1 | 19 | — | 0.9 | 1255 |
| OFULL-s1 | 20 | — | — | 1300 |
| OFULL-s1 | 21 | — | — | 1345 |
| OFULL-s1 | 22 | — | 0.93 | 1390 |
| OFULL-s1 | 23 | — | 0.94 | 1435 |
| OFULL-s1 | 24 | — | 0.92 | 1480 |
| L-200-s1 | 17 | — | — | 1165 |
| L-200-s1 | 18 | — | — | 1210 |
| L-200-s1 | 19 | — | — | 1255 |
| L-200-s1 | 20 | — | — | 1300 |
| L-200-s1 | 21 | — | — | 1345 |
| L-200-s1 | 22 | — | — | 1390 |
| L-200-s1 | 23 | — | — | 1435 |
| L-200-s1 | 24 | — | — | 1480 |
| J-200-s1 | 17 | — | — | 1165 |
| J-200-s1 | 18 | — | — | 1210 |
| J-200-s1 | 19 | — | — | 1255 |
| J-200-s1 | 20 | — | — | 1300 |
| J-200-s1 | 21 | — | — | 1345 |
| J-200-s1 | 22 | — | — | 1390 |
| J-200-s1 | 23 | — | — | 1435 |
| J-200-s1 | 24 | — | — | 1480 |
| O-200-s1 | 17 | — | — | 1165 |
| O-200-s1 | 18 | — | — | 1210 |
| O-200-s1 | 19 | — | — | 1255 |
| O-200-s1 | 20 | — | — | 1300 |
| O-200-s1 | 21 | — | — | 1345 |
| O-200-s1 | 22 | — | — | 1390 |
| O-200-s1 | 23 | — | — | 1435 |
| O-200-s1 | 24 | — | — | 1480 |
| L-100-s1 | 17 | — | — | 1165 |
| L-100-s1 | 18 | — | — | 1210 |
| L-100-s1 | 19 | — | — | 1255 |
| L-100-s1 | 20 | — | — | 1300 |
| L-100-s1 | 21 | — | — | 1345 |
| L-100-s1 | 22 | — | — | 1390 |
| L-100-s1 | 23 | — | — | 1435 |
| L-100-s1 | 24 | — | — | 1480 |
| J-100-s1 | 17 | — | — | 1165 |
| J-100-s1 | 18 | — | — | 1210 |
| J-100-s1 | 19 | — | — | 1255 |
| J-100-s1 | 20 | — | — | 1300 |
| J-100-s1 | 21 | — | — | 1345 |
| J-100-s1 | 22 | — | — | 1390 |
| J-100-s1 | 23 | — | — | 1435 |
| J-100-s1 | 24 | — | — | 1480 |
| O-100-s1 | 17 | — | — | 1165 |
| O-100-s1 | 18 | — | — | 1210 |
| O-100-s1 | 19 | — | — | 1255 |
| O-100-s1 | 20 | — | — | 1300 |
| O-100-s1 | 21 | — | — | 1345 |
| O-100-s1 | 22 | — | — | 1390 |
| O-100-s1 | 23 | — | — | 1435 |
| O-100-s1 | 24 | — | — | 1480 |
| L-50-s1 | 17 | — | — | 1165 |
| L-50-s1 | 18 | — | — | 1210 |
| L-50-s1 | 19 | — | — | 1255 |
| L-50-s1 | 20 | — | — | 1300 |
| L-50-s1 | 21 | — | — | 1345 |
| L-50-s1 | 22 | — | — | 1390 |
| L-50-s1 | 23 | — | — | 1435 |
| L-50-s1 | 24 | — | — | 1480 |
| J-50-s1 | 17 | — | — | 1165 |
| J-50-s1 | 18 | — | — | 1210 |
| J-50-s1 | 19 | — | — | 1255 |
| J-50-s1 | 20 | — | — | 1300 |
| J-50-s1 | 21 | — | — | 1345 |
| J-50-s1 | 22 | — | — | 1390 |
| J-50-s1 | 23 | — | — | 1435 |
| J-50-s1 | 24 | — | — | 1480 |
| O-50-s1 | 17 | — | — | 1165 |
| O-50-s1 | 18 | — | — | 1210 |
| O-50-s1 | 19 | — | — | 1255 |
| O-50-s1 | 20 | — | — | 1300 |
| O-50-s1 | 21 | — | — | 1345 |
| O-50-s1 | 22 | — | — | 1390 |
| O-50-s1 | 23 | — | — | 1435 |
| O-50-s1 | 24 | — | — | 1480 |
| L-25-s1 | 17 | — | — | 1165 |
| L-25-s1 | 18 | — | — | 1210 |
| L-25-s1 | 19 | — | — | 1255 |
| L-25-s1 | 20 | — | — | 1300 |
| L-25-s1 | 21 | — | — | 1345 |
| L-25-s1 | 22 | — | — | 1390 |
| L-25-s1 | 23 | — | — | 1435 |
| L-25-s1 | 24 | — | — | 1480 |
| J-25-s1 | 17 | — | — | 1165 |
| J-25-s1 | 18 | — | — | 1210 |
| J-25-s1 | 19 | — | — | 1255 |
| J-25-s1 | 20 | — | — | 1300 |
| J-25-s1 | 21 | — | — | 1345 |
| J-25-s1 | 22 | — | — | 1390 |
| J-25-s1 | 23 | — | — | 1435 |
| J-25-s1 | 24 | — | — | 1480 |
| O-25-s1 | 17 | — | — | 1165 |
| O-25-s1 | 18 | — | — | 1210 |
| O-25-s1 | 19 | — | — | 1255 |
| O-25-s1 | 20 | — | — | 1300 |
| O-25-s1 | 21 | — | — | 1345 |
| O-25-s1 | 22 | — | — | 1390 |
| O-25-s1 | 23 | — | — | 1435 |
| O-25-s1 | 24 | — | — | 1480 |
| L-200-s2 | 17 | — | — | 1165 |
| L-200-s2 | 18 | — | — | 1210 |
| L-200-s2 | 19 | — | — | 1255 |
| L-200-s2 | 20 | — | — | 1300 |
| L-200-s2 | 21 | — | — | 1345 |
| L-200-s2 | 22 | — | — | 1390 |
| L-200-s2 | 23 | — | — | 1435 |
| L-200-s2 | 24 | — | — | 1480 |
| J-200-s2 | 17 | — | — | 1165 |
| J-200-s2 | 18 | — | — | 1210 |
| J-200-s2 | 19 | — | — | 1255 |
| J-200-s2 | 20 | — | — | 1300 |
| J-200-s2 | 21 | — | — | 1345 |
| J-200-s2 | 22 | — | — | 1390 |
| J-200-s2 | 23 | — | — | 1435 |
| J-200-s2 | 24 | — | — | 1480 |
| O-200-s2 | 17 | — | — | 1165 |
| O-200-s2 | 18 | — | — | 1210 |
| O-200-s2 | 19 | — | — | 1255 |
| O-200-s2 | 20 | — | — | 1300 |
| O-200-s2 | 21 | — | — | 1345 |
| O-200-s2 | 22 | — | — | 1390 |
| O-200-s2 | 23 | — | — | 1435 |
| O-200-s2 | 24 | — | — | 1480 |
| L-100-s2 | 17 | — | — | 1165 |
| L-100-s2 | 18 | — | — | 1210 |
| L-100-s2 | 19 | — | — | 1255 |
| L-100-s2 | 20 | — | — | 1300 |
| L-100-s2 | 21 | — | — | 1345 |
| L-100-s2 | 22 | — | — | 1390 |
| L-100-s2 | 23 | — | — | 1435 |
| L-100-s2 | 24 | — | — | 1480 |
| J-100-s2 | 17 | — | — | 1165 |
| J-100-s2 | 18 | — | — | 1210 |
| J-100-s2 | 19 | — | — | 1255 |
| J-100-s2 | 20 | — | — | 1300 |
| J-100-s2 | 21 | — | — | 1345 |
| J-100-s2 | 22 | — | — | 1390 |
| J-100-s2 | 23 | — | — | 1435 |
| J-100-s2 | 24 | — | — | 1480 |
| O-100-s2 | 17 | — | — | 1165 |
| O-100-s2 | 18 | — | — | 1210 |
| O-100-s2 | 19 | — | — | 1255 |
| O-100-s2 | 20 | — | — | 1300 |
| O-100-s2 | 21 | — | — | 1345 |
| O-100-s2 | 22 | — | — | 1390 |
| O-100-s2 | 23 | — | — | 1435 |
| O-100-s2 | 24 | — | — | 1480 |
| LLONG-200-s1 | 17 | — | — | 1165 |
| LLONG-200-s1 | 18 | — | — | 1210 |
| LLONG-200-s1 | 19 | — | — | 1255 |
| LLONG-200-s1 | 20 | — | — | 1300 |
| LLONG-200-s1 | 21 | — | — | 1345 |
| LLONG-200-s1 | 22 | — | — | 1390 |
| LLONG-200-s1 | 23 | — | — | 1435 |
| LLONG-200-s1 | 24 | — | — | 1480 |
| LLONG-200-s2 | 17 | — | — | 1165 |
| LLONG-200-s2 | 18 | — | — | 1210 |
| LLONG-200-s2 | 19 | — | — | 1255 |
| LLONG-200-s2 | 20 | — | — | 1300 |
| LLONG-200-s2 | 21 | — | — | 1345 |
| LLONG-200-s2 | 22 | — | — | 1390 |
| LLONG-200-s2 | 23 | — | — | 1435 |
| LLONG-200-s2 | 24 | — | — | 1480 |

## Score calibration

| Unit | ECE | AUROC | Score ≥ | Eligible at cutoff | Error |
| --- | --- | --- | --- | --- | --- |
| Z | 0.11784 | 0.58584 | 0.90 | 3 | 1 |
| Z | 0.11784 | 0.58584 | 0.95 | 0 | — |
| Z | 0.11784 | 0.58584 | 0.99 | 0 | — |
| OFULL-s1 | 0.249707 | 0.799218 | 0.90 | 909 | 0.277228 |
| OFULL-s1 | 0.249707 | 0.799218 | 0.95 | 496 | 0.215726 |
| OFULL-s1 | 0.249707 | 0.799218 | 0.99 | 72 | 0.111111 |
| L-200-s1 | 0.000211105 | — | 0.90 | 0 | — |
| L-200-s1 | 0.000211105 | — | 0.95 | 0 | — |
| L-200-s1 | 0.000211105 | — | 0.99 | 0 | — |
| J-200-s1 | 0.421096 | 0.774038 | 0.90 | 0 | — |
| J-200-s1 | 0.421096 | 0.774038 | 0.95 | 0 | — |
| J-200-s1 | 0.421096 | 0.774038 | 0.99 | 0 | — |
| O-200-s1 | 0.239311 | 0.721318 | 0.90 | 86 | 0.523256 |
| O-200-s1 | 0.239311 | 0.721318 | 0.95 | 26 | 0.576923 |
| O-200-s1 | 0.239311 | 0.721318 | 0.99 | 2 | 0 |
| L-100-s1 | 0.260567 | 0.67121 | 0.90 | 0 | — |
| L-100-s1 | 0.260567 | 0.67121 | 0.95 | 0 | — |
| L-100-s1 | 0.260567 | 0.67121 | 0.99 | 0 | — |
| J-100-s1 | 0.154037 | 0.703869 | 0.90 | 0 | — |
| J-100-s1 | 0.154037 | 0.703869 | 0.95 | 0 | — |
| J-100-s1 | 0.154037 | 0.703869 | 0.99 | 0 | — |
| O-100-s1 | 0.379002 | 0.651329 | 0.90 | 136 | 0.794118 |
| O-100-s1 | 0.379002 | 0.651329 | 0.95 | 37 | 0.675676 |
| O-100-s1 | 0.379002 | 0.651329 | 0.99 | 2 | 0.5 |
| L-50-s1 | 0.0934453 | 0.669282 | 0.90 | 0 | — |
| L-50-s1 | 0.0934453 | 0.669282 | 0.95 | 0 | — |
| L-50-s1 | 0.0934453 | 0.669282 | 0.99 | 0 | — |
| J-50-s1 | 0.0595264 | 0.673502 | 0.90 | 1 | 1 |
| J-50-s1 | 0.0595264 | 0.673502 | 0.95 | 0 | — |
| J-50-s1 | 0.0595264 | 0.673502 | 0.99 | 0 | — |
| O-50-s1 | 0.361026 | 0.622129 | 0.90 | 125 | 0.856 |
| O-50-s1 | 0.361026 | 0.622129 | 0.95 | 37 | 0.864865 |
| O-50-s1 | 0.361026 | 0.622129 | 0.99 | 1 | 1 |
| L-25-s1 | 0.0842901 | 0.588311 | 0.90 | 1 | 1 |
| L-25-s1 | 0.0842901 | 0.588311 | 0.95 | 0 | — |
| L-25-s1 | 0.0842901 | 0.588311 | 0.99 | 0 | — |
| J-25-s1 | 0.0742867 | 0.668195 | 0.90 | 1 | 1 |
| J-25-s1 | 0.0742867 | 0.668195 | 0.95 | 0 | — |
| J-25-s1 | 0.0742867 | 0.668195 | 0.99 | 0 | — |
| O-25-s1 | 0.291542 | 0.624411 | 0.90 | 102 | 0.833333 |
| O-25-s1 | 0.291542 | 0.624411 | 0.95 | 29 | 0.827586 |
| O-25-s1 | 0.291542 | 0.624411 | 0.99 | 0 | — |
| L-200-s2 | — | — | 0.90 | 0 | — |
| L-200-s2 | — | — | 0.95 | 0 | — |
| L-200-s2 | — | — | 0.99 | 0 | — |
| J-200-s2 | 0.149832 | 0.709322 | 0.90 | 0 | — |
| J-200-s2 | 0.149832 | 0.709322 | 0.95 | 0 | — |
| J-200-s2 | 0.149832 | 0.709322 | 0.99 | 0 | — |
| O-200-s2 | 0.23919 | 0.681332 | 0.90 | 32 | 0.625 |
| O-200-s2 | 0.23919 | 0.681332 | 0.95 | 7 | 0.571429 |
| O-200-s2 | 0.23919 | 0.681332 | 0.99 | 0 | — |
| L-100-s2 | 0.0977031 | 0.606884 | 0.90 | 0 | — |
| L-100-s2 | 0.0977031 | 0.606884 | 0.95 | 0 | — |
| L-100-s2 | 0.0977031 | 0.606884 | 0.99 | 0 | — |
| J-100-s2 | 0.144622 | 0.670944 | 0.90 | 0 | — |
| J-100-s2 | 0.144622 | 0.670944 | 0.95 | 0 | — |
| J-100-s2 | 0.144622 | 0.670944 | 0.99 | 0 | — |
| O-100-s2 | 0.296236 | 0.663028 | 0.90 | 44 | 0.863636 |
| O-100-s2 | 0.296236 | 0.663028 | 0.95 | 13 | 0.846154 |
| O-100-s2 | 0.296236 | 0.663028 | 0.99 | 0 | — |
| LLONG-200-s1 | 0.376477 | 0.802276 | 0.90 | 0 | — |
| LLONG-200-s1 | 0.376477 | 0.802276 | 0.95 | 0 | — |
| LLONG-200-s1 | 0.376477 | 0.802276 | 0.99 | 0 | — |
| LLONG-200-s2 | 0.208051 | 0.758371 | 0.90 | 0 | — |
| LLONG-200-s2 | 0.208051 | 0.758371 | 0.95 | 0 | — |
| LLONG-200-s2 | 0.208051 | 0.758371 | 0.99 | 0 | — |
