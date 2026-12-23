"""Label-only counts for the F5.4.2 prereg (pooled cross-person ErrP detector). Never reads EEG values.

Iwane 2023: reads only the per-run behaviour .txt files, through the frozen G1.1.10 `label_counts.py`
(same trial definition). Prints per person: S1 fit (runs 1-8) / S1 cal (runs 9-10) trials and errors,
S1 errors by rotation size, and S2 trials and errors.
Kueper 2024: reads only <person>/data/ (not imp/): the BrainVision .vhdr header (channel names, sampling interval) and the .vmrk
marker files. Prints per person and set: markers S 96 (error), S 48 (no-error), S 64 / S 32 (movement
start), S 80 (ball squeeze), and the ball-squeeze delay after each error marker (behaviour timing).
Prints JSON (one object). Output is frozen by hash. Data root: FIDETYPE_BCI_DATA, else ~/bci-data.

    .venv/Scripts/python.exe -I experiments/2026-12-23-firewall-pooled-errp/label_counts.py \
        > <bci-data>/derived/2026-12-23-firewall-pooled-errp/label_counts.txt
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data")))
IWANE = DATA / "raw" / "iwane2023" / "extracted" / "data"
KUEPER = DATA / "raw" / "kueper2024-orthosis-errp" / "extracted" / "EEG" / "EEG"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


lc = _load("label_counts", EXP / "2026-12-21-ghost-iwane-fresh" / "label_counts.py")  # frozen trial definition


def iwane() -> dict:
    people = sorted({p.name.split("_")[0] for p in IWANE.glob("[ab][0-9]_*")})
    out = {}
    for pid in people:
        s1, s2, _s3 = lc.sessions(pid, IWANE)
        fit = [x for r in s1[:-2] for x in r]
        cal = [x for r in s1[-2:] for x in r]
        allS1 = fit + cal
        sizes = {}
        for x in allS1:
            k = str(int(round(abs(x[0]))))
            sizes[k] = sizes.get(k, 0) + 1
        tr2 = [x for r in s2 for x in r]
        out[pid] = {"S1_runs": len(s1), "S1_fit": [len(fit), sum(x[0] != 0 for x in fit)],
                    "S1_cal": [len(cal), sum(x[0] != 0 for x in cal)], "S1_by_abs_deg": sizes,
                    "S2": [len(tr2), sum(x[0] != 0 for x in tr2)]}
    tot = {k: [sum(out[p][k][i] for p in people) for i in (0, 1)] for k in ("S1_fit", "S1_cal", "S2")}
    return {"people": people, "per_person": out, "totals": tot}


MK = re.compile(r"^Mk\d+=([^,]*),([^,]*),(\d+),")


def vmrk(path: Path) -> list[tuple[str, int]]:
    out = []
    for ln in path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = MK.match(ln.strip())
        if m:
            out.append((m.group(2).replace(" ", ""), int(m.group(3))))
    return out


def vhdr(path: Path) -> tuple[list[str], float]:
    names, si = [], None
    for ln in path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"^Ch\d+=([^,]*),", ln.strip())
        if m:
            names.append(m.group(1))
        m = re.match(r"^SamplingInterval=([\d.]+)", ln.strip())
        if m:
            si = float(m.group(1))
    return names, (1e6 / si if si else float("nan"))


def kueper() -> dict:
    out, chans = {}, {}
    for sd in sorted(p for p in KUEPER.iterdir() if p.is_dir()):
        sets = {}
        files = sorted((sd / "data").glob("*.vmrk")) + sorted((sd / "data").glob("*/*.vmrk"))  # main sets; baseline + additional
        for vm in files:
            rel = str(vm.relative_to(sd / "data")).replace("\\", "/")
            names, fs = vhdr(vm.with_suffix(".vhdr")) if vm.with_suffix(".vhdr").exists() else ([], float("nan"))
            chans.setdefault(tuple(names), []).append(f"{sd.name}/{rel}")
            mk = vmrk(vm)
            cnt = {}
            for d, _ in mk:
                cnt[d] = cnt.get(d, 0) + 1
            err = [s for d, s in mk if d == "S96"]
            sq = [s for d, s in mk if d == "S80"]
            delays = []
            for e in err:
                nxt = [s for s in sq if s > e]
                delays.append(round((nxt[0] - e) / fs, 3) if nxt else None)
            sets[rel] = {"fs": fs, "n_ch": len(names), "counts": cnt, "squeeze_delay_s_after_S96": delays}
        out[sd.name] = sets
    layouts = [{"n": len(k), "names": list(k), "files": v} for k, v in chans.items()]
    return {"per_person": out, "channel_layouts": layouts}


def main() -> int:
    print(json.dumps({"iwane": iwane(), "kueper": kueper()}, indent=1, default=int))
    return 0


if __name__ == "__main__":
    sys.exit(main())
