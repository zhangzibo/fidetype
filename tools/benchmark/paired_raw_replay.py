r"""Paired CPU decision timing. With no arguments run the generated smoke check.

For authorized research only, with the local emg2qwerty-p11-01 v1 release::

    python -I tools/benchmark/paired_raw_replay.py offline --accept-research-only \
        --weights release.weights.npz --profile frozen.json --profile-sha256 PROFILE_SHA256 \
        --inputs windows.npz --input-sha256 INPUT_SHA256

Supply independently recorded lowercase SHA-256 digests of both files.
The NPZ must contain only windows (finite float32, N x T x 32, T >= 84,
native scale at 2000 Hz, left then right) and session_ids (nonnegative
int64, length N, at least two distinct sessions). Use numeric IDs, no text.
Each window starts with fresh decoder context. Keep calibration data separate.

Use a frozen fidetype.trust.personal.UserProfile JSON calibrated for this
decoder_name (emg2qwerty-p11-01), decoder_version ("1"), modality ("emg")
and n-best input with the trust policy enabled. Record weights_sha256 and
readout ("ctc-beam4-nbest4-noalign-v1")
in profile.calibration at calibration time. The readout uses no LM and passes
text, score and logp_acoustic. Pins check identity, not the origin of the inputs.
Resample whole sessions with replacement and pool their windows for each draw.

Each arm processes a complete in-memory raw window from scratch. Timing excludes
acquisition, model loading, calibration and warm-up. A withheld decision still
reaches the local sink. The report measures decision latency. It makes no
accuracy or safety estimate. Only generated mode uses random weights and dummy labels.
"""

import argparse
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import zipfile

import numpy as np

from fidetype import pretrained, trust
from fidetype.lm.beam import ctc_prefix_beam_search
from fidetype.pretrained import toy_model


_spec = importlib.util.spec_from_file_location("paired_guard_replay", Path(__file__).with_name("paired_guard_replay.py"))
paired = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(paired)

MODEL = "emg2qwerty-p11-01"
READOUT = "ctc-beam4-nbest4-noalign-v1"


def _decoder(model):
    def decode(window):
        stream = model.decode(window)
        beam = ctc_prefix_beam_search(stream, beam=4, n_best=4, align=False)
        return [dict(text=h.text, score=h.score, logp_acoustic=h.logp_acoustic) for h in beam]
    return decode


def _windows(seed, count):
    windows = np.random.default_rng(seed).standard_normal((count, 320, 32), dtype=np.float32)
    windows.setflags(write=False)
    return windows


def _collect(windows, decode, guard):
    if guard is None:
        raise ValueError("guard required")
    arms = (None, guard)
    sinks = [paired.OsTextExporter("application", lambda _: None) for _ in arms]
    warmup = np.random.default_rng(4).standard_normal(windows.shape[1:], dtype=np.float32)
    warmup.setflags(write=False)
    for policy in arms:
        paired.deliver(decode, policy, warmup, paired.OsTextExporter("warmup", lambda _: None))
    times = np.empty((len(windows), 2, 2))
    for i, window in enumerate(windows):
        first = None
        for arm in (i % 2, 1 - i % 2):
            total, decision, _, _, candidates = paired.deliver(decode, arms[arm], window, sinks[arm])
            if not candidates or (first is not None and candidates != first):
                raise ValueError("missing or mismatched paired decodes")
            first = candidates
            times[i, arm] = total, decision
    for sink in sinks:
        if sink.counts["typed"] + sink.counts["not_committed"] != len(windows):
            raise ValueError("incomplete sink delivery")
    return times, dict(zip(("unguarded", "guarded"), [len(s.typed) for s in sinks]))


def _intervals(times, sessions, draws):
    clusters = [np.flatnonzero(sessions == key) for key in np.unique(sessions)]
    if len(clusters) < 2 or draws < 1:
        raise ValueError("at least two sessions and one draw required")
    unguarded, guarded = times[:, 0], times[:, 1]
    delta = guarded - unguarded
    values = np.stack([unguarded[..., 0], guarded[..., 0], delta[..., 0], delta[..., 1]], axis=-1)
    points = np.percentile(values, [50, 95], axis=0)
    rng = np.random.default_rng(0)
    samples = []
    for _ in range(draws):
        chosen = rng.integers(len(clusters), size=len(clusters))
        indices = np.concatenate([clusters[i] for i in chosen])
        samples.append(np.percentile(values[indices], [50, 95], axis=0))
    bounds = np.percentile(samples, [2.5, 97.5], axis=0)
    names = ("unguarded", "guarded", "paired_total_delta", "paired_policy_and_sink_delta")
    return {f"{name}_p{q}_ms": {"value": float(points[j, k]), "ci": bounds[:, j, k].tolist()}
            for k, name in enumerate(names) for j, q in enumerate((50, 95))}


