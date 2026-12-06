"""Recompute the two historical held-out WER tables from local caches. Output is aggregate-only."""

import json
import os
import pickle
import re
import sqlite3
import sys
from collections import Counter
from contextlib import closing
from pathlib import Path

for device in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"):
    os.environ[device] = "-1"
for threads in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[threads] = "1"

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run as original
from fidetype.lm.llm import prompt_key
from fidetype.lm.phoneme_words import PronLexicon

DER = Path(os.environ.get("FIDETYPE_BCI_DATA", Path.home() / "bci-data")) / "derived"
P6 = HERE.parent / "2026-11-16-p15-06-halluc-bound"
P7 = HERE.parent / "2026-11-16-p15-07-halluc-bench"
T12 = HERE.parent / "2026-11-13-confirmatory-t12-v2"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


class EvidenceError(ValueError):
    pass


def check(condition, message):
    if not condition:
        raise EvidenceError(message)


class PrimitiveCache(pickle.Unpickler):
    def find_class(self, module, name):
        raise ValueError("base cache contains an unexpected object")


def llm_tables(folder):
    uri = (folder / "llm-cache.sqlite").as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        scores = {k: json.loads(v) for k, v in db.execute("SELECT k,v FROM scores")}
        rewrites = {k: json.loads(v) for k, v in db.execute("SELECT k,v FROM rewrites")}
    return scores, rewrites


class Pipeline(original.Pipeline):
    """Run the original arm construction with lookup-only base, score and rewrite providers."""

    def __init__(self, folder, folder6, dataset, prep, label_fn):
        with (folder / f"base-nbest-{dataset}.pkl").open("rb") as handle:
            self.base = PrimitiveCache(handle).load()
        self.scores, self.rewrites = llm_tables(folder)
        self.bound_scores, self.bound_rewrites = llm_tables(folder6)
        self.extra = {}
        extra = folder6 / "base-nbest-extra.pkl"
        if extra.exists():
            with extra.open("rb") as handle:
                self.extra = PrimitiveCache(handle).load()
        self.scorer = self.rewriter = self
        self.lam = prep["llm_weight"]
        self.stats = {}
        self.grounding = original.GroundingCheck(label_fn, tau=prep["tau"],
                                                  demote_margin=original.CFG["grounding"]["demote_margin"])

    def base_nbest(self, x):
        key = original.xkey(x)
        base = self.base[key]
        check(self.extra.get(key, base) == base, "benchmark base candidate mismatch")
        return base

    def score(self, texts):
        values = [self.scores[t] for t in texts]
        check(values == [self.bound_scores[t] for t in texts], "bound rescoring cache mismatch")
        return values

    def rewrite(self, guesses, constrained):
        key = prompt_key(guesses, constrained)
        value = self.rewrites[key]
        check(value == self.bound_rewrites[key], "bound rewrite cache mismatch")
        return value


def held(dataset):
    if dataset == "t15":
        folder = DER / "m4-01-02-lookahead"
        order = {s: i for i, s in enumerate(read(folder / "sessions.json"))}
        texts = read(folder / "texts.json")
        with np.load(folder / "logprobs-m4-12-fixed0.npz", allow_pickle=False) as archive:
            keys = sorted((k for k in archive.files if "|val_eval|" in k),
                          key=lambda k: (order[k.split("|")[0]], int(k.split("|")[2])))
            for key in keys:
                session, part, i, _ = key.split("|")
                yield archive[key].astype(np.float32), " ".join(texts[session][part][int(i)].split())
    else:
        folder = DER / "2026-11-13-confirmatory-t12-v2"
        texts = read(folder / "texts.json")
        check(read(folder / "logprobs-meta.json")["checkpoint_sha256"] == read(T12 / "config.json")[
            "decoder_checkpoint_sha256"], "T12 checkpoint mismatch")
        with np.load(folder / "logprobs.npz", allow_pickle=False) as archive:
            for row in read(T12 / "results/prep.json")["sessions"]:
                if row["role"] == "test":
                    session = row["session"]
                    for i, truth in enumerate(texts[session]["pool"]):
                        yield archive[f"{session}|pool|{i}"].astype(np.float32), " ".join(truth.split())


