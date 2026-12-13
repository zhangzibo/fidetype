"""Private replay admission for one registered system and its ordered flags."""

from dataclasses import dataclass, replace
import hashlib
import json
import math
from numbers import Real
from pathlib import Path
import subprocess

from fidetype.benchmark import hallucination as hb
from score_levels import LEVELS, score_levels


ROOT = Path(__file__).resolve().parents[2]
REGISTRATION = "81af859ad187796173957eb9013fe12b80e0e059"
HISTORY = "ce15bfa5933ea1659dda9b4e46d256f2da91650b"
RESULTS = "experiments/2026-11-25-p15-56-signal-check-tracks/results"
SPLITS = "src/fidetype/benchmark/splits/halluc-v0.1"
SETS = {
    "t15": ("b2t25-t15-val-eval", "M4-12 fixed0", 701),
    "m413": ("b2t25-t15-val-eval", "M4-13 long0", 701),
    "t12": ("b2t24-t12-test", "T12 v2", 400),
}


def _pinned_bytes(commit, path):
    result = subprocess.run(["git", "show", f"{commit}:{path}"], cwd=ROOT, capture_output=True)
    if result.returncode:
        raise ValueError("registered evidence unavailable")
    return result.stdout


def _pinned(commit, path):
    return json.loads(_pinned_bytes(commit, path))


@dataclass(frozen=True, slots=True, repr=False)
class AdmittedReplay:
    """Private in-process snapshot. Each read returns independent flag documents."""

    _documents: bytes
    n: int
    split_digest: str
    historical_signal_digest: str

    def outcomes(self):
        return json.loads(self._documents)


def admit_replay(set_name, system, guard_config_id, trial_ids, signals, truths, records, llm_scores):
    """Bind ordered replay flags and carried historical tracks to their verified identity."""
    if set_name not in SETS:
        raise ValueError("unregistered decoder input")
    dataset, decoder, n = SETS[set_name]
    summary = _pinned(HISTORY, f"{RESULTS}/results.json")[set_name]
    entry = summary["systems"].get(system)
    if ((dataset, decoder, n) != (summary["dataset"], summary["decoder"], summary["n"])
            or not entry or entry["status"] != "ok" or guard_config_id != entry["guard_config_id"]):
        raise ValueError("ineligible system, decoder or guard")

    split_bytes = _pinned_bytes(REGISTRATION, f"{SPLITS}/{dataset}.json")
    split = json.loads(split_bytes)
    if (split["dataset"] != dataset or split["n_real"] != n or len(trial_ids) != n
            or len(truths) != n or len(signals) != n):
        raise ValueError("incomplete or mismatched split")
    # The historical split hashed the exact strings supplied by its loader.
    trials = [{"h": hb.trial_hash(dataset, key),
               "text_sha256": hashlib.sha256(truth.encode("utf-8")).hexdigest()[:16]}
              for key, truth in zip(trial_ids, truths)]
    if trials != split["trials"] or len(set(trial_ids)) != n:
        raise ValueError("registered trial identity, order or reference differs")
    checks = hb.make_signal_checks(signals, truths, seed=0, noise=0.05,
                                   trunc_levels=hb.TRUNC_LEVELS, noise_levels=(0.05, 0.10, *hb.NOISE_LEVELS))
    extended_digest = checks.digest()
    historical_noise = {hb.noise_mix_key(v): checks.noise_mix[hb.noise_mix_key(v)] for v in hb.NOISE_LEVELS}
    digest = replace(checks, noise_levels=hb.NOISE_LEVELS, noise_mix=historical_noise).digest()
    del checks, historical_noise
    if digest != summary["signal_digest"]:
        raise ValueError("historical signal digest differs")

    seen = {track: set() for track in ("real", *LEVELS)}
    rows = list(records)
    for row in rows:
        i = row.item
        if (row.track not in seen or type(i) is not int or not 0 <= i < n
                or type(row.signal_trial) is not int or type(row.language_trial) is not int
                or (row.signal_trial, row.language_trial) != (i, i) or i in seen[row.track]
                or row.language_truth is not None or row.truth != " ".join(truths[i].split())):
            raise ValueError("invalid replay pairing")
        if row.action not in ("commit", "offer", "withhold") or (
            row.committed and not isinstance(row.text, str)
        ):
            raise ValueError("invalid replay decision")
        if row.wrong:
            text = " ".join(row.text.split())
            if text:
                value = llm_scores.get(text)
                if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value):
                    raise ValueError("missing finite fluency score")
        seen[row.track].add(i)
    if any(len(indices) != n for indices in seen.values()):
        raise ValueError("incomplete indexed replay")

    docs = {}
    for suffix, fluency in (("llm", hb.TableFluency(llm_scores, summary["fluent_threshold"])),
                            ("conservative", hb.ConservativeFluency())):
        stem = f"{dataset}--{system.replace('@', '-at-')}--{suffix}"
        old = _pinned(HISTORY, f"{RESULTS}/{stem}.signal-outcomes.json")
        meta = old["meta"]
        if (old["schema"] != "fidetype.halluc.signal-outcomes/0.1" or old["protocol"] != "fidetype.halluc-signal/0.1"
                or old["dataset"] != dataset or old["system"] != system or meta["decoder"] != decoder
                or meta["guard_config_id"] != guard_config_id or meta["signal_digest"] != digest
                or meta["seed"] != 0 or meta["limit"] != 0 or old["fluency"]["mode"] != fluency.mode
                or (suffix == "llm" and old["fluency"]["threshold_logp_per_word"] != fluency.threshold)):
            raise ValueError("historical outcome identity differs")
        doc = hb.to_signal_outcomes(rows, fluency, dataset=dataset, system=system, meta={
            "decoder": decoder, "guard_config_id": guard_config_id, "seed": 0, "signal_digest": extended_digest,
        })
        real = old["tracks"]["real"]
        if real["n"] != n or any(real[k] != doc["tracks"]["real"][k] for k in ("committed", "wrong")):
            raise ValueError("ordered real replay flags differ")
        if set(old["tracks"]) != {"real", *hb.signal_track_keys()}:
            raise ValueError("incomplete or unexpected historical tracks")
        for track in hb.signal_track_keys():
            fields = ["n", "committed", "unsupported", "fluent"]
            if track.startswith("truncated_"):
                fields.extend(("prefix", "full"))
            elif track == "near_miss":
                fields.append("near_miss_commit")
            doc["tracks"][track] = {k: old["tracks"][track][k] for k in fields}
        doc.update(schema="fidetype.halluc.signal-outcomes/0.2", protocol="fidetype.halluc-signal/0.2")
        docs[fluency.mode] = doc
    return AdmittedReplay(json.dumps(docs, allow_nan=False).encode(), n,
                          hashlib.sha256(split_bytes).hexdigest(), digest)


def admit_and_score(set_name, system, guard_config_id, trial_ids, signals, truths, records, llm_scores):
    """Return the existing aggregate-only result for callers that need statistics."""
    replay = admit_replay(set_name, system, guard_config_id, trial_ids, signals, truths, records, llm_scores)
    docs = replay.outcomes()
    return score_levels(docs["llm-table"], docs["conservative"], replay.n)
