"""Prospective physical-edit feedback replay. The predictor never opens references."""
import argparse
from collections import Counter
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from fidetype.adapters.emg2qwerty import typed_char


HERE = Path(__file__).resolve().parent
N_SHAM = 100


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def registration():
    """The parent publishes this aggregate-only gate after independent eligibility review."""
    rel = HERE.relative_to(HERE.parents[1]).as_posix()
    record = subprocess.run(["git", "show", f"HEAD:{rel}/registration.json"], cwd=HERE,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    require(record.returncode == 0, "no committed independent registration")
    reg = json.loads(record.stdout)
    for name in ("plan.md", "replay.py"):
        normalized = (HERE / name).read_bytes().replace(b"\r\n", b"\n")
        require(sha(normalized) == reg[name], "protocol differs from reviewed registration")
    require(reg["eligible"] is True, "cohort has not passed independent review")
    return reg["manifest_sha256"]


def bound_json(path, digest):
    data = path.read_bytes()
    require(sha(data) == digest, "private file differs from frozen inventory")
    return json.loads(data)


def publish(path, value):
    """Publish one complete private file; preserve any existing destination."""
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
    try:
        with tmp.open("wb") as f:
            f.write(json.dumps(value, allow_nan=False, separators=(",", ":")).encode())
            f.flush()
            os.fsync(f.fileno())
        os.link(tmp, path)
    finally:
        tmp.unlink()


def inventory(manifest):
    sessions = manifest["sessions"]
    by_user = {}
    seen_sessions = set()
    seen_items = set()
    for s in sessions:
        require(s["session"] not in seen_sessions and type(s["order"]) is int, "invalid session inventory")
        seen_sessions.add(s["session"])
        items = s["items"]
        require(isinstance(items, list) and items and all(isinstance(i, str) and i for i in items)
                and len(set(items)) == len(items) and seen_items.isdisjoint(items), "invalid prompt inventory")
        seen_items.update(items)
        by_user.setdefault(s["typist"], []).append(s)
    require(len(by_user) >= 8, "fewer than eight eligible typists")
    for group in by_user.values():
        group.sort(key=lambda s: s["order"])
        require(len(group) >= 2 and len({s["order"] for s in group}) == len(group)
                and all(s["role"] == "adapt" for s in group[:-1]) and group[-1]["role"] == "eval",
                "adaptation must precede the last evaluation session")
    return by_user


def key_categories(keys):
    require(isinstance(keys, list) and all(isinstance(k, str) and k for k in keys),
            "physical key sequence must be a list of key names")
    for key in keys:
        if key in {"Key.shift", "Key.shift_l", "Key.shift_r", "Key.caps_lock"}:
            continue
        c = typed_char(key)
        if c in {"\x08", " ", "\r"}:
            yield {"\x08": "backspace", " ": "space", "\r": "enter"}[c]
        else:
            yield "char" if c.isprintable() and len(c) == 1 and not c.isspace() else "unsupported"


def markers(keys):
    """Derive marked word ordinals using only physical event categories."""
    words = []
    length = 0
    marked = separated = ended = False
    for k in keys:
        if k == "enter":
            ended = True
        elif ended:
            return None
        elif k == "char":
            length += 1
        elif k == "backspace":
            if length:
                marked = True
                length -= 1
            elif separated:
                return None
        elif k == "space":
            if not length and marked:
                return None
            if length:
                words.append(marked)
            length, marked, separated = 0, False, True
        else:
            return None
    if not length and marked:
        return None
    return words + ([marked] if length else [])


def candidates(row):
    choices = row["candidates"]
    require(isinstance(choices, list) and choices, "missing frozen first choice")
    result = []
    for text, score in choices[:20]:
        require(isinstance(text, str) and type(score) in (int, float) and math.isfinite(score),
                "invalid frozen candidate")
        require(not result or score <= result[-1][1], "candidate order differs from frozen score order")
        result.append((text.lower().split(), score))
    return result


def verify_baseline(rows, archived):
    for i, row in rows.items():
        candidates(row)
        require(row["candidates"][0][0] == archived[i], "first choice differs from frozen prediction")


def learn(rows, coverage):
    exposures = Counter()
    marked = [Counter() for _ in range(1 + N_SHAM)]
    generators = [np.random.Generator(np.random.PCG64(i)) for i in range(N_SHAM)]
    for row in rows:
        words = candidates(row)[0][0]
        flags = markers(key_categories(row["keys"]))
        coverage["adapt_prompts"] += 1
        if flags is None or len(words) != len(flags):
            continue
        coverage["mapped_prompts"] += 1
        coverage["exposures"] += len(words)
        coverage["marks"] += sum(flags)
        exposures.update(words)
        marked[0].update(w for w, flag in zip(words, flags) if flag)
        for rng, counter in zip(generators, marked[1:]):
            counter.update(words[i] for i in rng.choice(len(words), sum(flags), replace=False))
    penalties = []
    for counter in marked:
        base = (sum(counter.values()) + 1) / (sum(exposures.values()) + 2)
        penalties.append({w: min(1., max(0., math.log((m + 1) / (exposures[w] + 2) / base)))
                          for w, m in counter.items()})
    return penalties


def predict(manifest, adaptation, evaluation):
    groups = inventory(manifest)
    coverage = Counter(adapt_prompts=0, mapped_prompts=0, exposures=0, marks=0, with_alternative=0)
    predicted = {}
    for role, rows in (("adapt", adaptation), ("eval", evaluation)):
        required = {"candidates", "keys"} if role == "adapt" else {"candidates"}
        require(set(rows) == {i for s in manifest["sessions"] if s["role"] == role for i in s["items"]}
                and all(set(row) == required for row in rows.values()), "decoder bundle inventory mismatch")
    for group in groups.values():
        fits = learn((adaptation[i] for s in group[:-1] for i in s["items"]), coverage)
        for i in group[-1]["items"]:
            choices = candidates(evaluation[i])
            first, base_score = choices[0]
            alternatives = []
            for rank, (words, score) in enumerate(choices[1:], 1):
                if len(words) == len(first):
                    diffs = [a for a, b in zip(first, words) if a != b]
                    if len(diffs) == 1:
                        alternatives.append((rank, score, diffs[0]))
            coverage["with_alternative"] += bool(alternatives)
            ranks = [0]
            for penalties in fits:
                best, best_score = 0, base_score
                for rank, score, word in alternatives:
                    adjusted = score + penalties.get(word, 0.)
                    if adjusted > best_score:
                        best, best_score = rank, adjusted
                ranks.append(best)
            predicted[i] = ranks
    return {"coverage": coverage, "ranks": predicted}


def aligned(ref, hyp):
    """Edit distance and deterministic reference alignment for every frozen slot."""
    d = [list(range(len(hyp) + 1))]
    for i, r in enumerate(ref, 1):
        row = [i]
        for j, h in enumerate(hyp, 1):
            row.append(min(d[-1][j] + 1, row[-1] + 1, d[-1][j-1] + (r != h)))
        d.append(row)
    i, j = len(ref), len(hyp)
    slots = [None] * j
    while i or j:
        if i and j and d[i][j] == d[i-1][j-1] + (ref[i-1] != hyp[j-1]):
            slots[j-1] = ref[i-1]
            i, j = i-1, j-1
        elif i and d[i][j] == d[i-1][j] + 1:
            i -= 1
        else:
            j -= 1
    return d[-1][-1], slots


def endpoints(counts):
    f, b, *sham = counts
    return ((f["errors"] - b["errors"]) / f["words"],
            (sum(s["errors"] for s in sham) / N_SHAM - b["errors"]) / f["words"],
            b["damaged"] / f["initial_correct"] if f["initial_correct"] else None)


def score(manifest, seal, evaluation, references):
    groups = inventory(manifest)
    expected = {i for group in groups.values() for i in group[-1]["items"]}
    require(expected == set(references) == set(evaluation) == set(seal["ranks"]), "incomplete scoring inventory")
    keys = "prompts words errors initial_correct changes repaired damaged wrong_to_wrong changed_insertions".split()
    def counters():
        return [Counter(dict.fromkeys(keys, 0)) for _ in range(2 + N_SHAM)]
    pooled = counters()
    effects = []
    for group in groups.values():
        counts = counters()
        for i in group[-1]["items"]:
            ref = references[i].lower().split()
            require(ref, "empty evaluation reference")
            choices = candidates(evaluation[i])
            first = choices[0][0]
            distance, slots = aligned(ref, first)
            correct = sum(a == b for a, b in zip(first, slots))
            ranks = seal["ranks"][i]
            require(len(ranks) == len(counts) and ranks[0] == 0, "incomplete sealed arms")
            for count, rank in zip(counts, ranks):
                require(type(rank) is int and 0 <= rank < len(choices), "invalid sealed rank")
                words = choices[rank][0]
                count.update(prompts=1, words=len(ref), initial_correct=correct,
                             errors=aligned(ref, words)[0] if rank else distance)
                for old, new, target in zip(first, words, slots):
                    if new != old:
                        count["changes"] += 1
                        if target is None:
                            count["changed_insertions"] += 1
                        elif old == target:
                            count["damaged"] += 1
                        elif new == target:
                            count["repaired"] += 1
                        else:
                            count["wrong_to_wrong"] += 1
        for total, count in zip(pooled, counts):
            total.update(count)
        effects.append(endpoints(counts))
    gains = endpoints(pooled)
    n = len(groups)
    tests = []
    for j, (limit, sign) in enumerate(((.01, 1), (0., 1), (.01, -1))):
        if any(e[j] is None for e in effects):
            tests.append(None)
            continue
        k = sum(sign * (e[j] - limit) > 0 for e in effects)
        p = sum(math.comb(n, v) for v in range(k, n+1)) / 2**n
        tests.append({"successes": k, "typists": n, "p": p, "passed": p <= .05 and sign*(gains[j]-limit)>0})
    def summary(count):
        return {**count, "word_accuracy": 1-count["errors"]/count["words"],
                "damage_fraction": count["damaged"]/count["initial_correct"] if count["initial_correct"] else None,
                "damage_among_changes": count["damaged"]/count["changes"] if count["changes"] else None,
                "per_1000_ref_words": {k: 1000*count[k]/count["words"] for k in keys[-4:]}}
    sham_mean = summary({k: sum(c[k] for c in pooled[2:])/N_SHAM for k in keys})
    seed_fractions = [c["damaged"]/c["changes"] for c in pooled[2:] if c["changes"]]
    sham_mean["seeds_with_changes"] = len(seed_fractions)
    sham_mean["damage_among_changes"] = sum(seed_fractions)/N_SHAM if len(seed_fractions) == N_SHAM else None
    return {"typists": n, "coverage": seal["coverage"], "frozen": summary(pooled[0]), "backspace": summary(pooled[1]),
            "sham_mean": sham_mean, "backspace_minus_frozen_pp": 100*gains[0],
            "backspace_minus_sham_pp": 100*gains[1], "sign_tests": tests,
            "verdict": "insufficient" if None in tests else "support" if all(t["passed"] for t in tests) else "no support"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["predict", "score"])
    parser.add_argument("archive", type=Path)
    parser.add_argument("seal", type=Path)
    parser.add_argument("--seal-sha256")
    args = parser.parse_args(argv)
    digest = registration()
    root = args.archive
    manifest = bound_json(root / "manifest.json", digest)
    inventory(manifest)
    archived = bound_json(root / "baseline.json", manifest["baseline_sha256"])
    require(set(archived) == {i for s in manifest["sessions"] for i in s["items"]}, "incomplete baseline inventory")
    evaluation = bound_json(root / "evaluation.json", manifest["evaluation_sha256"])
    verify_baseline(evaluation, archived)
    if args.stage == "predict":
        adaptation = bound_json(root / "adaptation.json", manifest["adaptation_sha256"])
        verify_baseline(adaptation, archived)
        seal = predict(manifest, adaptation, evaluation)
        seal["manifest_sha256"] = digest
        publish(args.seal, seal)
        print("sealed predictions SHA256", sha(args.seal.read_bytes()))
    else:
        seal = bound_json(args.seal, args.seal_sha256)
        require(seal["manifest_sha256"] == digest, "seal belongs to another inventory")
        refs = bound_json(root / "references.json", manifest["references_sha256"])
        print(json.dumps(score(manifest, seal, evaluation, refs), allow_nan=False))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, IndexError):
        raise SystemExit("Replay stopped. Check registration, inventory, input format and private file bindings.")
