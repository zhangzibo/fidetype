"""Frozen M1-09 timing-only replay. No model or data access at import."""
import hashlib
import json
import os
from pathlib import Path
import sys

import numpy as np

from fidetype.benchmark.timing_only import noise_samples
from fidetype.eval.metrics import cer
from fidetype.streams.vocab import normalize_text

RUN = "m1-09-r4b-full-medium"
ORIGINAL = Path(__file__).resolve().parents[1] / "2026-11-11-m1-09-async-full"
N = 637


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def lines(path):
    return [json.loads(row) for row in path.read_bytes().splitlines()]


def filename(seg):
    return f"{seg.subject}_{seg.session}_{seg.block}_{seg.trial_idx}.npz"


def check_rows(segments, labels, archive, scores):
    names = [filename(s) for s in segments]
    require(len(set(names)) == len(names) == len(labels) == len(archive) == len(scores),
            "duplicate or missing trials")
    for s, name, lab, old, score in zip(segments, names, labels, archive, scores):
        expected = dict(file=name, subject=s.subject, target_text=s.target_text, typed_text=s.typed_text)
        require(all(lab[k] == old[k] == v for k, v in expected.items())
                and old["participant"] == s.participant and s.split == "test", "trial alignment")
        require(cer(s.target_text, old["hyp"]) == old["cer_target"] == score, "archived CER")


def check_checkpoint(ck, recipe):
    cfg = ck["config"]
    require(cfg["run_name"] == RUN, "wrong checkpoint run")
    seed = cfg["train"]["seed"]
    require(type(seed) is int and seed == 0, "wrong training seed")
    require(cfg["data"]["pad_multiple"] == 100 and
            all(ck["model_config"][k] == v for k, v in recipe["model"].items()), "checkpoint mismatch")


def check_subject_map(segments, subject_map):
    people = sorted({s.participant for s in segments})
    expected = {person: i for i, person in enumerate(people)}
    require(len(people) == 19 and subject_map == expected
            and all(type(i) is int for i in subject_map.values()), "participant index mismatch")


def roster(cache, streams, model, subject_map):
    from fidetype.decoders.dataset import scan_cache
    import torch

    blocks = sorted(cache.glob("*/*.json"))
    paths = [p.with_suffix(".npz") for p in blocks]
    require(len(paths) == 80 and set(paths) == set(cache.glob("*/*.npz")), "block inventory")
    ordinals = {p.relative_to(cache).as_posix(): i for i, p in enumerate(paths)}
    segments = [s for s in scan_cache(cache) if s.split == "test"]
    check_subject_map(segments, subject_map)
    require(len(segments) == N and len({normalize_text(s.target_text) for s in segments}) == 17,
            "unexpected test cohort")
    test = streams / "test"
    archive = lines(streams / "per_sentence_test.jsonl")
    scores = json.loads((ORIGINAL / "results" / f"beam-{RUN}" /
                         "per_sentence_cer.json").read_bytes())["test"]["real"]["greedy"]
    check_rows(segments, lines(test / "labels.jsonl"), archive, scores)
    require({p.name for p in test.glob("*.npz")} == {filename(s) for s in segments}, "stream inventory")
    for s in segments:
        with np.load(test / filename(s), allow_pickle=False) as z:
            meta = json.loads(z["meta_json"].item())
            require(all(meta[k] == getattr(s, k) for k in
                        ("subject", "session", "block", "trial_idx", "participant", "split"))
                    and meta["run_name"] == RUN and meta["checkpoint"] == "best.pt"
                    and np.isclose(meta["segment_start_s"], s.start / 100, atol=1e-8, rtol=0)
                    and meta["frame_period_s"] == model.frame_period_s(), "stream alignment")
            length = int(model.out_lengths(torch.tensor([s.end - s.start]))[0])
            require(z["log_probs"].shape[0] == length, "archived frame count")
    return segments, ordinals, archive


def inputs(block, ordinal, start, end):
    require(0 <= start < end <= block.shape[1], "invalid segment bounds")
    real = np.ascontiguousarray(block[:, start:end], dtype=np.float32)
    require(np.isfinite(real).all(), "nonfinite input")
    null = noise_samples(ordinal, start, end, block.shape[0], seed=0)
    return real, np.ascontiguousarray(null.T)


