r"""Stored calibration-item scores and label nulls for the Toronto, T15, T12 and B2T '25 pooled cards. CPU only.

Follow-up of the pooled-guard check (``experiments/2026-11-25-pooled-guard-check``, plan ``plan.md`` there). That
check ran the label nulls NX / NW / NP only on emg2qwerty and SpanishBCBL, because the calibration-item scores of
the other pooled cards were not stored. This script rebuilds them from existing local outputs (no GPU, no network
re-run), stores them locally, and runs the same label nulls with the same rules (R1, R1-ref, R2).

Stages (each writes ``<derived>/items-<guard>.json`` and is skipped when that file exists):

  b2t       B2T '25 ours / published CRC and LTT (S-B2T). Scores: the committed M2-13 items files
            (experiments/2026-11-11-m2-13-conformal/results/items-b2t-*.json). Groups: post-implant days.
  toronto   Toronto calib and xsession CRC (T-CAL, T-XS). The P13-13 refit of the build step (same logits,
            split, seed, decoder and fit), then the CRC items of the fitted pipeline. Groups: participants.
  t15       B2T '25 M4-13 drop-in guard (S-T15). The committed guard file, the stored M4-13 val_select
            log-probs and the T15 phoneme-to-word decoder; the LTT items of the guard. Groups: days.
  t12       B2T '24 T12 v2 drop-in guard (S-T12). The committed guard file, the stored T12 v2 log-probs and
            the word-LM decoder; the LTT items of the guard. Groups: sessions.
  nulls     NX / NW / NP label nulls, 20 seeds each, on every stored items file -> results/summary.json.
            The threshold step is the shipped one: max(grid commit_p, lambda) where the grid value binds
            (Toronto and the drop-in guards); "nulls_lambda_only" keeps lambda without that floor.
  groupctl  Post-hoc shuffled-group control (2026-12-01): NW on the real groups vs NW on random groups of the
            same sizes, plus the R2 false-alarm rate of random groupings -> summary.json "group_control".
  e2q-groupctl, e2q-summary
            The same control for E-S / E-SL of the pooled-guard check (full recalibrations on its src snapshot;
            --worker / --workers) -> summary.json "e2q_group_control".

These nulls and the control are a POST-HOC extension: the pooled-guard plan gives these cards no null.

Per-item files hold only salted hashes (unit id and group, the salt of the track), the commit score, the
"top-1 wrong" label and the OFFER_WORDS / fallback flag. No text and no plain id. They stay local.
results/summary.json holds aggregates only (counts, thresholds, test statistics).

  .venv\Scripts\python.exe -m fidetype.utils.isolation run --class background --threads 2 -- \
      .venv\Scripts\python.exe -I experiments/2026-11-30-cal-scores-label-nulls/run.py b2t toronto t15 t12 nulls groupctl
  (E-S / E-SL: e2q-groupctl --worker 0 --workers 2, e2q-groupctl --worker 1 --workers 2, then e2q-summary)
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[_v] = "2"
os.environ["HIP_VISIBLE_DEVICES"] = "-1"  # CPU only (an empty string does not hide the GPU on this machine)
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"

import argparse  # noqa: E402
import importlib.util  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from dataclasses import replace  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "src"))
DATA_ROOT = Path(os.environ.get("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser()
DER = DATA_ROOT / "derived"
OWN = DER / "cal-scores-label-nulls"  # the only folder this script writes per-item files to
OUT = HERE / "results"
V02 = REPO / "benchmark" / "results" / "v0.2"
LOGF = OWN / "run.log"

# --- constants of the pooled-guard plan (experiments/2026-11-25-pooled-guard-check/plan.md) ----------------
ALPHA, DELTA = 0.05, 0.1
NULLS = ("NX", "NW", "NP")
SEEDS = tuple(range(1, 21))
R1_MAX = 4
R2_P = 0.01
NULL_CODE = {"NX": 1, "NW": 2, "NP": 3}
RNG_TAG = 20261130

#: guard id -> (card stem in benchmark/results/v0.2, track of the salt, null step)
GUARDS = {
    "S-B2T-ours-crc": ("b2t25-t15__ours__crc", "b2t25-t15", "crc"),
    "S-B2T-ours-ltt": ("b2t25-t15__ours__ltt", "b2t25-t15", "ltt"),
    "S-B2T-pub-crc": ("b2t25-t15__published__crc", "b2t25-t15", "crc"),
    "S-B2T-pub-ltt": ("b2t25-t15__published__ltt", "b2t25-t15", "ltt"),
    "T-CAL": ("toronto-semg__cnn-calib__crc", "toronto-semg", "crc-max"),
    "T-XS": ("toronto-semg__cnn-xsession__crc", "toronto-semg", "crc-max"),
    "S-T15": ("b2t25-t15__m4-13__guard", "b2t25-t15", "ltt-guard"),
    "S-T12": ("b2t24-t12__t12v2__guard", "b2t24-t12", "ltt-guard"),
}


def log(*a: object) -> None:
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + " ".join(str(x) for x in a)
    print(line, flush=True)
    OWN.mkdir(parents=True, exist_ok=True)
    with open(LOGF, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


# E2Q imports fidetype from its own snapshot. Keep that package name free.
_atomic = load_module("_cal_scores_atomic", REPO / "src/fidetype/utils/atomic.py")


def save_record(path: Path, rec: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(rec) + "\n", encoding="utf-8")
    _atomic.replace_retry(tmp, path)


def jnum(x: float) -> float | str:
    x = float(x)
    return x if math.isfinite(x) else ("inf" if x > 0 else "-inf")


def fnum(x: object) -> float:
    return float(x) if x not in (None, "-inf", "inf") else (-math.inf if x in (None, "-inf") else math.inf)


def items_path(gid: str) -> Path:
    return OWN / f"items-{gid}.json"


def save_items(gid: str, rec: dict) -> None:
    p = items_path(gid)
    assert p.parent == OWN
    stem, track, step = GUARDS[gid]
    n = len(rec["score"])
    assert all(len(rec[k]) == n for k in ("h", "g", "score", "wrong", "fallback")), gid
    rec = {"guard": gid, "card": stem, "track": track, "null_step": step,
           "note": "salted hashes only (unit h, group g; salt of the track split file); no text, no plain id; "
                   "score -inf = cannot commit at any threshold; fallback = loss of the commit_p = inf decision",
           **rec, "score": [jnum(x) for x in rec["score"]]}
    save_record(p, rec)
    log(f"{gid}: stored {n} calibration items -> {p.name}")


def load_items(gid: str) -> dict:
    return json.loads(items_path(gid).read_text(encoding="utf-8"))


def card(stem: str) -> dict:
    return json.loads((V02 / f"{stem}.json").read_text(encoding="utf-8"))


# --- B2T '25 ours / published CRC, LTT ------------------------------------------------------------------


def check_b2t_fallback(loss: np.ndarray, n: int, *, offer_words: bool) -> None:
    """Check the M2-13 fixed-loss invariant before using a B2T calibration table."""
    if offer_words is not False or loss.shape != (n,) or np.any(loss != 0):
        raise ValueError("B2T fixed fallback requires offer_words=False and zero loss on every item")


def stage_b2t() -> None:
    from fidetype.benchmark import tracks as TR
    from fidetype.trust.risk_control import crc_threshold, ltt_threshold

    if all(items_path(g).exists() for g in GUARDS if g.startswith("S-B2T")):
        return
    bt = load_module("b2t25run", REPO / "experiments/2026-11-10-b2t25-trust/run.py")
    trials = bt.load_trials()
    fit, test = bt.split(trials)
    units = {u.ref["index"]: u for u in TR.local_units("b2t25-t15", bt.CONFIG["pkl"])}
    h, g = [], []
    for t in fit:
        u = units[t.index]
        assert u.split == "cal", "M2-13 fit half != track cal split"
        assert int(u.group[3:]) == t.post_implant_day
        h.append(TR.id_hash("b2t25-t15", u.id))
        g.append(TR.group_hash("b2t25-t15", u.group))
    for tag in ("ours", "published"):
        d = json.loads((REPO / f"experiments/2026-11-11-m2-13-conformal/results/items-b2t-{tag}.json")
                       .read_text(encoding="utf-8"))
        fi, te = d["fit"], d["test"]
        assert len(fi["score"]) == len(fit) and d["days_fit"] == [t.post_implant_day for t in fit]
        s, c, f = (np.array([fnum(x) for x in fi[k]]) for k in ("score", "loss_c", "loss_f"))
        check_b2t_fallback(f, len(s), offer_words=fi["policy_config"]["offer_words"])
        st, ct = np.array([fnum(x) for x in te["score"]]), np.array([float(x) for x in te["loss_c"]])
        for meth in ("crc", "ltt"):
            gid = f"S-B2T-{'pub' if tag == 'published' else 'ours'}-{meth}"
            r = crc_threshold(s, c, ALPHA, f) if meth == "crc" else ltt_threshold(s, c, ALPHA, DELTA, f)
            lam = float(r.threshold)
            cm = st >= lam
            sw = card(GUARDS[gid][0])["safe_wpm"]
            repro = {"threshold": jnum(lam), "cal_commits": int((s >= lam).sum()),
                     "test_commits": int(cm.sum()), "test_wrong": int((cm & (ct > 0)).sum()),
                     "card_commits": sw["n_commits"], "card_wrong": sw["n_wrong_commits"]}
            repro["reproduces_card"] = bool(repro["test_commits"] == sw["n_commits"]
                                            and repro["test_wrong"] == sw["n_wrong_commits"])
            save_items(gid, {"source": f"experiments/2026-11-11-m2-13-conformal/results/items-b2t-{tag}.json "
                                       "(fit half = track cal split)",
                             "group_unit": "day", "h": h, "g": g, "score": s.tolist(),
                             "wrong": [bool(x > 0) for x in c], "fallback": f.tolist(), "fallback_kind": "loss",
                             "offer_words": fi["policy_config"]["offer_words"],
                             "shipped_threshold": jnum(lam), "reproduction": repro})
            log(f"{gid}: lambda {lam} test {repro['test_commits']}/{repro['test_wrong']} "
                f"card {repro['card_commits']}/{repro['card_wrong']} reproduces {repro['reproduces_card']}")


# --- Toronto calib / xsession CRC ---------------------------------------------------------------------------


def stage_toronto() -> None:
    from fidetype.benchmark import scorecard as SC
    from fidetype.benchmark import tracks as TR
    from fidetype.eval.harness import HarnessConfig, Item, TrustPipeline
    from fidetype.interact.simulated_user import UserConfig
    from fidetype.lm import CharNgramLM, ctc_prefix_beam_search
    from fidetype.trust.policy import Action, DecisionPolicy
    from fidetype.trust.risk_control import commit_calibration_data, crc_threshold
    from fidetype.trust.types import from_lm_hypotheses

    todo = [c for c, gid in (("calib", "T-CAL"), ("xsession", "T-XS")) if not items_path(gid).exists()]
    if not todo:
        return
    track = "toronto-semg"
    truth = SC.read_truth(DER / "p6-02b-v02-entries" / "truth" / f"{track}.jsonl", track)  # read only
    by_pt = {(r["group"], r["text"]): k for k, r in truth.items()}
    tm = load_module("toronto_trust", REPO / "experiments/2026-11-11-emg-toronto/trust.py")
    tm.LOG = OWN / "toronto-trust.log"  # never write into another experiment's folder
    C = tm.CONFIG
    y, file_idx, files, minfo = tm.load_meta()
    period = float(minfo["inter_key_interval_s"]["median"])
    user = UserConfig.aac_gaze(chars_per_min=60.0 / period)
    lm = CharNgramLM.load(C["char_lm"])
    texts = tm.sentences()
    nfit, ntest = C["sentences_per_participant"]["fit"], C["sentences_per_participant"]["test"]
    P = tm.pools(y, file_idx, files)
    pids = sorted(P, key=lambda s: int(s[1:]))
    half = len(texts) // 2
    fit_texts, test_texts = texts[:half], texts[half:]
    per_p = len(fit_texts) // len(pids)
    rng = np.random.default_rng(tm.SEED)
    plan = {}
    for k, p in enumerate(pids):
        plan[p] = {"fit": tm.compose(fit_texts[k * per_p:(k + 1) * per_p], P[p]["fit"], rng, nfit),
                   "test": tm.compose(test_texts[k * per_p:(k + 1) * per_p], P[p]["test"], rng, ntest)}
    agg = json.loads((REPO / "experiments/2026-11-11-emg-toronto/results/trust.json").read_text(encoding="utf-8"))
    for cond in todo:
        gid = {"calib": "T-CAL", "xsession": "T-XS"}[cond]
        tc = time.time()
        fit_run, test_run, _ = tm.CONDITIONS[cond]
        lg_fit, have_fit, _ = tm.load_logits(fit_run, len(y))
        lg_test, have_test, _ = tm.load_logits(test_run, len(y))

        def items_of(which, lg, have, cond=cond):
            its, meta = [], []
            for p in pids:
                for j, (t, idx) in enumerate(plan[p][which]):
                    assert have[idx].all()
                    its.append(Item(tm.make_stream(lg[idx], period, p, cond), t))
                    meta.append((p, j, t))
            return its, meta

        fit_items, fit_meta = items_of("fit", lg_fit, have_fit)
        test_items, test_meta = items_of("test", lg_test, have_test)
        order = np.random.default_rng(tm.SEED + 7).permutation(len(fit_items))
        fit_items = [fit_items[i] for i in order]
        fit_meta = [fit_meta[i] for i in order]
        Af, Bv = fit_items[: len(fit_items) // 2], fit_items[len(fit_items) // 2:]
        Bm = fit_meta[len(fit_items) // 2:]
        kw = {**C["beam"], "lm_weight": agg["conditions"][cond]["lm_weight"]}

        def decode_fn(s, kw=kw):
            return from_lm_hypotheses(ctc_prefix_beam_search(s, lm, **kw), s.meta, confidence_variant="frame")

        hc = HarnessConfig(seed=tm.SEED, user_config=user, max_wrong_commit=C["max_wrong_commit"], risk_control="crc")
        pipe = TrustPipeline(decode_fn, hc, {})
        pipe.fit(Af, Bv)
        n_rc = int(round(len(Bv) * hc.risk_control_fraction))
        rc_items, rc_meta = Bv[len(Bv) - n_rc:], Bm[len(Bv) - n_rc:]
        inputs = [pipe.analyze(pipe.decode(it, 0)).inputs for it in rc_items]
        truths = [it.text for it in rc_items]
        s, c, f = commit_calibration_data(pipe.policy, inputs, truths)
        hi = DecisionPolicy(replace(pipe.policy.config, commit_p=math.inf), use_guard=pipe.policy.use_guard)
        o = [hi.decide(x, final_attempt=True).action == Action.OFFER_WORDS for x in inputs]
        lam = float(crc_threshold(s, c, ALPHA, f).threshold)
        fr = pipe.fit_report
        shipped = float(pipe.policy.config.commit_p)
        # test decisions of the refit pipeline vs the card (v0.2 submission counts)
        n_com = n_wrong = 0
        for it in test_items:
            an = pipe.analyze(pipe.decode(it, 0))
            d = pipe.policy.decide(an.inputs, final_attempt=True)
            if d.action == Action.COMMIT:
                n_com += 1
                n_wrong += int(not an.inputs.texts or an.inputs.texts[0] != it.text)
        sw = card(GUARDS[gid][0])["safe_wpm"]
        keys = [by_pt[(p, t)] for p, _, t in test_meta]
        assert sorted(keys) == sorted(truth)
        repro = {"crc_threshold": jnum(lam), "crc_threshold_fit_report": jnum(fnum(fr.get("risk_control_threshold"))),
                 "shipped_commit_p": jnum(shipped), "cal_commits": int((s >= shipped).sum()),
                 "test_commits": n_com, "test_wrong": n_wrong,
                 "card_commits": sw["n_commits"], "card_wrong": sw["n_wrong_commits"]}
        repro["reproduces_card"] = bool(n_com == sw["n_commits"] and n_wrong == sw["n_wrong_commits"]
                                        and lam == fnum(fr.get("risk_control_threshold")))
        save_items(gid, {"source": "P13-13 refit of the build step (experiments/2026-11-21-p13-13-refreeze-cards, "
                                   "stage toronto): CRC items = last half of fit half B",
                         "group_unit": "participant",
                         "h": [TR.id_hash(track, f"{p}|cal|{j}") for p, j, _ in rc_meta],
                         "g": [TR.group_hash(track, p) for p, _, _ in rc_meta],
                         "score": s.tolist(), "wrong": [bool(x > 0) for x in c], "fallback": [bool(x) for x in o],
                         "fallback_kind": "offer_words_flag", "shipped_threshold": jnum(shipped),
                         "grid_commit_p_note": "shipped commit_p = max(grid commit_p, CRC lambda) (combine max)",
                         "reproduction": repro})
        log(f"{gid}: crc lambda {lam} shipped {shipped} test {n_com}/{n_wrong} card {sw['n_commits']}/"
            f"{sw['n_wrong_commits']} reproduces {repro['reproduces_card']} ({time.time() - tc:.0f}s)")


# --- drop-in guards: T15 (M4-13) and T12 (v2) ---------------------------------------------------------------


def guard_view(gid: str, guard_file: Path, inputs: list, texts: list[str], fn, h: list[str], g: list[str],
               source: str, group_unit: str) -> None:
    import fidetype.trust as ft
    from fidetype.trust import dropin as D
    from fidetype.trust.user_check import certified

    guard = ft.load(guard_file, decode_fn=fn)
    sh = guard.sheet
    assert sh.n_items == len(inputs), (sh.n_items, len(inputs))
    order = np.random.default_rng(int(sh.seed)).permutation(len(inputs))
    ltt = [int(i) for i in order[sh.n_fit + sh.n_policy:]]
    assert len(ltt) == sh.n_ltt
    nt = [D._norm_text(t) for t in texts]
    s, w, o = D._user_view(guard, inputs, nt, ltt, fn)
    lam, k = certified(s, w, o, ALPHA, DELTA)
    thr = float(guard.config.policy.get("commit_p", math.inf))
    repro = {"ltt_lambda": jnum(lam), "sheet_lambda_hat": jnum(sh.lambda_hat), "commit_threshold": jnum(thr),
             "ltt_commits_at_threshold": int((s >= thr).sum()), "ltt_wrong_at_threshold": int(((s >= thr) & w).sum()),
             "sheet_ltt_commits": int(sh.ltt_commits), "sheet_ltt_wrong": int(sh.ltt_wrong_commits),
             "config_id": guard.config_id}
    repro["reproduces_sheet"] = bool(lam == float(sh.lambda_hat) and repro["ltt_commits_at_threshold"] == sh.ltt_commits
                                     and repro["ltt_wrong_at_threshold"] == sh.ltt_wrong_commits)
    save_items(gid, {"source": source, "group_unit": group_unit, "h": [h[i] for i in ltt], "g": [g[i] for i in ltt],
                     "score": s.tolist(), "wrong": [bool(x) for x in w], "fallback": [bool(x) for x in o],
                     "fallback_kind": "offer_words_flag", "shipped_threshold": jnum(thr),
                     "grid_commit_p_note": "shipped commit_p = max(grid commit_p, LTT lambda) (combine max)",
                     "reproduction": repro})
    log(f"{gid}: ltt lambda {lam} (sheet {sh.lambda_hat}) commits {repro['ltt_commits_at_threshold']}/"
        f"{repro['ltt_wrong_at_threshold']} (sheet {sh.ltt_commits}/{sh.ltt_wrong_commits}) "
        f"reproduces {repro['reproduces_sheet']}")


def stage_t15() -> None:
    from fidetype.benchmark import tracks as TR

    gid = "S-T15"
    if items_path(gid).exists():
        return
    t0 = time.time()
    p602b = load_module("p602brun", REPO / "experiments/2026-11-17-p6-02b-v02-entries/run.py")
    p1403 = load_module("p1403run", REPO / "experiments/2026-11-16-p14-03-replay-validation/run.py")
    p1405 = load_module("p1405run", REPO / "experiments/2026-11-16-p14-05-safe-wpm/run.py")
    import datetime

    norm = p1403.B.normalize_words
    d_in = DER / "m4-01-02-lookahead"
    sessions = json.loads((d_in / "sessions.json").read_text(encoding="utf-8"))
    texts = json.loads((d_in / "texts.json").read_text(encoding="utf-8"))
    truth = p602b.load_truth("b2t25-t15")
    rows_t = list(truth.values())
    off = p602b._day_offset(texts, rows_t, norm)
    test_by: dict = {}
    for k, r in truth.items():
        test_by.setdefault((int(r["group"][3:]), norm(r["text"])), []).append(k)

    def day_of(sess: str) -> int:
        return (datetime.date(*map(int, sess[4:].split("."))) - datetime.date(2023, 1, 1)).days - off

    cal_p = DER / "trust-reruns-m4-13" / "logprobs-m4-13-long0-val_select.npz"  # read only
    z = np.load(cal_p)
    keys = p1405.t15_keys(cal_p, sessions, "val_select")
    cal = []
    for k in keys:
        s, pp, i, _ = k.split("|")
        w = texts[s][pp][int(i)]
        cal.append((k, z[k].astype(np.float32), w, test_by.get((day_of(s), norm(w)), []), day_of(s)))
    cal_keep = [c for c in cal if not c[3]]
    assert len(cal) == 722 and len(cal_keep) == 616, (len(cal), len(cal_keep))
    bt = load_module("b2t25run", REPO / "experiments/2026-11-10-b2t25-trust/run.py")
    tune = bt.load_json("tune.json")
    dec = bt.Decoders([], {k: tune["best"][k] for k in ("lm_weight", "edit_penalty", "word_bonus")})
    fn = p1403.make_decode_fn(dec)
    h = [TR.id_hash("b2t25-t15", f"m4-13-val_select|{c[0]}") for c in cal_keep]
    g = [TR.group_hash("b2t25-t15", f"day{c[4]:03d}") for c in cal_keep]
    guard_view(gid, REPO / "experiments/2026-11-17-p6-02b-v02-entries/results/guard-t15-m4-13.json",
               [c[1] for c in cal_keep], [c[2] for c in cal_keep], fn, h, g,
               "committed guard guard-t15-m4-13.json + stored M4-13 val_select log-probs (derived/trust-reruns-m4-13, "
               "read only); LTT items of the guard split", "day")
    log(f"{gid}: {time.time() - t0:.0f}s")


def stage_t12() -> None:
    from fidetype.adapters import b2t25 as B
    from fidetype.benchmark import tracks as TR

    gid = "S-T12"
    if items_path(gid).exists():
        return
    t0 = time.time()
    p1403 = load_module("p1403run", REPO / "experiments/2026-11-16-p14-03-replay-validation/run.py")
    exp = REPO / "experiments/2026-11-13-confirmatory-t12-v2"
    cfg = json.loads((exp / "config.json").read_text(encoding="utf-8"))
    d_in = Path(cfg["derived_dir"])  # read only
    texts = json.loads((d_in / "texts.json").read_text(encoding="utf-8"))
    meta = json.loads((d_in / "logprobs-meta.json").read_text(encoding="utf-8"))
    assert meta["checkpoint_sha256"] == cfg["decoder_checkpoint_sha256"]
    z = np.load(d_in / "logprobs.npz")
    split = TR.load_split("b2t24-t12")
    cal_units = TR.select_units(split, TR.local_units("b2t24-t12", cfg["extract_dir"]), "cal")
    cx, ct, sess = [], [], []
    for s in sorted(texts):
        for j, w in enumerate(texts[s]["val"]):
            cx.append(z[f"{s}|val|{j}"].astype(np.float32))
            ct.append(w)
            sess.append((s, j))
    assert sorted(ct) == sorted(u.payload for u in cal_units), "decoder val part != track cal split"
    # unit hash: the track cal unit with the same session and text (one-to-one where the text is unique)
    by: dict = {}
    for u in cal_units:
        by.setdefault((u.group, u.payload), []).append(u)
    h, g = [], []
    for (s, j), w in zip(sess, ct):
        cands = by.get((s, w)) or []
        h.append(TR.id_hash("b2t24-t12", cands[0].id) if len(cands) == 1 else
                 TR.id_hash("b2t24-t12", f"t12v2-val|{s}|{j}"))
        g.append(TR.group_hash("b2t24-t12", s))
    bt = load_module("b2t25run", REPO / "experiments/2026-11-10-b2t25-trust/run.py")
    dec = bt.Decoders([], cfg["word_decoder_tuned"])
    sys.path.insert(0, str(exp))
    import wordlm  # noqa: E402

    beta = cfg["word_lm"]["beta"]
    cache = Path(cfg["word_lm"]["cache"])
    assert cache.exists(), "word LM cache missing (it would be rebuilt; stop)"
    wm = wordlm.load_or_build(bt.CONFIG["tatoeba_eng"], cache, B.normalize_words)
    char = dec.lm.score_sentence
    dec.wdec.sentence_lm = lambda t: char(t) + beta * wm.score_sentence(t)
    dec.wdec.clear_caches()
    dec._wcache.clear()
    fn = p1403.make_decode_fn(dec)
    guard_view(gid, REPO / "experiments/2026-11-16-p6-02-scorer/results/guard-t12.json", cx, ct, fn, h, g,
               "committed guard guard-t12.json + stored T12 v2 log-probs (derived/2026-11-13-confirmatory-t12-v2, "
               "read only); LTT items of the guard split", "session")
    log(f"{gid}: {time.time() - t0:.0f}s")


# --- label nulls (pooled-guard plan rules) ------------------------------------------------------------------


def derangement(rng: np.random.Generator, n: int) -> np.ndarray:
    if n < 2:
        raise ValueError("a derangement needs n >= 2")
    while True:
        p = rng.permutation(n)
        if not np.any(p == np.arange(n)):
            return p


def null_labels(kind: str, right: np.ndarray, comm: np.ndarray, users: np.ndarray,
                rng: np.random.Generator) -> np.ndarray:
    """The label nulls of the pooled-guard check (same code as its ``null_labels``)."""
    y = right.copy()
    idx = np.nonzero(comm)[0]
    if kind == "NP":
        y[idx] = rng.permutation(right[idx])
        return y
    us = sorted(set(users[idx].tolist()))
    if kind == "NW":
        for u in us:
            iu = idx[users[idx] == u]
            y[iu] = rng.permutation(right[iu])
        return y
    if kind == "NX":
        pi = derangement(rng, len(us))
        for k, u in enumerate(us):
            iu = idx[users[idx] == u]
            pool = right[idx[users[idx] == us[pi[k]]]]
            if len(pool) >= len(iu):
                lab = rng.choice(pool, size=len(iu), replace=False)
            else:
                lab = rng.permutation(np.concatenate([pool, rng.choice(pool, size=len(iu) - len(pool), replace=True)]))
            y[iu] = lab
        return y
    raise ValueError(kind)


def mwu_greater(a: list[float], b: list[float]) -> float:
    from scipy.stats import mannwhitneyu

    if len(set(a) | set(b)) == 1:
        return 1.0
    return float(mannwhitneyu(a, b, alternative="greater").pvalue)


def step_fn(step: str):
    """(scores, wrong labels, fallback, offer) -> (threshold, in-sample commits) of the shipped threshold step."""
    from fidetype.trust.risk_control import crc_threshold, ltt_threshold
    from fidetype.trust.user_check import certified

    def run(s, w, f_loss, o, floor):
        c = w.astype(float)
        if step == "crc":
            lam = float(crc_threshold(s, c, ALPHA, f_loss).threshold)
        elif step == "ltt":
            lam = float(ltt_threshold(s, c, ALPHA, DELTA, f_loss).threshold)
        elif step == "crc-max":
            lam = max(float(crc_threshold(s, c, ALPHA, (w & o).astype(float)).threshold), floor)
        elif step == "ltt-guard":  # the drop-in guard: shipped commit_p = max(grid commit_p, LTT lambda)
            lam = max(certified(s, w, o, ALPHA, DELTA)[0], floor)
        else:
            raise ValueError(step)
        k = int((s >= lam).sum()) if math.isfinite(lam) else 0
        return lam, k

    return run


class GuardData:
    """The stored calibration items of one guard, as arrays, with its threshold step and its grid floor."""

    def __init__(self, gid: str) -> None:
        stem, track, step = GUARDS[gid]
        d = load_items(gid)
        self.gid, self.stem, self.track, self.step, self.d = gid, stem, track, step, d
        self.s = np.array([fnum(x) for x in d["score"]])
        self.w = np.array(d["wrong"], bool)
        self.users = np.array(d["g"])
        if d["fallback_kind"] == "loss":
            # The four historical M2-13 exports predate storage of the offer flag.
            if not gid.startswith("S-B2T-"):
                raise ValueError("unknown policy for stored fallback losses")
            check_b2t_fallback(np.array(d["fallback"], float), len(self.s), offer_words=d.get("offer_words", False))
            self.o = np.zeros(len(self.s), bool)
        else:
            self.o = np.array(d["fallback"], bool)
        self.f_loss = (self.w & self.o).astype(float)
        self.comm = np.isfinite(self.s)
        self.right = self.comm & ~self.w
        self.run = step_fn(step)
        self.lam_raw = self.run(self.s, self.w, self.f_loss, self.o, -math.inf)[0]
        # The grid commit_p of the shipped combine-max step (shipped = max(grid commit_p, lambda)). It is known
        # only when it binds (shipped > lambda). Toronto (crc-max) and the drop-in guards (ltt-guard) use it.
        self.floor = -math.inf
        if step in ("crc-max", "ltt-guard"):
            shipped = fnum(d["shipped_threshold"])
            self.floor = shipped if shipped > self.lam_raw else -math.inf
        self.gsum = sum(map(ord, gid))

    def relabel(self, lab: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        w2 = np.where(self.comm, ~lab, self.w)
        f2 = (w2 & self.o).astype(float)
        return w2, f2

    def null_run(self, kind: str, rng: np.random.Generator, floor: float, users: np.ndarray | None = None) -> dict:
        lab = null_labels(kind, self.right, self.comm, self.users if users is None else users, rng)
        w2, f2 = self.relabel(lab)
        lam2, k2 = self.run(self.s, w2, f2, self.o, floor)
        return {"commits": k2, "certified": bool(math.isfinite(lam2) and k2 >= 1), "threshold": lam2,
                "wrong": int(((self.s >= lam2) & w2).sum()) if math.isfinite(lam2) else 0}

    def rng(self, seed: int, code: int) -> np.random.Generator:
        return np.random.default_rng([RNG_TAG, seed, code, self.gsum])


def null_block(G: GuardData, floor: float) -> dict:
    """NX / NW / NP x 20 seeds with the plan rules R1, R1-ref, R2, for one threshold step (floor)."""
    runs = {kind: [{"seed": seed, **G.null_run(kind, G.rng(seed, NULL_CODE[kind]), floor)} for seed in SEEDS]
            for kind in NULLS}
    cert = {k: sum(r["certified"] for r in v) for k, v in runs.items()}
    cnt = {k: [float(r["commits"]) for r in v] for k, v in runs.items()}
    p_nw, p_nx = mwu_greater(cnt["NW"], cnt["NP"]), mwu_greater(cnt["NX"], cnt["NP"])
    r1, r1ref, r2 = cert["NX"] <= R1_MAX, cert["NP"] > R1_MAX, (p_nw >= R2_P and p_nx >= R2_P)
    thr = {k: sorted({jnum(r["threshold"]) for r in v}, key=fnum) for k, v in runs.items()}
    return {"certified_of_20": cert,
            "commits_median": {k: float(np.median(v)) for k, v in cnt.items()},
            "commits_range": {k: [min(v), max(v)] for k, v in cnt.items()},
            "thresholds_seen": thr,
            "mwu_p_NW_gt_NP": p_nw, "mwu_p_NX_gt_NP": p_nx,
            "R1": r1, "R1_ref_applies": r1ref, "R2": r2, "null_pass": bool((r1 or r1ref) and r2)}


def stage_nulls() -> dict:
    res: dict = {"task": "stored calibration-item scores + label nulls of the pooled cards (CPU)",
                 "plan": "experiments/2026-11-25-pooled-guard-check/plan.md (rules R1, R1-ref, R2; nulls NX, NW, NP)",
                 "preregistered": False,
                 "preregistration_note": (
                     "post-hoc extension: the plan (section Recalibration) gives T-CAL, T-XS, S-T15, S-T12 and S-B2T "
                     "no null. These nulls apply the plan rules at the score level only: no recipe refit, no "
                     "policy-grid refit, and the B2T '25 fallback loss stays as stored"),
                 "date": time.strftime("%Y-%m-%d %H:%M"), "alpha": ALPHA, "delta": DELTA, "seeds": len(SEEDS),
                 "step_note": ("nulls = the shipped step: max(grid commit_p, lambda) for crc-max and ltt-guard when "
                               "the grid value binds on the real labels; nulls_lambda_only = lambda without that "
                               "floor (only where the floor binds; the first version of this run used it for the "
                               "ltt-guard cards)"),
                 "note": "aggregates only: no per-item value, no text, no id", "guards": {}}
    for gid, (stem, track, step) in GUARDS.items():
        if not items_path(gid).exists():
            res["guards"][gid] = {"card": stem, "status": "no stored items"}
            continue
        G = GuardData(gid)
        lam0, k0 = G.run(G.s, G.w, G.f_loss, G.o, G.floor)
        n_groups = len(set(G.users.tolist()))
        rec = {
            "card": stem, "track": track, "null_step": step, "group_unit": G.d["group_unit"],
            "n_cal_items": int(G.s.size), "n_committable": int(G.comm.sum()), "n_groups": n_groups,
            "n_groups_committable": len(set(G.users[G.comm].tolist())), "n_right_committable": int(G.right.sum()),
            "grid_floor": jnum(G.floor), "lambda_real": jnum(G.lam_raw),
            "real": {"threshold": jnum(lam0), "commits": k0,
                     "wrong": int(((G.s >= lam0) & G.w).sum()) if math.isfinite(lam0) else 0},
            "reproduction": G.d["reproduction"],
            "nulls": null_block(G, G.floor),
        }
        if math.isfinite(G.floor):
            lr, kr = G.run(G.s, G.w, G.f_loss, G.o, -math.inf)
            rec["real_lambda_only"] = {"threshold": jnum(lr), "commits": kr, "wrong": int(((G.s >= lr) & G.w).sum())}
            rec["nulls_lambda_only"] = null_block(G, -math.inf)
        res["guards"][gid] = rec
        n = rec["nulls"]
        log(f"nulls {gid}: real {k0} commits; certified NX {n['certified_of_20']['NX']} NW {n['certified_of_20']['NW']} "
            f"NP {n['certified_of_20']['NP']} of 20; p NW>NP {n['mwu_p_NW_gt_NP']:.3g} NX>NP {n['mwu_p_NX_gt_NP']:.3g}; "
            f"null_pass {n['null_pass']}" + (f"; lambda only: null_pass {rec['nulls_lambda_only']['null_pass']}"
                                             if "nulls_lambda_only" in rec else ""))
    OUT.mkdir(exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    return res


# --- shuffled-group control (post-hoc, 2026-12-01) ----------------------------------------------------------
#
# R2 compares NW (labels permuted inside each group) with NP (labels permuted over all items). Two things other
# than group identity make NW > NP:
#   1. Group size. NW keeps on average one label per group in place (a random permutation of m items has one fixed
#      point on average). With many small groups NW keeps a large part of the real labels.
#   2. Conditioning. NW on ONE grouping keeps the number of right labels of each group; its commit counts scatter
#      around a value of that grouping, not around the NP value. Twenty NW runs against twenty NP runs then often
#      differ, for any grouping.
# The control asks the right question: is the real grouping special among random groupings of the same sizes?
# Statistic: the mean NW commits of the 20 NW seeds of the null stage. Reference: the same mean on CTL_GROUPINGS
# random groupings (the group labels of the committable items permuted; 20 NW runs each). p_identity = the rank
# p-value of the real mean. The same runs also give the R2 false-alarm rate (share of random groupings that fail R2
# against the 20 NP runs) and a size test (one NW run per random grouping vs CTL_NP NP runs).

CTL_TAG = 20261201
CTL_GROUPINGS = 500  # random groupings of the same sizes, 20 NW runs each
CTL_NP = 500  # NP runs for the size test (one NW run per random grouping against these)
CTL_P = 0.01  # group-identity effect if p_identity < 0.01; group-size effect if the size test p < 0.01
CTL_R2_MAX = 0.05  # R2 is informative only if at most 5 % of random groupings fail it


def shuffled_groups(users: np.ndarray, comm: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Random groups of the same sizes: the group labels of the committable items, permuted."""
    g = users.copy()
    idx = np.nonzero(comm)[0]
    g[idx] = users[idx][rng.permutation(idx.size)]
    return g