def measure(*, batches=12, per_batch=10, draws=2000):
    if batches < 2 or per_batch < 2 or per_batch % 2 or draws < 1:
        raise ValueError("need two or more batches, even positive batch size and positive draws")
    with tempfile.TemporaryDirectory() as folder:
        model = toy_model("crt-ctc", folder=folder, seed=0)

        decode = _decoder(model)

        # Deliberately unrelated targets. Disjoint seeds for calibration, nulls and timing.
        calibration = [decode(x) for x in _windows(1, 64)]
        nulls = [decode(x) for x in _windows(2, 24)]
        guard = trust.calibrate(calibration, ["generated"] * len(calibration), null_inputs=nulls,
                                null_trials=len(nulls), modality="emg", decoder_name="toy-crt")
        windows = _windows(3, batches * per_batch)
        sessions = np.repeat(np.arange(batches), per_batch)
        return _report(model, decode, guard, windows, sessions, draws, {
            "source": "generated noise only, random toy crt-ctc weights, dummy calibration labels",
            "input_sha256": paired.inventory_digest([(str(i), x, None, None) for i, x in enumerate(windows)]),
            "ci": {"method": "paired generated batch bootstrap", "batches": batches, "per_batch": per_batch},
        })


def _report(model, decode, guard, windows, sessions, draws, metadata):
    times, typed = _collect(windows, decode, guard)
    return {**metadata,
            "boundary": "in-memory raw EMG through packaged decoder, CTC beam and decision to OsTextExporter stub",
            "excludes": "acquisition, loading, calibration, warm-up and OS typing",
            "window": {"samples": windows.shape[1], "channels": 32, "hz": 2000},
            "weights_sha256": model.weights_sha256,
            "trials_per_arm": len(windows), "typed_per_arm": typed,
            "delta": "guarded minus unguarded within each window, including withheld decisions",
            "ci": {**metadata["ci"], "draws": draws, "level": 0.95, "seed": 0},
            "metrics": _intervals(times, sessions, draws)}


def _pinned(path, digest):
    data = Path(path).read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("SHA-256 mismatch")
    return data


def _read_windows(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if sorted(archive.namelist()) != ["session_ids.npy", "windows.npy"]:
            raise ValueError("expected only session_ids and windows")

        def array(name):
            with archive.open(name + ".npy") as member:
                value = np.lib.format.read_array(member, allow_pickle=False)
                if member.read(1):
                    raise ValueError("unexpected trailing array data")
                return value

        sessions = array("session_ids")
        windows = array("windows")
    if (windows.dtype != np.float32 or windows.ndim != 3 or windows.shape[1] < 84
            or windows.shape[2] != 32 or not np.isfinite(windows).all()):
        raise ValueError("expected finite float32 raw windows (N, T >= 84, 32)")
    if (sessions.dtype != np.int64 or sessions.shape != (len(windows),)
            or np.any(sessions < 0) or np.unique(sessions).size < 2):
        raise ValueError("need one nonnegative int64 ID per window and at least two sessions")
    windows.setflags(write=False)
    return windows, sessions


def _profile_guard(data, model):
    profile = paired.UserProfile.from_dict(json.loads(data))
    guard = profile.load_guard(audit_text=False)
    decoder = {"name": MODEL, "version": "1", "modality": "emg"}
    if (guard.config.policy_class != "trust" or guard.config.use_guard is not True
            or guard.input_kind != "nbest" or guard.to_dict()["input"]["decoder"] != decoder
            or profile.calibration.get("weights_sha256") != model.weights_sha256
            or profile.calibration.get("readout") != READOUT):
        raise ValueError("profile does not match the decoder, weights and readout")
    return guard


def offline(*, weights, inputs, input_sha256, profile, profile_sha256, accept_research_only=False, draws=2000):
    if accept_research_only is not True:
        raise ValueError("explicit research-only licence acceptance required")
    weights = Path(weights)
    if not weights.is_file():
        raise ValueError("supply a local release weights file")
    windows, sessions = _read_windows(_pinned(inputs, input_sha256))
    profile_data = _pinned(profile, profile_sha256)
    # The fixed registry name excludes user manifests. Keep the loader's fallback cache empty.
    with tempfile.TemporaryDirectory() as cache:
        model = pretrained.load(MODEL, weights=weights, cache_dir=cache, download=False,
                                verify=True, accept_research_only=True)
        manifest = model.manifest
        if (model.name != MODEL or manifest.version != "1" or manifest.runtime != "crt-ctc"
                or manifest.task == "tutorial" or not model.research_only or manifest.modality != "emg"
                or model.weights_sha256 != pretrained.load_manifest(MODEL).weights_sha256):
            raise ValueError("expected the registered research release")
        guard = _profile_guard(profile_data, model)
        return _report(model, _decoder(model), guard, windows, sessions, draws, {
            "source": "user-supplied offline windows, origin unverified",
            "model": MODEL, "version": manifest.version, "research_only": True, "readout": READOUT,
            "input_sha256": input_sha256, "profile_sha256": profile_sha256,
            "guard_config_id": guard.config_id,
            "ci": {"method": "paired session bootstrap", "sessions": int(np.unique(sessions).size)},
        })


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    command = parser.add_subparsers(dest="mode").add_parser("offline", allow_abbrev=False)
    command.add_argument("--accept-research-only", action="store_true", required=True,
                         help="I accept the research-only licence for non-commercial research")
    for flag in ("weights", "profile", "profile-sha256", "inputs", "input-sha256"):
        command.add_argument("--" + flag, required=True)
    args = vars(parser.parse_args(argv))
    if args.pop("mode") == "offline":
        try:
            report = offline(**args)
        except Exception:
            # Loader and archive errors can include private paths and input values.
            parser.error("offline replay failed. Check local files, pins, profile compatibility and array format")
    else:
        report = measure()
    print(json.dumps(report, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
