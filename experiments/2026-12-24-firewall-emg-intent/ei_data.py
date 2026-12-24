"""F6.2.8 data passes: per-person feature caches from inside the zips (prereg 3, 4.1). Our own code.

A person cache holds, per trial: window features (unshifted), block statistics (only for people whose decision
spans are scored), label (0 = rest, -1 = no label), block or session, rank within the block (sample-key order)
or run, and the active-label interval in samples (EPN groundTruthIndex, 1-based; GRABMyo fixed window).
"""
from __future__ import annotations

import pickle
import re
import zipfile
from pathlib import Path

import numpy as np

from ei_common import BLOCKS, EPN_CLASSES, GRAB_GESTURES, OUT, epn_load, epn_trials
from ei_core import Device, block_stats, make_device, window_features

EPN_DEV = make_device("epn", 200.0, 10, None, 10.0, 127.0)
LABEL_ID = {n: i for i, n in enumerate(EPN_CLASSES)}


def cache_path(ds: str, key: str) -> Path:
    return OUT / ds / f"{key}.pkl"


def save(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with open(tmp, "wb") as f:
        pickle.dump(obj, f, protocol=pickle.HIGHEST_PROTOCOL)
    tmp.replace(path)


def load(path: Path):
    with open(path, "rb") as f:
        return pickle.load(f)


def trial_record(x: np.ndarray, dev: Device, keep_bs: bool) -> tuple[np.ndarray | None, dict | None]:
    bs = block_stats(x, dev)
    if bs is None:
        return None, None
    return window_features(bs, dev.step), (bs if keep_bs else None)


def epn_person(zf: zipfile.ZipFile, group: str, user: int, blocks: tuple[int, ...], keep_bs: bool) -> dict:
    d = epn_load(zf, group, user)
    rec = dict(feats=[], bs=[], label=[], blk=[], rank=[], gt=[], n=[])
    for bi in blocks:
        for rank, _k, lab, x, gt in epn_trials(d, BLOCKS[bi]):
            F, bs = trial_record(x, EPN_DEV, keep_bs)
            rec["feats"].append(F)
            rec["bs"].append(bs)
            rec["label"].append(LABEL_ID[lab] if lab is not None else -1)
            rec["blk"].append(bi)
            rec["rank"].append(rank)
            rec["gt"].append(gt if gt is not None else (-1, -1))
            rec["n"].append(x.shape[1])
    for k in ("label", "blk", "rank", "n"):
        rec[k] = np.array(rec[k], dtype=np.int64)
    rec["gt"] = np.array(rec["gt"], dtype=np.int64).reshape(-1, 2)
    return rec


# ---------------------------------------------------------------- GRABMyo (WFDB inside the zip)

GRAB_ROOT = "gesture-recognition-and-biometrics-electromyogram-grabmyo-1.1.0/"
ADC_RAIL = 32767.0


def grab_base(session: int, participant: int, gesture: int, trial: int) -> str:
    return (f"{GRAB_ROOT}Session{session}/session{session}_participant{participant}/"
            f"session{session}_participant{participant}_gesture{gesture}_trial{trial}")


def parse_hea(text: str) -> dict:
    lines = [ln for ln in text.splitlines() if ln.strip() and not ln.startswith("#")]
    head = lines[0].split()
    nsig, fs, nsamp = int(head[1]), float(head[2].split("/")[0]), int(head[3])
    sigs = []
    for ln in lines[1:1 + nsig]:
        p = ln.split()
        m = re.match(r"([-\d.eE+]+)(?:\(([-\d]+)\))?(?:/(\S+))?$", p[2])
        sigs.append(dict(fmt=p[1], gain=float(m.group(1)), baseline=int(m.group(2) or 0), units=m.group(3),
                         adcres=int(p[3]), adczero=int(p[4]), desc=p[8] if len(p) > 8 else ""))
    return dict(nsig=nsig, fs=fs, nsamp=nsamp, sigs=sigs)


def read_wfdb(zf: zipfile.ZipFile, base: str, hea: dict) -> tuple[np.ndarray, np.ndarray]:
    """Returns (physical mV, raw ADC) as (nsig, nsamp). Format 16 only."""
    if {s["fmt"] for s in hea["sigs"]} != {"16"}:
        raise ValueError("unsupported WFDB format")
    raw = np.frombuffer(zf.read(base + ".dat"), dtype="<i2")
    raw = raw[: hea["nsig"] * hea["nsamp"]].reshape(hea["nsamp"], hea["nsig"]).T.astype(np.float64)
    g = np.array([s["gain"] for s in hea["sigs"]])[:, None]
    b = np.array([s["baseline"] for s in hea["sigs"]])[:, None]
    return (raw - b) / g, raw


def grab_device(fs: float) -> Device:
    # deviation D2: window 612 samples (6 x 102) instead of 614, so that windows are whole blocks
    return make_device("grab", fs, 102, (20.0, 450.0), None, ADC_RAIL, gt_window_s=(0.5, 4.5))


def grab_label(gesture: int) -> int:
    return 0 if gesture == 17 else 1 + GRAB_GESTURES.index(gesture)


def grab_person(zf: zipfile.ZipFile, participant: int, sessions: tuple[int, ...], keep_bs: bool,
                channels: np.ndarray, dev: Device) -> dict:
    rec = dict(feats=[], bs=[], label=[], blk=[], rank=[], gt=[], n=[])
    lo, hi = dev.gt_window_s
    for s in sessions:
        for g in list(GRAB_GESTURES) + [17]:
            for t in range(1, 8):
                base = grab_base(s, participant, g, t)
                hea = parse_hea(zf.read(base + ".hea").decode("utf-8", "replace"))
                x, raw = read_wfdb(zf, base, hea)
                bs = block_stats(x[channels], dev, sat_src=np.abs(raw[channels]))
                rec["feats"].append(None if bs is None else window_features(bs, dev.step))
                rec["bs"].append(bs if keep_bs else None)
                rec["label"].append(grab_label(g))
                rec["blk"].append(s - 1)
                rec["rank"].append(t - 1)
                rec["gt"].append((int(lo * dev.fs) + 1, int(hi * dev.fs)))
                rec["n"].append(x.shape[1])
    for k in ("label", "blk", "rank", "n"):
        rec[k] = np.array(rec[k], dtype=np.int64)
    rec["gt"] = np.array(rec["gt"], dtype=np.int64).reshape(-1, 2)
    return rec
