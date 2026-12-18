"""P19-22 word-surprise pilot on Podcast ECoG (prereg.md). CPU, numpy ridge, no sklearn.

    .venv\\Scripts\\python.exe -I run.py score <sub-01|all>     # needs freeze.json (prereg + code hashes)
    .venv\\Scripts\\python.exe -I run.py summary                  # group test from the per-participant files
    .venv\\Scripts\\python.exe -I run.py selftest                 # synthetic data only, no recording read

Writes only aggregates (r, AUC, null arrays) to <bci-data>/derived/p19-22-podcast-surprise/.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", Path.home() / "bci-data"))
RAW = DATA / "raw/podcast-ecog-ds005574"
OUT = DATA / "derived/p19-22-podcast-surprise"
SUBS = [f"sub-{i:02d}" for i in range(1, 10)]
POST = ((0.0, 0.2), (0.2, 0.4), (0.4, 0.6))
PRE = ((-0.4, 0.0),)
ALPHAS = np.array([1e1, 1e2, 1e3, 1e4, 1e5])
N_SHIFT, MIN_SHIFT, OUTER, INNER = 1000, 100, 10, 5
MIN_CH, MIN_WORDS, EDGE_S = 20, 2000, 1.0


# ---------- freeze ----------
def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def code_hashes() -> dict[str, str]:
    return {p.name: _sha(p) for p in (HERE / "prereg.md", HERE / "run.py")}


def check_freeze() -> None:
    f = HERE / "freeze.json"
    if not f.is_file() or json.loads(f.read_text(encoding="utf-8"))["sha256"] != code_hashes():
        raise SystemExit("not frozen or changed since the freeze: no recording is read")


# ---------- targets (stimulus only) ----------
def words() -> dict[str, np.ndarray]:
    rows: dict[int, dict] = {}
    with open(RAW / "stimuli/gpt2-xl/transcript.tsv", encoding="utf-8") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            i = int(r["word_idx"])
            w = rows.setdefault(i, {"word": r["word"], "start": float(r["start"]), "end": float(r["end"]),
                                    "s": 0.0, "n": 0, "rank0": int(r["rank"]), "ent": float(r["entropy"])})
            w["s"] += -math.log2(max(float(r["true_prob"]), 1e-30))
            w["n"] += 1
    idx = sorted(rows)
    start = np.array([rows[i]["start"] for i in idx])
    end = np.array([rows[i]["end"] for i in idx])
    sur = np.array([rows[i]["s"] for i in idx])
    gap = np.diff(start, prepend=start[0]) - np.r_[0.0, (end - start)[:-1]]
    nuis = np.column_stack([np.ones(len(idx)), end - start,
                            [sum(c.isalnum() for c in rows[i]["word"]) for i in idx], gap,
                            np.log2(1 + np.array([rows[i]["n"] for i in idx]))])
    ok = np.isfinite(sur) & np.isfinite(nuis).all(1)
    beta, *_ = np.linalg.lstsq(nuis[ok], sur[ok], rcond=None)
    return {"start": start, "resid": sur - nuis @ beta, "raw": sur,
            "top1_wrong": np.array([rows[i]["rank0"] > 0 for i in idx]),
            "entropy": np.array([rows[i]["ent"] for i in idx]), "ok": ok}


# ---------- features ----------
def good_channels(sub: str) -> set[str]:
    p = RAW / sub / "ieeg" / f"{sub}_task-podcast_channels.tsv"
    with open(p, encoding="utf-8-sig") as fh:  # amendment A1: the file starts with a BOM
        return {r["name"] for r in csv.DictReader(fh, delimiter="\t") if r["status"] == "good"}


def load_signal(sub: str) -> tuple[np.ndarray, float]:
    import mne

    mne.set_log_level("ERROR")
    raw = mne.io.read_raw_fif(RAW / "derivatives/ecogprep" / sub / "ieeg" /
                              f"{sub}_task-podcast_desc-highgamma_ieeg.fif", preload=True)
    keep = [c for c in raw.ch_names if c in good_channels(sub) and c not in raw.info["bads"]]
    x = raw.get_data(picks=keep).astype(np.float64)
    x = (x - x.mean(1, keepdims=True)) / (x.std(1, keepdims=True) + 1e-12)
    return x, float(raw.info["sfreq"])


def window_means(x: np.ndarray, sf: float, onsets: np.ndarray, wins) -> np.ndarray:
    cs = np.concatenate([np.zeros((x.shape[0], 1)), np.cumsum(x, 1)], 1)
    out = []
    for a, b in wins:
        i0 = np.round((onsets + a) * sf).astype(int)
        i1 = np.maximum(np.round((onsets + b) * sf).astype(int), i0 + 1)
        out.append(((cs[:, i1] - cs[:, i0]) / (i1 - i0)).T)
    return np.concatenate(out, 1)


# ---------- ridge with many targets ----------
def blocks(n: int, k: int) -> list[np.ndarray]:
    return np.array_split(np.arange(n), k)


def _fit_predict(xtr: np.ndarray, ytr: np.ndarray, xte: np.ndarray, alphas: np.ndarray) -> np.ndarray:
    """Predictions (alphas, n_te, n_targets); xtr, xte already standardised, y centred inside."""
    ym = ytr.mean(0)
    u, s, vt = np.linalg.svd(xtr, full_matrices=False)
    uty = u.T @ (ytr - ym)
    xv = xte @ vt.T
    return np.stack([xv @ ((s / (s * s + a))[:, None] * uty) for a in alphas]) + ym


def cv_predict(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Outer contiguous CV; alpha per outer fold and per target column by inner contiguous CV (lowest MSE)."""
    pred = np.empty_like(y)
    for te in blocks(len(y), OUTER):
        tr = np.setdiff1d(np.arange(len(y)), te)
        mu, sd = x[tr].mean(0), x[tr].std(0) + 1e-12
        xtr, xte = (x[tr] - mu) / sd, (x[te] - mu) / sd
        mse = np.zeros((len(ALPHAS), y.shape[1]))
        for ite in blocks(len(tr), INNER):
            itr = np.setdiff1d(np.arange(len(tr)), ite)
            p = _fit_predict(xtr[itr], y[tr][itr], xtr[ite], ALPHAS)
            mse += ((p - y[tr][ite][None]) ** 2).mean(1)
        best = mse.argmin(0)
        p = _fit_predict(xtr, y[tr], xte, ALPHAS)
        pred[te] = p[best, :, np.arange(y.shape[1])].T
    return pred