def nw_fixed_share(users: np.ndarray, comm: np.ndarray) -> float:
    """Expected share of committable labels that NW leaves on their own item: (groups) / (committable items)."""
    u = users[comm]
    return float(len(set(u.tolist())) / u.size) if u.size else math.nan


def ltt_label_blind_cap(n: int, alpha: float = ALPHA, delta: float = DELTA) -> int:
    """The largest number of losses (wrong commits + fallback losses) on n items that the exact binomial LTT test
    still accepts at alpha, delta, whatever the labels are."""
    from scipy.stats import binom

    k = -1
    while binom.cdf(k + 1, n, alpha) <= delta:
        k += 1
    return k


def within_group_support(users: np.ndarray, comm: np.ndarray, right: np.ndarray) -> dict:
    """Count groups with enough distinct NW labelings for a one-sided exact p <= .05."""
    # Keep the groups intact. This screen does not filter the pooled rank test.
    minimum = 20
    empty = insufficient = eligible = 0
    for group in np.unique(users):
        mask = comm & (users == group)
        n = int(mask.sum())
        k = int(right[mask].sum())
        if not n:
            empty += 1
        elif math.comb(n, k) < minimum:
            insufficient += 1
        else:
            eligible += 1
    return {"minimum_labelings": minimum, "no_committable": empty,
            "below_minimum": insufficient, "meets_minimum": eligible,
            "scope": "pooled only; no individual p-values or verdicts"}


