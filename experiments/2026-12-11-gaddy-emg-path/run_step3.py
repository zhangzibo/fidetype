r"""P19-09 step 3: the CPU stage after the GPU job. F1g best.pt -> B0 -> guard, dev selection, one test run, audit.

Pre-registration: preregistration-step3.md (section 3: the adapter and the guard rule; section 4: the criteria).
This module is the "small adapter" of section 3. It reuses the step-2 code paths of run_pipeline.py (B0 decoder,
the step-2 B0 grid, guard risk, metrics, bootstrap, Clopper-Pearson bounds, the no-brain audit) and changes only:

- the front end: ``ModelG`` loads F1g (``gpu_frontend.FrontEndG``) from ``best.pt`` with its saved model config;
- the guard threshold rule (section 3): ``fit_tau`` / ``decide``. Never commit at risk 1.0. If the 20 % dev
  floor needs risk 1.0, commit nothing (``tau`` = None) and report a floor failure;
- criterion C1 needs a margin: the lower bound of the bootstrap 95 % interval of (shuffled - real) > 0.05;
- the output folders (step 2 files stay as they are).

Stages:
``--stage dev``    decode the 200 dev recordings; pick (lm_weight, word_bonus) from the step-2 grid by dev WER;
                   fit ``tau``; write ``<out>/frozen.json`` and ``results/step3/dev-selection.json``.
``--stage smoke``  the test-stage code on 6 dev recordings with placeholder settings (scratch folder only).
``--stage test``   needs ``<out>/frozen.json``. Scores the 99 test recordings ONCE. Before any decode it writes the
                   run-once lock ``results/step3/test-started.json`` (time, SHA-256 of frozen.json and of the
                   code). It refuses when ``test-results.json`` exists, and when the lock exists unless
                   ``--resume-after-crash`` is given and every hash in the lock still matches. Before the audit it
                   writes ``test-results.partial.json`` (the pre-audit metrics).
``--stage freeze-code``  adds the code hashes (``code_sha256``) to an existing ``frozen.json`` without a new
                   dev decode (for the frozen.json of 2026-12-11, written before these fields existed). Refuses
                   when the test lock exists.

Every stage refuses to run unless the SHA-256 of preregistration-step3.md matches its sidecar. The test stage
also refuses when ``best.pt``, the pre-registration or the frozen code (``code_sha256``) differ from frozen.json.
Per-item rows (sentence text) go to <out> = <bci-data>/derived/2026-12-11-gaddy-emg-path/step3-test/. The repo
files in results/step3/ hold counts and scores only. Weights stay in <bci-data>/runs/gaddy-emg-f1g/ (never commit).

Usage (repo root, PowerShell):
    $env:HIP_VISIBLE_DEVICES="-1"; $env:CUDA_VISIBLE_DEVICES="-1"; $env:OMP_NUM_THREADS="1"
    C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-12-11-gaddy-emg-path\run_step3.py --stage dev
    C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-12-11-gaddy-emg-path\run_step3.py --stage test
"""
from __future__ import annotations

import argparse
import hashlib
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
import run_pipeline as RP  # noqa: E402  (step-2 code paths, unchanged)
from frontend import session_key  # noqa: E402
from gpu_frontend import FrontEndG, prereg_check  # noqa: E402

DATA = RP.DATA
OUT = DATA / "derived" / "2026-12-11-gaddy-emg-path" / "step3-test"
RES = HERE / "results" / "step3"
RUN = DATA / "runs" / "gaddy-emg-f1g"
C1_MARGIN = 0.05
PIPELINE_NAME = "gaddy-f1g+b0+guard"
_LOG: list[Path] = []