def decode(model, x, subject):
    import torch
    from fidetype.decoders.conv_ctc import greedy_decode_batch

    n = x.shape[1]
    tensor = torch.nn.functional.pad(torch.from_numpy(x)[None], (0, -n % 100))
    out = model(tensor, torch.tensor([n]), torch.tensor([subject]))
    logits = out["logits"].float().log_softmax(-1)
    require(torch.isfinite(logits[0, :int(out["out_lengths"][0])]).all(), "nonfinite output")
    return greedy_decode_batch(logits, out["out_lengths"])[0]


def summarize(groups, errors):
    e = np.asarray(errors, dtype=float)
    require(e.shape == (len(groups), 2) and np.isfinite(e).all() and np.all(e >= 0), "invalid CER")
    who = np.asarray(groups)
    people = sorted(set(groups))
    require(len(people) >= 2, "need paired participants")
    counts = np.array([(who == p).sum() for p in people])
    sums = np.stack([e[who == p].sum(axis=0) for p in people])
    weights = np.random.default_rng(0).integers(len(people), size=(2000, len(people)))
    gap = sums[:, 1] - sums[:, 0]
    boot = gap[weights].sum(axis=1) / counts[weights].sum(axis=1)
    interval = np.percentile(boot, [2.5, 97.5]).tolist()
    return dict(n=len(e), participants=len(people), arms=["real", "timing_only"],
                mean_cer=e.mean(axis=0).tolist(), participant_mean_cer=(sums / counts[:, None]).mean(0).tolist(),
                exact=(e == 0).sum(axis=0).tolist(), null_minus_real=float(gap.sum() / len(e)),
                paired_ci95=interval, timing_ambiguous=interval[0] <= 0)


def main():
    require(sys.flags.isolated and sys.dont_write_bytecode and
            all(os.getenv(k) == "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES")) and
            all(os.getenv(k) == "1" for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")),
            "use isolated single-thread CPU")
    import torch
    require(torch.__version__ == "2.9.1+cpu", "unexpected torch")
    from fidetype.decoders.conv_ctc import ConvCTC, ModelConfig

    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    base = Path(os.getenv("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser()
    cache = base / "cache/spanishbcbl/v1"
    checkpoint = base / "runs" / RUN / "best.pt"
    with checkpoint.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
        f.seek(0)
        ck = torch.load(f, map_location="cpu", weights_only=True)
    recipe = json.loads((ORIGINAL / "config-r4b-full-medium.json").read_bytes())
    check_checkpoint(ck, recipe)
    model = ConvCTC(ModelConfig.from_dict(ck["model_config"]))
    model.load_state_dict(ck["model"], strict=True)
    model.eval()
    subjects = ck["subject_map"]
    segments, ordinals, archive = roster(cache, base / "streams" / RUN, model, subjects)
    errors, disagreements = [], 0
    previous = None
    with torch.inference_mode():
        for s, old in zip(segments, archive):
            if s.npz != previous:
                block = None
                with np.load(cache / s.npz, allow_pickle=False) as z:
                    require(float(z["sfreq"]) == 100, "unexpected sample rate")
                    block = z["data"]
                previous = s.npz
                meta = json.loads((cache / s.npz).with_suffix(".json").read_bytes())
                require(block.shape == (306, int(meta["n_times"])), "block size mismatch")
            pair = inputs(block, ordinals[s.npz], s.start, s.end)
            real, null = [decode(model, x, subjects[s.participant]) for x in pair]
            errors.append([cer(s.target_text, real), cer(s.target_text, null)])
            disagreements += real != old["hyp"]
    result = summarize([s.participant for s in segments], errors)
    result.update(checkpoint_sha256=digest, archived_cer=float(np.mean([r["cer_target"] for r in archive])),
                  cpu_hyp_disagreements=disagreements,
                  historical_mean_reproduced=round(result["mean_cer"][0], 3) == 0.506)
    print(json.dumps(result, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
