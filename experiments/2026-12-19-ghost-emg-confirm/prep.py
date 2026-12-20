"""C4 (P21-09): cut sEMG windows of the Toronto typing set and cache detector features (CPU).

Reads every recording with ``fidetype.adapters.toronto_semg``. Per window it calls
``EmgConfirmDetector.raw_features`` (baseline 1); ``run.py`` applies the per-session
label-free baseline. See ``prereg.md``.

Window kinds: 0 space press (confirm), 1 letter press, 2 rest, 3 timing-shifted space,
4 timing-shifted letter, 5 synthetic no-signal noise.

Run (repo root):
    .venv/Scripts/python.exe -I experiments/2026-12-19-ghost-emg-confirm/prep.py
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import sys
import time
import zlib
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))
from fidetype.adapters import toronto_semg as T  # noqa: E402
from fidetype.ghost.detectors.emg_confirm import EmgConfirmDetector  # noqa: E402

BCI = Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data")))
RAW = BCI / "raw" / "toronto-semg" / "extracted"
CACHE = BCI / "cache" / "ghost-emg-confirm" / "v1"
FS = T.SAMPLE_RATE_HZ
W0, W1 = -0.2, 0.3
NW = int(round((W1 - W0) * FS))
MARGIN = 0.35  # key times kept in [MARGIN, duration - MARGIN]
REST_GAP = 0.3
REST_STEP = 0.25
REST_MAX = 6
N_NOISE = 50
SEED = 20261219


def check_freeze() -> None:
    fz = json.loads((HERE / "freeze.json").read_text(encoding="utf-8"))
    h = hashlib.sha256((HERE / "prereg.md").read_bytes()).hexdigest()
    if h != fz["sha256"]:
        raise SystemExit(f"prereg.md changed since freeze ({h} != {fz['sha256']})")


def log(msg: str) -> None:
    line = time.strftime("%H:%M:%S ") + msg
    print(line, flush=True)
    with open(CACHE / "prep.log", "a", encoding="utf-8") as f:
        f.write(line + "\n")


def excluded_files() -> set[str]:
    out = set()
    with open(RAW / "Warnings.csv", encoding="utf-8", errors="replace", newline="") as f:
        for row in csv.DictReader(f):
            if (row.get("Used") or "").strip().lower() == "no":
                out.add(row["Filename"].strip())
    return out


def cut(x: np.ndarray, starts: list[int]) -> np.ndarray:
    return np.stack([x[:, i:i + NW] for i in starts]) if starts else np.zeros((0, x.shape[0], NW))


def main() -> None:
    check_freeze()
    CACHE.mkdir(parents=True, exist_ok=True)
    t_start = time.time()
    det = EmgConfirmDetector([f"A-{i:03d}" for i in range(T.N_CHANNELS)], FS, window=(W0, W1))
    recs = T.list_recordings(RAW / "CleanData")
    excl = excluded_files()
    by_session = defaultdict(list)
    for r in recs:
        by_session[(r.participant, r.session)].append(r)
    log(f"{len(recs)} recordings, {len(by_session)} sessions, {len(excl)} files marked Used=No")
    n_used_no = sum(r.stem in excl for r in recs)
    log(f"Used=No files found in CleanData: {n_used_no} (files absent from CleanData need no exclusion)")

    F, kind, sess_idx, file_idx, tt = [], [], [], [], []
    sessions, files, log_base, q10s = [], [], [], []
    skipped = defaultdict(int)
    for (p, s), rs in sorted(by_session.items(), key=lambda kv: (int(kv[0][0][1:]), kv[0][1])):
        sdir = RAW / "CleanData" / p / s
        keylog = T.parse_keylog(sdir / "Keylogs.txt")
        lags = T.load_lag_timings(sdir / "LAG_TIMINGS.csv")
        si = len(sessions)
        block_rms = []
        for r in rs:
            if r.stem in excl:
                skipped["used_no"] += 1
                continue
            if r.stem not in lags:
                skipped["no_lag"] += 1
                continue
            try:
                rec = T.read_rhd(r.path)
            except T.RhdFormatError:
                skipped["rhd_error"] += 1
                continue
            if rec.amplifier_uv.shape[0] != T.N_CHANNELS or rec.sample_rate != FS:
                skipped["format"] += 1
                continue
            x = rec.amplifier_uv.astype(np.float64)
            N = x.shape[1]
            dur = rec.duration_s - rec.t0_s
            # label-free baseline blocks: consecutive non-overlapping 0.5 s blocks
            block_rms.append(det.window_rms(cut(x, list(range(0, N - NW + 1, NW)))))
            lag, _err = lags[r.stem]
            ev = T.key_events(r, keylog, lag, dur, margin_s=MARGIN)
            if not ev:
                skipped["no_events"] += 1
                continue
            fi = len(files)
            files.append({"key": r.key, "participant": p, "session": s, "letter": r.letter, "n_events": len(ev)})
            ev_t = np.array([e.t for e in ev])
            ev_k = np.array([0 if e.char == " " else 1 for e in ev])
            # all keylog entries near this recording (any key) for rest selection
            all_t = []
            for e in keylog:
                rel = (e.time - r.start).total_seconds()
                if -2.0 <= rel <= dur + 2.0:
                    all_t.append(rel + lag)
            all_t = np.array(all_t)
            cand = np.arange(MARGIN, dur - MARGIN - (W1 - W0) + 1e-9, REST_STEP)
            ok = [st for st in cand if not np.any((all_t >= st - REST_GAP) & (all_t <= st + (W1 - W0) + REST_GAP))]
            if len(ok) > REST_MAX:
                ok = [ok[i] for i in np.unique(np.linspace(0, len(ok) - 1, REST_MAX).round().astype(int))]
            # timing-shifted key times (one random circular shift per recording)
            lo, hi = MARGIN, dur - MARGIN
            L = hi - lo
            rng = np.random.default_rng(zlib.crc32(r.key.encode()))
            u = rng.uniform(2.0, L - 2.0)
            sh_t = lo + np.mod(ev_t - lo + u, L)

            groups = [
                (ev_t + W0, ev_k, ev_t),
                (np.array(ok, dtype=float), np.full(len(ok), 2), np.array(ok, dtype=float) - W0),
                (sh_t + W0, ev_k + 3, sh_t),
            ]
            for starts_s, kk, centre in groups:
                st = [int(round(v * FS)) for v in starts_s]
                good = [j for j, i0 in enumerate(st) if 0 <= i0 and i0 + NW <= N]
                skipped["edge"] += len(st) - len(good)
                if not good:
                    continue
                F.append(det.raw_features(cut(x, [st[j] for j in good])).astype(np.float32))
                kind.extend(int(kk[j]) for j in good)
                sess_idx.extend([si] * len(good))
                file_idx.extend([fi] * len(good))
                tt.extend(float(centre[j]) for j in good)
        if not block_rms:
            continue
        br = np.concatenate(block_rms)
        lb = np.log(np.median(br, axis=0))
        q10 = np.quantile(br, 0.10, axis=0)
        # synthetic no-signal windows: white noise, band-passed RMS = session 10th-percentile block RMS
        rng = np.random.default_rng(SEED + si)
        z = rng.normal(0, 1, (N_NOISE, T.N_CHANNELS, NW))
        z = z * (q10[None, :] / det.window_rms(z))[:, :, None]
        F.append(det.raw_features(z).astype(np.float32))
        kind.extend([5] * N_NOISE)
        sess_idx.extend([si] * N_NOISE)
        file_idx.extend([-1] * N_NOISE)
        tt.extend([0.0] * N_NOISE)
        sessions.append({"participant": p, "session": s, "n_blocks": int(len(br))})
        log_base.append(lb)
        q10s.append(q10)
        log(f"{p}/{s}: {len(rs)} files, total windows {sum(len(f) for f in F)}")

    Fa = np.concatenate(F)
    np.savez(CACHE / "features.npz", F=Fa, kind=np.array(kind, np.int8), session=np.array(sess_idx, np.int16),
             file_idx=np.array(file_idx, np.int32), t=np.array(tt), log_baseline=np.stack(log_base), q10=np.stack(q10s))
    kc = np.bincount(np.array(kind), minlength=6)
    info = {"n_windows": int(len(Fa)), "kind_counts": {k: int(c) for k, c in zip(
        ["space", "letter", "rest", "shift_space", "shift_letter", "noise"], kc)},
        "n_files": len(files), "n_sessions": len(sessions), "skipped": dict(skipped), "used_no_in_cleandata": n_used_no,
        "window_s": [W0, W1], "fs": FS, "n_features": int(Fa.shape[1]), "seconds": round(time.time() - t_start, 1)}
    (CACHE / "sessions.json").write_text(json.dumps(sessions, indent=0), encoding="utf-8")
    (CACHE / "files.json").write_text(json.dumps(files, indent=0), encoding="utf-8")
    (CACHE / "info.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    log(f"done: {info}")


if __name__ == "__main__":
    main()
