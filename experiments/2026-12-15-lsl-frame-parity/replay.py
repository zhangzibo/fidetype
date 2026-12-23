"""Registered single-host frame comparison. No study material is read by default."""

from collections import Counter
from contextlib import ExitStack
from hashlib import sha256
import inspect
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path[:0] = [str(HERE), str(HERE.parents[1] / "src")]

import fidetype
from fidetype.adapters import lsl
from fidetype.decoders._paths import data_directory
from fidetype.eval.harness import TrustPipeline
from fidetype.lm import CharNgramLM, ctc_prefix_beam_search
from fidetype.lm.phoneme_words import PhonemeWordDecoder
from fidetype.trust.frozen import FrozenTrustConfig
from fidetype.trust.streaming import StreamingTrustLayer
from fidetype.utils.atomic import write_text_atomic

from caller import Admission, _fresh_factory, _references, manifest_digest, paired
import historical
from loopback import HELPER, Isolation, local_lsl
from parity import compare, identity, require


N = 816
DAYS = 14
CONFIG = HERE.parent / "2026-11-13-m4-06-real-replay/configs/trust-config-b2t25-ours-splitA.json"
CONFIG_ID = "tcfg-f5ca0020b3b8fce2"
MANIFEST = "00e0880a765b844778753abb9e01ce2e7dca9e479837033fb54b9e4af19f9e33"
BATCH = "b259d9e071b3df4b80bd7b4c230455c4ca50ced69bddce0c496b47f9ccaa5438"
FIELDS = ("reference", "completed", "lsl_local", "lsl_batch", "local_batch")
CPU = dict(HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1", OMP_NUM_THREADS="1",
           MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate_field")
    return obj


def read_json(data):
    return json.loads(data, object_pairs_hook=unique)


def filename(index):
    return f"trial-{index:04d}.jsonl"


def header(path):
    with path.open("rb") as f:
        value = read_json(f.readline())
    require(value["type"] == "header", "header")
    key = identity(value["meta"])
    require(path.name == filename(key[1]), "identity")
    return key, value


def inventory(archive):
    # Independent historical source. Read only the first line of each file.
    hyp = sorted((archive / "streams/hyp-ours").glob("*.jsonl"))
    keys, headers = zip(*(header(p) for p in hyp))
    require(len(keys) == len({i for _, i in keys}) == N and len({s for s, _ in keys}) == DAYS
            and manifest_digest(keys) == MANIFEST, "manifest")
    frames = sorted((archive / "streams/frames").glob("*.jsonl"))
    require(len(frames) == N and all(header(p) == (key, h)
                                    for p, key, h in zip(frames, keys, headers)), "header")

    # stage_fit saved parallel arrays in test order. Pin both order and bytes
    # before assigning sessions. Never truncate an unmatched suffix with zip.
    raw = (archive / "batch-ours.json").read_bytes()
    require(sha256(raw).hexdigest() == BATCH, "reference")
    ref = read_json(raw)
    ids, rows = ref["trials"], ref["decisions"]
    require(type(ids) is list and type(rows) is list and len(rows) == N
            and all(type(i) is int for i in ids) and ids == [i for _, i in keys], "reference")
    return keys, frames, _references(keys, zip(keys, rows, strict=True))


def dense(data, stream):
    # iter_events stops at the first end, but an extra event must fail here.
    events = [read_json(line) for line in data.splitlines() if line.strip()]
    expected = dict(type="header", spec_version=stream.version, vocab=stream.vocab,
                    vocab_type=stream.vocab_type, blank_id=stream.blank_id, source=stream.source,
                    meta=stream.meta, frame_period=stream.frame_period, latency=stream.latency)
    require(events[0] == expected and events[-1] == {"type": "end"}
            and len(events) == stream.n_frames + 2 and stream.n_frames > 0, "header")
    for event in events[1:-1]:
        require(set(event) == {"type", "t", "log_probs"} and event["type"] == "frame"
                and type(event["t"]) in (int, float) and type(event["log_probs"]) is list
                and all(v is None or type(v) in (float, int) for v in event["log_probs"]), "unexpected_event")
    return events


def production_sources():
    # Include lazy imports as well as modules already loaded at admission.
    root = Path(fidetype.__file__).resolve().parent
    yield from root.glob("*.py")
    for directory in ("adapters", "decoders", "eval", "interact", "lm", "streams", "trust", "utils"):
        yield from (root / directory).rglob("*.py")
    yield historical.SOURCE / "run.py"
    if "pylsl" in sys.modules:
        yield from Path(sys.modules["pylsl"].__file__).parent.rglob("*.py")


def fingerprint(frames):
    h = sha256()
    for p in sorted(production_sources()):
        h.update(sha256(p.as_posix().encode()).digest())
        h.update(sha256(p.read_bytes()).digest())
    # Also bind the live entry points. Replacing a method in memory can
    # leave its original source file unchanged.
    for fn in (TrustPipeline.decode, TrustPipeline.analyze, StreamingTrustLayer.push,
               lsl.LSLTrustRunner.step, lsl.NTSOutlet.push, ctc_prefix_beam_search,
               PhonemeWordDecoder.decode, CharNgramLM.score_sentence):
        h.update(sha256(inspect.getsource(fn).encode()).digest())
        h.update(sha256(fn.__code__.co_code).digest())
    for p in [*sorted(HERE.glob("*.py")), HELPER, CONFIG, *frames]:
        h.update(sha256(p.read_bytes()).digest())
    return h.hexdigest()


def checkpoint(path, digest, offset, counts, faults, *, pending=False):
    state = dict(binding=digest, attempted=offset, counts=dict(counts), faults=dict(faults),
                 isolation_pending=pending)
    state["checksum"] = sha256(json.dumps(state, sort_keys=True).encode()).hexdigest()
    write_text_atomic(path, json.dumps(state) + "\n", log=None)


def restore(path, digest):
    state = read_json(path.read_bytes())
    checksum = state.pop("checksum")
    require(sha256(json.dumps(state, sort_keys=True).encode()).hexdigest() == checksum
            and state["binding"] == digest and state["isolation_pending"] is False
            and not {"isolation", "source_binding"}.intersection(state["faults"]), "checkpoint")
    offset, counts, faults = state["attempted"], state["counts"], state["faults"]
    require(type(offset) is int and 0 <= offset <= N and counts.keys() <= set(FIELDS)
            and all(type(n) is int and 0 <= n <= offset for n in counts.values())
            and all(type(n) is int and n > 0 for n in faults.values())
            and (faults or all(counts.get(k, 0) == offset for k in FIELDS)), "checkpoint")
    return offset, Counter(counts), Counter(faults)


def replay(keys, frames, streams, config, factory, check, network, guard, state, resume, *, finish=None):
    require(len(keys) == len(frames) == len(streams) == N
            and tuple(identity(s.meta) for s in streams) == tuple(keys)
            and manifest_digest(keys) == MANIFEST and config.config_id == CONFIG_ID, "admission")
    digest = fingerprint(frames)
    if resume:
        offset, counts, faults = restore(state, digest)
    else:
        state.parent.mkdir(parents=True, exist_ok=True)
        with state.open("x"):
            pass
        offset, counts, faults = 0, Counter(), Counter()

    def verified(attempted, operation):
        # Persist all observed faults before the gate. If the process exits
        # inside the gate or the next write fails, resume must fail closed.
        checkpoint(state, digest, attempted, counts, faults, pending=True)
        failure = "isolation"
        try:
            operation()
            if attempted == N:
                # The last gate includes source verification after LSL cleanup.
                failure = "source_binding"
                require(fingerprint(frames) == digest, failure)
        except Exception:
            faults[failure] += 1
            checkpoint(state, digest, attempted, counts, faults)
            raise
        checkpoint(state, digest, attempted, counts, faults)

    admission = Admission(MANIFEST, CONFIG_ID, historical.DECODER, True, True)
    fresh = _fresh_factory(factory, admission)
    for start in range(offset, N, 8):
        verified(start, guard.refresh)
        end = min(start + 8, N)
        group = streams[start:end]
        files = [dense(p.read_bytes(), s) for p, s in zip(frames[start:end], group, strict=True)]
        report = compare(keys[start:end], group, files, config, fresh, lambda ev: paired(ev, network),
                         check_batch=check)
        require(config.config_id == CONFIG_ID and report.get("trials") == end - start, "comparison")
        counts.update(report["counts"])
        faults.update(report["faults"])
        if end < N:
            verified(end, guard.check)
            print(json.dumps({"attempted": end, "faults": sum(faults.values())}), flush=True)

    def final_check():
        guard.check()
        if finish is not None:
            finish()  # includes local_lsl's final policy refresh and cleanup

    verified(N, final_check)
    print(json.dumps({"attempted": N, "faults": sum(faults.values())}), flush=True)
    passed = not faults and counts == Counter({k: N for k in FIELDS})
    return {"scope": "lsl_frames", "trials": N, "counts": dict(counts),
            "faults": dict(faults), "pass": passed}


def generated_check():
    """Native admission and round trip without data discovery or study output."""
    import numpy as np
    from fidetype.streams.spec import NeuralTextStream
    from fidetype.trust.types import Candidate, NBest

    def factory():
        def decode(stream):
            return NBest([Candidate("x", float(stream.log_probs[:, 1].sum()))])
        return decode

    key = ("generated", 0)
    stream = NeuralTextStream(np.log([[0.2, 0.8], [0.7, 0.3]]), [0.08, 0.16], ["_", "x"],
                              frame_period=0.08, meta={"session.id": key[0], "fidetype.trial_index": 0})
    events = [dict(type="header", spec_version=stream.version, vocab=stream.vocab,
                   vocab_type=stream.vocab_type, blank_id=stream.blank_id, meta=stream.meta,
                   frame_period=stream.frame_period)]
    events.extend(dict(type="frame", t=float(t), log_probs=row.tolist())
                  for t, row in zip(stream.frame_times, stream.log_probs))
    events.append({"type": "end"})
    guard = Isolation()
    with local_lsl(guard) as network:
        result = compare([key], [stream], [events], FrozenTrustConfig(), factory,
                         lambda ev: paired(ev, network))
    print(json.dumps({**result, "scope": "generated", "measured": False, **guard.evidence}))
    return 0 if result["pass"] else 1


def main(args):
    stage = "admission"
    try:
        require(args in (["--inventory"], ["--check-loopback"], ["--run"], ["--resume"])
                and all(os.getenv(k) == v for k, v in CPU.items()), stage)
        if args == ["--check-loopback"]:
            stage = "generated_loopback"
            return generated_check()
        root = Path(data_directory()).resolve()
        require(root.is_absolute() and not root.as_posix().startswith("//")
                and not root.is_relative_to(HERE.parents[1]), stage)
        stage = "inventory"
        keys, frames, check = inventory(root / "derived/m4-06-real-replay")
        config = FrozenTrustConfig.load(CONFIG)
        require(config.config_id == CONFIG_ID, stage)
        bt, options = historical.historical()
        if args == ["--inventory"]:
            require((root / "brain-to-text-25/t15_copyTask.pkl").stat().st_size == bt.B.DRYAD_SIZE, stage)
            assets = sum(1 for _ in historical.assets(root))
            print(json.dumps({"scope": "inventory", "measured": False, "keys": len(keys),
                              "days": DAYS, "frame_files": len(frames), "references": N,
                              "decoder_assets": assets, "config_id": config.config_id}))
            return 0
        stage = "isolation"
        guard = Isolation()
        stage = "loopback"
        with ExitStack() as stack:
            network = stack.enter_context(local_lsl(guard))
            stage = "inputs"
            streams = list(historical.streams(bt, root))
            base = historical.resources(bt, root, options)
            stage = "replay"
            out = root / "derived" / HERE.name
            report = replay(keys, frames, streams, config, lambda: historical.fresh(base), check,
                            network, guard, out / "checkpoint.json", args == ["--resume"],
                            finish=stack.close)
        stage = "report"
        write_text_atomic(out / "summary.json", json.dumps(report) + "\n", log=None)
        print(json.dumps(report))
        return 0 if report["pass"] else 1
    except Exception:
        print(json.dumps({"pass": False, "stopped": stage}))
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
