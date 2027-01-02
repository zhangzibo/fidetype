"""Generated SDK artifacts only. Nothing reads a configured data root."""

import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
import pytest
from fidetype.data import preprocess as pp
from fidetype.data import spanishbcbl as sb

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from tools.meg_personalization import reproduction as r  # noqa: E402


def generated():
    spec, = sb.discover_blocks(["MEG/FIF/02_demo/1/block1.fif"],
                               ["S2-session1_block1_list1.mat"]).blocks
    trials, events = [], []
    for i in range(66):
        sample = 600 + 100 * i
        key = sb.KeyPress(97, 97, "a", sample / 1000, sample / 1000)
        trials.append(sb.LogTrial(i, "a", i < sb.N_TRAINING_TRIALS, [key], []))
        events.append((sample, 0, 97))
    log = sb.BlockLog(trials, [], {})
    cfg = pp.get_config()
    aligned = sb.align_block(np.array(events), 0, 1000., log, cfg.align_tol_s)
    segments = pp.build_segments(log, aligned.key_samples, 1000., 100., 800, key_matched=aligned.key_matched)
    source = dict(fif=spec.fif, split_parts=[], session_dir=spec.session_dir, n_fif_files_read=1,
                  log=spec.log, notes=spec.notes, sfreq_raw=1000., n_times_raw=8000, duration_s=8.)
    prep = dict(config=cfg.to_dict(), version=cfg.version, mne_version="generated",
                destination_dev_head_t=np.eye(4).tolist(), dev_head_t_out=np.eye(4).tolist())
    stages = "load align bads tsss notch bandpass resample scale write".split()
    qc = dict(log_used=spec.log, log_reassigned=False, alignment=aligned.qc, bad_channels=[],
              bads_noisy=[], bads_flat=[], peak_23hz_before=dict(freq=23.3, prominence_db=10.),
              peak_23hz_after=dict(freq=23.3, prominence_db=1.), peak_23hz_removed=True,
              timings_s=dict.fromkeys(stages, 1.))
    side = dict(schema=1, subject=spec.subject, session=spec.session, block=spec.block,
                participant=spec.participant, source=source, preprocessing=prep, qc=qc,
                segments=segments, sfreq=100., n_times=800)
    arrays = dict(data=np.zeros((306, 800), np.float16), sfreq=np.float64(100.),
                  ch_names=np.array([f"demo{i}" for i in range(306)]),
                  ch_types=np.array(["mag", "grad", "grad"] * 102), ch_pos=np.zeros((306, 3), np.float32))
    return spec, side, arrays


@pytest.fixture
def pair():
    with TemporaryDirectory(dir=HERE) as folder:
        roots = Path(folder) / "historical", Path(folder) / "isolated"
        spec, side, arrays = generated()
        for i, root in enumerate(roots):
            npz, js = pp.cache_paths(root, spec)
            npz.parent.mkdir(parents=True)
            if i:
                side["qc"]["timings_s"]["write"] = 2.5
                side["qc"]["peak_memory_gb"] = 0.25
            js.write_text(json.dumps(side, sort_keys=bool(i)), encoding="utf-8")
            (np.savez_compressed if i else np.savez)(npz, **arrays)
        yield roots, dict(spec=spec, mne_version="generated", destination=np.eye(4).tolist()), side, arrays


def test_legacy_match_unchanged_inputs(pair, capsys):
    roots, args, _, _ = pair
    paths = [p for root in roots for p in pp.cache_paths(root, args["spec"])]
    snapshot = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in paths}
    for p in paths[::2]:
        pp.load_cached_block(p)
    assert r.compare_reproduction(*roots, **args) == "match"
    assert snapshot == {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in paths}
    assert capsys.readouterr() == ("", "")


def test_platform_peak_and_timing_variation(pair):
    roots, args, side, _ = pair
    for root, peak in zip(roots, (12., None), strict=True):
        side["qc"].update(peak_memory_gb=peak)
        side["qc"]["timings_s"]["load"] += 1
        pp.cache_paths(root, args["spec"])[1].write_text(json.dumps(side), encoding="utf-8")
    assert r.compare_reproduction(*roots, **args) == "match"


