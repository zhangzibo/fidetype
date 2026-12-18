# M2-12 prospective simulator guard comparison

Registered on 2026-12-17 after independent review of the protocol and
runner. No results. Keep the CPU hold until coordinated release.
The [original diagnostic](../2026-11-08-beam-retune/results.md) motivated
this test. Its separate AUROCs cannot determine a joint threshold.

## Question and population

Can a blend of n-best inconsistency and calibrated top-choice uncertainty
deliver more correct commits than the default guard at the same empirical
limits? This is a synthetic, single-attempt COMMIT or ABSTAIN comparison.
It does not change the SDK policy or measure utility from offers.

Use the original [beam experiment](../2026-11-08-beam-retune/run.py)
and [simulator ablation](../2026-11-14-m3-01-02-ablations/run_sim.py)
interfaces. Use sentences(3760, seed=0) and zero-based half-open ranges.
Fit the order-six character LM on [400,3400), as in the original comparison.
Reserve [3400,3520) for fitting, [3520,3640) for rule calibration and
[3640,3760) for testing. Reject overlapping prompts. Prompts share template
structure with the LM. They give no evidence of real-user performance.

Use RETUNED with n_best=10. Pair all arms on identical decodes. Reuse the
same prompts by split across conditions. Run median at 0.5 and 1.0, then
worst at 0.5 and 1.0 (confidence temperatures). Condition seeds are 10,
11, 20 and 21 respectively. For prompt i in 0..359 use 100000 times the
condition seed plus 1000 times i. Fit a separate TrustPipeline per condition.
Its first 60 fit items set frame and sentence temperatures. Its last 60 fit
the standard prediction sets, unused by the decision rules. Disable the
SDK policy search. No test input enters any fit.

**Seed dependence.** Retain the original seed formula. Within each
condition all 360 seeds are distinct. Across 10/11 and again across
20/21, index i + 100 in the earlier condition shares a seed with index
i in the later one for i = 0 through 259. This includes 100 earlier
test seeds shared with later calibration and 20 with later test, on
different prompts. Each rule uses its own condition alone. Do not treat
conditions as independent replications or choose a rule across them.

## Frozen selection and endpoints

Use the default guard risk, I = 1 minus posterior-weighted top-five word
consistency, U = 1 minus calibrated p_top1, and the blend (1-w) I + w U
for w in 0.25, 0.5, 0.75. Each arm commits the first candidate at risk
less than or equal to its threshold. Empty lists, blank top choices,
nonfinite candidate scores, missing top character evidence and invalid
probabilities abstain in all arms. Assign those rows risk one. For AUROC
label the actual first string by exact equality even if the guard abstains.
Missing or blank text is always wrong.

Validate the original frame variant (or the frame posterior array when
the variant is absent) before conversion. Require one finite probability
in [0,1] per original character, even before whitespace normalization.
Zero is valid. Never substitute fused values. An invalid hypothesis keeps
its text and score but has empty acoustic evidence in the decoded cache.
The SDK keeps the highest score for each normalized string, first on ties.
Only the winning hypothesis supplies evidence for the decision.

Generate three paired controls per calibration and test item from the raw
frames. In order, shuffle time, replace with uniform frames, then replace
with near-uniform frames (jitter 0.05). Use a fresh NumPy default_rng
per split seeded by 20261217 plus twice the condition seed for calibration
and one more for test. Apply the same fitted temperatures and decoder.
Every control commit counts as a false activation, regardless of text.

For each arm search thresholds 0.00 through 0.99 by 0.01 on calibration
only. Allow at most 6 wrong commits in 120 clean trials and zero commits
in each control set. Maximize correct commits, then minimize wrong commits,
then prefer smaller w and smaller threshold. If no admissible rule has any
correct commits, always abstain (null threshold). For that blend report
the first weight's descriptive AUROC. Freeze all four rules before test.

Report all conditions and arms separately, including failures. Primary
contrast per condition is blend minus default correct commits out of 120.
Call an improvement only if both arms pass the held-out screen (at least
one correct commit, at most six wrong commits, no control commits) and the
difference is positive. Otherwise report the counts without an improvement
claim. No pooled winner. Also report both single scores, calibration and
test coverage, errors per trial and per commit, invalid counts, control
counts and clean wrong-top-choice AUROC (higher risk predicts wrong,
half credit for ties). Undefined metrics are null. These are descriptive
checks without a risk certificate. Do not retune after inspecting test.

## Future operation

Use a single detached CPU worker after release and review. In PowerShell
from the repo root, select a new dedicated scratch directory outside Git.
Keep the directory private to this worker. The historical decoder cache
loads pickle. Resume only an intact directory you created and control.

    $env:OMP_NUM_THREADS='1'
    $env:MKL_NUM_THREADS='1'
    $env:OPENBLAS_NUM_THREADS='1'
    $env:HIP_VISIBLE_DEVICES='-1'
    $env:CUDA_VISIBLE_DEVICES='-1'
    $out = Join-Path $env:TEMP 'm2-12-guard-retune'
    $run = 'experiments/2026-12-17-guard-retune/run.py'
    .venv\Scripts\python.exe -I -B $run --out $out

Capture output in the worker log. Check the per-condition JSON files and
require summary.json and exit 0. Request a stop with
`New-Item -ItemType File -Path "$out/STOP"`. The next decode boundary
returns 3. After confirmed exit, clear the marker only for an approved
resume. Repeat the launch with `--resume`. It checks the manifest, replays
the deterministic fits and reuses decoded streams saved every 20 misses.
It refuses completed output. Preserve a failed directory for diagnosis.
Only aggregate results are for review. Do not publish decoder caches.

Run the generated checks separately with
`.venv\Scripts\python.exe -I -B -m pytest -p no:cacheprovider experiments/2026-12-17-guard-retune/test_retune.py`.
