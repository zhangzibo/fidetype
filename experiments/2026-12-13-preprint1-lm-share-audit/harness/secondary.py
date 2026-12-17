r"""The public tool's own report from the stored outputs (prereg.md S1 to S5 and S8 to S10). Seed 0, tiers L0 and L3.

``fidetype.benchmark.no_brain.run_audit`` runs with a decoder that looks the stored text up, so every metric, the
retrieval, the length split, ``context_dependence`` and the output-length null are those of ``fidetype audit
no-brain``. Its intervals resample items, not clusters: they are descriptive. Its floor is one derangement (seed 0).

    .venv\Scripts\python.exe -I harness\secondary.py <ds> [--part audit]     -> <ds>-tool.json (aggregates, no text)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import harness as H  # noqa: E402
from pilot_llm_weight import read_jsonl  # noqa: E402


def tool_report(rows: list[dict], llm: list[dict], refs: list[str], lengths: list[int], weight: float, tier: str,
                n_boot: int = 1000) -> dict:
    from fidetype.benchmark import no_brain as NB

    logp = {(r["c"], r["seed"], r["item"]): r["logp"] for r in llm}
    text = {}
    for r in rows:
        if r["seed"] == 0:
            key = (r["c"], 0, r["item"])
            text[r["c"], r["item"]] = r["L0"] if tier == "L0" else H.l3_text(r["nbest"], logp[key], weight)
    conds = [c for c in NB.DEFAULT_CONDITIONS if any(k[0] == c for k in text)]
    inputs = ({c: [(c, j) for j in range(len(refs))] for c in conds}, NB.derangement([NB._norm(r) for r in refs], 0))
    ctx = [0] * len(refs) if "contextswap" in conds else None  # the stored text already used the right context
    xs = [np.empty((n, 0)) for n in lengths]
    return NB.run_audit(lambda x, context=None: text[x], xs, refs, contexts=ctx, inputs=inputs, n_boot=n_boot, pipeline=tier)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("ds", choices=sorted(H.LANG))
    p.add_argument("--part", choices=["dev", "audit"], default="dev")
    p.add_argument("--out", type=Path)
    a = p.parse_args(argv)
    out = a.out or H.default_out(a.part)
    meta = json.loads((out / f"{a.ds}-items.json").read_text(encoding="utf-8"))
    rows, llm = read_jsonl(out / f"{a.ds}-decode.jsonl"), read_jsonl(out / f"{a.ds}-llm.jsonl")
    doc = {t: tool_report(rows, llm, meta["refs"], meta["lengths"], H.WEIGHT[a.ds], t) for t in ("L0", "L3")}
    (out / f"{a.ds}-tool.json").write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
