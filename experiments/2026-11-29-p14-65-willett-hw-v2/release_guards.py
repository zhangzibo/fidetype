"""Release copies of the two willett-hw-v2 guards: plain metadata names, same decisions.

The run wrote two guard files with internal names in four metadata strings (the config ``name``, the
recipe ``fitted_by``, ``git_tag`` and ``name``) and an internal code in the offer-control warning. Public
release files carry no internal codes. This script:

1. loads each run guard, changes ONLY these metadata strings, and saves a release copy to
   ``<bci-data>/derived/p14-65/release/`` (a new folder; the run files stay as they are). The config_id is
   a hash over the whole frozen config, so the copy has a new config_id and a new SHA-256;
2. decides the 80 test streams (real, time-shuffled, zero input; the run's own test inputs, read only) with
   the old and the new guard, and checks that the decisions are byte-equal (canonical JSON, with only the
   config_id replaced by a placeholder and the wall-clock ``event.latency_s`` left out).
   Real input is also decided with the full manifest offer-gate list;
3. writes ``results/release-guards.json`` (old-to-new id map, SHA-256, sizes, equality counts).

Run (CPU only), before the manifest points at the new files:

    .venv\\Scripts\\python.exe -I experiments/2026-11-29-p14-65-willett-hw-v2/release_guards.py
"""
from __future__ import annotations

import os

os.environ["HIP_VISIBLE_DEVICES"] = "-1"
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
os.environ.setdefault("OMP_NUM_THREADS", "1")

