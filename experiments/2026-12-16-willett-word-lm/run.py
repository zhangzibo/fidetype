"""P14-12 frozen word correction. In-memory replay, aggregate output only."""
import bz2
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import json
import math
import os
from pathlib import Path
import sys

import numpy as np

from fidetype import trust
from fidetype.adapters import willett_handwriting as W
from fidetype.benchmark import scorecard, tracks
from fidetype.benchmark.registry import normalize
from fidetype.eval.metrics import edit_distance

ROOT = Path(__file__).resolve().parents[2]
TRACK = "willett-hw"
NORM = scorecard.scoring_track(TRACK).normalizer
CONDITIONS = ("real", "shuffled", "zeros")
MAT = "bdff15e69f4a610c9377446e99ae97bc75e21620a58666898824922866e14161"
TRUTH = "4053c5930a80ba27ad6ad49395cc78255844d29b233ad470ed020f05d709e01c"
CORPUS = "1a2d75ac07aa5d035bff4e2bf053139dfd3b1f1645f6fd3d76fc852cc9ef6020"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").digest()


def counts(lines, limit=50_000):
    tokens = Counter()
    allowed = set(W.VOCAB)
    for line in lines:
        fields = line.rstrip("\n").split("\t")
        if len(fields) >= 3:
            text = fields[2].lower()
            if set(text) <= allowed:
                tokens.update(text.split())
    return dict(tokens.most_common(limit))


def best(items):
    return sorted(items, key=lambda pair: (-pair[1], pair[0]))[:10]


def decoder(words):
    # All choices have the same number of tokens and space frames.
    total = sum(words.values()) + len(words) + 2
    prior = {w: math.log((count + 1) / total) for w, count in words.items()}
    unknown = math.log(2 / total)

    def word_unigram(lp):
        rows = lp[::2, 1:]
        order = np.argsort(-rows, axis=1, kind="stable")
        greedy = "".join(W.VOCAB[j] for j in order[:, 0])
        partial = [("", 0.)]
        start = 0
        for token in greedy.split():
            start = greedy.index(token, start)
            end = start + len(token)
            base = sum(float(rows[i, order[i, 0]]) for i in range(start, end))
            options = [(token, base + 0.4 * prior.get(token, unknown))]
            for j, i in enumerate(range(start, end)):
                alternatives = [k for k in order[i, 1:4] if W.VOCAB[k] != " "][:2]
                for k in alternatives:
                    other = token[:j] + W.VOCAB[k] + token[j+1:]
                    if other in prior:
                        diff = float(rows[i, k] - rows[i, order[i, 0]])
                        options.append((other, base + diff + 0.4 * prior[other]))
            top = best(options)
            partial = best(((prefix + " " + w).lstrip(), a + b)
                           for prefix, a in partial for w, b in top)
            start = end
        return partial if start else []

    return word_unigram


def condition(st, name, key):
    if name == "real":
        return st
    p = np.exp(st.log_probs.astype(np.float64))
    if name == "shuffled":
        seed = int(hashlib.sha256(key.encode()).hexdigest()[:8], 16)
        p = p[np.random.default_rng(seed).permutation(len(p))]
    else:
        require(name == "zeros", "unknown control")
        p = np.full_like(p, 1 / p.shape[1])
    return W.char_stream(p, st.frame_times, dict(st.meta))


def streams(units):
    path = session = None
    for u in units:
        if path != u.ref["file"]:
            session = None
            path = u.ref["file"]
            session = W.load_sentences(path)
        yield W.trial_stream(session, int(u.ref["index"]), int(u.ref["session_index"]))


def frames(st):
    return W.to_ctc_stream(st).log_probs.astype(np.float32)


def entry(guard, x, decode):
    if guard is None:
        candidates = decode(x.astype(np.float64))
        return candidates[0][0] if candidates else "", None
    # Capture the frame decoder's actual list, even when no choices are shown.
    previous = guard._last_nb
    result = guard.decide(x)
    nb = guard._last_nb
    require(nb is not None and nb is not previous, "missing new decoder list")
    return nb.candidates[0].text if len(nb) else "", result


def add(c, truth, greedy, corrected, result):
    ref, g, h = (normalize(t, NORM) for t in (truth, greedy, corrected))
    c.update(n=1, chars=len(ref), greedy_edits=edit_distance(ref, g),
             edits=edit_distance(ref, h), greedy_exact=int(g == ref), exact=int(h == ref),
             gains=int(g != ref == h), losses=int(g == ref != h))
    if result is None:
        return
    require(result.action in ("commit", "offer", "withhold"), "unexpected action")
    c[result.action] += 1
    if result.action == "commit":
        require(result.text is not None, "missing commit text")
        c["wrong"] += int(normalize(result.text, NORM) != ref)


def summarize(c):
    n = c["n"]
    require(n and c["chars"] and c["exact"] == c["greedy_exact"] + c["gains"] - c["losses"],
            "invalid totals")
    actions = sum(c[k] for k in ("commit", "offer", "withhold"))
    require(actions in (0, n), "incomplete decisions")
    row = dict(c, greedy_cer=c["greedy_edits"]/c["chars"], cer=c["edits"]/c["chars"],
               greedy_accuracy=c["greedy_exact"]/n, accuracy=c["exact"]/n)
    for key in ("commit", "offer", "withhold", "wrong"):
        row[key] = c[key] if actions else None
    row.update(coverage=c["commit"]/n if actions else None,
               wrong_rate=c["wrong"]/n if actions else None,
               error_among_commits=c["wrong"]/c["commit"] if c["commit"] else None)
    return row