def group_control(G: GuardData, floor: float) -> dict:
    code = NULL_CODE["NW"]
    nw_real = [G.null_run("NW", G.rng(seed, code), floor)["commits"] for seed in SEEDS]
    np20 = [float(G.null_run("NP", G.rng(seed, NULL_CODE["NP"]), floor)["commits"]) for seed in SEEDS]
    np_many = [float(G.null_run("NP", np.random.default_rng([CTL_TAG, 50_000 + j, NULL_CODE["NP"], G.gsum]),
                                floor)["commits"]) for j in range(1, CTL_NP + 1)]
    means, singles, r2_fail = [], [], 0
    for j in range(1, CTL_GROUPINGS + 1):
        rng = np.random.default_rng([CTL_TAG, j, code, G.gsum])
        ug = shuffled_groups(G.users, G.comm, rng)
        a = [float(G.null_run("NW", rng, floor, ug)["commits"]) for _ in SEEDS]
        means.append(float(np.mean(a)))
        singles.append(a[0])
        r2_fail += mwu_greater(a, np20) < R2_P
    m_real = float(np.mean(nw_real))
    p_id = float((1 + sum(m >= m_real for m in means)) / (CTL_GROUPINGS + 1))
    p_size = mwu_greater(singles, np_many)
    rate = r2_fail / CTL_GROUPINGS
    sizes = np.unique(G.users[G.comm], return_counts=True)[1] if G.comm.any() else np.array([0])
    return {"groupings": CTL_GROUPINGS, "runs_per_grouping": len(SEEDS), "np_runs_size_test": CTL_NP,
            "committable_per_group": {"min": int(sizes.min()), "median": float(np.median(sizes)),
                                      "max": int(sizes.max()), "groups_of_1": int(np.sum(sizes == 1)),
                                      "groups_of_2": int(np.sum(sizes == 2))},
            "within_group_support": within_group_support(G.users, G.comm, G.right),
            "nw_fixed_share": nw_fixed_share(G.users, G.comm),
            "nw_real_mean": m_real, "nw_random_groups_mean": float(np.mean(means)),
            "nw_random_groups_mean_p5_p95": [float(np.percentile(means, 5)), float(np.percentile(means, 95))],
            "np_mean": float(np.mean(np_many)),
            "mean_difference": float(m_real - np.mean(means)),
            "p_identity": p_id, "group_identity_effect": bool(p_id < CTL_P),
            "p_size": p_size, "group_size_effect": bool(p_size < CTL_P),
            "r2_false_alarm_rate": rate, "r2_informative": bool(rate <= CTL_R2_MAX)}