import dataclasses  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import shutil  # noqa: E402
import sys  # noqa: E402
import tempfile  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "src"))
RES = HERE / "results"
DATA_ROOT = Path(os.environ.get("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser().absolute()
DATA = DATA_ROOT
OWN = DATA / "derived" / "p14-65"  # read only
OUT = OWN / "release"  # new folder: the release copies
WEIGHTS = DATA / "pretrained" / "willett-hw-v2" / "willett-hw-v2.weights.npz"
LM = OWN / "eng_tatoeba_6gram_mkn_noWillett.npz"
GUARDS = {"builtin": "willett-hw-v2.guard.json", "lm": "willett-hw-v2.lm.guard.json"}
PLAIN_NAME = {"builtin": "willett-hw-v2-greedy-guard", "lm": "willett-hw-v2-lm-guard"}
RECIPE_PLAIN = {
    "fitted_by": "fidetype.trust.calibrate (drop-in)",
    "git_tag": "none",
    "name": "frozen-config-v4",
}
OLD_WARN = "offer null control (P5-31) FAILED"
NEW_WARN = "offer null control FAILED"
KINDS = ("real", "timeshuf", "zero")
INTERNAL = ("p14-", "P14-", "P5-", "paper1")


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load_lps(name: str) -> list[np.ndarray]:
    with np.load(OWN / f"{name}.npz") as z:
        return [np.asarray(z[f"arr_{i}"], np.float32) for i in range(len(z.files))]


def release_copy(k: str, decode_fn) -> tuple[Path, dict]:
    import fidetype.trust as ft

    src = OWN / GUARDS[k]
    g = ft.load(src, decode_fn=decode_fn, offer_gate=False)
    old_id = g.config_id
    cfg = g.config
    recipe = dict(cfg.recipe)
    for key, val in RECIPE_PLAIN.items():
        assert key in recipe, key
        recipe[key] = val
    g.config = dataclasses.replace(cfg, name=PLAIN_NAME[k], recipe=recipe)
    new_id = g.config_id
    warns = tuple(w.replace(OLD_WARN, NEW_WARN) for w in g.sheet.warnings)
    g.sheet = dataclasses.replace(g.sheet, config_id=new_id, warnings=warns)
    OUT.mkdir(exist_ok=True)
    dst = OUT / GUARDS[k]
    g.save(dst)
    # what changed: only the five strings and the id
    a = json.loads(src.read_text(encoding="utf-8"))
    b = json.loads(dst.read_text(encoding="utf-8"))
    diffs: list[str] = []

    def walk(x, y, path=""):
        if isinstance(x, dict) and isinstance(y, dict):
            assert set(x) == set(y), path
            for kk in x:
                walk(x[kk], y[kk], f"{path}.{kk}")
        elif isinstance(x, list) and isinstance(y, list):
            assert len(x) == len(y), path
            for i, (u, v) in enumerate(zip(x, y)):
                walk(u, v, f"{path}[{i}]")
        elif x != y:
            diffs.append(path)

    walk(a, b)
    text = dst.read_text(encoding="utf-8")
    assert not any(s in text for s in INTERNAL), [s for s in INTERNAL if s in text]
    return dst, {"old_config_id": old_id, "new_config_id": new_id, "old_sha256": sha256(src),
                 "new_sha256": sha256(dst), "old_size": src.stat().st_size, "new_size": dst.stat().st_size,
                 "changed_fields": diffs}


def canon(r, cid: str) -> bytes:
    d = dataclasses.asdict(r)
    if isinstance(d.get("event"), dict) and "latency_s" in d["event"]:
        d["event"]["latency_s"] = None  # wall-clock time of the call, not a decision field
    s = json.dumps(d, sort_keys=True, ensure_ascii=False, default=str)
    return s.replace(cid, "<config_id>").encode("utf-8")


def main() -> int:
    import fidetype.pretrained as ftp
    import fidetype.trust as ft
    from fidetype.pretrained import manifest_offer_gates

    t0 = time.time()
    tmp = Path(tempfile.mkdtemp(prefix="p1465-release-"))
    try:
        for p in (WEIGHTS, LM, OWN / GUARDS["builtin"], OWN / GUARDS["lm"]):
            shutil.copy(p, tmp / p.name)
        m = ftp.load("willett-hw-v2", weights=tmp, cache_dir=tmp / "cache")  # manifest of the run files
        ro = m.lm_readout()
        decode = {"builtin": None, "lm": ro.decode_fn()}
        blocks = {"builtin": m.manifest.raw["trust"], "lm": m.manifest.raw["readouts"]["lm"]["trust"]}
        cache = {x: load_lps(f"lp_test_{x}") for x in KINDS}
        out: dict = {"date": "2026-12-03", "script": "release_guards.py", "inputs": "lp_test_{real,timeshuf,zero}.npz "
                     "(80 test streams each)", "release_folder": "<bci-data>/derived/p14-65/release/", "guards": {}}
        for k in ("builtin", "lm"):
            dst, rec = release_copy(k, decode[k])
            kw = {"decode_fn": decode[k]} if decode[k] is not None else {}
            old = ft.load(OWN / GUARDS[k], offer_gate=False, **kw)
            new = ft.load(dst, offer_gate=False, **kw)
            assert new.config_id == rec["new_config_id"] != old.config_id
            eq: dict = {}
            hs_old, hs_new = hashlib.sha256(), hashlib.sha256()
            for kind in KINDS:
                n_eq = 0
                acts: dict = {}
                for x in cache[kind]:
                    a, b = canon(old._decide_quiet(x), old.config_id), canon(new._decide_quiet(x), new.config_id)
                    hs_old.update(a)
                    hs_new.update(b)
                    n_eq += a == b
                    act = json.loads(a)["action"]
                    acts[act] = acts.get(act, 0) + 1
                eq[f"{kind} (no offer gate)"] = {"n": len(cache[kind]), "equal": n_eq, "actions": acts}
            gates = manifest_offer_gates(blocks[k]["offer_gate"], lambda: ro)
            old.set_offer_gate(gates)
            new.set_offer_gate(gates)
            assert old.offer_gate_id == new.offer_gate_id
            n_eq, acts = 0, {}
            for x in cache["real"]:
                a, b = canon(old._decide_quiet(x), old.config_id), canon(new._decide_quiet(x), new.config_id)
                hs_old.update(a)
                hs_new.update(b)
                n_eq += a == b
                act = json.loads(a)["action"]
                acts[act] = acts.get(act, 0) + 1
            eq["real (manifest offer gates)"] = {"n": len(cache["real"]), "equal": n_eq, "actions": acts}
            rec["offer_gate_id"] = new.offer_gate_id
            rec["new_guard_id"] = new.guard_id
            rec["decisions"] = eq
            rec["decisions_sha256_old"] = hs_old.hexdigest()
            rec["decisions_sha256_new"] = hs_new.hexdigest()
            rec["byte_equal"] = all(v["equal"] == v["n"] for v in eq.values()) and hs_old.digest() == hs_new.digest()
            out["guards"][GUARDS[k]] = rec
            print(k, json.dumps(rec, indent=1), flush=True)
        out["byte_equal"] = all(r["byte_equal"] for r in out["guards"].values())
        out["seconds"] = round(time.time() - t0, 1)
        (RES / "release-guards.json").write_text(json.dumps(out, indent=1, sort_keys=False) + "\n",
                                                 encoding="utf-8", newline="\n")
        print("byte_equal", out["byte_equal"], out["seconds"], "s")
        return 0 if out["byte_equal"] else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
