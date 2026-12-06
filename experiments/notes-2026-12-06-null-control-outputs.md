# Per-item null controls in P15 replays

P15-26 saved private per-item outcomes for every held-out control track in its registered hallucination replay. This provides a later P15 example for gap 13. [Roadmap criterion](../wiki/questions/roadmap-standard.md#p15-18-pilots-store-per-item-null-control-outputs) · [P15-26 registration](2026-11-19-p15-26-replication/plan.md#hallucination-protocol-02)

The registration (`39e9419`) specified 300 uniform draws, 300 frame-shuffled draws, and one swapped decision paired with each real evaluation item. The runner (`83448eb`) wrote one row for each real or control decision in the same private file. Each row identified the track, draw, signal and language trial, and action. [Track construction](../src/fidetype/benchmark/hallucination.py) · [P15-26 writer, `run_halluc`](2026-11-19-p15-26-replication/run.py)

| Registered evaluation | Arm runs | Real items per run | Uniform | Frame-shuffled | Swapped |
|---|---:|---:|---:|---:|---:|
| T15, L1 on c0–c3 and p1 | 5 | 701 | 300 | 300 | 701 |
| T12, L0, L1 and L2 | 3 | 400 | 300 | 300 | 400 |

All eight committed protocol 0.2 scorecards in LLM-table mode reported these denominators (`30b7842`). Each corresponding private file existed and was nonempty. This check used scorecards and file metadata only. [Aggregate scorecards](2026-11-19-p15-26-replication/results/halluc/) · [Replication results](2026-11-19-p15-26-replication/results.md#hallucination-protocol-02)

P15-15 demonstrated reuse of this type of evidence. It applied a new paired swapped-versus-real rule to saved P15-07 outcomes. Pairing the original decisions by item changed the verdict for five of six systems. [Re-score implementation](2026-11-17-p15-15-halluc-0.2/rescore.py) · [Re-score results](2026-11-17-p15-15-halluc-0.2/results.md)

Changing a commit threshold requires more evidence than recounting decisions at the recorded threshold. P5-01 had only earlier per-day null counts and registered a conservative proxy for a new threshold. P15-03a recorded control totals per proposal and reported up to 2 commits per 100 draws across 20 accepted updates. The P15-26 evidence covers its held-out tracks. Replaying a proposed update at a different threshold still requires that proposal’s per-draw scores and gate evidence. [P5-01 proxy rule](2026-11-16-p5-01-personal/plan.md#null-controls-in-the-replay-proxies-conservative) · [P15-03a writer](2026-11-17-p15-03-f1-m4-13/run.py) · [P15-03a H5 result](2026-11-17-p15-03-f1-m4-13/results.md)
