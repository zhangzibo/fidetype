"""Recover S-T15's pre-LTT policy grid with the original CPU implementation.

Run with isolated Python -I -B, CPU masks and one thread. No disk caches.
"""
from __future__ import annotations

import ast
from collections import Counter
import ctypes
from dataclasses import asdict
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BUILD = "da2981a0"
TRUST = "experiments/2026-11-10-b2t25-trust"
VALIDATION = "experiments/2026-11-16-p14-03-replay-validation"
GUARD = "experiments/2026-11-17-p6-02b-v02-entries/results/guard-t15-m4-13.json"


def memory_check():
    if sys.platform == "win32":
        status = (ctypes.c_ulonglong * 8)(64)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(status) or status[2] < 2 * 1024**3:
            raise MemoryError("Less than 2 GiB available or memory status unavailable")


class Original:
    """Read the build revision in memory. Never check it out or import launcher code."""

    def __init__(self):
        paths = ["src/fidetype", TRUST + "/config.json", TRUST + "/results/tune.json",
                 TRUST + "/run.py", VALIDATION + "/run.py", GUARD]
        data = subprocess.check_output(["git", "archive", "--format=zip", BUILD, "--", *paths], cwd=ROOT)
        self.archive = ZipFile(io.BytesIO(data))
        self.sources = {}
        for path in self.archive.namelist():
            if path.startswith("src/fidetype/") and path.endswith(".py"):
                module = path[4:-3].replace("/", ".").removesuffix(".__init__")
                self.sources[module] = path

    def find_spec(self, fullname, path=None, target=None):
        if fullname in self.sources:
            return importlib.util.spec_from_loader(fullname, self,
                                                   is_package=self.sources[fullname].endswith("/__init__.py"))
        if fullname.split(".")[0] in {"torch", "fidetype"}:
            raise ImportError("Unavailable in original CPU build")
        return None

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        source = self.sources[module.__name__]
        module.__file__ = str(ROOT / source)
        exec(compile(self.archive.read(source), source, "exec", dont_inherit=True), vars(module))

    def definitions(self, folder, names, env):
        src = folder + "/run.py"
        tree = ast.parse(self.archive.read(src))
        tree.body = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name in names]
        exec(compile(tree, src, "exec"), env)


def decoder(build):
    from fidetype.adapters import b2t25 as B
    from fidetype.lm import CharNgramLM, ctc_prefix_beam_search
    from fidetype.lm.phoneme_words import PhonemeWordDecoder, PronLexicon, unigram_logprobs
    from fidetype.streams.spec import NeuralTextStream

    cfg = json.loads(build.archive.read(TRUST + "/config.json"))
    for key in ("cmudict", "word_counts_cache", "char_lm"):
        if not Path(cfg[key]).is_file():
            raise FileNotFoundError(key)
    counts = Counter(json.loads(Path(cfg["word_counts_cache"]).read_bytes()))
    env = dict(globals(), **locals(), CONFIG=cfg, word_counts=lambda: counts)
    build.definitions(TRUST, {"build_lexicon", "Decoders"}, env)
    build.definitions(VALIDATION, {"make_decode_fn"}, env)
    best = json.loads(build.archive.read(TRUST + "/results/tune.json"))["best"]
    dec = env["Decoders"]([], {k: best[k] for k in ("lm_weight", "edit_penalty", "word_bonus")})
    return env["make_decode_fn"](dec)


