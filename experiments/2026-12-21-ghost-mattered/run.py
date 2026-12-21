"""Ghost G2.2.3: "mattered" detector on OpenNeuro ds009147 (public data, CC0).

Runs exactly what ``prereg.md`` (frozen 2026-12-21, SHA-256 in ``freeze.json``) fixes:
hash checks, gates, the primary models, the shuffled-label null, the conditional
(C5c-style) EEG-gain test, secondaries S1-S8 and the verdict.

Run (CPU only, from the repo root):

    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-21-ghost-mattered/run.py

Raw data and per-trial outputs stay in ``<bci-data>`` (never in git). Only aggregate
numbers go to ``results/``. Downloaded files are read as data only.
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
os.environ.setdefault("HIP_VISIBLE_DEVICES", "-1")
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "-1")

import csv  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from multiprocessing import Pool  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
from scipy.stats import rankdata  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from fidetype.ghost.detectors.errp import _logit, _sigmoid, logistic_fit, platt_fit  # noqa: E402
from fidetype.ghost.detectors.mattered import (  # noqa: E402
    EEG_CHANNELS, N_PER_CHANNEL, STRICT_CHANNELS, artefact_names, eeg_columns, eeg_names, epoch_features,
)

DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data")))
RAW = DATA / "raw" / "ds009147"
OUT = DATA / "derived" / "2026-12-21-ghost-mattered"
RES = HERE / "results"
FS = 500.0
PRE, POST = 500, 1250  # extraction window [-1.0, +2.5) s
LAM = 0.1
ABSTAIN = 0.20
N_BOOT = 10_000
N_NULL = 99
N_CP = 999
N_BINS = 10
N_PROC = 8
ELIG_MIN = 10
R, K, F, NA = 2, 1, 0, -1
LABELS = {"remember": R, "know": K, "forgotten": F}
MODELS: dict[str, tuple[str, ...]] = {
    "B": ("B",), "A": ("A",), "E": ("E",), "A+B": ("A", "B"), "A+E": ("A", "E"),
    "A+B+E": ("A", "B", "E"), "A+B+E_strict": ("A", "B", "Es"),
}
LOG_LINES: list[str] = []


def log(msg: str) -> None:
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    LOG_LINES.append(line)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


# --------------------------------------------------------------------------- hashes
def check_hashes() -> dict:
    freeze = json.loads((HERE / "freeze.json").read_text(encoding="utf-8"))
    out = {"prereg.md": sha256_file(HERE / "prereg.md"), "run.py": sha256_file(Path(__file__)),
           "mattered.py": sha256_file(ROOT / "src" / "fidetype" / "ghost" / "detectors" / "mattered.py")}
    if out["prereg.md"] != freeze["sha256"]["prereg.md"]:
        raise SystemExit("prereg.md SHA-256 does not match freeze.json")
    paths = {
        "<bci-data>/raw/ds009147.manifest.tsv": DATA / "raw" / "ds009147.manifest.tsv",
        "<bci-data>/derived/ghost-datasets/ds009147.sha256": DATA / "derived" / "ghost-datasets" / "ds009147.sha256",
        "ds009147/stimuli/word_lists.tsv": RAW / "stimuli" / "word_lists.tsv",
        "ds009147/participants.tsv": RAW / "participants.tsv",
    }
    for key, p in paths.items():
        h = sha256_file(p)
        if h != freeze["data_sha256"][key]:
            raise SystemExit(f"{key} SHA-256 does not match freeze.json")
        out[key] = h
    return out


def load_sha_list() -> dict[str, str]:
    lst = {}
    for line in (DATA / "derived" / "ghost-datasets" / "ds009147.sha256").read_text(encoding="utf-8").splitlines():
        h, p = line.split(maxsplit=1)
        lst[p.lstrip("*")] = h
    return lst


def checked(rel: str, sha: dict[str, str]) -> Path:
    p = RAW / rel
    if sha256_file(p) != sha[rel]:
        raise SystemExit(f"SHA-256 mismatch: {rel}")
    return p


def read_tsv(p: Path) -> list[dict[str, str]]:
    with open(p, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def parse_vhdr(p: Path) -> tuple[list[str], np.ndarray, float, str]:
    names, res = [], []
    fs = None
    fmt = ""
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("SamplingInterval="):
            fs = 1e6 / float(line.split("=", 1)[1])
        elif line.startswith("BinaryFormat="):
            fmt = line.split("=", 1)[1].strip()
        elif line.startswith("Ch") and "=" in line and line[2].isdigit():
            parts = line.split("=", 1)[1].split(",")
            names.append(parts[0].strip())
            res.append(float(parts[2]) if len(parts) > 2 and parts[2].strip() else 1.0)
    if fs is None:
        raise SystemExit(f"no SamplingInterval in {p}")
    return names, np.array(res), fs, fmt


# --------------------------------------------------------------------------- data
def load_all(sha: dict[str, str]) -> dict:
    cache = OUT / "features_cache.npz"
    det_sha = sha256_file(ROOT / "src" / "fidetype" / "ghost" / "detectors" / "mattered.py")
    parts = read_tsv(RAW / "participants.tsv")
    included = {r["participant_id"]: r["included_in_analysis"] == "yes" for r in parts}
    norms = {}
    for r in read_tsv(RAW / "stimuli" / "word_lists.tsv"):
        norms[(int(r["stimulus_list"]), int(r["list_index"]))] = [float(r["Length"]), float(r["LgSUBTLWF"]),
                                                                   float(r["Concreteness_Rating"]), float(r["NSyll"])]
    subs = sorted(d for d in os.listdir(RAW) if d.startswith("sub-"))
    cols: dict[str, list] = {k: [] for k in ("person", "cond", "lab", "block", "trial", "wid", "norms", "onset_ok",
                                            "ok", "A", "E", "maxabs", "included")}
    if cache.exists():
        z = np.load(cache, allow_pickle=False)
        if str(z["mattered_sha"]) == det_sha:
            log(f"feature cache reused ({cache})")
            # Still check every events.tsv, header and data file the cache came from.
            for s in subs:
                for suf in ("events.tsv", "eeg.vhdr", "eeg.eeg"):
                    checked(f"{s}/eeg/{s}_task-productioneffect_{suf}", sha)
            return {k: z[k] for k in z.files if k != "mattered_sha"}
    for s in subs:
        pn = int(s.split("-")[1])
        ev = read_tsv(checked(f"{s}/eeg/{s}_task-productioneffect_events.tsv", sha))
        vh = checked(f"{s}/eeg/{s}_task-productioneffect_eeg.vhdr", sha)
        names, res, fs, fmt = parse_vhdr(vh)
        if abs(fs - FS) > 1e-6 or fmt != "IEEE_FLOAT_32" or len(names) != 31:
            raise SystemExit(f"{s}: unexpected header fs={fs} fmt={fmt} n={len(names)}")
        eeg_p = checked(f"{s}/eeg/{s}_task-productioneffect_eeg.eeg", sha)
        mm = np.memmap(eeg_p, dtype="<f4", mode="r").reshape(-1, len(names))
        st = sorted([r for r in ev if r["trial_type"].startswith("study")], key=lambda r: float(r["onset"]))
        if len(st) != 240:
            raise SystemExit(f"{s}: {len(st)} study rows")
        X = np.full((len(st), len(names), PRE + POST), np.nan)
        for k, r in enumerate(st):
            smp = int(r["sample"])
            cols["onset_ok"].append(int(round(float(r["onset"]) * fs)) == smp)
            a, b = smp - PRE, smp + POST
            if a >= 0 and b <= mm.shape[0]:
                X[k] = (np.asarray(mm[a:b], dtype=np.float64) * res).T
            cols["person"].append(pn)
            cols["cond"].append(1 if r["condition"] == "aloud" else 0)
            cols["lab"].append(LABELS.get(r["subsequent_memory"], NA))
            cols["block"].append(k // 60 + 1)
            cols["trial"].append(k % 60 + 1)
            sl, li = int(r["stimulus_list"]), int(r["list_index"])
            cols["wid"].append((sl - 1) * 120 + (li - 1))
            cols["norms"].append(norms[(sl, li)])
            cols["included"].append(included[s])
        fin = np.all(np.isfinite(X), axis=(1, 2))
        A = np.full((len(st), 18), np.nan)
        E = np.full((len(st), len(EEG_CHANNELS) * N_PER_CHANNEL), np.nan)
        mx = np.full(len(st), np.nan)
        if fin.any():
            a_, e_, m_ = epoch_features(X[fin], FS, names, t0=-1.0)
            A[fin], E[fin], mx[fin] = a_, e_, m_
        ok = fin & np.all(np.isfinite(A), 1) & np.all(np.isfinite(E), 1)
        cols["ok"].extend(ok.tolist())
        cols["A"].append(A)
        cols["E"].append(E)
        cols["maxabs"].append(mx)
        log(f"{s}: 240 study epochs, {int(ok.sum())} ok")
        del mm, X
    D = {k: (np.concatenate(v) if k in ("A", "E", "maxabs") else np.array(v)) for k, v in cols.items()}
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez(cache, mattered_sha=np.array(det_sha), **D)
    return D


# --------------------------------------------------------------------------- pipeline pieces
def splits() -> list[tuple[np.ndarray, np.ndarray, np.ndarray]]:
    perm = np.random.default_rng(0).permutation(np.arange(1, 39))
    out = []
    for k, test in enumerate(np.array_split(perm, 8)):
        others = np.array(sorted(set(range(1, 39)) - set(test.tolist())))
        o = np.random.default_rng(100 + k).permutation(others)
        out.append((np.sort(test), o[:7], o[7:]))
    return out


def roi_block(E: np.ndarray) -> np.ndarray:
    def col(chans, k):
        return np.mean([E[:, EEG_CHANNELS.index(c) * N_PER_CHANNEL + k] for c in chans], axis=0)
    cp, fr, po = ("CP1", "CP2", "P3", "Pz", "P4"), ("Fz", "F3", "F4", "FC1", "FC2"), ("P3", "Pz", "P4", "O1", "Oz", "O2")
    return np.stack([col(cp, 1), col(cp, 2), col(fr, 2), col(fr, 3), col(po, 6), col(fr, 5)], axis=1)


def make_blocks(D: dict, base: np.ndarray, per_person: bool = True, cond: bool = False) -> dict[str, np.ndarray]:
    """Feature blocks over all rows; per-person z-score over ``base`` rows of each person (labels not used)."""
    B0 = np.column_stack([D["block"], D["trial"], (D["trial"] <= 3).astype(float), D["norms"]]).astype(float)
    raw = {"A": D["A"], "E": D["E"], "Eroi": roi_block(D["E"]), "B0": B0}
    out = {}
    for k, M in raw.items():
        M = np.array(M, dtype=float)
        Z = np.full_like(M, np.nan)
        if per_person:
            for p in np.unique(D["person"]):
                m = (D["person"] == p) & base
                if m.sum() < 2:
                    continue
                pm = D["person"] == p
                Z[pm] = (M[pm] - M[m].mean(0)) / (M[m].std(0) + 1e-9)
        else:
            Z = M
        out[k] = Z
    out["Es"] = out["E"][:, eeg_columns("strict")]
    if cond:
        out["B0"] = np.column_stack([out["B0"], D["cond"].astype(float)])
    return out


def memorability(D: dict, mem_lab: np.ndarray, fit_people: np.ndarray) -> np.ndarray:
    """logit((n_pos + 1) / (n_pos + n_neg + 2)) per word over fit people; mem_lab: 1 pos, 0 neg, -1 unused."""
    m = np.isin(D["person"], fit_people) & (mem_lab >= 0)
    npos = np.bincount(D["wid"][m], weights=(mem_lab[m] == 1).astype(float), minlength=360)
    nall = np.bincount(D["wid"][m], minlength=360).astype(float)
    r = (npos + 1.0) / (nall + 2.0)
    return np.log(r) - np.log1p(-r)


def design(blocks: dict, spec: tuple[str, ...], mem: np.ndarray | None, D: dict) -> np.ndarray:
    parts = []
    for b in spec:
        if b == "B":
            parts.append(blocks["B0"])
            assert mem is not None
            parts.append(mem[D["wid"]][:, None])
        else:
            parts.append(blocks[b])
    return np.column_stack(parts)


def fit_predict(X: np.ndarray, y: np.ndarray, fit: np.ndarray, cal: np.ndarray, pred: np.ndarray):
    mu, sd = X[fit].mean(0), X[fit].std(0) + 1e-9
    w, b = logistic_fit((X[fit] - mu) / sd, y[fit], lam=LAM, balanced=True)
    s_cal = ((X[cal] - mu) / sd) @ w + b
    a, c = platt_fit(s_cal, y[cal])
    tau = float((y[fit].sum() + y[cal].sum()) / (fit.sum() + cal.sum()))
    p_cal = _sigmoid(np.clip(a * s_cal + c, -40, 40))
    delta = float(np.quantile(np.abs(_logit(p_cal) - _logit(tau)), ABSTAIN))
    p = _sigmoid(np.clip(a * (((X[pred] - mu) / sd) @ w + b) + c, -40, 40))
    ab = np.abs(_logit(p) - _logit(tau)) < delta
    return p, ab, tau, w


def cv_predict(D, blocks, y_tr, scored, mem_lab, models, extra=None, want_w=False):
    """Person-level CV. y_tr: labels used for fitting / calibration (may be shuffled)."""
    N = len(D["person"])
    P = {m: np.full(N, np.nan) for m in models}
    AB = {m: np.zeros(N, bool) for m in models}
    TAU = {m: np.full(N, np.nan) for m in models}
    W = {m: [] for m in models}
    for test, cal_p, fit_p in SPLITS:
        fit = scored & np.isin(D["person"], fit_p)
        cal = scored & np.isin(D["person"], cal_p)
        pred = (scored | (extra if extra is not None else False)) & np.isin(D["person"], test)
        mem = memorability(D, mem_lab, fit_p)
        for m in models:
            X = design(blocks, MODELS[m], mem, D)
            p, ab, tau, w = fit_predict(X, y_tr, fit, cal, pred)
            P[m][pred], AB[m][pred], TAU[m][pred] = p, ab, tau
            if want_w:
                W[m].append(w)
    return P, AB, TAU, W


# --------------------------------------------------------------------------- metrics
def auc(p: np.ndarray, y: np.ndarray) -> float:
    n1, n0 = int(y.sum()), int(len(y) - y.sum())
    if n1 == 0 or n0 == 0:
        return float("nan")
    r = rankdata(p)
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def eligible(D, rows, y, min_n=ELIG_MIN) -> np.ndarray:
    return np.array([p for p in range(1, 39)
                     if ((D["person"] == p) & rows & (y == 1)).sum() >= min_n
                     and ((D["person"] == p) & rows & (y == 0)).sum() >= min_n])


def person_aucs(D, p, y, rows, people) -> np.ndarray:
    return np.array([auc(p[(D["person"] == q) & rows], y[(D["person"] == q) & rows]) for q in people])


def calib_stats(p, y, ab, tau) -> dict:
    edges = np.linspace(0, 1, 11)
    bins = np.clip(np.digitize(p, edges[1:-1]), 0, 9)
    rel, ece = [], 0.0
    for b in range(10):
        m = bins == b
        if m.any():
            ece += m.mean() * abs(p[m].mean() - y[m].mean())
        rel.append({"bin": f"{edges[b]:.1f}-{edges[b + 1]:.1f}", "n": int(m.sum()),
                    "mean_p": float(p[m].mean()) if m.any() else None,
                    "frac_pos": float(y[m].mean()) if m.any() else None})
    pred = p >= tau

    def bacc(mask):
        if mask.sum() == 0 or y[mask].min() == y[mask].max():
            return float("nan")
        return float(0.5 * ((pred[mask] & (y[mask] == 1)).sum() / (y[mask] == 1).sum()
                            + (~pred[mask] & (y[mask] == 0)).sum() / (y[mask] == 0).sum()))
    return {"pooled_auc": auc(p, y), "ece": float(ece), "brier": float(np.mean((p - y) ** 2)),
            "abstain_rate": float(ab.mean()), "bacc_kept": bacc(~ab), "bacc_all": bacc(np.ones_like(ab)),
            "reliability": rel, "n_rows": int(len(y)), "base_rate": float(y.mean())}


def boot_idx(n: int) -> np.ndarray:
    return np.random.default_rng(0).integers(0, n, size=(N_BOOT, n))


def ci(vals: np.ndarray, idx: np.ndarray) -> list[float]:
    bs = vals[idx].mean(axis=1)
    return [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]


def summarise(D, P, AB, TAU, y, rows, people, models, ref_pairs) -> dict:
    out: dict = {"n_people": int(len(people)), "people": [int(q) for q in people], "models": {}, "gains": {}}
    idx = boot_idx(len(people))
    pa = {m: person_aucs(D, P[m], y, rows, people) for m in models}
    for m in models:
        cs = calib_stats(P[m][rows], y[rows], AB[m][rows], TAU[m][rows])
        out["models"][m] = {"mean_auc": float(np.mean(pa[m])), "ci95": ci(pa[m], idx), **cs}
    for name, (a, b) in ref_pairs.items():
        d = pa[a] - pa[b]
        out["gains"][name] = {"model": a, "base": b, "delta": float(d.mean()), "ci95": ci(d, idx)}
    out["_per_person"] = {m: pa[m].tolist() for m in models}
    return out


GAIN_PAIRS = {"delta": ("A+B+E", "A+B"), "delta_strict": ("A+B+E_strict", "A+B"),
              "delta_A": ("A+E", "A"), "delta_B": ("A+B", "B")}


# --------------------------------------------------------------------------- null workers
_G: dict = {}


def _init(state: dict) -> None:
    global SPLITS
    _G.update(state)
    SPLITS = state["splits"]


def _null_rep(seed: int) -> dict:
    D, blocks, y, scored, mem_rf, people = (_G[k] for k in ("D", "blocks", "y", "scored", "mem_rf", "people"))
    rng = np.random.default_rng(seed)
    y_sh = y.copy()
    mem_sh = mem_rf.copy()
    for q in range(1, 39):
        m = np.where(scored & (D["person"] == q))[0]
        y_sh[m] = y[m][rng.permutation(len(m))]
        mem_sh[m] = y_sh[m]
        a = np.where((D["person"] == q) & (mem_rf >= 0) & ~scored & (D["cond"] == 1))[0]
        mem_sh[a] = mem_rf[a][rng.permutation(len(a))]
    P, _, _, _ = cv_predict(D, blocks, y_sh, scored, mem_sh, list(MODELS))
    res = {m: float(np.mean(person_aucs(D, P[m], y, scored, people))) for m in MODELS}
    pa = person_aucs(D, P["A+B+E"], y, scored, people) - person_aucs(D, P["A+B"], y, scored, people)
    res["delta"] = float(pa.mean())
    return res


def _cp_rep(seed: int) -> float:
    D, y, scored, people, folds, auc_ab = (_G[k] for k in ("D", "y", "scored", "people", "cp_folds", "auc_ab"))
    rng = np.random.default_rng(seed)
    N = len(y)
    P = np.full(N, np.nan)
    for f in folds:
        Rn = f["R"].copy()
        for role in ("fit", "cal", "test"):
            for b in f["bins"][role]:
                Rn[b] = f["R"][b[rng.permutation(len(b))]]
        Xn = np.column_stack([f["X_ab"], f["Ehat"] + Rn])
        loc = f["rows"]
        fit, cal, te = f["role"] == 0, f["role"] == 1, f["role"] == 2
        p, _, _, _ = fit_predict(Xn, y[loc], fit, cal, te)
        P[loc[te]] = p
    return float(np.mean(person_aucs(D, P, y, scored, people) - auc_ab))


SPLITS = splits()


# --------------------------------------------------------------------------- main
def main() -> None:
    t_start = time.time()
    RES.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    hashes = check_hashes()
    log(f"hashes ok: prereg {hashes['prereg.md'][:16]}, run.py {hashes['run.py'][:16]}")
    sha = load_sha_list()
    D = load_all(sha)
    N = len(D["person"])
    log(f"{N} study rows; {int(D['ok'].sum())} ok epochs")

    silent = D["cond"] == 0
    prim = silent & np.isin(D["lab"], (R, F))
    scored = prim & D["ok"]
    y = (D["lab"] == R).astype(int)
    mem_rf = np.where(np.isin(D["lab"], (R, F)) & D["ok"], (D["lab"] == R).astype(int), -1)
    # Gate G-E
    n_drop = int((prim & ~D["ok"]).sum())
    ge = bool(D["onset_ok"].all()) and bool(n_drop <= 0.01 * prim.sum())
    log(f"G-E: onset==sample for all study rows: {bool(D['onset_ok'].all())}; dropped primary rows {n_drop} "
        f"of {int(prim.sum())} -> {'hold' if ge else 'FAIL'}")
    people = eligible(D, scored, y)
    log(f"eligible people: {len(people)} ({sorted(set(range(1, 39)) - set(people.tolist()))} excluded)")

    # ---------------- primary
    base = silent & D["ok"]
    blocks = make_blocks(D, base)
    know_extra = silent & (D["lab"] == K) & D["ok"]
    P, AB, TAU, W = cv_predict(D, blocks, y, scored, mem_rf, list(MODELS), extra=know_extra, want_w=True)
    prim_sum = summarise(D, P, AB, TAU, y, scored, people, list(MODELS), GAIN_PAIRS)
    for m in MODELS:
        r = prim_sum["models"][m]
        log(f"primary {m:13s} AUC {r['mean_auc']:.4f} [{r['ci95'][0]:.4f}, {r['ci95'][1]:.4f}] "
            f"pooled {r['pooled_auc']:.4f} ECE {r['ece']:.4f} abstain {r['abstain_rate']:.3f}")
    for g, r in prim_sum["gains"].items():
        log(f"primary {g}: {r['delta']:+.4f} [{r['ci95'][0]:+.4f}, {r['ci95'][1]:+.4f}]")
    np.savez(OUT / "primary_predictions.npz", person=D["person"], y=y, scored=scored, know=know_extra,
             **{f"p__{m}": P[m] for m in MODELS}, **{f"abstain__{m}": AB[m] for m in MODELS})

    # top weights (mean over folds) of A+B+E
    names = artefact_names() + ["block", "trial", "primacy", "Length", "LgSUBTLWF", "Concreteness", "NSyll",
                                "memorability"] + eeg_names()
    wm = np.mean(W["A+B+E"], axis=0)
    top = np.argsort(-np.abs(wm))[:10]
    top_w = [{"feature": names[i], "weight": float(wm[i])} for i in top]

    # ---------------- shuffled-label null
    state = {"D": D, "blocks": blocks, "y": y, "scored": scored, "mem_rf": mem_rf, "people": people,
             "splits": SPLITS}
    log(f"shuffled-label null: {N_NULL} reps on {N_PROC} processes")
    with Pool(N_PROC, initializer=_init, initargs=(state,)) as pool:
        nulls = pool.map(_null_rep, range(1, N_NULL + 1))
    null_auc = {m: np.array([r[m] for r in nulls]) for m in MODELS}
    null_delta = np.array([r["delta"] for r in nulls])
    g_mean = float(null_auc["A+B+E"].mean())
    gate_g = 0.45 <= g_mean <= 0.55
    p_E = (1 + int((null_auc["E"] >= prim_sum["models"]["E"]["mean_auc"]).sum())) / (N_NULL + 1)
    p_ABE = (1 + int((null_auc["A+B+E"] >= prim_sum["models"]["A+B+E"]["mean_auc"]).sum())) / (N_NULL + 1)
    log(f"G: null mean AUC A+B+E {g_mean:.4f} -> {'hold' if gate_g else 'FAIL'}; p_E {p_E:.3f}; p_A+B+E {p_ABE:.3f}")

    # ---------------- conditional test (CP)
    log("conditional test: building strata and residuals")
    auc_ab = np.array(prim_sum["_per_person"]["A+B"])
    cp_folds = []
    mix = {"fit": [0, 0], "cal": [0, 0], "test": [0, 0]}
    for test, cal_p, fit_p in SPLITS:
        rows = np.where(scored)[0]
        role = np.where(np.isin(D["person"][rows], fit_p), 0, np.where(np.isin(D["person"][rows], cal_p), 1, 2))
        mem = memorability(D, mem_rf, fit_p)
        X_ab = design(blocks, MODELS["A+B"], mem, D)[rows]
        fit, cal = role == 0, role == 1
        s, _, _, _ = fit_predict(X_ab, y[rows], fit, cal, np.ones(len(rows), bool))
        Eb = blocks["E"][rows]
        Z = np.column_stack([np.ones(len(rows)), X_ab])
        coef, *_ = np.linalg.lstsq(Z[fit], Eb[fit], rcond=None)
        Ehat = Z @ coef
        bins = {}
        for rn, rv in (("fit", 0), ("cal", 1), ("test", 2)):
            loc = np.where(role == rv)[0]
            order = loc[np.argsort(s[loc], kind="stable")]
            bins[rn] = np.array_split(order, N_BINS)
            for b in bins[rn]:
                fr = y[rows][b].mean()
                mix[rn][1] += len(b)
                if 0.15 <= fr <= 0.85:
                    mix[rn][0] += len(b)
        cp_folds.append({"rows": rows, "role": role, "X_ab": X_ab, "Ehat": Ehat, "R": Eb - Ehat, "bins": bins})
    mix_frac = {k: v[0] / v[1] for k, v in mix.items()}
    cg2 = all(v >= 0.40 for v in mix_frac.values())
    state.update({"cp_folds": cp_folds, "auc_ab": auc_ab})
    log(f"conditional test: {N_CP} reps; stratum mix {mix_frac}")
    with Pool(N_PROC, initializer=_init, initargs=(state,)) as pool:
        cp_null = np.array(pool.map(_cp_rep, range(1, N_CP + 1), chunksize=8))
    d_obs = prim_sum["gains"]["delta"]["delta"]
    cg1 = -0.03 <= float(cp_null.mean()) <= 0.02
    p_cp = (1 + int((cp_null >= d_obs).sum())) / (N_CP + 1)
    margin = d_obs - float(cp_null.mean())
    log(f"CP: null mean {cp_null.mean():+.4f}, p {p_cp:.3f}, margin {margin:+.4f}, CG1 {cg1}, CG2 {cg2}")

    # ---------------- verdict
    g = prim_sum["gains"]
    pass_rules = {"delta_ci_lower_gt_0": g["delta"]["ci95"][0] > 0, "delta_ge_0.02": g["delta"]["delta"] >= 0.02,
                  "p_E_le_0.05": p_E <= 0.05}
    if not ge or not gate_g:
        verdict = "INVALID"
    else:
        verdict = "PASS" if all(pass_rules.values()) else "FAIL"
    strict = verdict == "PASS" and g["delta_strict"]["ci95"][0] > 0 and g["delta_strict"]["delta"] >= 0.02
    if not (cg1 and cg2):
        cond_label = "INVALID"
    else:
        cond_label = bool(verdict == "PASS" and p_cp <= 0.05 and margin >= 0.02)
    ae = prim_sum["models"]["A+E"]
    usable = bool(ae["ci95"][0] > 0.5 and ae["ece"] <= 0.10)
    log(f"VERDICT {verdict}; rules {pass_rules}; strict {strict}; conditional {cond_label}; usable(A+E) {usable}")

    # ---------------- secondaries
    sec: dict = {}
    # S1a: remember + know vs forgotten
    rk = silent & D["ok"] & np.isin(D["lab"], (R, K, F))
    y_rk = np.isin(D["lab"], (R, K)).astype(int)
    mem_rk = np.where(np.isin(D["lab"], (R, K, F)) & D["ok"], y_rk, -1)
    P1, AB1, T1, _ = cv_predict(D, blocks, y_rk, rk, mem_rk, list(MODELS))
    s1a = summarise(D, P1, AB1, T1, y_rk, rk, eligible(D, rk, y_rk), list(MODELS), GAIN_PAIRS)
    s1a.pop("_per_person")
    sec["S1a_remember_or_know_vs_forgotten"] = s1a
    # S1b: primary A+B+E scores on know rows
    pk = P["A+B+E"]
    kf_rows = (scored | know_extra) & np.isin(D["lab"], (K, F))
    y_kf = (D["lab"] == K).astype(int)
    ppl_kf = eligible(D, kf_rows, y_kf)
    rk_rows = (scored | know_extra) & np.isin(D["lab"], (R, K))
    y_rkk = (D["lab"] == R).astype(int)
    ppl_rk = eligible(D, rk_rows, y_rkk)
    a_kf = person_aucs(D, pk, y_kf, kf_rows, ppl_kf)
    a_rk = person_aucs(D, pk, y_rkk, rk_rows, ppl_rk)
    sec["S1b_primary_scores_on_know"] = {
        "know_vs_forgotten": {"n_people": int(len(ppl_kf)), "mean_auc": float(a_kf.mean()),
                              "ci95": ci(a_kf, boot_idx(len(ppl_kf)))},
        "remember_vs_know": {"n_people": int(len(ppl_rk)), "mean_auc": float(a_rk.mean()),
                             "ci95": ci(a_rk, boot_idx(len(ppl_rk)))}}
    log(f"S1a delta {s1a['gains']['delta']['delta']:+.4f}; S1b K-vs-F {a_kf.mean():.4f} (n {len(ppl_kf)}), "
        f"R-vs-K {a_rk.mean():.4f} (n {len(ppl_rk)})")

    # S2: all words, both conditions
    allw = D["ok"] & np.isin(D["lab"], (R, F))
    blocks2 = make_blocks(D, D["ok"], cond=True)
    P2, AB2, T2, _ = cv_predict(D, blocks2, y, allw, mem_rf, list(MODELS))
    al, si = allw & (D["cond"] == 1), allw & (D["cond"] == 0)
    e_al, e_si = set(eligible(D, al, y).tolist()), set(eligible(D, si, y).tolist())
    ppl2 = np.array(sorted(e_al & e_si))
    idx2 = boot_idx(len(ppl2))
    s2: dict = {"n_people_both_conditions": int(len(ppl2)), "models": {}, "gains": {}}
    pa2 = {}
    for m in MODELS:
        a_al = person_aucs(D, P2[m], y, al, ppl2)
        a_si = person_aucs(D, P2[m], y, si, ppl2)
        a_un = person_aucs(D, P2[m], y, allw, ppl2)
        strat = 0.5 * (a_al + a_si)
        pa2[m] = {"stratified": strat, "aloud": a_al, "silent": a_si, "unstratified": a_un}
        s2["models"][m] = {k: {"mean_auc": float(v.mean()), "ci95": ci(v, idx2)} for k, v in pa2[m].items()}
        s2["models"][m]["ece_pooled"] = calib_stats(P2[m][allw], y[allw], AB2[m][allw], T2[m][allw])["ece"]
    for k in ("stratified", "aloud", "silent", "unstratified"):
        d = pa2["A+B+E"][k] - pa2["A+B"][k]
        s2["gains"][k] = {"delta": float(d.mean()), "ci95": ci(d, idx2)}
    sec["S2_all_words_condition_covariate"] = s2
    log(f"S2 stratified delta {s2['gains']['stratified']['delta']:+.4f}; aloud (speech EMG present) "
        f"A+B+E {s2['models']['A+B+E']['aloud']['mean_auc']:.4f}")

    # S3: fit-split normalisation only
    blocks3 = make_blocks(D, base, per_person=False)
    P3, AB3, T3, _ = cv_predict(D, blocks3, y, scored, mem_rf, list(MODELS))
    s3 = summarise(D, P3, AB3, T3, y, scored, people, list(MODELS), GAIN_PAIRS)
    s3.pop("_per_person")
    sec["S3_fit_split_normalisation"] = s3
    log(f"S3 delta {s3['gains']['delta']['delta']:+.4f}")

    # S4: literature ROI model
    MODELS["A+B+E_roi"] = ("A", "B", "Eroi")
    P4, AB4, T4, _ = cv_predict(D, blocks, y, scored, mem_rf, ["A+B", "A+B+E_roi"])
    s4 = summarise(D, P4, AB4, T4, y, scored, people, ["A+B", "A+B+E_roi"],
                   {"delta_roi": ("A+B+E_roi", "A+B")})
    s4.pop("_per_person")
    sec["S4_literature_roi"] = s4
    del MODELS["A+B+E_roi"]
    log(f"S4 delta_roi {s4['gains']['delta_roi']['delta']:+.4f}")

    # S5: amplitude rejection
    keep = D["maxabs"] <= 150.0
    base5 = base & keep
    sc5 = scored & keep
    blocks5 = make_blocks(D, base5)
    P5, AB5, T5, _ = cv_predict(D, blocks5, y, sc5, np.where(keep, mem_rf, -1), list(MODELS))
    s5 = summarise(D, P5, AB5, T5, y, sc5, eligible(D, sc5, y), list(MODELS), GAIN_PAIRS)
    s5.pop("_per_person")
    s5["dropped"] = {"remember": int((scored & ~keep & (y == 1)).sum()),
                     "forgotten": int((scored & ~keep & (y == 0)).sum()),
                     "know": int((know_extra & ~keep).sum())}
    sec["S5_amplitude_rejection_150uV"] = s5
    log(f"S5 dropped {s5['dropped']}; delta {s5['gains']['delta']['delta']:+.4f} (n {s5['n_people']})")

    # S6: conditional test (above)
    sec["S6_conditional"] = {"see": "conditional"}

    # S7: within-person CV
    s7 = {}
    wp = {m: [] for m in ("A", "E", "A+E")}
    for q in people:
        rows = np.where(scored & (D["person"] == q))[0]
        yq = y[rows]
        rng = np.random.default_rng(1000 + int(q))
        fold = np.empty(len(rows), int)
        for c in (0, 1):
            ii = np.where(yq == c)[0]
            ii = ii[rng.permutation(len(ii))]
            fold[ii] = np.arange(len(ii)) % 5
        Xs = {"A": D["A"][rows], "E": D["E"][rows], "A+E": np.column_stack([D["A"][rows], D["E"][rows]])}
        for m, X in Xs.items():
            sc = np.empty(len(rows))
            for f in range(5):
                tr, te = fold != f, fold == f
                mu, sd = X[tr].mean(0), X[tr].std(0) + 1e-9
                w, b = logistic_fit((X[tr] - mu) / sd, yq[tr], lam=LAM, balanced=True)
                sc[te] = ((X[te] - mu) / sd) @ w + b
            wp[m].append(auc(sc, yq))
    idx7 = boot_idx(len(people))
    for m, v in wp.items():
        v = np.array(v)
        s7[m] = {"mean_auc": float(v.mean()), "ci95": ci(v, idx7)}
    sec["S7_within_person_cv"] = s7
    log(f"S7 within-person A {s7['A']['mean_auc']:.4f} E {s7['E']['mean_auc']:.4f} A+E {s7['A+E']['mean_auc']:.4f}")

    # S8: paper sample
    inc_people = np.array([q for q in people if D["included"][D["person"] == q][0]])
    s8 = summarise(D, P, AB, TAU, y, scored & np.isin(D["person"], inc_people), inc_people, list(MODELS), GAIN_PAIRS)
    s8.pop("_per_person")
    sec["S8_paper_sample"] = s8
    log(f"S8 (n {len(inc_people)}) delta {s8['gains']['delta']['delta']:+.4f}")

    # ---------------- write
    per_person = {"people": [int(q) for q in people], **prim_sum.pop("_per_person")}
    agg = {
        "card": "Ghost G2.2.3 mattered (ds009147, public data, CC0)",
        "hashes": hashes,
        "gates": {"G-E": {"hold": ge, "onset_equals_sample": bool(D["onset_ok"].all()),
                          "dropped_primary_rows": n_drop, "primary_rows": int(prim.sum())},
                  "G": {"hold": gate_g, "null_mean_auc_A+B+E": g_mean}},
        "verdict": verdict, "pass_rules": {k: bool(v) for k, v in pass_rules.items()},
        "labels": {"strict": bool(strict), "conditional": cond_label, "detector_usable_A+E": usable},
        "p_values": {"p_E": p_E, "p_A+B+E": p_ABE, "p_CP": p_cp},
        "primary": prim_sum,
        "conditional": {"null_mean": float(cp_null.mean()), "null_q": [float(np.percentile(cp_null, 2.5)),
                                                                      float(np.percentile(cp_null, 97.5))],
                        "null_max": float(cp_null.max()), "delta_obs": d_obs, "margin": margin, "p": p_cp,
                        "CG1": cg1, "CG2": cg2, "stratum_mix": mix_frac},
        "shuffled_null": {m: {"mean": float(v.mean()), "q": [float(np.percentile(v, 2.5)),
                                                             float(np.percentile(v, 97.5))]}
                          for m, v in null_auc.items()} | {"delta": {"mean": float(null_delta.mean())}},
        "secondary": sec,
        "top_weights_A+B+E": top_w,
        "implementation_notes": [
            "Shuffled-label null: one permutation per person per rep (people 1..38 in order); silent R/F labels "
            "permuted within the person; the person's aloud R/F labels are also permuted within the person "
            "so that word memorability is recomputed from shuffled labels only.",
            "S1a: word memorability counts remember+know as positive (the S1a label).",
            "S2: the condition indicator is appended raw (0/1) to B; per-person baseline over all study epochs.",
            "S5: per-person baseline over the kept silent epochs.",
            "S8: paper sample = included_in_analysis == yes, intersected with the eligible people.",
        ],
        "runtime_s": round(time.time() - t_start, 1),
    }
    (RES / "aggregate.json").write_text(json.dumps(agg, indent=1, default=float), encoding="utf-8")
    (RES / "per_person_auc.json").write_text(json.dumps(per_person, indent=1), encoding="utf-8")
    (RES / "null_distribution.json").write_text(json.dumps({
        "shuffled_label": {m: v.round(6).tolist() for m, v in null_auc.items()} | {"delta": null_delta.round(6).tolist()},
        "conditional_delta": cp_null.round(6).tolist()}, indent=0), encoding="utf-8")
    np.savez(OUT / "nulls.npz", cp_null=cp_null, null_delta=null_delta, **{f"null__{m}": v for m, v in null_auc.items()})
    log(f"done in {time.time() - t_start:.0f} s")
    (RES / "run.log").write_text("\n".join(LOG_LINES) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