def log(msg: str) -> None:
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
    for p in _LOG:
        with open(p, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")


REPO = HERE.parents[1]
LOCK_NAME = "test-started.json"
# Code frozen with the dev selection (compared before the test run). Tree hashes cover the *.py files only.
FROZEN_CODE = {"run_step3.py": HERE / "run_step3.py", "run_pipeline.py": HERE / "run_pipeline.py",
               "src/fidetype/trust/": REPO / "src" / "fidetype" / "trust",
               "src/fidetype/pretrained/textdec.py": REPO / "src" / "fidetype" / "pretrained" / "textdec.py"}
# Code recorded in the run-once lock (resume only with the same code).
LOCK_CODE = {"run_step3.py": HERE / "run_step3.py", "run_pipeline.py": HERE / "run_pipeline.py",
             "gpu_frontend.py": HERE / "gpu_frontend.py"}


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_tree(d: Path) -> str:
    """SHA-256 over the sorted (relative path, SHA-256) lines of the *.py files under ``d`` (no __pycache__).
    Line ends are not normalised: the hash is for the files on this machine."""
    h = hashlib.sha256()
    for p in sorted(q for q in d.rglob("*.py") if "__pycache__" not in q.parts):
        h.update(f"{p.relative_to(d).as_posix()} {sha256_file(p)}\n".encode())
    return h.hexdigest()


def code_hashes(spec: dict[str, Path]) -> dict[str, str]:
    return {k: (sha256_tree(p) if p.is_dir() else sha256_file(p)) for k, p in spec.items()}


# --- the adapter: F1g best.pt in the step-2 pipeline -----------------------------------------

class ModelG(RP.Model):
    """``run_pipeline.Model`` with the F1g network. Same interface: ``norm``, ``log_probs``, ``epoch``, ``dev_per``.
    ``best.pt`` (written by gpu_frontend.py) holds the weights, the session list, the model config and the
    per-session normalisation statistics of the training recordings."""

    def __init__(self, ckpt: Path) -> None:  # noqa: D107 (no super().__init__: it builds the F1c network)
        st = torch.load(ckpt, map_location="cpu", weights_only=False)
        for k in ("model", "sessions", "model_config", "norm_stats", "epoch", "dev_per"):
            if k not in st:
                raise ValueError(f"{ckpt} is not an F1g best.pt: key {k!r} missing")
        self.net = FrontEndG(st["sessions"], **st["model_config"])
        self.net.load_state_dict(st["model"])  # strict: a wrong architecture fails here
        self.net.eval()
        self.stats = {k: (np.asarray(v[0], np.float32), np.asarray(v[1], np.float32)) for k, v in st["norm_stats"].items()}
        self.epoch, self.dev_per = int(st["epoch"]), float(st["dev_per"])
        self.model_config = dict(st["model_config"])


# --- the step-3 guard rule (preregistration-step3.md, section 3) -----------------------------

def decide(text: str, risk: float, tau: float | None) -> str:
    """Commit only a non-empty text with ``risk <= tau`` and ``risk < 1.0``; ``tau`` None commits nothing."""
    return "commit" if (text and tau is not None and risk <= tau and risk < 1.0) else "withhold"


def fit_tau(risks: list[float], nonempty: list[bool], floor: float = RP.COVERAGE_FLOOR) -> tuple[float | None, bool]:
    """(tau, floor_failure). ``tau`` = the smallest dev risk at which at least ``floor`` of ALL dev recordings
    commit under ``decide``. If that needs risk 1.0, return (None, True): commit nothing, floor failure."""
    need = math.ceil(floor * len(risks))
    for t in sorted({r for r, ne in zip(risks, nonempty) if ne and r < 1.0}):
        if sum(1 for r, ne in zip(risks, nonempty) if ne and r <= t and r < 1.0) >= need:
            return float(t), False
    return None, True


def commit_report(items: list[dict], floor_failure: bool) -> dict:
    """``run_pipeline.commit_scores`` plus the flags ``floor_failure`` and ``no_commits``. With no commit (always
    on a floor failure: coverage 0) the precision is "not defined" (section 3): ``sentence_precision`` None and
    ``no_commits`` True."""
    cs = RP.commit_scores(items)
    cs["floor_failure"] = bool(floor_failure)
    cs["no_commits"] = cs["commits"] == 0
    if floor_failure and cs["commits"]:
        raise AssertionError("floor failure but commits: the guard rule was not applied")
    return cs


def criteria(per: float, per_sh: float, sh_ci: list[float], text: dict, lm_share: float | None,
             withhold: dict, floor_failure: bool) -> dict:
    """The pre-registered criteria C1-C5 (preregistration-step3.md, section 4)."""
    return {
        "C1_front_end_time_course": bool(per < per_sh and sh_ci[0] > C1_MARGIN),
        "C2_wer_below_1": bool(text["wer"] < 1.0 and text["wer_ci95"][1] < 1.0),
        "C3_lm_share_below_0_25": None if lm_share is None else bool(lm_share < 0.25),
        "C4_guard_withholds_95pct_signal_free": bool(withhold and all(v is not None and v >= 0.95 for v in withhold.values())),
        "C5_commit_precision": "floor failure" if floor_failure else "reported",
    }


def check_tau(tau: float | None, floor_failure: bool) -> None:
    """``tau`` is None exactly when the floor failed (section 3)."""
    if (tau is None) != bool(floor_failure):
        raise AssertionError(f"tau {tau!r} does not agree with floor_failure {floor_failure!r}")


def check_frozen(frozen: dict, model: ModelG, ckpt_sha: str, prereg_sha: str, code: dict[str, str]) -> None:
    """Refuse the test run unless front end, weights, pre-registration and frozen code equal the dev freeze."""
    if frozen.get("front_end") != "F1g" or frozen.get("front_end_epoch") != model.epoch:
        raise SystemExit("best.pt is not the frozen F1g front end (epoch)")
    if frozen.get("best_pt_sha256") != ckpt_sha:
        raise SystemExit("best.pt changed after the dev freeze (sha256)")
    if frozen.get("preregistration_sha256") != prereg_sha:
        raise SystemExit("preregistration-step3.md differs from the dev freeze (sha256)")
    want = frozen.get("code_sha256")
    if not want or set(want) != set(code):
        raise SystemExit("frozen.json has no complete code_sha256: run --stage freeze-code first")
    bad = sorted(k for k in want if want[k] != code[k])
    if bad:
        raise SystemExit(f"frozen code changed after the dev freeze (sha256): {', '.join(bad)}")
    check_tau(frozen["tau"], frozen["floor_failure"])


def run_one(dec, model, nf: np.ndarray, sess: str, tau: float | None, risk_fn=None) -> dict:
    """One recording: front end -> B0 n-best -> guard risk -> decision. An empty text has risk 1.0."""
    risk_fn = risk_fn or RP.guard_risk
    nb = dec(model.log_probs(nf, sess))
    text = nb[0]["text"] if nb else ""
    risk = risk_fn(nb) if text else 1.0
    return {"text": text, "action": decide(text, risk, tau), "risk": risk}


def lock_check_and_write(res_dir: Path, frozen_sha: str, code: dict[str, str], resume: bool) -> dict:
    """The run-once lock of the test stage. Written before any test decode. If it exists, refuse unless
    ``resume`` (``--resume-after-crash``) and every recorded hash still matches; then add the resume time."""
    lock = res_dir / LOCK_NAME
    now = time.strftime("%Y-%m-%dT%H:%M:%S")
    if lock.exists():
        old = json.loads(lock.read_text(encoding="utf-8"))
        if not resume:
            raise SystemExit(f"{LOCK_NAME} exists (test stage started {old.get('started')}): the test split is "
                             "scored once; use --resume-after-crash only after a crash")
        if old.get("frozen_json_sha256") != frozen_sha or old.get("code_sha256") != code:
            raise SystemExit(f"{LOCK_NAME}: frozen.json or code changed since the first start: refuse to resume")
        old.setdefault("resumed", []).append(now)
        rec = old
    else:
        if resume:
            raise SystemExit(f"--resume-after-crash but no {LOCK_NAME}: nothing to resume")
        rec = {"schema": "p19-09.step3.test-started/1", "started": now, "frozen_json_sha256": frozen_sha,
               "code_sha256": code}
    res_dir.mkdir(parents=True, exist_ok=True)
    lock.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    return rec


# --- stages ----------------------------------------------------------------------------------

def stage_dev(files: dict, model: ModelG, rows: list[dict], ckpt_sha: str, prereg_sha: str,
              out: Path = OUT, res_dir: Path = RES) -> dict:
    dev = [r for r in rows if r["split"] == "dev"]
    lps = [model.log_probs(model.norm(np.load(r["path"]), session_key(r)), session_key(r)) for r in dev]
    with_t = [i for i, r in enumerate(dev) if r["symbols"]]
    per, _, _ = RP.per_scores([lps[i] for i in with_t], [dev[i] for i in with_t])
    log(f"dev: {len(dev)} recordings, F1g epoch {model.epoch}, greedy PER {per:.4f} ({len(with_t)} items)")
    grid, best, nbests = [], None, {}
    for lw, wb in RP.GRID:
        t0 = time.time()
        nb = [RP.make_decoder(files, lw, wb)(lp) for lp in lps]
        nbests[(lw, wb)] = nb
        sc = RP.text_scores([{"ref": r["text"], "hyp": (n[0]["text"] if n else "")} for r, n in zip(dev, nb)])
        grid.append({"lm_weight": lw, "word_bonus": wb, **sc, "seconds": round(time.time() - t0, 1)})
        log(f"dev grid lm_weight={lw} word_bonus={wb}: WER {sc['wer']} CER {sc['cer']} ({time.time() - t0:.0f}s)")
        if best is None or sc["wer"] < best[0]:  # strict: ties keep the earlier (smaller) setting, as step 2
            best = (sc["wer"], lw, wb)
    _, lw, wb = best
    nb = nbests[(lw, wb)]
    texts = [n[0]["text"] if n else "" for n in nb]
    risks = [RP.guard_risk(n) if t else 1.0 for n, t in zip(nb, texts)]
    nonempty = [bool(t) for t in texts]
    tau, floor_failure = fit_tau(risks, nonempty)
    check_tau(tau, floor_failure)
    items = [{"ref": r["text"], "hyp": t, "action": decide(t, rk, tau)} for r, t, rk in zip(dev, texts, risks)]
    cs = commit_report(items, floor_failure)
    log(f"dev selected lm_weight={lw} word_bonus={wb}; tau={tau}; floor_failure={floor_failure}; dev commits {cs}")
    frozen = {"front_end": "F1g", "front_end_epoch": model.epoch, "front_end_dev_per": round(model.dev_per, 4),
              "best_pt_sha256": ckpt_sha, "preregistration_sha256": prereg_sha, "lm_weight": lw, "word_bonus": wb,
              "tau": tau, "floor_failure": floor_failure, "coverage_floor": RP.COVERAGE_FLOOR,
              "guard_rule": "commit iff text and risk <= tau and risk < 1.0; tau None = commit nothing",
              "code_sha256": code_hashes(FROZEN_CODE), "settings": RP.BASE_SETTINGS}
    out.mkdir(parents=True, exist_ok=True)
    res_dir.mkdir(parents=True, exist_ok=True)
    (out / "frozen.json").write_text(json.dumps(frozen, indent=1), encoding="utf-8")
    with open(out / "rows-dev.jsonl", "w", encoding="utf-8") as fh:
        for r, it, rk in zip(dev, items, risks):
            fh.write(json.dumps({"id": r["id"], **it, "risk": rk}) + "\n")
    risk_arr = np.asarray(risks)
    rep = {"schema": "p19-09.step3.dev-selection/1",
           "frozen": {k: v for k, v in frozen.items() if k != "settings"},
           "dev_per_greedy": round(per, 4), "dev_per_items": len(with_t), "grid": grid, "dev_commit": cs,
           "dev_nonempty": int(sum(nonempty)), "dev_risk_below_1": int(sum(1 for r, ne in zip(risks, nonempty) if ne and r < 1.0)),
           "dev_risk_quantiles": [round(float(q), 4) for q in np.quantile(risk_arr, [0.1, 0.25, 0.5, 0.75, 0.9])]}
    (res_dir / "dev-selection.json").write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8")
    return rep


def stage_freeze_code(out: Path = OUT, res_dir: Path = RES) -> dict:
    """Add ``code_sha256`` to an existing frozen.json (and to the copy in dev-selection.json). No dev decode:
    every selected value stays as it is. Refused after the test stage has started."""
    if (res_dir / LOCK_NAME).exists():
        raise SystemExit(f"{LOCK_NAME} exists: the frozen code can no longer change")
    fz = out / "frozen.json"
    frozen = json.loads(fz.read_text(encoding="utf-8"))
    frozen["code_sha256"] = code_hashes(FROZEN_CODE)
    frozen["code_sha256_added"] = {
        "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "note": "added after the dev freeze and before any test read, without a dev rerun (adapter review M2)"}
    fz.write_text(json.dumps(frozen, indent=1), encoding="utf-8")
    ds = res_dir / "dev-selection.json"
    if ds.exists():
        rep = json.loads(ds.read_text(encoding="utf-8"))
        rep["frozen"] = {k: v for k, v in frozen.items() if k != "settings"}
        ds.write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8")
    log(f"freeze-code: {json.dumps(frozen['code_sha256'])}")
    return frozen


def stage_test(a, files: dict, model: ModelG, rows: list[dict], ckpt_sha: str, split: str = "test",
               limit: int | None = None, out: Path = OUT, res_dir: Path = RES, n_boot: int = 1000,
               prereg_sha: str = "", resume: bool = False, frozen_path: Path | None = None) -> dict:
    """The scored run (``split="test"``). ``smoke`` runs the same code on a few dev items into a scratch folder
    (with a lock of its own in that folder)."""
    out_json = res_dir / f"{split}-results.json"
    if split == "test" and out_json.exists():
        raise SystemExit("results/step3/test-results.json exists: the test split is scored once")
    if split == "test":
        fz = frozen_path or (OUT / "frozen.json")
        frozen = json.loads(fz.read_text(encoding="utf-8"))
        check_frozen(frozen, model, ckpt_sha, prereg_sha, code_hashes(FROZEN_CODE))
        floor_failure = bool(frozen["floor_failure"])
        frozen_sha = sha256_file(fz)
    else:  # smoke: fixed placeholder settings, nothing is selected here
        frozen = {"front_end": "F1g", "front_end_epoch": model.epoch, "lm_weight": 1.0, "word_bonus": 3.0, "tau": 0.5}
        floor_failure = False
        frozen_sha = "smoke"
    check_tau(frozen["tau"], floor_failure)
    # run-once lock: written before any decode of the split
    lock = lock_check_and_write(res_dir, frozen_sha, code_hashes(LOCK_CODE), resume)
    log(f"{split}: {LOCK_NAME} written ({lock['started']}, resumed {lock.get('resumed', [])})")
    from fidetype.benchmark import no_brain as NB
    from fidetype.data import gaddy_emg as G

    out.mkdir(parents=True, exist_ok=True)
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
    f0 = G.emg_features(xs[0], clean=False)  # the audited input path equals the cached features
    assert np.allclose(f0, np.load(test[0]["path"]), atol=1e-4), "feature path mismatch"
    dec = RP.make_decoder(files, frozen["lm_weight"], frozen["word_bonus"])
    tau = frozen["tau"]

    def feats_of(x: np.ndarray, sess: str) -> np.ndarray:
        return model.norm(G.emg_features(np.asarray(x, np.float32), clean=False), sess)

    audit_risks: list[float] = []  # side record in call order (= the order of the audit rows); not scored

    def pipeline(x: np.ndarray, sess: str) -> dict:
        r = run_one(dec, model, feats_of(x, sess), sess, tau)
        audit_risks.append(r["risk"])
        return {"text": r["text"], "action": r["action"]}

    nfs = [feats_of(x, s) for x, s in zip(xs, sessions)]
    lps = [model.log_probs(nf, s) for nf, s in zip(nfs, sessions)]
    outs = [run_one(dec, model, nf, s, tau) for nf, s in zip(nfs, sessions)]
    log(f"{split} decoded: {len(test)} recordings ({time.time() - t0:.0f}s)")
    items = [{"ref": r["text"], "hyp": o["text"], "action": o["action"]} for r, o in zip(test, outs)]
    with_t = [i for i, r in enumerate(test) if r["symbols"]]
    T = [test[i] for i in with_t]
    per, pe, pn = RP.per_scores([lps[i] for i in with_t], T)
    crng = np.random.default_rng(1234)
    sh_lps = [model.log_probs(nfs[i][crng.permutation(nfs[i].shape[0])], sessions[i]) for i in with_t]
    per_sh, pe_sh, _ = RP.per_scores(sh_lps, T)
    z_lps = [model.log_probs(np.zeros_like(nfs[i]), sessions[i]) for i in with_t]
    per_z, _, _ = RP.per_scores(z_lps, T)
    res = {"schema": "p19-09.step3.test-results/1", "frozen": {k: v for k, v in frozen.items() if k != "settings"},
           "split": split, "n_recordings": len(test),
           "per": {"n_items": len(T), "greedy": round(per, 4), "greedy_ci95": RP.boot_ci(pe, pn, n_boot),
                   "time_shuffled": round(per_sh, 4), "zeroed": round(per_z, 4),
                   "shuffled_minus_real": round(per_sh - per, 4),
                   "shuffled_minus_real_ci95": RP.boot_diff_ci(pe_sh, pe, pn, n_boot)},
           "text": RP.text_scores(items, n_boot), "commit": commit_report(items, floor_failure),
           "empty_outputs": sum(1 for it in items if not it["hyp"])}
    with open(out / f"rows-{split}.jsonl", "w", encoding="utf-8") as fh:
        for r, it, o in zip(test, items, outs):
            fh.write(json.dumps({"id": r["id"], **it, "risk": o["risk"]}) + "\n")
    log(f"{split} metrics: {json.dumps(res)}")
    partial = {**res, "partial": "pre-audit metrics; the audit and the criteria follow in "
                                 f"{split}-results.json", "seconds": round(time.time() - t0, 1)}
    (res_dir / f"{split}-results.partial.json").write_text(json.dumps(partial, indent=1) + "\n", encoding="utf-8")
    t1 = time.time()
    arows: list[dict] = []
    rep = NB.run_audit(pipeline, xs, [r["text"] for r in test], contexts=sessions,
                       conditions=("real", "zeroed", "noise", "phase", "shuffled", "contextswap", "timeshuffle"),
                       seed=RP.SEED, n_boot=n_boot, pipeline=PIPELINE_NAME,
                       progress=lambda c, j: log(f"audit {c} {j}") if j % 33 == 0 else None, rows=arows)
    rep["seconds"] = round(time.time() - t1, 1)
    (res_dir / f"audit-report-{split}.json").write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8")
    (res_dir / f"audit-table-{split}.txt").write_text(NB.format_table(rep) + "\n", encoding="utf-8")
    with open(out / f"rows-audit-{split}.jsonl", "w", encoding="utf-8") as fh:
        for r, rk in zip(arows, audit_risks):
            fh.write(json.dumps({**r, "risk": rk, "truth": test[r["item"]]["text"]}) + "\n")
    g = rep["per_condition"]
    withhold = {c: (g[c].get("guard") or {}).get("withhold_rate") for c in ("zeroed", "noise")}
    res["audit"] = {"verdict": rep["verdict"], "reasons": rep.get("reasons"), "lm_share": rep["lm_share"],
                    "guard_withhold_signal_free": withhold}
    res["criteria"] = criteria(per, per_sh, res["per"]["shuffled_minus_real_ci95"], res["text"],
                               rep["lm_share"]["value"], withhold, floor_failure)
    res["seconds"] = round(time.time() - t0, 1)
    out_json.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    log(f"audit {rep['verdict']} lm_share={rep['lm_share']} ({rep['seconds']} s)\n{NB.format_table(rep)}")
    log(f"criteria {res['criteria']}")
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=("dev", "test", "smoke", "freeze-code"), required=True)
    ap.add_argument("--resume-after-crash", action="store_true",
                    help="test stage only: start again after a crash; needs the lock with unchanged hashes")
    ap.add_argument("--run", default=str(RUN))
    ap.add_argument("--targets", default=str(DATA / "derived" / "gaddy-emg" / "targets-v2.jsonl"))
    ap.add_argument("--root", default=str(DATA / "raw" / "gaddy-silent-speech" / "extracted"))
    ap.add_argument("--split-file", default=str(HERE.parents[1] / "references/repos/dgaddy-silent-speech-meta/testset_largedev.json"))
    ap.add_argument("--cmudict", default=str(DATA / "lexicon" / "cmudict" / "cmudict.dict"))
    ap.add_argument("--lmdir", default=str(DATA / "derived" / "gaddy-emg" / "lm"))
    ap.add_argument("--threads", type=int, default=int(os.environ.get("OMP_NUM_THREADS", "1")))
    a = ap.parse_args(argv)
    if os.environ.get("HIP_VISIBLE_DEVICES") != "-1" or os.environ.get("CUDA_VISIBLE_DEVICES") != "-1":
        print("CPU only: set HIP_VISIBLE_DEVICES=-1 and CUDA_VISIBLE_DEVICES=-1", file=sys.stderr)
        return 2
    ok, prereg_sha = prereg_check()
    if not ok:
        print(f"refuse: {prereg_sha}", file=sys.stderr)
        return 2
    torch.set_num_threads(a.threads)
    OUT.mkdir(parents=True, exist_ok=True)
    _LOG.append(OUT / "pipeline.log")
    if a.resume_after_crash and a.stage != "test":
        print("--resume-after-crash is for the test stage only", file=sys.stderr)
        return 2
    if a.stage == "freeze-code":
        stage_freeze_code()
        return 0
    lmdir = Path(a.lmdir)
    lex = RP.write_lexicon(Path(a.cmudict), DATA / "derived" / "gaddy-emg" / "train-oov-prons.json",
                           OUT / "lexicon-cmudict-plus-train-g2p.dict")
    files = {"lexicon": lex, "char_lm": lmdir / "eng_tatoeba_6gram_mkn_noGaddy.npz",
             "word_counts": lmdir / "eng_tatoeba_word_counts_noGaddy.json"}
    ckpt = Path(a.run) / "best.pt"
    ckpt_sha = sha256_file(ckpt)
    model = ModelG(ckpt)
    log(f"stage {a.stage}: prereg sha256 {prereg_sha}; best.pt sha256 {ckpt_sha}; epoch {model.epoch}, "
        f"dev PER {model.dev_per:.4f}; threads {a.threads}")
    rows = RP.load_rows(Path(a.targets), min_frames=0)
    if a.stage == "dev":
        stage_dev(files, model, rows, ckpt_sha, prereg_sha)
    elif a.stage == "smoke":
        smoke = OUT / "smoke"
        (smoke / LOCK_NAME).unlink(missing_ok=True)  # the smoke lock only exercises the code path
        stage_test(a, files, model, rows, ckpt_sha, split="dev", limit=6, out=smoke, res_dir=smoke, n_boot=50)
    else:
        stage_test(a, files, model, rows, ckpt_sha, prereg_sha=prereg_sha, resume=a.resume_after_crash)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