def verify_benchmark(dataset, refs, decisions, guard_id):
    system = "p15-06-B1_rescore_G"
    summary = read(P7 / "results/results.json")[dataset]["systems"][system]
    check(summary["status"] == "ok" and summary["guard_config_id"] == guard_id, "benchmark guard mismatch")
    counts = Counter()
    with (DER / "p15-07-halluc-bench" / f"records-{dataset}-{system}.jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            r = json.loads(line)
            if r["track"] != "real":
                continue
            i = counts.total()
            check(i < len(refs) and r["item"] == r["signal"] == r["language"] == i and r["truth"] == refs[i],
                  "benchmark real-track pairing mismatch")
            check(r["action"] == decisions[i]["action"] and r["text"] == decisions[i]["text"],
                  "benchmark decision mismatch")
            counts[r["action"]] += 1
    check(counts.total() == len(refs), "benchmark real-track length mismatch")
    return dict(counts)


def recheck(dataset, label_fn):
    sub = Path() if dataset == "t15" else Path(dataset)
    folder = DER / "f2-e3-llm-grounding" / sub
    folder6 = DER / "p15-06-halluc-bound" / sub
    p5 = read(HERE / "results" / f"results-{dataset}.json")
    p6 = read(P6 / "results" / f"results-{dataset}.json")["arms"]
    arms = [a for a, settings in original.CFG["arms"].items() if settings["ground"]]
    bound_names = {k for k, v in p6.items() if v["p15_05_arm"] in arms}
    check(bound_names == set(arms) | {"B1_rescore_G@most_right", "C1_rewrite_G@most_right"},
          "bound arm selections mismatch")
    pipe = Pipeline(folder, folder6, dataset, p5["ground_prep"], label_fn)
    saved = {a: read(folder / f"trials-{dataset}-{a}.json") for a in ["A0_ngram", *arms]}
    base = saved["A0_ngram"]["tops"]
    n = 701 if dataset == "t15" else 400
    check(len(base) == n, "baseline length mismatch")
    predictions = {a: [] for a in arms}
    refs = []
    for i, (lp, ref) in enumerate(held(dataset)):
        refs.append(ref)
        x = original.temper(lp, p5["ground_prep"]["frame_temperature"])
        candidates = pipe.base_nbest(x)
        check((candidates[0]["text"] if candidates else "") == base[i], "baseline cache order mismatch")
        for arm in arms:
            settings = original.CFG["arms"][arm]
            check(p5["arms"][arm]["frame_temperature"] == p5["ground_prep"]["frame_temperature"],
                  "arm frame temperature mismatch")
            before = pipe._run(dict(settings, ground=False), x, lang_x=None)
            after = pipe._run(settings, x, lang_x=None)
            old = before[0]["text"] if after else ""
            check(old == saved[arm]["tops"][i], "historical pipeline order mismatch")
            top = after[0]["text"] if after else ""
            decision = saved[arm]["decisions"][i]
            check(decision["choices"] and decision["choices"][0] == top, "sorted guard top-1 mismatch")
            predictions[arm].append(top)
    check(len(refs) == n, "reference length mismatch")
    words = sum(len(r.split()) for r in refs)
    check(original.wer(refs, base) == p5["arms"]["A0_ngram"]["wer"], "historical baseline WER mismatch")
    report = {"trials": n, "words": words, "baseline_errors": sum(original.word_errors(r, h) for r, h in zip(refs, base)),
              "arms": {}}
    for arm, tops in predictions.items():
        old = saved[arm]["tops"]
        old_wer = original.wer(refs, old)
        check(len(old) == len(saved[arm]["decisions"]) == n and old_wer == p5["arms"][arm]["wer"],
              "historical grounded WER mismatch")
        for name, row in p6.items():
            if row["p15_05_arm"] != arm:
                continue
            trials = read(folder6 / ("trials-" + name.replace("@", "-") + ".json"))
            check(trials["tops"] == old and row["arm"] == original.CFG["arms"][arm] and row["wer"] == old_wer
                  and row["frame_temperature"] == p5["arms"][arm]["frame_temperature"], "bound arm mismatch")
            if name == "B1_rescore_G":
                report["benchmark_real_actions"] = verify_benchmark(dataset, refs, trials["decisions"], row["config_id"])
        errors = sum(original.word_errors(r, h) for r, h in zip(refs, tops))
        report["arms"][arm] = {"old_errors": round(old_wer * words), "errors": errors, "wer": errors / words,
                               "changed": sum(a != b for a, b in zip(old, tops)),
                               "exact": sum(r == h for r, h in zip(refs, tops)),
                               "vs_A0": original.paired_bootstrap(refs, base, tops, original.CFG["bootstrap_B"],
                                                                  original.CFG["seed"])}
    return report


if __name__ == "__main__":
    try:
        lex = PronLexicon.from_cmudict(DER.parent / "lexicon/cmudict/cmudict.dict", original.B.phonemes_to_symbols,
                                      keep=lambda w: re.fullmatch(r"[a-z']+", w) is not None)
        labels = original.lexicon_label_fn(lex.prons, dict(zip(original.B.SYMBOL_VOCAB, range(len(original.B.SYMBOL_VOCAB)))),
                                          word_sep=" ", max_variants=original.CFG["grounding"]["max_variants"])
        print(json.dumps({s: recheck(s, labels) for s in ("t15", "t12")}, indent=2))
    except KeyError:
        sys.exit("Required cache key missing. No replacement predictions were generated.")
    except OSError as exc:
        sys.exit(f"Cannot read required cache ({type(exc).__name__}).")
    except EvidenceError as exc:
        sys.exit(str(exc))
    except Exception as exc:
        sys.exit(f"Cache scoring failed ({type(exc).__name__}).")
