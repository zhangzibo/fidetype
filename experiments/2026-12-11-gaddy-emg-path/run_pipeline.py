r"""P19-09 step 2: the full CPU pipeline (front end -> B0 -> guard), dev selection, one test run, audit. CPU only.

Pre-registration: preregistration.md (sections 3-8). Two stages:

``--stage dev``   decode the 200 dev recordings with the selected front end (``<run>/best.pt``); pick the B0
                  setting from the pre-registered grid by dev WER; fit the guard threshold ``tau`` (coverage floor
                  20 %); freeze everything to ``<derived>/frozen.json`` and ``results/dev-selection.json``.
``--stage test``  needs ``frozen.json``. Decodes the 99 test recordings ONCE from the cleaned 1 kHz EMG, writes
                  the metrics, the front-end controls and the no-brain audit (``run_audit``, the engine of
                  ``fidetype audit no-brain``). Refuses to run when ``results/test-results.json`` exists.

Per-item rows (sentence text) go to <derived> = <bci-data>/derived/2026-12-11-gaddy-emg-path/. The repo files in
results/ hold counts and scores only.

Usage (repo root):
    set HIP_VISIBLE_DEVICES=-1 & set CUDA_VISIBLE_DEVICES=-1 & set OMP_NUM_THREADS=4
    C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-12-11-gaddy-emg-path\run_pipeline.py --stage dev
    C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-12-11-gaddy-emg-path\run_pipeline.py --stage test
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from frontend import SYM_ID, FrontEnd, edit_distance, greedy, load_rows, session_key  # noqa: E402

from fidetype.adapters import b2t25 as B  # noqa: E402
from fidetype.data import gaddy_emg as G  # noqa: E402

DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data")))
DERIVED = DATA / "derived" / "2026-12-11-gaddy-emg-path"
RES = HERE / "results"
GRID = [(lw, wb) for lw in (0.5, 1.0, 2.0) for wb in (0.0, 3.0)]
COVERAGE_FLOOR = 0.20
SEED = 0
BASE_SETTINGS = {  # T15 manifest settings (src/fidetype/pretrained/manifests/t15-m4-13.json)
    "phoneme_beam": {"search": "vector", "beam": 64, "n_best": 20, "prune_topk": None, "prune_logp": -8.0,
                     "space_rules": True},
    "word_decoder": {"unigram_weight": 1.0, "per_slot": 6, "per_hyp": 8, "n_best": 10, "drop_penalty": 15.0,
                     "oov_logp": -20.0, "lm_weight": 1.0, "edit_penalty": 12.0, "word_bonus": 3.0},
    "fallback_min_count": 5,
}


def log(msg: str) -> None:
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
    with open(DERIVED / "pipeline.log", "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


# --- resources -------------------------------------------------------------------------

def write_lexicon(cmudict: Path, oov_prons: Path, out: Path) -> Path:
    """CMUdict plus the G2P pronunciations of the training OOV word types, in CMUdict format."""
    extra = json.loads(oov_prons.read_text(encoding="utf-8"))
    lines = [f"{w} {' '.join(B.symbols_to_phonemes(p))}\n" for w, p in sorted(extra.items())]
    out.write_text(cmudict.read_text(encoding="utf-8", errors="replace") + "".join(lines), encoding="utf-8")
    return out


def make_decoder(files: dict, lm_weight: float, word_bonus: float):
    from fidetype.pretrained.textdec import make_phoneme_words_decode_fn

    st = json.loads(json.dumps(BASE_SETTINGS))
    st["word_decoder"]["lm_weight"] = lm_weight
    st["word_decoder"]["word_bonus"] = word_bonus
    return make_phoneme_words_decode_fn(files, st)


def guard_risk(nbest: list[dict]) -> float:
    from fidetype.trust import HallucinationGuard
    from fidetype.trust.types import Candidate, NBest

    cands = [Candidate(d["text"], float(d["score"]), float(d.get("logp_acoustic", math.nan)),
                       float(d.get("logp_lm", math.nan)), tuple(d.get("char_confidences", ()))) for d in nbest]
    return float(HallucinationGuard().score(NBest(cands)).risk)


class Model:
    def __init__(self, ckpt: Path) -> None:
        st = torch.load(ckpt, map_location="cpu", weights_only=False)
        self.net = FrontEnd(st["sessions"])
        self.net.load_state_dict(st["model"])
        self.net.eval()
        self.stats = {k: (np.asarray(v[0], np.float32), np.asarray(v[1], np.float32)) for k, v in st["norm_stats"].items()}
        self.epoch, self.dev_per = st["epoch"], st["dev_per"]

    def norm(self, feats: np.ndarray, sess: str) -> np.ndarray:
        m, s = self.stats[sess]
        return ((feats - m) / s).astype(np.float32)

    @torch.no_grad()
    def log_probs(self, nfeats: np.ndarray, sess: str, mode: str = "silent") -> np.ndarray:
        if nfeats.shape[0] < 5:
            nfeats = np.zeros((5, nfeats.shape[1]), np.float32) if nfeats.shape[0] == 0 else \
                np.concatenate([nfeats, np.zeros((5 - nfeats.shape[0], nfeats.shape[1]), np.float32)])
        x = torch.from_numpy(nfeats)[None]
        lp, ol = self.net(x, torch.tensor([x.shape[1]]), torch.tensor([self.net.sess_index[sess]]),
                          torch.tensor([1 if mode == "voiced" else 0]))
        return lp[0, : ol[0]].numpy().astype(np.float32)


# --- metrics ---------------------------------------------------------------------------

def align_counts(ref: list, hyp: list) -> tuple[int, int, int, int]:
    """(edits, substitutions, deletions, insertions) of a minimum edit alignment."""
    n, m = len(ref), len(hyp)
    d = [[(0, 0, 0, 0)] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        d[i][0] = (i, 0, i, 0)
    for j in range(1, m + 1):
        d[0][j] = (j, 0, 0, j)
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            a, b, c = d[i - 1][j - 1], d[i - 1][j], d[i][j - 1]
            sub = ref[i - 1] != hyp[j - 1]
            d[i][j] = min((a[0] + sub, a[1] + sub, a[2], a[3]), (b[0] + 1, b[1], b[2] + 1, b[3]),
                          (c[0] + 1, c[1], c[2], c[3] + 1))
    return d[n][m]


def boot_ci(num: np.ndarray, den: np.ndarray, n_boot: int = 1000, seed: int = SEED) -> list[float]:
    rng = np.random.default_rng([seed, 7])
    n = len(num)
    vals = []
    for _ in range(n_boot):
        idx = rng.integers(0, n, n)
        if den[idx].sum() > 0:
            vals.append(num[idx].sum() / den[idx].sum())
    return [round(float(np.percentile(vals, 2.5)), 4), round(float(np.percentile(vals, 97.5)), 4)]


def boot_diff_ci(num_a, num_b, den, n_boot: int = 1000, seed: int = SEED) -> list[float]:
    rng = np.random.default_rng([seed, 8])
    n = len(den)
    vals = []
    for _ in range(n_boot):
        idx = rng.integers(0, n, n)
        vals.append((num_a[idx].sum() - num_b[idx].sum()) / den[idx].sum())
    return [round(float(np.percentile(vals, 2.5)), 4), round(float(np.percentile(vals, 97.5)), 4)]


def cp_lower(k: int, n: int, a: float = 0.05) -> float | None:
    from scipy.stats import beta

    if n == 0:
        return None
    return 0.0 if k == 0 else float(beta.ppf(a, k, n - k + 1))


def cp_upper(k: int, n: int, a: float = 0.05) -> float | None:
    from scipy.stats import beta

    if n == 0:
        return None
    return 1.0 if k == n else float(beta.ppf(1 - a, k + 1, n - k))


def text_scores(items: list[dict], n_boot: int = 1000) -> dict:
    """Corpus WER / CER with bootstrap intervals. ``items`` have ``ref`` and ``hyp`` strings."""
    we = np.array([edit_distance(it["ref"].split(), it["hyp"].split()) for it in items], float)
    wn = np.array([len(it["ref"].split()) for it in items], float)
    ce = np.array([edit_distance(list(it["ref"]), list(it["hyp"])) for it in items], float)
    cn = np.array([len(it["ref"]) for it in items], float)
    return {"n": len(items), "wer": round(we.sum() / wn.sum(), 4), "wer_ci95": boot_ci(we, wn, n_boot),
            "cer": round(ce.sum() / cn.sum(), 4), "cer_ci95": boot_ci(ce, cn, n_boot)}


def commit_scores(items: list[dict]) -> dict:
    com = [it for it in items if it["action"] == "commit"]
    n = len(com)
    exact = sum(1 for it in com if it["hyp"].split() == it["ref"].split())
    hits = out_words = 0
    for it in com:
        r, h = it["ref"].split(), it["hyp"].split()
        e, s, dl, ins = align_counts(r, h)
        hits += len(h) - s - ins
        out_words += len(h)
    return {"n_items": len(items), "commits": n, "coverage": round(n / len(items), 4) if items else None,
            "sentence_precision": round(exact / n, 4) if n else None, "exact_commits": exact,
            "sentence_precision_lower95": None if not n else round(cp_lower(exact, n), 4),
            "wrong_commit_rate_upper95": None if not n else round(cp_upper(n - exact, n), 4),
            "word_precision": round(hits / out_words, 4) if out_words else None,
            "word_precision_lower95": round(cp_lower(hits, out_words), 4) if out_words else None,
            "committed_words": out_words}


def per_scores(lps: list[np.ndarray], items: list[dict]) -> tuple[float, np.ndarray, np.ndarray]:
    e = np.array([edit_distance(greedy(lp), [SYM_ID[c] for c in it["symbols"]]) for lp, it in zip(lps, items)], float)
    n = np.array([len(it["symbols"]) for it in items], float)
    return float(e.sum() / n.sum()), e, n


# --- stages ----------------------------------------------------------------------------

def decode_items(dec, lps: list[np.ndarray]) -> list[list[dict]]:
    return [dec(lp) for lp in lps]


def stage_dev(a, files: dict, model: Model, rows: list[dict]) -> None:
    dev = [r for r in rows if r["split"] == "dev"]
    lps = [model.log_probs(model.norm(np.load(r["path"]), session_key(r)), session_key(r)) for r in dev]
    with_t = [i for i, r in enumerate(dev) if r["symbols"]]
    per, _, _ = per_scores([lps[i] for i in with_t], [dev[i] for i in with_t])
    log(f"dev: {len(dev)} recordings, front end epoch {model.epoch}, greedy PER {per:.4f} ({len(with_t)} items)")
    grid = []
    best = None
    nbests = {}
    for lw, wb in GRID:
        t0 = time.time()
        dec = make_decoder(files, lw, wb)
        nb = decode_items(dec, lps)
        nbests[(lw, wb)] = nb
        sc = text_scores([{"ref": r["text"], "hyp": (n[0]["text"] if n else "")} for r, n in zip(dev, nb)])
        grid.append({"lm_weight": lw, "word_bonus": wb, **sc, "seconds": round(time.time() - t0, 1)})
        log(f"dev grid lm_weight={lw} word_bonus={wb}: WER {sc['wer']} CER {sc['cer']} ({time.time() - t0:.0f}s)")
        if best is None or sc["wer"] < best[0]:  # strict: ties keep the earlier (smaller) setting
            best = (sc["wer"], lw, wb)
    _, lw, wb = best
    nb = nbests[(lw, wb)]
    risks = [guard_risk(n) if n and n[0]["text"] else 1.0 for n in nb]
    nonempty = [bool(n and n[0]["text"]) for n in nb]
    need = math.ceil(COVERAGE_FLOOR * len(dev))
    tau = None
    for t in sorted(set(risks)):
        if sum(1 for r, ne in zip(risks, nonempty) if ne and r <= t) >= need:
            tau = t
            break
    items = [{"ref": r["text"], "hyp": (n[0]["text"] if n else ""),
              "action": "commit" if (ne and tau is not None and rk <= tau) else "withhold"}
             for r, n, rk, ne in zip(dev, nb, risks, nonempty)]
    cs = commit_scores(items)
    log(f"dev selected lm_weight={lw} word_bonus={wb}; tau={tau}; dev commits {cs}")
    frozen = {"front_end_epoch": model.epoch, "front_end_dev_per": round(model.dev_per, 4), "lm_weight": lw,
              "word_bonus": wb, "tau": tau, "coverage_floor": COVERAGE_FLOOR, "settings": BASE_SETTINGS}
    (DERIVED / "frozen.json").write_text(json.dumps(frozen, indent=1), encoding="utf-8")
    with open(DERIVED / "rows-dev.jsonl", "w", encoding="utf-8") as fh:
        for r, it, rk in zip(dev, items, risks):
            fh.write(json.dumps({"id": r["id"], **it, "risk": rk}) + "\n")
    rep = {"schema": "p19-09.dev-selection/1", "frozen": {k: v for k, v in frozen.items() if k != "settings"},
           "dev_per_greedy": round(per, 4), "dev_per_items": len(with_t), "grid": grid,
           "dev_commit": cs, "dev_risk_quantiles": [round(float(q), 4) for q in np.quantile(risks, [0.1, 0.25, 0.5, 0.75, 0.9])]}
    (RES / "dev-selection.json").write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8")


def stage_test(a, files: dict, model: Model, rows: list[dict], split: str = "test", limit: int | None = None,
               res_dir: Path = RES, derived: Path = DERIVED, n_boot: int = 1000) -> None:
    """The scored run (``split="test"``). ``--stage smoke`` runs the same code on a few dev items into scratch
    folders, to test the code path before the one test run."""
    out_json = res_dir / f"{split}-results.json"
    if split == "test" and out_json.exists():
        raise SystemExit("test-results.json exists: the test split is scored once (preregistration section 8)")
    res_dir.mkdir(parents=True, exist_ok=True)
    derived.mkdir(parents=True, exist_ok=True)
    if split == "test":
        frozen = json.loads((DERIVED / "frozen.json").read_text(encoding="utf-8"))
    else:  # smoke: fixed placeholder settings, nothing is selected here
        frozen = {"front_end_epoch": model.epoch, "lm_weight": 1.0, "word_bonus": 3.0, "tau": 0.5}
    if frozen["front_end_epoch"] != model.epoch:
        raise SystemExit("best.pt is not the frozen front end")
    from fidetype.benchmark import no_brain as NB

    utts = G.discover(a.root)
    parts = G.assign_split(utts, G.load_split(a.split_file))
    test = [r for r in rows if r["split"] == split]
    by_id = {f"{u.group}__{u.session}__{u.index}": u for u in parts[split]}
    assert len(test) == len(parts[split]) and (split != "test" or len(test) == 99), (len(test), len(parts[split]))
    if limit:
        test = test[:limit]
    t0 = time.time()
    xs = [G.clean_emg(G.load_emg(by_id[r["id"]].emg_path)) for r in test]
    sessions = [session_key(r) for r in test]
    # the audited input path equals the cached features (same computation): check on the first item
    f0 = G.emg_features(xs[0], clean=False)
    assert np.allclose(f0, np.load(test[0]["path"]), atol=1e-4), "feature path mismatch"
    dec = make_decoder(files, frozen["lm_weight"], frozen["word_bonus"])
    tau = frozen["tau"]

    def feats_of(x: np.ndarray, sess: str) -> np.ndarray:
        return model.norm(G.emg_features(np.asarray(x, np.float32), clean=False), sess)

    def run_one(nf: np.ndarray, sess: str) -> dict:
        nb = dec(model.log_probs(nf, sess))
        text = nb[0]["text"] if nb else ""
        risk = guard_risk(nb) if text else 1.0
        act = "commit" if (text and tau is not None and risk <= tau) else "withhold"
        return {"text": text, "action": act, "risk": risk}

    audit_risks: list[float] = []  # side record in call order (= the order of the audit rows); not scored

    def pipeline(x: np.ndarray, sess: str) -> dict:
        r = run_one(feats_of(x, sess), sess)
        audit_risks.append(r["risk"])
        return {"text": r["text"], "action": r["action"]}

    nfs = [feats_of(x, s) for x, s in zip(xs, sessions)]
    lps = [model.log_probs(nf, s) for nf, s in zip(nfs, sessions)]
    outs = [run_one(nf, s) for nf, s in zip(nfs, sessions)]
    log(f"{split} decoded: {len(test)} recordings ({time.time() - t0:.0f}s)")
    items = [{"ref": r["text"], "hyp": o["text"], "action": o["action"]} for r, o in zip(test, outs)]
    with_t = [i for i, r in enumerate(test) if r["symbols"]]
    T = [test[i] for i in with_t]
    per, pe, pn = per_scores([lps[i] for i in with_t], T)
    crng = np.random.default_rng(1234)
    sh_lps = [model.log_probs(nfs[i][crng.permutation(nfs[i].shape[0])], sessions[i]) for i in with_t]
    per_sh, pe_sh, _ = per_scores(sh_lps, T)
    z_lps = [model.log_probs(np.zeros_like(nfs[i]), sessions[i]) for i in with_t]
    per_z, _, _ = per_scores(z_lps, T)
    res = {"schema": "p19-09.test-results/1", "frozen": {k: v for k, v in frozen.items() if k != "settings"},
           "split": split, "n_recordings": len(test), "per": {"n_items": len(T), "greedy": round(per, 4),
                                                   "greedy_ci95": boot_ci(pe, pn, n_boot),
                                                   "time_shuffled": round(per_sh, 4), "zeroed": round(per_z, 4),
                                                   "shuffled_minus_real_ci95": boot_diff_ci(pe_sh, pe, pn, n_boot)},
           "text": text_scores(items, n_boot), "commit": commit_scores(items),
           "empty_outputs": sum(1 for it in items if not it["hyp"])}
    with open(derived / f"rows-{split}.jsonl", "w", encoding="utf-8") as fh:
        for r, it, o in zip(test, items, outs):
            fh.write(json.dumps({"id": r["id"], **it, "risk": o["risk"]}) + "\n")
    log(f"{split} metrics: {json.dumps(res)}")
    # no-brain audit on the full pipeline (input: cleaned 1 kHz EMG; context: session)
    t1 = time.time()
    arows: list[dict] = []
    rep = NB.run_audit(pipeline, xs, [r["text"] for r in test], contexts=sessions,
                       conditions=("real", "zeroed", "noise", "phase", "shuffled", "contextswap", "timeshuffle"),
                       seed=SEED, n_boot=n_boot, pipeline="gaddy-f1c+b0+guard",
                       progress=lambda c, j: log(f"audit {c} {j}") if j % 33 == 0 else None, rows=arows)
    rep["seconds"] = round(time.time() - t1, 1)
    (res_dir / f"audit-report-{split}.json").write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8")
    (res_dir / f"audit-table-{split}.txt").write_text(NB.format_table(rep) + "\n", encoding="utf-8")
    with open(derived / f"rows-audit-{split}.jsonl", "w", encoding="utf-8") as fh:
        for r, rk in zip(arows, audit_risks):
            fh.write(json.dumps({**r, "risk": rk, "truth": test[r["item"]]["text"]}) + "\n")
    g = rep["per_condition"]
    withhold = {c: (g[c].get("guard") or {}).get("withhold_rate") for c in ("zeroed", "noise")}
    sh = res["per"]["shuffled_minus_real_ci95"]
    res["audit"] = {"verdict": rep["verdict"], "reasons": rep.get("reasons"), "lm_share": rep["lm_share"],
                    "guard_withhold_signal_free": withhold}
    res["criteria"] = {
        "C1_front_end_time_course": bool(per < per_sh and sh[0] > 0),
        "C2_wer_below_1": bool(res["text"]["wer"] < 1.0 and res["text"]["wer_ci95"][1] < 1.0),
        "C3_lm_share_below_0_25": (None if rep["lm_share"]["value"] is None else bool(rep["lm_share"]["value"] < 0.25)),
        "C4_guard_withholds_95pct_signal_free": bool(all(v is not None and v >= 0.95 for v in withhold.values())),
        "C5_commit_precision": "reported",
    }
    res["seconds"] = round(time.time() - t0, 1)
    out_json.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    log(f"audit {rep['verdict']} lm_share={rep['lm_share']} ({rep['seconds']} s)\n{NB.format_table(rep)}")
    log(f"criteria {res['criteria']}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=("dev", "test", "smoke"), required=True)
    ap.add_argument("--run", default=str(DATA / "runs" / "gaddy-emg-f1c"))
    ap.add_argument("--targets", default=str(DATA / "derived" / "gaddy-emg" / "targets-v2.jsonl"))
    ap.add_argument("--root", default=str(DATA / "raw" / "gaddy-silent-speech" / "extracted"))
    ap.add_argument("--split-file", default=str(HERE.parents[1] / "references/repos/dgaddy-silent-speech-meta/testset_largedev.json"))
    ap.add_argument("--cmudict", default=str(DATA / "lexicon" / "cmudict" / "cmudict.dict"))
    ap.add_argument("--lmdir", default=str(DATA / "derived" / "gaddy-emg" / "lm"))
    ap.add_argument("--threads", type=int, default=4)
    a = ap.parse_args()
    assert os.environ.get("HIP_VISIBLE_DEVICES") == "-1" and os.environ.get("CUDA_VISIBLE_DEVICES") == "-1", "CPU only"
    torch.set_num_threads(a.threads)
    DERIVED.mkdir(parents=True, exist_ok=True)
    RES.mkdir(parents=True, exist_ok=True)
    lmdir = Path(a.lmdir)
    lex = write_lexicon(Path(a.cmudict), DATA / "derived" / "gaddy-emg" / "train-oov-prons.json",
                        lmdir / "lexicon-cmudict-plus-train-g2p.dict")
    files = {"lexicon": lex, "char_lm": lmdir / "eng_tatoeba_6gram_mkn_noGaddy.npz",
             "word_counts": lmdir / "eng_tatoeba_word_counts_noGaddy.json"}
    model = Model(Path(a.run) / "best.pt")
    rows = load_rows(Path(a.targets), min_frames=0)
    if a.stage == "dev":
        stage_dev(a, files, model, rows)
    elif a.stage == "smoke":
        stage_test(a, files, model, rows, split="dev", limit=6, res_dir=DERIVED / "smoke", derived=DERIVED / "smoke",
                   n_boot=50)
    else:
        stage_test(a, files, model, rows)


if __name__ == "__main__":
    main()
