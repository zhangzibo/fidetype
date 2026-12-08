"""Post-training CPU entry: python -I draw_holdout.py.

After final training, decode_archives.py publishes one generation under
t15-calho/draw-inputs. Its manifest selects both files. holdout.npz and
reference.npz contain float32 log-probabilities keyed by session|part|index,
and scalar strings split_sha256, source_sha256, checkpoint_sha256 and code_sha256. The producer saves
the SHA-256 of the completed archive in its sibling .sha256 file. The holdout archive
contains calibration_holdout, val_select and val_eval; reference omits train.
After final training, run draw_holdout.py --prepare-fit to produce fit.json
and its companion receipt directly from fit_tune() on the registered tune set.
Reference values are fixed by P15-22. Truth, pool order and timing come from
the source session files. Completed draw flags are checkpointed under t15-calho.
"""
import argparse
import hashlib
import inspect
import json
import math
import re
import sqlite3
import sys
from contextlib import ExitStack, closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import fidetype
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fit_tune as F
import holdout as H
import train_holdout as trainer
from fidetype import trust
from fidetype.adapters import b2t25 as B
from fidetype.benchmark import hallucination as HB
from fidetype.benchmark.safe_wpm import (CorrectionRule, READ_S_PER_COMMIT, READ_S_PER_WORD,
                                         calibration_draw_interval, controls_from_sheet,
                                         guarantee_from_sheet, prefix_outcome)
from fidetype.benchmark.scoring import bootstrap_weights
from fidetype.eval.metrics import ctc_greedy_decode, edit_distance
from fidetype.trust.calibration import TemperatureScaler

ALPHA, GAZE, BOOT = 0.05, 4.0153, 2000
COUNTS = (1966, 722, 701)
REF = dict(frame_temperature=2.37015800035291, tau=0.06996627059278283,
           fluent_logp_per_word=-7.88165954200173, llm_weight=1.0)


@dataclass
class Trial:
    key: str
    text: str
    phones: str
    bins: int


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def content_sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def trial_digest(key, text, phones, features):
    """Bind the key, label, ordered phoneme IDs and the exact feature matrix used for inference."""
    header = json.dumps([key, text, phones.tolist(), features.dtype.str, features.shape], separators=(",", ":"))
    digest = hashlib.sha256(header.encode())
    digest.update(np.ascontiguousarray(features).data)
    return digest.hexdigest()


def final_binding(root):
    own = root / "t15-calho"
    split = sha(own / "split.json")
    final = sha(own / "runs" / trainer.RUN / "latest.pt")
    ledger = own / "training-clock.sqlite"
    with closing(sqlite3.connect(ledger.as_uri() + "?mode=ro", uri=True)) as db:
        if not db.execute("SELECT 1 FROM checkpoints WHERE digest=? AND run=? AND split=? AND step=? "
                          "AND EXISTS(SELECT 1 FROM launches WHERE split=? AND outcome='done')",
                          (final, trainer.RUN, split, trainer.STEPS, split)).fetchone():
            raise ValueError("expected the completed final holdout checkpoint")
    return split, final


def fit_binding(root):
    own = root / "t15-calho"
    split, final = final_binding(root)
    return dict(split_sha256=split, checkpoint_sha256=final, assets=pipeline_assets(), code=fit_source_id(),
                tune_labels=sha(own / "tune-labels.json"),
                source=H.tune_source_version(root / "m4-01-02-lookahead"))


def pipeline_assets():
    bt = HERE.parent / "2026-11-10-b2t25-trust"
    ground = HERE.parent / "2026-11-16-f2-e3-llm-grounding"
    cfg = json.loads((bt / "config.json").read_bytes())
    model = json.loads((ground / "config.json").read_bytes())["llm"]
    counts = "word_counts_cache" if Path(cfg["word_counts_cache"]).is_file() else "tatoeba_eng"
    assets = {key: sha(Path(cfg[key])) for key in ("cmudict", "char_lm", counts)}
    assets["llm"] = sha(Path(model["path"]))
    if assets["llm"] != model["sha256"]:
        raise ValueError("wrong grounding model digest")
    return assets


