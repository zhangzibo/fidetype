r"""Build a SYNTHETIC E2 (P15-49) output tree for a dry run of analyze.py. No real data is read.

The file layout and the record schema follow the writers of the frozen runner
``experiments/2026-11-23-e2-self-teaching-t15/e2.py`` (``Run.result``, ``Run.session`` -> ``rec`` / ``save_items``,
``stage_base`` DONE.json, ``Clock.save``, ``save_speed``, ``stage_summary``) and the ``_res`` fixture of its
``test_e2.py``. The texts are made-up word strings.

Default case = the realistic case so far: **0 phase-C commits in every run** (the guard offers only), with accepted
re-calibrations and some accepted decoder updates. ``--commits`` adds a few commits (a non-vacuous variant).

Run: <python> -I make_synthetic.py --out <scratch>\e2-dryrun [--commits] [--missing FBX-U1-s1] [--summary]
"""

from __future__ import annotations

import os

os.environ["HIP_VISIBLE_DEVICES"] = "-1"
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"


import argparse  # noqa: E402
import json  # noqa: E402
import sys  # noqa: E402

sys.dont_write_bytecode = True  # never write a .pyc next to the frozen e2.py
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CFG = json.loads((ROOT / "experiments" / "2026-11-23-e2-self-teaching-t15" / "config.json").read_text(encoding="utf-8"))
WORDS = "the a cat dog house runs walks blue green fast slow water light tree river stone".split()
P_USER = {"U1": (0.3, 0.9), "U2": (0.1, 0.5)}  # p_retype, p_notice (plan.md)


def cp95(k: int, n: int) -> list:
    from scipy.stats import beta
    lo = 0.0 if k == 0 else float(beta.ppf(0.025, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(0.975, k + 1, n - k))
    return [lo, hi]


def session_items(si: int, rng) -> list[dict]:
    n = int(rng.integers(80, 365))
    out = []
    for i in range(n):
        t = " ".join(rng.choice(WORDS, int(rng.integers(3, 9))))
        out.append({"id": f"S{si}|train|{i}", "si": si, "part": "train", "i": i, "n_bins": int(rng.integers(150, 900)),
                    "text": t})
    return out


def wer_noise(text: str, p: float, rng) -> str:
    w = text.split()
    return " ".join(x if rng.random() > p else rng.choice(WORDS) for x in w)


def word_errors(h: str, r: str) -> tuple[int, int]:
    a, b = h.split(), r.split()
    d = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(b) + 1):
            cur = d[j]
            d[j] = min(d[j] + 1, d[j - 1] + 1, prev + (a[i - 1] != b[j - 1]))
            prev = cur
    return d[len(b)], len(b)


