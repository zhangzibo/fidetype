"""Run the M2-14 OFFER_WORDS real-MEG harness (part_real) on M1-15 streams.

CPU only, about 4 min. Run with the repo .venv:
    .venv/Scripts/python.exe experiments/2026-11-09-m1-15-sentence-context/ewpm_check.py            # r1 -> results/ewpm/real.json
    .venv/Scripts/python.exe experiments/2026-11-09-m1-15-sentence-context/ewpm_check.py r2 ewpm-r2 # r2 -> results/ewpm-r2/real.json
Arg 1: run suffix (streams dir m1-15-sentence-context-<suffix>), default r1. Arg 2: output folder under results/, default ewpm.
"""
import importlib.util, json, sys
from pathlib import Path
REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
spec = importlib.util.spec_from_file_location("m2ow", REPO / "experiments/2026-11-08-m2-offer-words/run.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
from fidetype.decoders._paths import data_directory  # noqa: E402
from fidetype.streams.spec import NeuralTextStream
RUN = sys.argv[1] if len(sys.argv) > 1 else "r1"
OUTDIR = sys.argv[2] if len(sys.argv) > 2 else "ewpm"
ROOT = Path(data_directory("streams", f"m1-15-sentence-context-{RUN}"))
m.OUT = Path(__file__).resolve().parent / "results" / OUTDIR; m.OUT.mkdir(parents=True, exist_ok=True)
def load_split(split):
    rows = [json.loads(x) for x in (ROOT / split / "labels.jsonl").read_text(encoding="utf-8").splitlines() if x]
    return [(NeuralTextStream.from_npz(ROOT / split / r["file"]), r) for r in rows]
m.load_split = load_split
res = m.part_real(quick=False)
print(json.dumps({k: {kk: v.get(kk) for kk in ("ewpm", "wrong_commit_rate", "silent_error_rate", "cer", "wer", "system_word_accuracy", "rate_commit", "rate_offer")} for k, v in res["policies"].items()}, indent=1))
print("diffs", json.dumps({k: v for k, v in res["bootstrap_sentences"].get("diffs", {}).items() if k.endswith(":ewpm")}, indent=1, default=str))
print("seconds", res.get("seconds"))
