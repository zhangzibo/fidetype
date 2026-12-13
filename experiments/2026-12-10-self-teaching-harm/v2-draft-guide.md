# V2 draft implementation and generated CPU check

**Unregistered implementation reference.** The independent receipts cover the following Git blobs. The scientific critique examined the earlier draft blob `d9b9cba2559f907236bc10d46b42aa296c1c9b63`. The [revised draft](preregistration-v2-draft.md) incorporates that critique. The static policy choice is still open.

| Component | Implementation blob | Independent receipt |
|---|---|---|
| Source pin utility | `933163e32e747272ad30d70fa4587b5f7d9c4d7e` | [Source attestation](results/notes-2026-12-12-v2-source-attestation.md) |
| Cache preparation | `57621a29c3464746bc745974a06b01366fedbba7` | [Preparation recheck](results/notes-2026-12-12-v2-prepare-cache-review.md) |
| Cache runner | `d13291c5dafefa9e60a14a4851feccfa2278025a` | [Runner recheck](results/notes-2026-12-12-v2-run-cache-review.md) |
| Proposal kernel | `820fdafb6d238ffd3690276c4d39c79bac7b0009` | [Kernel review](results/notes-2026-12-12-v2-kernel-review.md) |
| Split and paired PER gate | `907f5c271164ae55816e4085b143a0cee204af46` | [Gate review](results/notes-2026-12-12-v2-gate-review.md) |
| Producer | `53f22c976527549e4f7fc17dc51d111be2579442` | [Producer recheck](results/notes-2026-12-12-v2-producer-review.md) |
| Optional static word policy | `29578e9b6733e8f18293a3749dd6466abe10771a` | [Policy review](results/notes-2026-12-12-v2-static-policy-review.md) |
| Paired analysis | `3d066037fe9446625067e468acb6e0543bd9d968` | [Analysis review](results/notes-2026-12-12-v2-analysis-review.md) |

The seed-map SHA-256 is `38c107bbe6d853c126921e9442c8b2dbaedb5fc86d346c1d919ab88668678b8d`. It covers session, seed, arm, CPU dropout seed and ordered donor positions. Preparation also verifies the producer and kernel blob identities. The optional policy computes a separate manifest SHA-256 from code, settings, expected resource digests and NumPy version. On this checkout the metadata-only value was `6b7336e6a50d62d487d883b00e2bc14ac3982c9a7cd937f675688ea5311bdc50`. It can change with the wider Fidetype source tree. Any future selection must identify the exact environment and matching resource bytes.

## Generated end-to-end invocation

Run this PowerShell block from the repository root. The fallback uses the existing local CPU PyTorch cache when the isolated venv lacks PyTorch. It requires no download. Each test creates a separate private-format fixture under a temporary directory.

```powershell
$env:OMP_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
@'
import importlib.util
import os
from pathlib import Path
import sys
import tempfile

if importlib.util.find_spec("torch") is None:
    cache = Path(os.environ["LOCALAPPDATA"]) / "uv/cache/archive-v0"
    sys.path.append(str(cache / "h-mH17xgqoLSQOpZ"))
    for package in ("sympy", "mpmath", "networkx", "jinja2", "markupsafe", "fsspec", "filelock"):
        matches = sorted(cache.glob("*/" + package + "/__init__.py"))
        if matches:
            sys.path.append(str(matches[0].parents[1]))

import pytest
import torch

assert torch.__version__ == "2.9.1+cpu" and torch.get_num_threads() == 1
folder = "experiments/2026-12-10-self-teaching-harm/"
cases = [
    "test_pin_sources_v2.py::test_repeat_and_prospective_change",
    "test_prepare_cache_v2.py::test_reproduces_bundle_and_s7_features",
    "test_run_cache_v2.py::test_complete_cache_cli",
]
with tempfile.TemporaryDirectory() as tmp:
    sys.exit(pytest.main(["-q", "--basetemp", str(Path(tmp) / "pytest"),
                          *(folder + case for case in cases)]))
'@ | .venv\Scripts\python.exe -I -
```

The first fixture checks source pinning and detects a changed prospective input. The second prepares the same generated sources twice, loads the resulting cache with the reviewed loader and checks the S7 forward. The third exercises the cache runner’s normal argument path through the real proposal, gate, static adapter and paired analysis. Its generated guard and text resources cover all 70 cells and 396 baseline items. The tests establish software behavior only.

## Evidence still needed

A measured comparison would retain a dated source-manifest digest separately, then verify the prepared bundle digest and policy pin before fitting. Of the 15 prospective-only files, eight are M4 products (texts and seven session archives) and seven are F-U1-s2 item logs. M4 products can be reconciled to the pinned upstream archive and writer. Roster and reference checks establish which F records are paired. Independent corroboration of their top-1 values would require a trusted historical copy or a specified reproduction. Document the level of corroboration used. [Preparation contract](prepare-cache-v2.md) and [source evidence](results/notes-2026-12-12-v2-source-attestation.md)