def source_sha(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def archive_code_id():
    m4 = HERE.parent / "2026-11-15-m4-13-long-train"
    e2 = HERE.parent / "2026-11-23-e2-self-teaching-t15"
    sources = [HERE / name for name in ("decode_archives.py", "decode_tune.py", "train_holdout.py",
                                        "holdout.py", "draw_holdout.py")]
    sources.extend([m4 / "train.py", m4 / "t15.py", m4 / "config.json", e2 / "e2.py", e2 / "config.json"])
    manifest = {p.relative_to(HERE.parent).as_posix(): source_sha(p) for p in sources}
    manifest["fidetype/decoders/lookahead_gru.py"] = source_sha(Path(inspect.getfile(F.D.LookaheadGRUConfig)))
    manifest["fidetype/adapters/b2t25.py"] = source_sha(Path(B.__file__))
    return content_sha(manifest)


def archive_generation(folder):
    receipt = json.loads((folder / "archives.json").read_bytes())
    generation = receipt["generation"]
    if not re.fullmatch(r"[0-9a-f]{32}", generation) or receipt["code_sha256"] != archive_code_id():
        raise ValueError("stale or invalid decode generation")
    base = folder / "archives" / generation
    if base.resolve() != base:
        raise ValueError("redirected decode generation")
    return base, receipt


def fit_source_id():
    # Discover the package supplying this process, including local/untracked
    # dependencies. Separate CLI invocations may use different editable installs.
    package = Path(fidetype.__file__).resolve().parent
    manifest = {"fidetype/" + p.relative_to(package).as_posix(): source_sha(p)
                for p in package.rglob("*.py")}
    experiments = HERE.parent
    sources = {
        HERE.name: ("fit_tune.py", "decode_tune.py", "holdout.py", "train_holdout.py", "tune_smoke.py"),
        "2026-11-10-b2t25-trust": ("run.py", "config.json", "results/tune.json"),
        "2026-11-16-f2-e3-llm-grounding": ("run.py", "config.json"),
        "2026-11-23-e2-self-teaching-t15": ("e2.py", "config.json"),
        "2026-11-15-m4-13-long-train": ("train.py", "t15.py", "config.json"),
    }
    for folder, names in sources.items():
        for name in names:
            manifest["experiments/" + folder + "/" + name] = source_sha(experiments / folder / name)
    return content_sha(manifest)


def prepare_fit(root):
    binding = fit_binding(root)
    values = F.fit_tune()
    if binding != fit_binding(root) or values["checkpoint"] != "holdout":
        raise ValueError("inputs changed during the final holdout fit")
    folder = root / "t15-calho" / "draw-inputs"
    folder.mkdir(exist_ok=True)
    if values["tau"] == math.inf:
        values["tau"] = "inf"
    digest = H._write_json(folder / "fit.json", values)
    H._write_json(folder / "fit-receipt.json", dict(binding=binding, fit_sha256=digest))


def load_inputs(root):
    own, source = root / "t15-calho", root / "m4-01-02-lookahead"
    folder = own / "draw-inputs"
    binding = fit_binding(root)
    split, final = binding["split_sha256"], binding["checkpoint_sha256"]
    receipt = json.loads((folder / "fit-receipt.json").read_bytes())
    raw = (folder / "fit.json").read_bytes()
    if receipt != dict(binding=binding, fit_sha256=hashlib.sha256(raw).hexdigest()):
        raise ValueError("stale fit receipt or edited fit parameters")
    fit = json.loads(raw)
    if (fit["checkpoint"], fit["n_tune"],
            fit["llm_weight"], fit["max_variants"], fit["demote_margin"]) != (
            "holdout", H.N_TUNE, 1.0, 16, 1.0):
        raise ValueError("fit is not bound to this holdout checkpoint and split")
    fit["tau"] = float(fit["tau"])
    if (not math.isfinite(fit["frame_temperature"]) or fit["frame_temperature"] <= 0
            or not math.isfinite(fit["fluent_logp_per_word"]) or math.isnan(fit["tau"])
            or fit["tau"] == -math.inf):
        raise ValueError("invalid fitted parameters")
    fit.update(split_sha256=split, checkpoint_sha256=final, fit_sha256=receipt["fit_sha256"])

    base, receipt = archive_generation(folder)
    partitions = draw_partitions(source, own, split)
    by_day = {}
    for rows in partitions:
        for key, day, text in rows:
            by_day.setdefault(day, []).append((key, text))
    trials = {}
    trial_hashes = {}
    for day, rows in by_day.items():
        with np.load(source / (day + ".npz"), allow_pickle=False) as z:
            for key, text in rows:
                _, part, i = key.split("|")
                phones = z[f"{part}_ph{i}"]
                if (phones.ndim != 1 or not phones.size or phones.dtype.kind not in "iu"
                        or (phones <= 0).any() or (phones >= len(B.VOCAB)).any()):
                    raise ValueError("invalid source phonemes")
                features = z[f"{part}_X{i}"]
                trial_hashes[key] = trial_digest(key, text, phones, features)
                trials[key] = Trial(key, " ".join(text.split()), B.phonemes_to_symbols(B.VOCAB[j] for j in phones),
                                    len(features))
    if content_sha(trial_hashes) != receipt["trials_sha256"]:
        raise ValueError("selected trial content differs from the published decode generation")
    hold, select, evaluation = [[trials[r[0]] for r in rows] for rows in partitions]
    recipe = F.D.LookaheadGRUConfig()
    archives = {}
    for name, digest, rows in (("holdout", final, hold + select + evaluation),
                               ("reference", F.D.REFERENCE_SHA256, select + evaluation)):
        path = base / (name + ".npz")
        with path.open("rb") as stream:
            promised = receipt["archives"][name]
            if (path.with_suffix(".sha256").read_text().strip() != promised
                    or hashlib.file_digest(stream, "sha256").hexdigest() != promised):
                raise ValueError("edited decode archive")
            stream.seek(0)
            with np.load(stream, allow_pickle=False) as z:
                archives[name] = read_frames(z, digest, split, content_sha(binding["source"]), rows, recipe,
                                            receipt["code_sha256"])
    if H.tune_source_version(source) != binding["source"]:
        raise ValueError("trial source changed during draw preparation")
    # Archive digests bind the matrices. Include the input order, references and
    # timing in the resume signature, as well as the exact scorer version.
    signature = hashlib.sha256(json.dumps([binding, fit, REF, source_sha(Path(__file__)),
        [vars(r) for r in hold + select + evaluation]], sort_keys=True).encode())
    for frames in archives.values():
        for x in frames.values():
            signature.update(np.ascontiguousarray(x).data)
    return hold, select, evaluation, archives, fit, signature.hexdigest()


def draw_partitions(source, own, split):
    path = own / "split.json"
    if trainer.verified_split(source, path)[2] != split:
        raise ValueError("split changed before draw preparation")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != split:
        raise ValueError("split changed during draw preparation")
    held = json.loads(raw)["calibration_holdout"]
    parts = H.load_parts(source)
    train = {r[0]: r for r in parts["train"]}
    partitions = [[train[k] for k in held], parts["val_select"], parts["val_eval"]]
    if tuple(map(len, partitions)) != COUNTS:
        raise ValueError("wrong draw population")
    return partitions


def read_frames(z, digest, split, source, rows, recipe, code):
    tags = {"checkpoint_sha256": digest, "split_sha256": split, "source_sha256": source, "code_sha256": code}
    if (len(z.files) != len(rows) + len(tags) or set(z.files) != {r.key for r in rows} | set(tags)
            or any(z[k].item() != v for k, v in tags.items())):
        raise ValueError("draw log-probabilities differ from expected checkpoint, split or keys")
    frames = {}
    for r in rows:
        x = z[r.key]
        if (x.ndim != 2 or not len(x) or x.shape != (recipe.n_steps(r.bins), len(B.VOCAB))
                or x.dtype != np.float32 or not np.allclose(np.logaddexp.reduce(x, axis=1), 0, atol=1e-4)):
            raise ValueError("invalid draw log-probabilities")
        frames[r.key] = x
    return frames


@contextmanager
def pipeline(own, values):
    with TemporaryDirectory(prefix="draw-pipe-", dir=own) as tmp, ExitStack() as stack:
        f = F.upstream(Path(tmp))
        dec = F.word_decoder(f)
        scorer, rewriter = f.make_llm()
        for resource in (scorer, rewriter):
            stack.callback(resource.store.db.close)
        pipe = f.Pipeline("t15", dec, scorer, rewriter)
        pipe.frame_T, pipe.fluent_thr = values["frame_temperature"], values["fluent_logp_per_word"]
        pipe.grounding.tau, pipe.lam = values["tau"], values["llm_weight"]
        yield pipe, f.temper


def decisions(guard, rows, frames):
    committed, right, words = [], [], []
    for r in rows:
        d = guard.decide(frames[r.key], utterance_id=r.key)
        cm = d.action == "commit"
        if cm and d.complete is False:
            raise ValueError("expected a sentence commit")
        outcome = prefix_outcome(d.text or "", r.text, True) if cm else None
        committed.append(cm)
        right.append(bool(cm and outcome["correct"]))
        words.append(outcome["committed_words"] if cm else 0)
    guard.audit_log.clear()
    return dict(committed=committed, correct=right, committed_words=words)


def draw(arm, k, pool, evaluation, frames, pipe, temper):
    seed = H.draw_seed(arm, k)
    groups = [H.normalize_text(r.text) for r in pool]
    split = H.part_crossing(groups, seed, group_aware=True)
    record = dict(arm=arm, k=k, seed=seed, ltt_groups=split["ltt_groups"], part_sizes=split["sizes"])
    lang = None
    def decode(x):
        return pipe.run({"rescore": True, "rewrite": None, "ground": True}, np.asarray(x, np.float32), lang_x=lang)
    try:
        # P15-29's pinned-temperature route. Each process runs draws serially.
        with patch("fidetype.eval.harness.fit_frame_temperature", return_value=TemperatureScaler(pipe.frame_T)):
            guard = trust.calibrate([frames[r.key] for r in pool], [r.text for r in pool],
                stream_texts=[r.phones for r in pool], groups=groups, alpha=ALPHA, delta=0.1,
                input_scale="log_probs", vocab=list(B.SYMBOL_VOCAB), blank=0, frame_period=0.08,
                decode_fn=decode, confidence="learned", confidence_l2=1.0, commit_unit="sentence",
                null_trials=300, null_max_commit_rate=ALPHA, seed=seed, modality="intracortical",
                name=f"t15-calho-{arm}-{k}", audit_text=False)
    except trust.NullControlError as exc:
        return dict(record, controls=[c.to_dict() for c in exc.report], score={"refused": True})
    if guard.config.frame_temperature != pipe.frame_T:
        raise ValueError("guard did not use the registered frame temperature")
    sheet = guard.sheet.to_dict()
    record["controls"] = sheet["controls"]
    if not controls_from_sheet(sheet)["passed"]:
        return dict(record, score={"refused": True})
    score = decisions(guard, evaluation, frames)
    score["guarantee"] = guarantee_from_sheet(sheet)
    if arm == "A" and k == 1:
        record["pool_wrong_rate"] = {}
        for part in ("train", "val_select"):
            rows = [r for r in pool if r.key.split("|")[1] == part]
            out = decisions(guard, rows, frames)
            record["pool_wrong_rate"][part] = (sum(out["committed"]) - sum(out["correct"])) / len(rows)
        wrong = []
        for row, j in zip(evaluation, HB.swap_permutation([r.text for r in evaluation], seed=0)):
            lang = temper(frames[evaluation[j].key], pipe.frame_T)
            out = decisions(guard, [row], frames)
            wrong.append(out["committed"][0] and not out["correct"][0])
        flags = lambda xs: "".join("1" if x else "0" for x in xs)
        record["swapped"] = HB.paired_swap_test(flags(score["committed"]), flags(wrong))
    return dict(record, score=score)


def summarize(records, evaluation):
    truth = [r.text for r in evaluation]
    nw = np.array([len(t.split()) for t in truth])
    nc = np.array([len(t) for t in truth])
    seconds = np.array([r.bins * .02 for r in evaluation])
    draws = [r["score"] for r in records]
    interval = calibration_draw_interval(draws, nw, nc, seconds, B=BOOT, seed=0, reference=GAZE,
                                         draw_scheme="partition", metric_version="0.2")
    # Descriptive amendment-1 interval: reuse the same sentence-group weights
    # across draws. Apply exactly the primary draw's whole-sample credit status.
    weights = bootstrap_weights(np.random.default_rng(0), "sentence", [{"sentence": H.normalize_text(t)} for t in truth])
    W = np.stack([weights() for _ in range(BOOT)])
    clustered = []
    for d, scored in zip(draws, interval["draws"]):
        if scored["status"] != "certified":
            clustered.append(np.zeros(BOOT))
            continue
        cm, ok = np.asarray(d["committed"]), np.asarray(d["correct"])
        costs = seconds + (cm & ~ok) * CorrectionRule().penalty(nc)
        costs += cm * (READ_S_PER_COMMIT + READ_S_PER_WORD * np.asarray(d["committed_words"]))
        clustered.append(60 * (W @ (nw * ok)) / (W @ costs))
    wrong = [r.get("n_wrong_commits", 0) / len(truth) for r in interval["draws"]]
    return dict(primary=interval, sentence_cluster_interval=np.percentile(np.concatenate(clustered), [2.5, 97.5]).tolist(),
                null_pass=sum(not d.get("refused", False) for d in draws), mean_wrong_rate=float(np.mean(wrong)),
                above_alpha=sum(v > ALPHA for v in wrong),
                draws=[{k: v for k, v in r.items() if k != "score"} for r in records])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare-fit", action="store_true")
    args = parser.parse_args(argv)
    root = H.DERIVED_ROOT.resolve()
    own = root / "t15-calho"
    if (own.resolve() != own or (own / "draw-inputs").resolve() != own / "draw-inputs"
            or (own / "draws").resolve() != own / "draws"):
        raise ValueError("redirected draw directory")
    if args.prepare_fit:
        prepare_fit(root)
        return 0
    hold, select, evaluation, frames, fit, signature = load_inputs(root)
    out = own / "draws" / signature
    if out.resolve() != out:
        raise ValueError("redirected draw checkpoint directory")
    out.mkdir(parents=True, exist_ok=True)
    summary = {"provenance": dict(input_signature=signature, split_sha256=fit["split_sha256"],
                                  holdout_checkpoint_sha256=fit["checkpoint_sha256"], fit_sha256=fit["fit_sha256"],
                                  reference_checkpoint_sha256=F.D.REFERENCE_SHA256)}
    for arm in ("A", "B", "R"):
        pool = hold + select if arm == "A" else select
        name = "reference" if arm == "R" else "holdout"
        records = []
        with ExitStack() as stack:
            pipe = None
            for k in range(1, H.N_DRAWS + 1):
                path = out / f"{arm}-{k}.json"
                if path.is_file():
                    saved = json.loads(path.read_bytes())
                    record = saved["record"]
                    if (saved["sha256"] != content_sha([signature, record]) or
                            (record["arm"], record["k"], record["seed"]) != (arm, k, H.draw_seed(arm, k))):
                        raise ValueError("mismatched saved draw")
                else:
                    if pipe is None:
                        pipe = stack.enter_context(pipeline(own, REF if arm == "R" else fit))
                    record = draw(arm, k, pool, evaluation, frames[name], *pipe)
                    H._write_json(path, {"record": record, "sha256": content_sha([signature, record])})
                records.append(record)
        summary[arm] = summarize(records, evaluation)
    edits, symbols = 0, 0
    for r in evaluation:
        x = frames["holdout"][r.key]
        stream = F.NeuralTextStream(log_probs=x, frame_times=np.arange(len(x)) * .08,
                                    vocab=list(B.SYMBOL_VOCAB), blank_id=0, vocab_type="phoneme")
        edits += edit_distance(r.phones, ctc_greedy_decode(stream))
        symbols += len(r.phones)
    summary["greedy_per"] = edits / symbols
    a = summary["A"]
    summary["rules"] = dict(P1=a["primary"]["lower_above_reference"], P2=summary["greedy_per"] <= 0.1410,
                            P3=a["null_pass"] >= 114 and a["draws"][0].get("swapped", {}).get("verdict") == "pass",
                            S=a["mean_wrong_rate"] <= ALPHA)
    H._write_json(out / "summary.json", summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