def stage_groupctl() -> dict:
    sp = OUT / "summary.json"
    res = json.loads(sp.read_text(encoding="utf-8"))
    for gid in GUARDS:
        if not items_path(gid).exists():
            continue
        t0 = time.time()
        G = GuardData(gid)
        rec = res["guards"][gid]
        # The control runs on the step where R2 was judged first (lambda only) and, where a grid floor binds, on
        # the shipped step too.
        ctl = {"lambda_only": group_control(G, -math.inf)}
        if math.isfinite(G.floor):
            ctl["shipped"] = group_control(G, G.floor)
        c = ctl["lambda_only"]
        r2_lam = rec.get("nulls_lambda_only", rec["nulls"])["R2"]
        r2_ship = rec["nulls"]["R2"]
        eff_ship = "shipped" in ctl and ctl["shipped"]["group_identity_effect"]
        r2_note = ("" if c["r2_informative"] else
                   f"; R2 not informative here ({c['r2_false_alarm_rate']:.0%} of random groupings of the same "
                   "sizes fail R2)")
        if not c["group_identity_effect"] and not eff_ship:
            outcome = ("no group-identity finding" + ("" if r2_lam else ": random groups of the same sizes give the same NW, "
                                                                        "so the R2 failure is not group identity") + r2_note)
        elif c["group_identity_effect"] and "shipped" in ctl and not eff_ship:
            outcome = (f"no group-identity finding at the shipped threshold: a small group effect "
                       f"({c['mean_difference']:+.2f} commits, mean NW on the real vs random groups) exists only "
                       f"below the grid commit_p" + r2_note)
        else:
            outcome = "group-identity finding (the control confirms R2)" + r2_note
        rec["group_control"] = {**ctl, "outcome": outcome, "preregistered": False,
                                "rule": (f"group-identity effect if the mean NW commits on the real groups (20 runs) "
                                         f"is above the same mean on random groups of the same sizes ({CTL_GROUPINGS} "
                                         f"groupings x 20 runs; rank p-value < {CTL_P:g}); group-size effect if one "
                                         f"NW run per random grouping certifies more than NP (one-sided Mann-Whitney "
                                         f"U, {CTL_GROUPINGS} vs {CTL_NP} runs, p < {CTL_P:g}); R2 is informative if "
                                         f"at most {CTL_R2_MAX:.0%} of the random groupings fail R2")}
        if G.step == "ltt-guard":
            n = int(G.s.size)
            rec["label_blind"] = {
                "n_ltt": n, "max_losses_accepted": ltt_label_blind_cap(n),
                "np_thresholds_seen": rec.get("nulls_lambda_only", rec["nulls"])["thresholds_seen"]["NP"],
                "note": ("LTT accepts a threshold whose losses (wrong commits + fallback losses) on the n LTT items "
                         "stay at or below max_losses_accepted, whatever the labels are")}
        log(f"groupctl {gid}: {outcome}; lambda only: NW real {c['nw_real_mean']:.2f} random {c['nw_random_groups_mean']:.2f} "
            f"p_identity {c['p_identity']:.3g}; p_size {c['p_size']:.3g}; R2 false alarms {c['r2_false_alarm_rate']:.2f} ({time.time() - t0:.0f}s)")
    res["group_control_date"] = time.strftime("%Y-%m-%d %H:%M")
    sp.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    return res