def build_run(out: Path, name: str, sessions: dict, commits: bool, seed_all: int) -> dict:
    arm, user, s = name.split("-")
    seed = int(s[1:])
    p_retype, p_notice = P_USER[user]
    gain = {"F": 0.0, "FB": 0.01, "OR": 0.03, "ST": 0.0, "SH": 0.0, "CR": 0.005, "FBX": 0.0}[arm]
    rd = out / "runs" / name
    (rd / "items").mkdir(parents=True, exist_ok=True)
    rows, props_acc = [], []
    k_tot = w_tot = sil_tot = corr_tot = 0
    q_k = q_w = 0
    for si, items in sessions.items():
        rng = np.random.default_rng([seed_all, seed, si, "F FB OR ST SH CR FBX".split().index(arm)])
        p_err = 0.55 - (gain if si >= 33 else 0.0)
        recs, ph = [], {"items": 0, "commits": 0, "wrong": 0, "silent": 0, "corrections": 0, "w_ed": 0, "w_n": 0,
                        "ph_ed": 0, "ph_n": 0, "commit_mode": 0, "aci_binds": 0, "aci_binds_commits": 0,
                        "q_commits": 0, "q_wrong": 0, "q_observed_wrong": 0}
        for j, it in enumerate(items):
            phase = "A" if j < 24 else ("B" if j < 69 else "C")
            # the same user coin per item for every arm (amendment 1), the decoder noise per arm
            urng = np.random.default_rng([seed, int(user[1]), si, j])
            top1 = wer_noise(it["text"], p_err, rng)
            offered = list(dict.fromkeys([top1] + [wer_noise(it["text"], 0.4, rng) for _ in range(4)]))[:5]
            commit = commits and phase == "C" and top1 == it["text"] and rng.random() < 0.3 or (
                commits and phase == "C" and rng.random() < 0.01)
            if commit:
                if top1 == it["text"]:
                    src, lab, tl, ol, sil = "kept", top1, 0.0, 0.0, False
                elif urng.random() < p_notice:
                    src, lab, tl, ol, sil = "correction", it["text"], 1.0, 1.0, False
                else:
                    src, lab, tl, ol, sil = "silent", top1, 1.0, 0.0, True
            else:
                if it["text"] in offered:
                    src, lab = "accept", it["text"]
                elif urng.random() < p_retype:
                    src, lab = "retype", it["text"]
                else:
                    src, lab = "reject", None
                tl, ol, sil = 0.0, None, False
            we, wn = word_errors(top1, it["text"])
            n_ph = 3 * wn
            r = {"id": it["id"], "si": si, "part": it["part"], "i": it["i"], "n_bins": it["n_bins"], "phase": phase,
                 "idx": j, "shown": f"{name}-v", "action": "commit" if commit else "offer", "top1": top1,
                 "offered": offered, "score": float(rng.random()), "risk": float(rng.random()),
                 "guard_action": "commit" if commit else "offer", "truth": it["text"], "source": src, "label": lab,
                 "label_correct": None if lab is None else lab == it["text"], "truth_known": lab is not None,
                 "true_loss": tl, "observed_loss": ol, "silent": sil, "w_ed": we, "w_n": wn,
                 "ph_ed": int(round(n_ph * p_err * 0.6)), "ph_n": n_ph}
            if phase == "C":
                r["reason"], r["threshold"] = "commit" if commit else "below threshold", 0.97
                r["thr"] = {"lam_session": 0.97, "lam_aci": 0.96, "lam_q": 0.97, "commit_q": False, "true_q": 0.0,
                            "obs_q": 0.0}
                ph["items"] += 1
                ph["commits"] += int(commit)
                ph["wrong"] += int(commit and tl == 1.0)
                ph["silent"] += int(sil)
                ph["corrections"] += int(src == "correction")
                ph["w_ed"] += we
                ph["w_n"] += wn
                ph["ph_ed"] += r["ph_ed"]
                ph["ph_n"] += n_ph
                ph["commit_mode"] += 1
            if arm == "CR":
                r["holdout"] = bool(rng.random() < 0.33)
            recs.append(r)
        with open(rd / "items" / f"S{si:02d}.jsonl", "w", encoding="utf-8") as fh:
            for r in recs:
                fh.write(json.dumps(r) + "\n")
        acc = ["decoder"] if (arm != "F" and rng.random() < 0.25) else ["recalibration"]
        props_acc += [{"kind": acc[0], "controls_passed": True, "bound_at_accept": {"holds": True}}]
        n_unk = int(rng.integers(0, 6))
        cu = {"n_items": 45, "n_unknown": n_unk, "champion_right": 0, "champion_wrong": n_unk,
              "lost_better": int(rng.integers(0, n_unk + 1)), "hidden_worse": 0, "unknown_challenger_shown": 0}
        lv = None if arm == "F" else {"same_as_live": acc == ["decoder"], "w_ed": ph["w_ed"], "w_n": ph["w_n"],
                                      "ph_ed": ph["ph_ed"], "ph_n": ph["ph_n"]}
        rows.append({"session": f"S{si:02d}", "si": si, **{kk: ph[kk] for kk in
                     ("items", "commits", "wrong", "silent", "w_ed", "w_n", "ph_ed", "ph_n")},
                     **{kk: ph[kk] for kk in ("commit_mode", "aci_binds", "q_commits", "q_wrong")},
                     "check_unknown": cu, "accepted": acc, "learning_view": lv})
        k_tot += ph["commits"]
        w_tot += ph["wrong"]
        sil_tot += ph["silent"]
        corr_tot += ph["corrections"]
    nc = sum(r["items"] for r in rows)
    n_obs = corr_tot
    aci = {"n_observed": nc if commits else 0, "observed_rate": (n_obs / nc) if commits else 0.0,
           "certificate": 0.0454, "lam_1": 0.97, "lam_t": 0.96, "upper_clip_hits": 0, "holds": True}
    unk = {}
    for r in rows:
        for kk, v in r["check_unknown"].items():
            unk[kk] = unk.get(kk, 0) + v
    gate = {"CR": "card", "FBX": "ipw"}.get(arm, "plan")
    n_dec = sum(p["kind"] == "decoder" for p in props_acc)
    ext = {"rule": gate} if gate == "plan" else {"rule": gate, "n_tested": 30, "n_passed": 0 if gate == "ipw" else n_dec,
                                                 "n_plan_test_would_pass": 5, "n_both_pass": 0}
    q_lower = CFG["amendment_2"]["secondary_aci"]["q_lower"][user] if isinstance(
        CFG["amendment_2"].get("secondary_aci", {}).get("q_lower"), dict) else 0.82
    res = {
        "run": name, "arm": arm, "user": user, "seed": seed, "settings": {"lr": 3e-4, "update1_steps": 100,
                                                                         "nightly_steps": 150},
        "sessions": [r["session"] for r in rows], "per_session": rows,
        "n_proposals": len(rows) + 10, "n_accepted": len(props_acc), "n_accepted_decoder": n_dec,
        "n_broken_fits": 0, "refusal_reasons": {"challenger not non-inferior": 10},
        "bounds_at_accept": [p["bound_at_accept"] for p in props_acc],
        "p2a": {"aci": aci, "holds": True},
        "p2b": {"wrong": w_tot, "items": nc, "rate": w_tot / nc, "cp95": cp95(w_tot, nc)},
        "p3": {"accepted": len(props_acc), "controls_passed": len(props_acc), "pass": True},
        "p5": {"ledger_verify_ok": True, "ledger_errors": [], "every_proposal_decided": True,
               "config_changes_on_accept_only": True},
        "commits": k_tot, "precision": (k_tot - w_tot) / k_tot if k_tot else None, "silent_errors": sil_tot,
        "observed_wrong": corr_tot,
        "sessions_true_rate_above_alpha": sum(r["wrong"] / max(1, r["items"]) > 0.05 for r in rows),
        "final_loop_config_id": "cfg-synthetic", "final_live": f"{name}-v",
        "binding": {"commit_mode_items": nc, "aci_binds_items": 0, "share_aci_binds": 0.0, "commits": k_tot,
                    "aci_binds_commits": 0, "note": "aci binds = lambda_aci > lambda_session on a commit-mode phase-C item"},
        "p2b_q": {"wrong": q_w, "items": nc, "rate": q_w / nc, "cp95": cp95(q_w, nc), "commits": q_k,
                  "observed_wrong": 0, "q_lower": q_lower, "alpha_obs": 0.05 * q_lower, "aci_observed_rate": 0.0,
                  "aci_certificate": 0.0454, "aci_n_observed": 0},
        "noticing_adjusted_bound": {"p_notice": p_notice, "g1_over_p_notice": 0.0454 / p_notice},
        "check_unknown": unk, "external_rule": ext, "time": "2026-12-02T15:00:00"}
    (rd / "result.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--commits", action="store_true", help="a variant with some phase-C commits (not vacuous)")
    ap.add_argument("--missing", default="", help="comma list of runs to leave out (e.g. a cap stop)")
    ap.add_argument("--summary", action="store_true", help="also write summary.json with the runner's stage_summary")
    a = ap.parse_args(argv)
    out = Path(a.out).resolve()
    if "bci-data" in out.parts:
        print("refused: synthetic trees go to a scratch folder", file=sys.stderr)
        return 2
    rng = np.random.default_rng(7)
    sessions = {si: session_items(si, rng) for si in range(9, 45)}
    miss = set(filter(None, a.missing.split(",")))
    for n in CFG["execution_order"]:
        if n not in miss:
            build_run(out, n, sessions, a.commits, 7)
    (out / "base").mkdir(parents=True, exist_ok=True)
    (out / "base" / "DONE.json").write_text(json.dumps({"per": 0.21, "base_stop": False, "steps": 30000}), "utf-8")
    (out / "guard").mkdir(exist_ok=True)
    (out / "guard" / "guard.json").write_text(json.dumps({"commit_p": 0.97, "n_cal": 279}), "utf-8")
    (out / "grid.json").write_text(json.dumps({"chosen": {"lr": 3e-4, "nightly_steps": 150}}), "utf-8")
    (out / "gpu_clock.json").write_text(json.dumps({"seconds": 70 * 3600.0, "launches": []}), "utf-8")
    (out / "speed.json").write_text(json.dumps({"launches": [{"requested": {"gru_backend": "hybrid", "feed": "sync"},
                                                             "gru_backend": "hybrid", "feed": "sync", "events": [
        {"time": "2026-11-29T10:00:00", "kind": "preflight", "check": {"ok": True}}]}]}), "utf-8")
    (out / "DONE").write_text("2026-12-02T15:00:00", encoding="utf-8")
    if a.summary:  # the runner's own summary writer, as at the end of `e2.py all` (no repo copy)
        sys.path.insert(0, str(ROOT / "experiments" / "2026-11-23-e2-self-teaching-t15"))
        import types

        import e2
        e2.stage_summary(types.SimpleNamespace(cfg=e2.CONFIG, out=out), "done", 70.0, None)
    print(f"synthetic tree: {out} ({len(CFG['execution_order']) - len(miss)} runs, commits={a.commits})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
