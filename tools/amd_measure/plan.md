# AMD performance probes

Prospective engineering comparison for P2-20 and P2-22. No new model or safety claim.
Use the [graph criteria](../hip_graph_probe/README.md) and
[bf16 criteria](../bf16_probe/README.md) as written. Keep the two independent.
No result from one can choose a configuration for the other.

Use only the ordered stride-four training subset in the existing
[speed bench](../../experiments/2026-11-28-training-speed-bench/bench.py).
Pin the eligible feature and phoneme arrays in loading order, the code and
configuration, the target Windows gfx1101 device and the job identifier.
Exclude every validation and test split. Recheck the snapshot before and
after measurement. Store only private receipts outside the checkout.
Never commit model files, identifiers or step traces.

Start only after the CPU comparisons and AMD smoke have completed and
their result has been checked. The shared queue must approve each job
separately. Its lock, existing job order, PID guards, disk limits and RAM
checks remain in force. A job has a single attempt and an external 55 minute
cap including preflight, controls and candidate. The two bf16 phases share
one cap. Reserve four CPU threads and 4 GB of incremental host memory.
Keep other training and timing jobs off the GPU. A stop, timeout, failed
check or missing receipt prevents success. Do not retry automatically.

Report the graph capture stage and any supported diagnostic separately from
numerically accepted timings. Report the bf16 loss verdict, timing, peak
allocation and failure stage if available. A clean synchronous bf16 result
does not establish the origin of a historical error. Preserve negative
results and require independent review before calling either item done.