def roster(data, truth_path):
    split = tracks.load_split(TRACK)
    units = tracks.local_units(TRACK, data)
    check = tracks.verify_units(split, units)
    require(check.ok and not check.skipped_sets and not check.extra, "split mismatch")
    truth = scorecard.read_truth(truth_path, TRACK, split)
    full = tracks.select_units(split, units, "test")
    test = [u for u in full if u.ref["rnn"]]
    cal = [u for u in units if u.set == "trial" and u.split in ("train", "val") and u.ref["rnn"]]
    require((len(cal), len(test), len(full)) == (195, 81, 254), "roster mismatch")
    require({tracks.id_hash(TRACK, u.id) for u in full} == set(truth), "truth roster mismatch")
    return cal, test, truth


def calibrate(cx, texts, decode):
    return trust.calibrate(cx, texts, alpha=0.05, delta=0.1, vocab=list(W.CTC_VOCAB),
                           blank=0, input_scale="log_probs", frame_period=0.1,
                           decode_fn=decode, decoder_name="willett2021-rnn",
                           modality="intracortical", name="p14-12-word", seed=0, audit_text=False)


def freeze(cx, texts, decode):
    try:
        guard = calibrate(cx, texts, decode)
    except trust.NullControlError as exc:
        guard = None
        s, controls, cause = exc.sheet, exc.report, exc.cause
        require(s is not None, "missing refusal diagnostics")
        status = "refused"
    else:
        s, controls, cause = guard.sheet, guard.sheet.controls, None
        status = "feasible" if s.feasible and math.isfinite(s.commit_threshold) else "vacuous"
    require((s.n_fit, s.n_policy, s.n_ltt) == (49, 73, 73), "guard partition mismatch")
    return guard, dict(status=status, cause=cause, split=[s.n_fit, s.n_policy, s.n_ltt],
                       candidate=dict(feasible=s.feasible, ltt_commits=s.ltt_commits,
                                      ltt_wrong=s.ltt_wrong_commits,
                                      threshold=s.commit_threshold if math.isfinite(s.commit_threshold) else "inf"),
                       controls=[dict(name=c.name, n=c.n, commits=c.n_commit, allowed=c.allowed)
                                 for c in controls])


def run():
    root = Path(os.environ.get("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser()
    data = root / "raw/willett-handwriting/extracted/handwritingBCIData"
    truth_path = root / "derived/p6-02-scorer/truth/willett-hw.jsonl"
    config = ROOT / "experiments/2026-11-10-b2t25-trust/config.json"
    corpus = Path(json.loads(config.read_bytes())["tatoeba_eng"])
    files = sorted(data.glob("Datasets/*/sentences.mat"))
    require(len(files) == 10 and hashlib.sha256(b"".join(map(digest, files))).hexdigest() == MAT
            and digest(truth_path).hex() == TRUTH and digest(corpus).hex() == CORPUS, "input mismatch")
    with bz2.open(corpus, "rt", encoding="utf-8") as f:
        words = counts(f)
    require(len(words) == 50_000, "vocabulary mismatch")
    decode = decoder(words)
    cal, test, truth = roster(data, truth_path)
    guard, diagnostics = freeze([frames(st) for st in streams(cal)],
                                [u.payload.rsplit("|", 1)[0] for u in cal], decode)
    totals = {name: Counter() for name in CONDITIONS}
    for u, st in zip(test, streams(test), strict=True):
        key = tracks.id_hash(TRACK, u.id)
        for name in CONDITIONS:
            stream = condition(st, name, key)
            top, action = entry(guard, frames(stream), decode)
            add(totals[name], truth[key]["text"], " ".join(W.greedy_text(stream).split()), top, action)
    rows = {name: summarize(c) for name, c in totals.items()}
    card = json.loads((ROOT / "benchmark/results/v0.2/willett-hw__rnn-published__always-commit.json").read_bytes())
    baseline = [card["metrics"]["cer"]["value"]] + [card["controls"][k]["cer_control"] for k in CONDITIONS[1:]]
    require(rows["real"]["greedy_exact"] == 3 and all(
        abs(rows[k]["greedy_cer"] - v) <= 1e-10 for k, v in zip(CONDITIONS, baseline, strict=True)),
        "historical control mismatch")
    return dict(coverage="[partial: 81/254]", conditions=rows, guard=diagnostics)


if __name__ == "__main__":
    require(sys.flags.isolated and sys.dont_write_bytecode and
            all(os.getenv(k) == "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES")) and
            all(os.getenv(k) == "1" for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")),
            "require isolated CPU execution")
    try:
        with redirect_stdout(None), redirect_stderr(None):
            report = json.dumps(run(), allow_nan=False, indent=2)
    except Exception as error:
        raise SystemExit(f"Replay stopped ({type(error).__name__}). No results released.") from None
    print(report)