def corr_cols(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    a, b = a - a.mean(0), b - b.mean(0)
    return (a * b).sum(0) / np.sqrt((a * a).sum(0) * (b * b).sum(0))


def auc(score: np.ndarray, lab: np.ndarray) -> float:
    from scipy.stats import rankdata

    r = rankdata(score)
    n1, n0 = lab.sum(), (~lab).sum()
    return float((r[lab].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def shifted(y: np.ndarray, shifts: np.ndarray) -> np.ndarray:
    return np.column_stack([y] + [np.roll(y, k) for k in shifts])


def analyse(x_post: np.ndarray, x_pre: np.ndarray, w: dict, sub_seed: int) -> dict:
    rng = np.random.default_rng([0, sub_seed])
    n = len(w["resid"])
    shifts = rng.integers(MIN_SHIFT, n - MIN_SHIFT + 1, size=N_SHIFT)
    y = shifted(w["resid"], shifts)
    r_all = corr_cols(cv_predict(x_post, y), y)
    pred = cv_predict(x_post, y[:, :1])[:, 0]
    lab = w["top1_wrong"]
    bl = blocks(n, OUTER)
    brng = np.random.default_rng([1, sub_seed])
    boots = []
    for _ in range(2000):
        pick = np.concatenate([bl[j] for j in brng.integers(0, OUTER, OUTER)])
        if lab[pick].all() or (~lab[pick]).all():
            continue
        boots.append(auc(pred[pick], lab[pick]))
    out = {"n_words": int(n), "n_channels": int(x_post.shape[1] // len(POST)),
           "r": float(r_all[0]), "null_r": r_all[1:].round(6).tolist(),
           "p": float((1 + (r_all[1:] >= r_all[0]).sum()) / (N_SHIFT + 1)),
           "auc_top1_wrong": auc(pred, lab), "auc_ci95": np.percentile(boots, [2.5, 97.5]).tolist(),
           "top1_wrong_rate": float(lab.mean())}
    nch = out["n_channels"]
    out["r_by_window"] = {f"{int(a*1000)}-{int(b*1000)}ms": float(corr_cols(cv_predict(
        x_post[:, i * nch:(i + 1) * nch], y[:, :1]), y[:, :1])[0]) for i, (a, b) in enumerate(POST)}
    for name, xx, t in (("pre_resid", x_pre, w["resid"]), ("pre_entropy", x_pre, w["entropy"]),
                        ("post_raw", x_post, w["raw"])):
        tt = t[:, None]
        out[f"r_{name}"] = float(corr_cols(cv_predict(xx, tt), tt)[0])
    return out


def score(sub: str) -> dict:
    check_freeze()
    w = words()
    x, sf = load_signal(sub)
    dur = x.shape[1] / sf
    keep = w["ok"] & (w["start"] >= EDGE_S) & (w["start"] <= dur - EDGE_S)
    w = {k: v[keep] for k, v in w.items()}
    res = {"participant": sub, "n_good_channels": int(x.shape[0])}
    if x.shape[0] < MIN_CH or keep.sum() < MIN_WORDS:
        res["excluded"] = f"{x.shape[0]} channels, {int(keep.sum())} words"
    else:
        res.update(analyse(window_means(x, sf, w["start"], POST), window_means(x, sf, w["start"], PRE),
                           w, SUBS.index(sub)))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{sub}.json").write_text(json.dumps(res), encoding="utf-8")
    return res


def summary() -> dict:
    from scipy import stats

    res = [json.loads((OUT / f"{s}.json").read_text(encoding="utf-8")) for s in SUBS if (OUT / f"{s}.json").is_file()]
    inc = [r for r in res if "excluded" not in r]
    obs = float(np.mean([r["r"] for r in inc]))
    null = np.mean([r["null_r"] for r in inc], 0)
    p = float((1 + (null >= obs).sum()) / (len(null) + 1))
    ps = np.array([r["p"] for r in inc])
    order = np.argsort(ps)
    holm = np.empty_like(ps)
    run = 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - rank) * ps[i]))
        holm[i] = run
    z = np.arctanh([r["r"] for r in inc])
    t = stats.ttest_1samp(z, 0, alternative="greater")
    out = {"participants": len(res), "included": len(inc),
           "excluded": {r["participant"]: r["excluded"] for r in res if "excluded" in r},
           "h1": {"mean_r": obs, "null_mean": float(null.mean()), "null_95": float(np.percentile(null, 95)),
                  "p": p, "pass": p < 0.05},
           "s1_t": {"t": float(t.statistic), "p": float(t.pvalue)},
           "per_participant": {r["participant"]: {k: r[k] for k in (
               "n_words", "n_channels", "r", "p", "auc_top1_wrong", "auc_ci95", "r_by_window",
               "r_pre_resid", "r_pre_entropy", "r_post_raw")} | {"p_holm": float(holm[i]), "h2": bool(holm[i] < 0.05)}
               for i, r in enumerate(inc)},
           "mean_auc_top1_wrong": float(np.mean([r["auc_top1_wrong"] for r in inc])),
           "mean_r_post_raw": float(np.mean([r["r_post_raw"] for r in inc])),
           "mean_r_pre_resid": float(np.mean([r["r_pre_resid"] for r in inc])),
           "mean_r_pre_entropy": float(np.mean([r["r_pre_entropy"] for r in inc]))}
    (OUT / "summary.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out


def selftest() -> None:
    """Synthetic: a planted signal must pass, pure noise must not (no recording is read)."""
    global N_SHIFT
    N_SHIFT = 200
    rng = np.random.default_rng(5)
    n, ch = 2400, 30
    y = rng.standard_normal(n)
    w = {"resid": y, "raw": y, "entropy": rng.standard_normal(n), "top1_wrong": y > 0}
    planted = rng.standard_normal((n, 3 * ch))
    planted[:, ch:2 * ch] += 0.15 * y[:, None]
    a = analyse(planted, rng.standard_normal((n, ch)), w, 0)
    b = analyse(rng.standard_normal((n, 3 * ch)), rng.standard_normal((n, ch)), w, 1)
    print("planted r %.3f p %.4f auc %.3f | noise r %.3f p %.3f" % (a["r"], a["p"], a["auc_top1_wrong"], b["r"], b["p"]))
    assert a["p"] < 0.01 and a["r"] > 0.2 and a["auc_top1_wrong"] > 0.6
    assert b["p"] > 0.01
    assert a["r_by_window"]["200-400ms"] > a["r_by_window"]["0-200ms"]
    print("selftest OK")


if __name__ == "__main__":
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "selftest":
        selftest()
    elif cmd == "score":
        for s in (SUBS if sys.argv[2] == "all" else [sys.argv[2]]):
            r = score(s)
            print(s, {k: r.get(k) for k in ("n_words", "n_channels", "r", "p", "excluded")}, flush=True)
    elif cmd == "summary":
        print(json.dumps(summary(), indent=1))
    else:
        raise SystemExit(__doc__)