@pytest.mark.parametrize("change", [
    lambda d: d["source"].update(log="private"),
    lambda d: d["preprocessing"].update(mne_version="other"),
    lambda d: d["preprocessing"]["config"].update(tsss=False),
    lambda d: d["preprocessing"]["dev_head_t_out"][0].__setitem__(1, 1e-12),
    lambda d: d["segments"][-1].update(typed_text="private"),
    lambda d: d["segments"][0].update(key_samples=[39]),
    lambda d: d["segments"][1].update(is_training=1),
    lambda d: d["qc"]["alignment"].update(resid_ms_p95=1.25),
    lambda d: d["qc"]["peak_23hz_after"].update(prominence_db=2.),
    lambda d: d["qc"].update(bad_channels=["demo1"]),
    lambda d: d["qc"].update(peak_memory_gb="private"),
    lambda d: d["qc"]["timings_s"].update(load=float("nan")),
    lambda d: d["qc"].pop("peak_memory_gb"),
    lambda d: d.update(subject="private"),
    lambda d: d.update(peak_memory_gb=2.),
])
def test_sidecar_drift(pair, change, capsys):
    roots, args, side, _ = pair
    change(side)
    pp.cache_paths(roots[1], args["spec"])[1].write_text(json.dumps(side), encoding="utf-8")
    assert r.compare_reproduction(*roots, **args) in ("different", "invalid")
    assert capsys.readouterr() == ("", "")


@pytest.mark.parametrize("change", [
    lambda a: a["data"].__setitem__((-1, -1), -0.),
    lambda a: a["data"].__setitem__((0, 0), 0.125),
    lambda a: a["ch_pos"].__setitem__((-1, 1), 1e-10),
    lambda a: a.update(ch_names=a["ch_names"][::-1]),
    lambda a: a.update(ch_types=a["ch_types"][::-1]),
    lambda a: a.update(sfreq=np.float32(100.)),
    lambda a: a.update(data=a["data"].astype(np.float32)),
    lambda a: a.update(data=a["data"][:, :-1]),
    lambda a: a.update(extra="private"),
    lambda a: a.update(ch_names=a["ch_names"].astype(object)),
])
def test_array_drift(pair, change):
    roots, args, _, arrays = pair
    change(arrays)
    np.savez(pp.cache_paths(roots[1], args["spec"])[0], **arrays)
    assert r.compare_reproduction(*roots, **args) in ("different", "invalid")


@pytest.mark.parametrize("field", ["source", "schema", "clock", "trials", "qc", "data", "destination", "mne"])
def test_equal_but_invalid(pair, field):
    roots, args, side, arrays = pair
    if field == "source":
        side["source"]["fif"] = "private"
    elif field == "schema":
        side["schema"] = True
    elif field == "clock":
        side["source"]["sfreq_raw"] = 2048.
    elif field == "trials":
        side["segments"].pop()
    elif field == "qc":
        side["qc"].pop("peak_23hz_before")
    elif field == "data":
        arrays["data"][0, 0] = np.inf
    elif field == "destination":
        args["destination"][0][3] = 0.01
    else:
        args["mne_version"] = "other"
    for root in roots:
        npz, js = pp.cache_paths(root, args["spec"])
        np.savez(npz, **arrays)
        js.write_text(json.dumps(side), encoding="utf-8")
    assert r.compare_reproduction(*roots, **args) == "invalid"


@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("magnitude, verdict", [
    (5., "match"),
    (np.nextafter(np.float16(5.), np.float16(np.inf)), "invalid"),
    (6., "invalid"),
])
def test_equal_signal_clamp(pair, sign, magnitude, verdict):
    roots, args, _, arrays = pair
    arrays["data"][-1, -1] = sign * magnitude
    for root in roots:
        np.savez(pp.cache_paths(root, args["spec"])[0], **arrays)
    assert r.compare_reproduction(*roots, **args) == verdict


def test_alias_missing_and_duplicate_json(pair, capsys):
    roots, args, _, _ = pair
    assert r.compare_reproduction(roots[0], roots[0], **args) == "invalid"
    assert r.compare_reproduction(roots[0], roots[1] / "private", **args) == "invalid"
    _, js = pp.cache_paths(roots[1], args["spec"])
    js.write_text('{"schema":1,' + js.read_text(encoding="utf-8")[1:], encoding="utf-8")
    assert r.compare_reproduction(*roots, **args) == "invalid"
    assert capsys.readouterr() == ("", "")
