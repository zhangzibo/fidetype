"""Read-only diagnostic for the one SpanishBCBL block without a completion trace.

The report at d327596e identifies an earlier test run. Its summary reads
the sidecars. The November 8-9 handoffs give queue and restart counts, not
an independent completion record. The archived launcher skips cache hits.

Use only after separate authorization. A custodian supplies the original SDK
BlockSpec and first-block transform from verified input records, plus the
pinned MNE version. Reproduce just that spec with process_block, default
configuration and this destination in an empty, isolated output root.
Use the SDK transform for processing and its 4x4 matrix for comparison.
Never point the producer at the historical cache. Keep both roots immutable
during comparison. This module does no discovery, preprocessing or admission.

A match means equal SDK content. Copies can match too. Independent custody,
source bytes and execution history must be established separately.
"""

from __future__ import annotations

import json
import math
import warnings
from pathlib import Path
from types import SimpleNamespace
from typing import Literal

import numpy as np
from fidetype.data import preprocess as pp
from fidetype.data import spanishbcbl as sb

from . import blocks, cohort
from .cohort import require

_ARRAYS = {"data", "sfreq", "ch_names", "ch_types", "ch_pos"}
_STAGES = {"load", "align", "bads", "tsss", "notch", "bandpass", "resample", "scale", "write"}


def _resource(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def _metadata(path, *, historical):
    # Only strip resource measurements from a freshly parsed copy. In
    # particular, keep alignment, spectral QC, transforms and every trial.
    d = json.loads(cohort.read(path), object_pairs_hook=cohort.unique)
    qc = d["qc"]
    times = qc.pop("timings_s")
    require(type(times) is dict and times.keys() == _STAGES and all(map(_resource, times.values())))
    # The earlier test writer lacked the peak field. The SDK can also
    # explicitly write null on platforms without a working-set measurement.
    require(historical or "peak_memory_gb" in qc)
    peak = qc.pop("peak_memory_gb", None)
    require(peak is None or _resource(peak))
    return d


def _validate(d, spec, mne_version, destination):
    identity = spec.subject, spec.session, spec.block
    require((d["subject"], d["session"], d["block"]) == identity)
    require(d["participant"] == spec.participant == blocks.run.person(spec.subject))
    require(type(d["schema"]) is int and d["schema"] == pp.SIDECAR_SCHEMA == 1)
    require(type(d["n_times"]) is int and d["n_times"] > 0)
    require(d["sfreq"] == blocks.CONFIG.sfreq_out == 100.)
    src, prep, qc = d["source"], d["preprocessing"], d["qc"]
    require((src["fif"], src["split_parts"], src["session_dir"], src["log"], src["notes"]) ==
            (spec.fif, spec.split_parts, spec.session_dir, spec.log, spec.notes))
    # As in cohort.screen, use the SDK source and segment checks without
    # minting a Plan or expected fingerprints from either block.
    ref = SimpleNamespace(identity=identity, samples=d["n_times"])
    context = SimpleNamespace(plan=SimpleNamespace(raw_hz=1000.), directories={}, files=set())
    blocks._Audit.source(context, d, ref)
    require(prep["version"] == blocks.CONFIG.version and pp.PIPELINE_REVISION == 1)
    require(blocks._digest(prep["config"]) == blocks._digest(blocks.CONFIG.to_dict()))
    require(type(mne_version) is str and mne_version.strip() and prep["mne_version"] == mne_version)
    dest = prep["destination_dev_head_t"]
    require(cohort.transforms_match(destination, dest) and cohort.transforms_match(dest, prep["dev_head_t_out"]))
    alignment = qc["alignment"]
    require(alignment["tol_ms"] == 1000 * blocks.CONFIG.align_tol_s)
    for key in ("slope", "drift_ms_per_1000s", "offset_s", "resid_ms_median", "resid_ms_p95", "resid_ms_max"):
        require(type(alignment[key]) in (int, float))
    require(qc["bad_channels"] == sorted(set(qc["bads_noisy"]) | set(qc["bads_flat"])))
    for peak in (qc["peak_23hz_before"], qc["peak_23hz_after"]):
        require(all(type(peak[k]) is float for k in ("freq", "prominence_db")))
    require(qc["peak_23hz_removed"] is (qc["peak_23hz_after"]["prominence_db"] < 3.0))
    require(len(d["segments"]) == 66 and not pp.validate_sidecar(d))
    blocks._Audit.segments(d, ref)


def _arrays(path, d):
    with np.load(path, allow_pickle=False) as archive:
        require(len(archive.files) == len(_ARRAYS) and set(archive.files) == _ARRAYS)
        arrays = {k: archive[k] for k in _ARRAYS}
    hz, names, kinds = arrays["sfreq"], arrays["ch_names"], arrays["ch_types"]
    require(hz.dtype == np.float64 and hz.shape == () and hz.item() == d["sfreq"])
    require(names.shape == kinds.shape == (306,) and names.dtype.kind == kinds.dtype.kind == "U")
    require(len(set(names)) == 306 and all(n.strip() for n in names))
    require(set(kinds) <= {"mag", "grad"})
    data, pos = arrays["data"], arrays["ch_pos"]
    require(pos.dtype == np.float32 and pos.shape == (306, 3) and np.isfinite(pos).all())
    require(data.dtype == np.float16 and data.shape == (306, d["n_times"]))
    clamp = blocks.CONFIG.clamp if blocks.CONFIG.robust_scale else None
    for row in data:
        require(np.isfinite(row).all())
        require(clamp is None or np.abs(row).max() <= clamp)
    return arrays


def _same(a, b):
    # Compare logical C-order bytes, including signed zeros, without a
    # second block-sized copy. ZIP timestamps and compression can differ.
    if a.dtype != b.dtype or a.shape != b.shape:
        return False
    if a.ndim <= 1:
        return a.tobytes() == b.tobytes()
    return all(x.tobytes() == y.tobytes() for x, y in zip(a, b, strict=True))


def compare_reproduction(cached_root: Path, reproduced_root: Path, *, spec: sb.BlockSpec,
                         mne_version: str, destination) -> Literal["match", "different", "invalid"]:
    """Compare exactly two SDK pairs. Return only a fixed, identifier-free verdict."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            require(type(spec) is sb.BlockSpec and (spec.session, spec.block) == cohort.FIRST)
            blocks.run.person(spec.subject)  # Validate path components before opening files.
            require((spec.subject_num, spec.session_num, spec.block_num) == (int(spec.subject[1:]), 1, 1))
            old, old_json = pp.cache_paths(cached_root, spec)
            new, new_json = pp.cache_paths(reproduced_root, spec)
            for p in (old, new):
                require(not p.parent.is_symlink() and not p.parent.is_junction())
            paths = old, old_json, new, new_json
            require(all(p.is_file() and not p.is_symlink() for p in paths))
            require(len({(s.st_dev, s.st_ino) for s in map(Path.stat, paths)}) == 4)
            before = _metadata(old_json, historical=True)
            after = _metadata(new_json, historical=False)
            if blocks._digest(before) != blocks._digest(after):
                return "different"
            _validate(before, spec, mne_version, destination)
            a, b = _arrays(old, before), _arrays(new, after)
            return "match" if all(_same(a[k], b[k]) for k in _ARRAYS) else "different"
    except Exception:
        # SDK errors, malformed JSON, ZIP warnings and OS errors can expose
        # private paths, channel names or trial content.
        return "invalid"