# --- E-S / E-SL (emg2qwerty, P11-12 guards) with the same control: full recalibrations ------------------------
#
# The pooled-guard check ran NW and NP with the full shipped recipe (ft.calibrate) on its own src snapshot. This
# stage adds NW on random groups of the same sizes (CTL_E2Q groupings per arm, one recalibration each) with the
# same snapshot and the same E2Q loader, read only. Per-run files go to OWN / "e2q-groupctl".

CTL_E2Q = 20
E2Q_USERS = 8  # emg2qwerty test users of the P11-12 arms, each with committable cal items (pooled-guard check)
E2Q_DIR = OWN / "e2q-groupctl"
PGC = REPO / "experiments" / "2026-11-25-pooled-guard-check" / "run.py"
PGC_RUNS = DER / "pooled-guard-check" / "e2q" / "runs"  # read only


def _pgc():
    m = load_module("pgc_run", PGC)
    # its import sets the GPU variables to "" (that does not hide the GPU here): set them again
    os.environ["HIP_VISIBLE_DEVICES"] = "-1"
    os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
    return m


def stage_e2q_groupctl(worker: int = 0, n_workers: int = 1) -> None:
    import pickle

    P = _pgc()
    E2Q_DIR.mkdir(parents=True, exist_ok=True)
    E = P.E2Q()  # uses the snapshot src (P.SNAP); loads the base labels read only
    jobs = [(a, j) for j in range(1, CTL_E2Q + 1) for a in ("S", "SL")][worker::n_workers]
    for a, j in jobs:
        f = E2Q_DIR / f"{a}-NWr-{j:02d}.json"
        if f.exists():
            continue
        bp = P.OWN / "e2q" / f"base-{a}.pkl"
        with open(bp, "rb") as fh:
            b = pickle.load(fh)
        t0 = time.time()
        rng = np.random.default_rng([CTL_TAG, j, NULL_CODE["NW"], P.ARM_CODE[a]])
        ug = shuffled_groups(E.users, b["comm"], rng)
        labels = P.null_labels("NW", b["right"], b["comm"], ug, rng)
        texts = P.build_texts(E.truths, b["top1"], b["comm"], b["right"], labels, E.users, rng)
        chk = np.array([c and P.same(t, tr) for c, t, tr in zip(b["comm"], b["top1"], texts)])
        assert np.array_equal(chk, labels & b["comm"]), "texts do not give the null labels"
        import fidetype.trust as ft

        rec: dict = {"arm": a, "null": "NW-random-groups", "grouping": j}
        try:
            g = E.calibrate(a, texts, labels)
        except ft.NullControlError as e:
            rec.update(status="refused", reason=str(e)[:300], certified=False, ltt_commits=0)
        else:
            sh = g.sheet
            thr = float(sh.commit_threshold)
            rec.update(status="guard", commit_threshold=thr if math.isfinite(thr) else None,
                       ltt_commits=int(sh.ltt_commits), ltt_wrong=int(sh.ltt_wrong_commits), n_ltt=int(sh.n_ltt),
                       certified=bool(math.isfinite(thr) and sh.ltt_commits >= 1))
        rec["seconds"] = round(time.time() - t0, 1)
        save_record(f, rec)
        log(f"e2q-groupctl w{worker} {a} grouping {j}: {rec['status']} commits {rec['ltt_commits']} ({rec['seconds']} s)")