def grid():
    memory_check()
    build = Original()
    sys.meta_path.insert(0, build)
    from fidetype.eval.harness import Item, TrustPipeline
    from fidetype.trust.frozen import paper1_v4_harness_config
    from fidetype.trust import dropin

    replay = runpy.run_path(str(HERE / "replay_st15_grid.py"))
    tracks = replay["tracks"]
    directory = ROOT / f"src/fidetype/benchmark/splits/tracks-v{tracks.TRACKS_VERSION}"
    tracks.split_dir = lambda: directory
    split_file = tracks.split_path("b2t25-t15")
    assert json.loads(split_file.read_bytes()) == json.loads(build.archive.read(split_file.relative_to(ROOT).as_posix()))
    der = replay["DER"]
    saved = json.loads((der / "cal-scores-label-nulls/items-S-T15.json").read_bytes())
    assert json.loads(build.archive.read(GUARD)) == json.loads((ROOT / GUARD).read_bytes())
    fn = decoder(build)
    guard = dropin.load(ROOT / GUARD, decode_fn=fn)
    assert guard.config_id == saved["reproduction"]["config_id"] == "tcfg-995e4aad89eb96aa"
    sh = guard.sheet
    assert (sh.seed, sh.n_fit, sh.n_policy, sh.n_ltt) == (0, 154, 231, 231)
    hc = paper1_v4_harness_config(max_wrong_commit=.05, risk_control_delta=.1, max_attempts=1,
                                  seed=0, risk_control_fraction=.5)
    pipe = TrustPipeline(dropin._decode_fn_for(fn), hc, {})
    components = guard.config.build()
    for field in ("frame_scaler", "calibrator", "conformal", "guard"):
        setattr(pipe, field, getattr(components, field))
    assert pipe.frame_scaler.temperature == 2.384950301370056
    assert hc.use_guard and hc.grid is None
    texts = json.loads((der / "m4-01-02-lookahead/texts.json").read_bytes())
    with np.load(der / "trust-reruns-m4-13/logprobs-m4-13-long0-val_select.npz") as z:
        keys = replay["split"](z, saved)
        assert len(set(keys)) == len(keys) == 462
        items = []
        for start in range(0, len(keys), 8):
            memory_check()
            for key in keys[start:start+8]:
                session, part, i, _ = key.split("|")
                text = dropin._norm_text(texts[session][part][int(i)])
                item = Item(guard._codec.stream(z[key].astype(np.float32)), text)
                items.append(item)
                pipe.decode(item, 0)
            if start % 40 == 0:
                print("Decoded", len(items), flush=True)
        pipe._fit_policy(items[:231])
        floor = pipe.policy.config.commit_p
        print("Grid winner", floor, "feasible", pipe.fit_report["policy_fit_feasible"],
              "eWPM", pipe.fit_report["val_ewpm"], "wrong", pipe.fit_report["val_wrong_commit_rate"], flush=True)
        result = pipe.calibrate_commit(items[231:])
        assert result.threshold == sh.lambda_hat == .51
        assert asdict(pipe.policy.config) == asdict(components.policy.config)
        print("Rebuilt policy matches stored policy after LTT", flush=True)
        print(json.dumps({"floor": floor}))


def main():
    if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode):
        raise SystemExit("Use python -I -B with assertions enabled")
    for key, value in (("OMP_NUM_THREADS", "1"), ("CUDA_VISIBLE_DEVICES", "-1"), ("HIP_VISIBLE_DEVICES", "-1")):
        if os.environ.get(key) != value:
            raise SystemExit("CPU masks required")
    os.environ.update(OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1")
    global np
    import numpy as np

    if sys.argv[1:] == ["--grid"]:
        grid()
        return
    child = subprocess.run([sys.executable, "-I", "-B", str(Path(__file__).resolve()), "--grid"],
                           stdout=subprocess.PIPE, text=True, check=True)
    print(child.stdout, flush=True)
    floor = json.loads(child.stdout.splitlines()[-1])["floor"]
    replay = runpy.run_path(str(HERE / "replay_st15_grid.py"))
    r = replay["null_helpers"]()
    g = r.GuardData("S-T15")
    archived = json.loads((HERE / "results/summary.json").read_bytes())["guards"]["S-T15"]
    assert r.null_block(g, floor) == archived["nulls"]
    controls = r.group_control(g, floor)
    original = archived["group_control"]["lambda_only"]
    print("All 60 nulls matched. Group changes", {k: controls[k] for k in original if controls[k] != original[k]})


if __name__ == "__main__":
    main()
