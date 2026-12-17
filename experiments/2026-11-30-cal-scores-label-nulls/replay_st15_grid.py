"""Read-only S-T15 split, decoder-cache compatibility and group-control replay."""
from __future__ import annotations

import argparse
import ast
import datetime
import hashlib
import json
import math
import os
import re
from collections import Counter, defaultdict
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from fidetype.adapters.b2t25 import normalize_words
from fidetype.benchmark import scorecard, tracks
from fidetype.trust import dropin

HERE = Path(__file__).resolve().parent
DER = Path(os.environ.get("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser() / "derived"
TRACK = "b2t25-t15"


def split(z, saved):
    """Mirror stage_t15 without creating a decoder or opening recording files."""
    truth = scorecard.read_truth(DER / "p6-02b-v02-entries/truth/b2t25-t15.jsonl", TRACK)
    by = defaultdict(list)
    for row in truth.values():
        by[normalize_words(row["text"])].append(int(row["group"][3:]))
    source = DER / "m4-01-02-lookahead"
    sessions = json.loads((source / "sessions.json").read_bytes())
    texts = json.loads((source / "texts.json").read_bytes())

    def day(s):
        return (datetime.date(*map(int, s[4:].split("."))) - datetime.date(2023, 1, 1)).days

    votes = Counter(day(s) - n for s, parts in texts.items() for w in parts.get("val_eval", [])
                    for n in by[normalize_words(w)])
    off = votes.most_common(1)[0][0]
    keys = sorted((k for k in z.files if "|val_select|" in k),
                  key=lambda k: (sessions.index(k.split("|")[0]), int(k.split("|")[2])))
    keep = []
    for k in keys:
        s, part, i, _ = k.split("|")
        if day(s) - off not in by[normalize_words(texts[s][part][int(i)])]:
            keep.append(k)
    assert (len(keys), len(keep)) == (722, 616)
    order = np.random.default_rng(0).permutation(len(keep))
    policy = [keep[i] for i in order[154:385]]
    ltt = [keep[i] for i in order[385:]]
    assert saved["h"] == [tracks.id_hash(TRACK, f"m4-13-val_select|{k}") for k in ltt]
    assert saved["g"] == [tracks.group_hash(TRACK, f"day{day(k.split('|')[0])-off:03d}") for k in ltt]
    print("Verified LTT IDs and groups", len(ltt))
    return policy + ltt


def check_cache(saved):
    guard = dropin.load(HERE.parent / "2026-11-17-p6-02b-v02-entries/results/guard-t15-m4-13.json",
                        decode_fn=lambda _: [])
    assert guard.config_id == saved["reproduction"]["config_id"] == "tcfg-995e4aad89eb96aa"
    sh = guard.sheet
    assert (sh.seed, sh.n_fit, sh.n_policy, sh.n_ltt) == (0, 154, 231, 231)
    scaler = guard.config.build().frame_scaler
    with np.load(DER / "trust-reruns-m4-13/logprobs-m4-13-long0-val_select.npz") as z:
        keys = split(z, saved)

        def fingerprints(temperature):
            scaler.temperature = temperature
            result = []
            for k in keys:
                stream = guard._codec.stream(z[k].astype(np.float32))
                lp = scaler.transform_stream(stream).log_probs
                result.append(hashlib.sha1(np.ascontiguousarray(lp, dtype=np.float32).tobytes()).digest())
            return result

        original = fingerprints(scaler.temperature)
        control = fingerprints(2.37015800035291)  # F2 M4-13, different calibration
    # Scan the producers' SHORT_BINBYTES and hex SHA-1 forms. Never unpickle private files.
    names = {"base-nbest-t15.pkl", "base-nbest-new.pkl", "base-nbest-extra.pkl",
             "word-decode-cache.pkl", "nbest.pkl", "decode-b2t-words-main.pkl"}
    files = [p for p in DER.rglob("*.pkl") if p.name in names]
    matched = set()
    positive = DER / "f2-reruns-m4-13/p15-05/base-nbest-t15.pkl"
    assert positive in files
    for path in files:
        data = path.read_bytes()
        hits = {m[1] for m in re.finditer(rb"C\x14(?=(.{20}))", data, re.S)}
        hits.update(bytes.fromhex(m[0].decode()) for m in re.finditer(rb"[0-9a-f]{40}", data))
        if path == positive:
            assert all(k in hits for k in control)
            print("F2 control hits", len(control))
        matched.update(hits.intersection(original))
    print("Cache files, original policy hits, LTT hits", len(files),
          sum(k in matched for k in original[:231]), sum(k in matched for k in original[231:]))


def null_helpers():
    # Keep the runner's exact functions and seeds. Skip its thread overrides and all stages.
    path = HERE / "run.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    functions = set("jnum fnum items_path load_items derangement null_labels mwu_greater step_fn GuardData "
                    "null_block shuffled_groups nw_fixed_share within_group_support group_control".split())
    constants = set("ALPHA DELTA NULLS SEEDS R1_MAX R2_P NULL_CODE RNG_TAG GUARDS "
                    "CTL_TAG CTL_GROUPINGS CTL_NP CTL_P CTL_R2_MAX".split())
    tree.body = [node for node in tree.body
                 if (isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in functions)
                 or (isinstance(node, ast.Assign) and isinstance(node.value, (ast.Constant, ast.Tuple,
                                                                               ast.Call, ast.Dict))
                     and any(isinstance(t, ast.Name) and t.id in constants for t in ast.walk(node.targets[0])))]
    ns = dict(np=np, math=math, json=json, Path=Path, OWN=DER / "cal-scores-label-nulls")
    exec(compile(tree, str(path), "exec"), ns)
    return SimpleNamespace(**ns)


def replay(r, g):
    public = json.loads((HERE / "results/summary.json").read_bytes())["guards"]["S-T15"]
    assert r.null_block(g, -math.inf) == public["nulls"]
    draws = defaultdict(list)
    run = g.null_run

    def observe(kind, rng, floor, users=None):
        result = run(kind, rng, floor, users)
        draws[kind].append(result)
        return result

    g.null_run = observe
    result = r.group_control(g, -math.inf)
    archived = public["group_control"]["lambda_only"]
    if "within_group_support" not in archived:
        result.pop("within_group_support")  # introduced after the original summary
    assert result == archived
    for kind, count in [("NW", 10000), ("NP", 500)]:
        # group_control first repeats the 20 published draws for each kind.
        extra = [row["threshold"] for row in draws[kind][20:]]
        assert len(extra) == count
        print(kind, count, "minimum", min(extra), "raised by .30/.40/.50",
              [sum(t < f for t in extra) for f in (0.3, 0.4, 0.5)])
    baseline = draws
    draws = defaultdict(list)
    assert r.null_block(g, 0.5) == public["nulls"]
    draws.clear()
    alternative = r.group_control(g, 0.5)
    for kind in ("NW", "NP"):
        losses = [a["commits"] - b["commits"]
                  for a, b in zip(baseline[kind], draws[kind], strict=True)]
        assert min(losses) >= 0
        print(kind, "draws with fewer commits, total removed", sum(x > 0 for x in losses), sum(losses))
    print("Changes at .50", {k: alternative[k] for k in archived if alternative[k] != archived[k]})


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled")
    runner = null_helpers()
    guard_data = runner.GuardData("S-T15")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scan-caches", action="store_true",
                        help="Also check historic decoder caches. Use only on an idle derived tree.")
    if parser.parse_args().scan_caches:
        check_cache(guard_data.d)
    replay(runner, guard_data)