def stage_e2q_summary() -> dict:
    import pickle

    sp = OUT / "summary.json"
    res = json.loads(sp.read_text(encoding="utf-8"))
    out: dict = {}
    for a, gid in (("S", "E-S"), ("SL", "E-SL")):
        def runs(kind: str, a: str = a) -> list[float]:
            return [float(json.loads(p.read_text(encoding="utf-8")).get("ltt_commits") or 0)
                    for p in sorted(PGC_RUNS.glob(f"{a}-{kind}-*.json"))]

        nw, npp = runs("NW"), runs("NP")
        shuf = [float(json.loads(p.read_text(encoding="utf-8")).get("ltt_commits") or 0)
                for p in sorted(E2Q_DIR.glob(f"{a}-NWr-*.json"))]
        with open(DER / "pooled-guard-check" / "e2q" / f"base-{a}.pkl", "rb") as fh:
            b = pickle.load(fh)
        rec = {"source": "pooled-guard check runs (NW, NP: 20 each, full recipe) + this stage (NW on random groups)",
               "n_nw": len(nw), "n_np": len(npp), "n_nw_random_groups": len(shuf),
               "cal_committable": int(np.sum(b["comm"])),
               "nw_mean": float(np.mean(nw)), "np_mean": float(np.mean(npp)),
               "nw_random_groups_mean": float(np.mean(shuf)) if shuf else None,
               "nw_fixed_share": E2Q_USERS / max(1, int(np.sum(b["comm"]))),
               "p_nw_gt_np": mwu_greater(nw, npp),
               "p_size": mwu_greater(shuf, npp) if shuf else None,
               "p_nw_gt_random_groups_descriptive": mwu_greater(nw, shuf) if shuf else None,
               "note": ("p_size: one NW run per random grouping vs the NP runs (independent runs; a valid test of a "
                        "group-size effect). p_nw_gt_random_groups_descriptive: the 20 real-group NW runs share one "
                        "grouping, so this Mann-Whitney p is descriptive only (a full rank test needs 20 runs per "
                        "random grouping, about 20 h of CPU per arm)")}
        if shuf:
            rec["group_size_effect"] = bool(rec["p_size"] < CTL_P)
        out[gid] = rec
        log(f"e2q-summary {gid}: NW {rec['nw_mean']:.1f} NP {rec['np_mean']:.1f} random groups "
            f"{rec['nw_random_groups_mean']} p_size {rec['p_size']}")
    res["e2q_group_control"] = {"preregistered": False, "groupings_per_arm": CTL_E2Q, "arms": out,
                                "rule": (f"group-size effect if NW on random groups of the same sizes (one full "
                                         f"recalibration per grouping) certifies more than NP (p_size < {CTL_P:g}); "
                                         "if not, R2 (NW vs NP) is not confounded by group size for this arm")}
    sp.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    return res


STAGES = {"b2t": stage_b2t, "toronto": stage_toronto, "t15": stage_t15, "t12": stage_t12, "nulls": stage_nulls,
          "groupctl": stage_groupctl, "e2q-groupctl": stage_e2q_groupctl, "e2q-summary": stage_e2q_summary}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("stages", nargs="+", choices=list(STAGES))
    ap.add_argument("--worker", type=int, default=0, help="e2q-groupctl: this worker's index")
    ap.add_argument("--workers", type=int, default=1, help="e2q-groupctl: number of workers")
    a = ap.parse_args()
    OWN.mkdir(parents=True, exist_ok=True)
    for st in a.stages:
        t0 = time.time()
        log(f"stage {st} start")
        try:
            if st == "e2q-groupctl":
                stage_e2q_groupctl(a.worker, a.workers)
            else:
                STAGES[st]()
        except Exception as e:  # record and go on: one card that cannot be rebuilt must not stop the others
            log(f"stage {st} FAILED: {type(e).__name__}: {e}")
            import traceback

            traceback.print_exc()
        log(f"stage {st} end ({time.time() - t0:.0f}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
