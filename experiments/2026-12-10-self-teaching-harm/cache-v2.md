# Draft v2 prepared-cache CPU entry point

Run from the repository root with a CPU PyTorch installation visible to the isolated repository interpreter. The entry point sets both GPU masks and one OpenMP and PyTorch thread. It takes an explicit private bundle directory and an independently recorded SHA-256 of the exact manifest bytes.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
.venv\Scripts\python.exe -I experiments/2026-12-10-self-teaching-harm/run_cache_v2.py <bundle> --manifest-sha256 <pin>
```

Standard output contains one aggregate JSON object after analysis. Exit 0 means all expected cells supplied valid comparisons, including a possible negative or uninformative result. Exit 1 emits the descriptive incomplete report. Invalid input exits before publishing a report. Keep the private bundle outside the repository.

## Private bundle contract

| File | Required contents |
|---|---|
| `manifest.json` | JSON object with `schema` equal to `self-teaching-cache-v2`, `origin` equal to `generated` or `frozen-replay`, the proposed static adapter's pinned `policy_sha256`, and `files` mapping every head, roster, label and session NPZ filename below to its lowercase SHA-256. |
| `head.npz` | Float32 arrays `weight` (41 by hidden width) and `bias` (41). Export the frozen E2 base output head for a measured bundle. |
| `roster.json` | Object keyed by the seven decimal session numbers. Each value is the F-U1-s2 stream in replay order. Each row has only `si`, `idx`, `phase` and `id`. Include B metadata for order and exclusion checks. |
| `S17.npz`, `S19.npz`, `S20.npz`, `S22.npz`, `S23.npz`, `S25.npz`, `S26.npz` | Original feature-writer format. The Unicode vector `keys` identifies the float16 time-by-hidden arrays `f0`, `f1`, etc. Include either all eligible IDs in that session or exactly its A and C IDs. The loader joins by ID and materializes only active arrays. |
| `labels.json` | Three ID-keyed maps. `training` holds clean pseudo-phone lists from the frozen top-1 and E2 phonemization, with null or an empty list for an unavailable label. `check` holds nonempty reference phone lists for local A and bank items. `evaluation` holds objects with nonempty reference `phones` and normalized token lists `words`. No B labels. Phone IDs are integers 1 through 40. |
| `start_guard.json` and `text/` | The static adapter independently verifies the cg2 start guard and its three named release resources in the text directory, using the pinned policy identity. |

The loader delegates role assignment to ReplayGate. S17 contributes the first 48 C items to the bank. Each session supplies its 24 A checks, then alternates the remaining C items between training and evaluation. The producer verifies every identified row before fitting and passes paired counts to the draft analysis. Output includes both manifest identities, the declared origin and aggregate evidence.

## Remaining prerequisites for measured evidence

The v1 feature command covers its pilot and first-study sessions. Its completion marker does not establish v2 cache availability. Prepare the seven session caches from the frozen E2 base with the S7 input layer and the original frame slicing. Reconcile the exported head, cache IDs, replay order, pseudo-label conversion, and reference normalization against their private sources before pinning the prepared bundle. A bundle digest verifies bytes and labels the input version. The historical derivation and origin require separate verification.

Reconcile the actual guard and text resources against their manifests. Resolve the draft bank, margin, word policy and endpoint choices, freeze the implementation and seed mapping, and complete the draft's independent critique and registration before a measured run. The integration test uses generated files and a generated prefix guard on the full draft roster. It supplies no T15 outcome.
