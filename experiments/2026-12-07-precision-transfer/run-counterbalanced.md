# Run the private counterbalanced comparison

The curator can join two selectors' evidence to independently scored decisions and write the aggregate report from `compare.py`. The command reads both arms locally. Individual selectors should receive only their own packet and authorized lookup access.

## Inputs

- **Assignment, packets, library and evidence directories.** Use the [curator assignment and existing packets](selector-inputs.md) and the [selector's library and evidence layout](fit-counterbalanced.md). The command reconstructs both expected packets from the assignment and compares them with the supplied packets before reading candidate evidence.
- **Registered settings.** Supply a JSON object with `registration` (the registered design digest), `assignment` (the fingerprint of the complete assignment object), `procedure` (the independently specified common procedure fingerprint in the selector's format), and `settings`. The latter has keys `x`, `y` and `untouched`. Each role holds the registered digest for each of `population`, `decoder`, `partition`, `role`, `loss`, `score` and `gate`. The selection digest depends on the fit. The command derives it separately for each arm. Fingerprints use the existing producer's SHA-256 of sorted, compact JSON.
- **Two scored files.** Each is an object with `registration`, `arm` (either `a` or `b`), and `assessments`. Each of the three assessment roles contains `settings` and `blocks`. Record all eight settings actually used for scoring, including `selection`: the fingerprint of the arm's `procedure`, chosen `artifact` and ordered `visible_rosters` manifest. Each block contains its assigned `block` digest, the `artifact` actually scored, the accepted `threshold` (null for an unaccepted session), and its complete ordered `decisions` array. Each decision carries `id`, `score`, `gate`, `wrong` and `alarm_clear` with the [paired producer's semantics](paired-decision-export.md). Include every assigned block and item, including exclusions.

The curator must authenticate the registration, settings, source assignments and scoring records independently. Matching digests check consistency with those inputs. They cannot establish actual exposure, the origin of the decisions, or the correctness of the recorded loss. Keep those records private. Never backfill a missing scoring identity from the winning artifact.

## Local command

From the repository root, substitute existing private paths. For software verification, use generated fixtures only.

```powershell
$env:OMP_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$script='experiments/2026-12-07-precision-transfer/run_counterbalanced.py'
.venv\Scripts\python.exe -I -B $script --settings registered.json --assignment assignment.json --library library.json `
  --packet-a packet-a.json --evidence-a evidence-a --scored-a scored-a.json `
  --packet-b packet-b.json --evidence-b evidence-b --scored-b scored-b.json
```

The runner checks the library and fitting rules against the registered procedure before either selector reads candidate evidence. A procedure mismatch exits 1. An unresolved tie under the registered procedure exits 2 before assessment processing. Invalid arguments and invalid or missing evidence exit 1 with a fixed diagnostic. Both failure statuses leave stdout empty.

Exit 0 prints one JSON report with role totals, pooled contrasts and per-block results. The runner uses the assignment's ordered IDs and checks the scored block identities, decision IDs, selection settings and scored artifacts against the verified pair. It does not write intermediate selector manifests, decisions or comparison inputs. Only consume stdout after exit 0.

No study has been run through this command. The [design's admission requirements](design.md#prospective-admission) and a common locked tie policy remain prerequisites for actual use.
