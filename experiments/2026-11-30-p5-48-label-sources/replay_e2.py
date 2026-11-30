"""P5-48 stage 2 (PREPARED, NOT RUN): the E2 replay under two label sources.

Plan: plan.md, stage 2. Run it only after the E2 job is DONE. It reads (read only) the per-item E2 records
``<out>/runs/<run>/items/<session>.jsonl`` (``out`` from the E2 config) and uses the phase C items:
prompted truth = ``true_loss``, user feedback = ``observed_loss`` (the E2 simulated user), per commit.
It writes counts only (no text) to results/e2-replay.json.

Run (repo root), after E2:
  .venv\\Scripts\\python.exe -I experiments/2026-11-30-p5-48-label-sources/replay_e2.py
  (--out DIR: another E2 output folder, for example a scratch copy; --delta: default 0.1)
Our own code (Apache-2.0).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

os.environ["HIP_VISIBLE_DEVICES"] = "-1"
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "src"))

from fidetype.trust import label_sources as LS  # noqa: E402

E2 = REPO / "experiments" / "2026-11-23-e2-self-teaching-t15"


def run_labels(run_dir: Path) -> tuple[list[bool], list[int], list[int | None]]:
    """Phase C labels of one E2 run: committed, truth wrong flags, feedback wrong flags (None: no feedback)."""
    com, tw, fw = [], [], []
    for f in sorted((run_dir / "items").glob("*.jsonl")):
        with open(f, encoding="utf-8") as fh:  # read only; E2 is DONE before this runs
            for line in fh:
                r = json.loads(line)
                if r.get("phase") != "C":
                    continue
                c = r.get("action") == "commit"
                com.append(c)
                tw.append(int(bool(c) and float(r.get("true_loss") or 0.0) > 0))
                ob = r.get("observed_loss")
                fw.append(0 if not c else (None if ob is None else int(float(ob) > 0)))
    return com, tw, fw


def arm_of(run: str) -> str:
    return run.split("-")[0]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None, help="E2 output folder (default: 'out' of the E2 config)")
    ap.add_argument("--delta", type=float, default=LS.DEFAULT_DELTA)
    a = ap.parse_args(argv)
    out = Path(a.out or json.loads((E2 / "config.json").read_text(encoding="utf-8"))["out"])
    runs = sorted(p for p in (out / "runs").iterdir() if (p / "result.json").exists())
    res = {"plan": "experiments/2026-11-30-p5-48-label-sources/plan.md", "stage": 2, "delta": a.delta,
           "label_sources": {"a": LS.PROMPTED_TRUTH.to_dict(), "b": LS.USER_FEEDBACK.to_dict()},
           "runs": {}, "arms": {}}
    pooled: dict[str, tuple[list, list, list]] = {}
    for rd in runs:
        com, tw, fw = run_labels(rd)
        if not com:
            continue
        rep = LS.compare_label_sources(tw, fw, committed=com, delta=a.delta)
        res["runs"][rd.name] = {"items": len(com), "commits": int(sum(com)), "report": rep}
        p = pooled.setdefault(arm_of(rd.name), ([], [], []))
        p[0].extend(com)
        p[1].extend(tw)
        p[2].extend(fw)
        print(f"{rd.name}: n {len(com)} commits {sum(com)} truth k {rep['a']['k']} upper {rep['a']['upper']:.4f} "
              f"feedback k {rep['b']['k']} upper {rep['b']['upper']:.4f} diff {rep['difference']['upper']:+.4f}")
    for arm, (com, tw, fw) in sorted(pooled.items()):
        res["arms"][arm] = {"items": len(com), "commits": int(sum(com)),
                            "report": LS.compare_label_sources(tw, fw, committed=com, delta=a.delta),
                            "note": "pooled over the runs of the arm (users and seeds together); descriptive"}
    dst = HERE / "results" / "e2-replay.json"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
