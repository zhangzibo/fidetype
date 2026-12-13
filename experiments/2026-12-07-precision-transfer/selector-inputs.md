# Prepare private selector inputs

Use this before selection, on the curator's machine. The curator supplies an existing assignment made under the [matched comparison design](design.md). This command checks that assignment and writes one selector's ordered lookup lists. It makes no assignment or fitted-artifact choice.

The private UTF-8 JSON object has exactly three keys, `x`, `y` and `untouched`. Each holds a nonempty array in the same matched-block order. Each block has exactly these fields:

| Field | Required value |
|---|---|
| `block` | Unique matched-block digest, repeated at the same position in all three roles |
| `ids` | Nonempty ordered list of opaque item digests, globally disjoint across blocks and roles |
| `roster` | Curator's previously recorded SHA-256 of that ordered list, using the producer's compact UTF-8 JSON serialization |

Use lowercase 64-character hex digests. X and Y must have equal counts **within each matched block**. The untouched block can have a different count. Keep the assignments and their approved hashes under curator control. Recomputing hashes checks consistency with the supplied manifest. Source independence, actual session matching and provenance of the assignment require curator verification.

From the repository root, use separate, access-controlled destinations outside the checkout. On Windows, provision directory ACLs before writing. The curator alone should be able to read both destinations. Substitute the existing private paths below.

```powershell
$env:OMP_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$script='experiments/2026-12-07-precision-transfer/prepare_selector_inputs.py'
.venv\Scripts\python.exe -I -B $script '<curator>/assignments.json' --selector a --output '<private-a>/input.json'
if ($LASTEXITCODE -ne 0) { throw 'Selector A preparation failed' }
.venv\Scripts\python.exe -I -B $script '<curator>/assignments.json' --selector b --output '<private-b>/input.json'
if ($LASTEXITCODE -ne 0) { throw 'Selector B preparation failed' }
```

Each invocation validates all three roles before opening a new output file. Deliver only a successfully written file to its designated selector. A receives X and B receives Y. Each file contains exactly `visible_ids` (one ordered ID list per block) and `visible_rosters` (the corresponding verified hashes). Keep the master, the opposite selector's packet and all untouched lookup access private. The selector's data reader must enforce the same ID allowlist. File preparation alone cannot enforce subsequent access.

At later authorized export, the curator copies each packet's `visible_ids` into the matching arm in the [paired decision export](paired-decision-export.md), adds the verified common procedure and actual chosen artifact, and checks the producer's `visible_rosters` against the packet. The producer computes those hashes itself. Neither packet is a complete decision export. Keep both packets out of shared results.
