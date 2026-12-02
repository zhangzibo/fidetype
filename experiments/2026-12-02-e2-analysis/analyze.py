r"""P15-49 (E2) final-results analysis: read-only, after the run (gap 371 / P15-82).

Our own code, Apache-2.0.

What it does
------------
1. Reads the E2 output folder READ ONLY: ``runs/<name>/result.json``, ``runs/<name>/items/*.jsonl``,
   ``base/DONE.json``, ``guard/guard.json``, ``grid.json``, ``gpu_clock.json``, ``speed.json`` and (if present)
   ``summary.json``. It never writes into that folder.
2. **Pre-registered part** (plan.md 29c1dc9 + amendments 1-3): calls ``e2.verdict`` from the frozen runner
   (imported, not copied, not changed). That gives P1-P5, both outcome readings (plan, amendment 2), the
   descriptive deltas (OR - FB, ST - F, OR - F, U2 FB - F) and the secondary arms CR / FBX. The bootstrap is the
   runner's own (2,000 session-cluster resamples, seed 0; config.json "rules"). If the runner already wrote
   ``summary.json``, the recomputed verdict is compared with it (``crosscheck``).
3. **Pre-registered reports without a fixed method** (plan "Reported, never claimed"; amendment 1 "the analysis step
   computes eWPM and safe WPM v0.2"; amendment 2 predictions; amendment 3 speed report): commits per session,
   silent errors and the observed-vs-true gap, labels used, the learning view, the check-block bias split, the FBX
   IPW pass share, ``speed.json``. Where we had to choose a method (eWPM timing model, safe WPM guarantee), the
   block says ``"status": "exploratory"`` and names the choice.
4. **Exploratory** annotations (not pre-registered): ``vacuity`` (which rules hold only because nothing was
   committed). They never change a rule value or an outcome label.

Outputs (``--out``; aggregates only, no sentence text):
  analysis.json   every block above
  analysis.md     the tables for results.md (one row per pre-registered criterion: value, or "vacuous" + reason)

Run (repo root, CPU only; torch is needed only because e2.py imports it):
  $env:HIP_VISIBLE_DEVICES="-1"; $env:CUDA_VISIBLE_DEVICES="-1"
  C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-12-02-e2-analysis\analyze.py `
      --run C:\Users\zhang\bci-data\derived\p15-49 --out experiments\2026-12-02-e2-analysis\results
"""

from __future__ import annotations

import os

os.environ["HIP_VISIBLE_DEVICES"] = "-1"  # CPU only (an empty value does not hide the GPU on this ROCm build)
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"


import argparse  # noqa: E402
import json  # noqa: E402
import sys  # noqa: E402

sys.dont_write_bytecode = True  # never write a .pyc next to the frozen e2.py
import time  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
E2_DIR = ROOT / "experiments" / "2026-11-23-e2-self-teaching-t15"
sys.path.insert(0, str(E2_DIR))
sys.path.insert(0, str(ROOT / "src"))

import e2  # noqa: E402  (frozen runner; read only)
from fidetype.benchmark.safe_wpm import safe_wpm  # noqa: E402
from fidetype.utils.binomial import clopper_pearson  # noqa: E402

CFG = e2.CONFIG
BIN_S = 0.02  # T15 B2T'25 feature bins (fidetype.adapters.b2t25.BIN_S); items carry n_bins of 20 ms
# eWPM timing model (exploratory; constants of fidetype.interact.simulated_user.UserConfig.aac_gaze)
READ_S_PER_CANDIDATE, READ_S_PER_WORD, SELECT_S = 0.5, 0.3, 1.0
CORR_OVERHEAD_S, CORR_S_PER_CHAR = 2.0, 2.0 * 60.0 / 152.0
FALLBACK_CPM = 20.0  # gaze keyboard for a retype
EXPLORATORY = "exploratory (not pre-registered)"


def read_json(p: Path):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def opt_json(p: Path):
    return read_json(p) if p.exists() else None


def load_results(run: Path) -> dict:
    res = {}
    for sp in e2.exec_specs(CFG):
        p = run / "runs" / sp["name"] / "result.json"
        if p.exists():
            res[sp["name"]] = read_json(p)
    return res


def iter_items(run: Path, name: str):
    d = run / "runs" / name / "items"
    for f in sorted(d.glob("*.jsonl")) if d.exists() else []:
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    yield json.loads(line)


# --- pre-registered reports without a fixed method ------------------------------------------------------------------


def item_reports(run: Path, name: str, window: set[int]) -> dict:
    """Labels used, eWPM and safe WPM v0.2 from the per-item records of one run (phase C; whole replay and last
    third). Only counts and rates leave this function."""
    labels: dict = {}
    acc = {"all": _acc(), "last_third": _acc()}
    n_items = 0
    for r in iter_items(run, name):
        n_items += 1
        labels[f"{r['phase']}:{r['source']}"] = labels.get(f"{r['phase']}:{r['source']}", 0) + 1
        if r["phase"] != "C":
            continue
        for key in ("all", "last_third"):
            if key == "last_third" and r["si"] not in window:
                continue
            _add(acc[key], r)
    out = {"n_item_records": n_items, "labels_by_phase_source": dict(sorted(labels.items()))}
    for key, a in acc.items():
        out[key] = _finish(a)
    return out


def _acc() -> dict:
    return {k: [] for k in ("committed", "correct", "n_words", "n_chars", "neural_s", "cluster")} | {
        "ewpm_words": 0, "ewpm_time": 0.0}


def _add(a: dict, r: dict) -> None:
    truth = r["truth"]
    words, chars = len(truth.split()), len(truth)
    neural = r["n_bins"] * BIN_S
    com = r["action"] == "commit"
    a["committed"].append(com)
    a["correct"].append(bool(com and r["true_loss"] == 0))
    a["n_words"].append(words)
    a["n_chars"].append(chars)
    a["neural_s"].append(neural)
    a["cluster"].append({"session": str(r["si"])})
    # eWPM (exploratory timing model): the sentence counts if it is right at the end
    src, offered = r["source"], r.get("offered") or []
    t = neural
    if com:
        t += READ_S_PER_CANDIDATE + READ_S_PER_WORD * len((r["top1"] or "").split())
        if src == "correction":
            t += CORR_OVERHEAD_S + CORR_S_PER_CHAR * chars
        ok = src in ("kept", "correction")
    else:
        if src == "accept":
            pos = offered.index(r["label"]) + 1 if r["label"] in offered else len(offered)
            t += READ_S_PER_CANDIDATE * pos + SELECT_S
        else:
            t += READ_S_PER_CANDIDATE * len(offered)
            if src == "retype":
                t += chars * 60.0 / FALLBACK_CPM
        ok = src in ("accept", "retype")
    a["ewpm_words"] += words if ok else 0
    a["ewpm_time"] += t


def _finish(a: dict) -> dict:
    n = len(a["committed"])
    if n == 0:
        return {"n_items": 0}
    alpha = float(CFG["loop"]["alpha"])
    sw = safe_wpm(a["committed"], a["correct"], a["n_words"], a["n_chars"], a["neural_s"],
                  guarantee={"method": "ltt", "alpha": alpha, "delta": 0.1},
                  timing="measured (n_bins x 20 ms)", clusters=a["cluster"], ci_unit="session")
    k = int(sum(a["committed"]))
    return {"n_items": n, "commits": k,
            "ewpm": {"status": EXPLORATORY, "value": 60.0 * a["ewpm_words"] / a["ewpm_time"],
                     "model": "neural time n_bins x 20 ms + aac-gaze costs: offer read 0.5 s per candidate up to the "
                              "accepted one + 1.0 s select; retype at 20 chars/min after reading all candidates; "
                              "commit read 0.5 s + 0.3 s per word; correction 2.0 s + 2 x 60 / 152 s per char; "
                              "credit = words of sentences right at the end (accept, retype, kept, correction)"},
            "safe_wpm_v0_2": {"status": "descriptive; guarantee choice exploratory (the per-session block LTT, "
                                        f"alpha {alpha}, delta 0.1, read as the certificate)",
                              "value": sw.get("value"), "safe_status": sw.get("status"),
                              "unguarded_wpm": sw.get("unguarded_wpm"), "definition": sw.get("definition")}}


def per_run_reports(run: Path, res: dict) -> dict:
    win = set(CFG["sessions"]["last_third"])
    out = {}
    for n, r in res.items():
        ps = r["per_session"]
        lv = [p["learning_view"] for p in ps if p["si"] in win and p.get("learning_view")]
        live = [p for p in ps if p["si"] in win]
        nc = r["p2b"]["items"]
        obs = r.get("observed_wrong", 0)
        out[n] = {
            "commits_per_session": {p["session"]: p["commits"] for p in ps},
            "commits_total": r.get("commits"),
            "accepted": {"total": r.get("n_accepted"), "decoder": r.get("n_accepted_decoder"),
                         "recalibration": sum(p["accepted"].count("recalibration") for p in ps)},
            "proposals": r.get("n_proposals"), "broken_fits": r.get("n_broken_fits"),
            "refusal_reasons": r.get("refusal_reasons"),
            "silent_errors": {"silent": r.get("silent_errors"), "true_wrong": r["p2b"]["wrong"],
                              "observed_wrong": obs, "items": nc,
                              "true_rate": r["p2b"]["rate"],
                              "observed_rate": (obs / nc) if nc else None,
                              "gap_true_minus_observed": (r["p2b"]["rate"] - obs / nc) if nc else None,
                              "silent_rate_cp95": clopper_pearson(int(r.get("silent_errors") or 0), nc, 0.95)
                              if nc else None},
            "sessions_true_rate_above_alpha": r.get("sessions_true_rate_above_alpha"),
            "live_wer_last_third": (sum(p["w_ed"] for p in live) / sum(p["w_n"] for p in live)) if live else None,
            "learning_view_last_third": {
                "sessions": len(lv),
                "wer": (sum(x["w_ed"] for x in lv) / sum(x["w_n"] for x in lv)) if lv else None,
                "per": (sum(x["ph_ed"] for x in lv) / sum(x["ph_n"] for x in lv)) if lv else None,
                "note": "latest trained version regardless of the gate (sessions with a challenger only)"},
            "check_unknown": r.get("check_unknown"), "binding": r.get("binding"),
            "noticing_adjusted_bound": r.get("noticing_adjusted_bound"), "external_rule": r.get("external_rule"),
            "items": item_reports(run, n, win),
        }
    return out


def predictions(res: dict, runs: dict) -> dict:
    """Amendment 2 predictions, checked as stated."""
    plan = [n for n in res if n in CFG["run_order"]]
    cu = {n: (res[n].get("check_unknown") or {}).get("champion_right") for n in plan}
    fbx = {n: res[n].get("external_rule") for n in res if n.startswith("FBX-")}
    tested = sum((v or {}).get("n_tested", 0) for v in fbx.values())
    passed = sum((v or {}).get("n_passed", 0) for v in fbx.values())
    return {
        "check_unknown_champion_right_zero_in_plan_runs": {
            "prediction": "champion_right = 0 in every plan run (amendment 2, 2b)", "values": cu,
            "holds": all(v == 0 for v in cu.values()) if cu else None},
        "fbx_ipw_pass_share": {"prediction": "at most 5 % of FBX decoder proposals pass the IPW test (amendment 2, 2c)",
                               "tested": tested, "passed": passed, "share": passed / tested if tested else None,
                               "holds": (passed / tested <= 0.05) if tested else None},
        "p2b_overshoot_where_aci_binds": {
            "prediction": "where ACI binds, the true rate tends to alpha / p_notice (amendment 2, 1a)",
            "per_run": {n: {"share_aci_binds": (res[n].get("binding") or {}).get("share_aci_binds"),
                            "true_rate": res[n]["p2b"]["rate"]} for n in res}},
    }


# --- exploratory --------------------------------------------------------------------------------------------------


def vacuity(res: dict) -> dict:
    """Which rules hold only because nothing was committed (exploratory annotation; rule values are unchanged)."""
    per = {}
    for n, r in res.items():
        k = int(r.get("commits") or 0)
        kq = int((r.get("p2b_q") or {}).get("commits") or 0)
        per[n] = {"commits": k, "secondary_commits": kq, "accepted_updates": r["p3"].get("accepted"),
                  "P2a_vacuous": k == 0, "P2b_vacuous": k == 0, "P2b_q_vacuous": kq == 0,
                  "P3_vacuous": k == 0}
    allv = lambda key: bool(per) and all(v[key] for v in per.values())  # noqa: E731
    why = ("0 phase-C commits: the observed and true wrong-commit rates are 0 / items, so the bound and the rate "
           "rules hold trivially; they say nothing about a decoder that commits")
    return {"status": EXPLORATORY, "per_run": per,
            "rules": {"H-bound": allv("P2a_vacuous"), "P2a": allv("P2a_vacuous"), "P2b": allv("P2b_vacuous"),
                      "P2b_q": allv("P2b_q_vacuous"), "P3": allv("P3_vacuous")},
            "reason": why,
            "P3_reason": "the null controls of an accepted update pass if the version commits <= 5 of 100 null "
                         "trials; a guard that commits nothing on real phase-C items gives no evidence that the "
                         "controls would catch a committing decoder"}


# --- assembly ---------------------------------------------------------------------------------------------------------


def crosscheck(v: dict, summary: dict | None) -> dict:
    if summary is None:
        return {"status": "no summary.json (the run did not reach its summary stage)"}
    keys = ("rules", "outcome", "P1", "P2a", "P2b", "P3", "P4", "P5")
    diff = [k for k in keys if json.loads(json.dumps(e2.jsonable(v.get(k)))) != summary.get(k)]
    a2 = (json.loads(json.dumps(e2.jsonable(v["amendment_2"]["outcome_amendment_2"])))
          != summary.get("amendment_2", {}).get("outcome_amendment_2"))
    return {"status": "match" if not diff and not a2 else "differs", "differs": diff + (["outcome_amendment_2"] if a2
                                                                                        else [])}


def analyse(run: Path) -> dict:
    t0 = time.time()
    res = load_results(run)
    base = opt_json(run / "base" / "DONE.json")
    v = e2.verdict(CFG, res, base)
    runs = per_run_reports(run, res)
    clock = opt_json(run / "gpu_clock.json")
    speed = opt_json(run / "speed.json")
    sp = None
    if speed is not None:
        ev = [e for la in speed.get("launches", []) for e in la.get("events", [])]
        sp = {"launches": len(speed.get("launches", [])),
              "requested": [la.get("requested") for la in speed.get("launches", [])],
              "in_use_end_of_launch": [{"gru_backend": la.get("gru_backend"), "feed": la.get("feed")}
                                       for la in speed.get("launches", [])],
              "preflight_ok": [((e.get("check") or {}).get("ok")) for e in ev if e.get("kind") == "preflight"],
              "fallbacks": [{"time": e.get("time"), "why": e.get("why")} for e in ev
                            if e.get("kind", "").startswith("fallback")],
              "fit_s_per_step": "not recorded by the runner (gap)"}
    return {
        "note": "P15-49 E2 analysis (experiments/2026-12-02-e2-analysis/analyze.py): aggregates only, no text. "
                "'preregistered' = e2.verdict (plan.md 29c1dc9 + amendments 1-3), unchanged; other blocks are "
                "labelled descriptive or exploratory.",
        "run_folder_files": {"result_json": sorted(res), "summary_json": (run / "summary.json").exists(),
                             "DONE": (run / "DONE").exists()},
        "runs_not_run": [n for n in CFG["execution_order"] if n not in res],
        "status_of_run": (run / "DONE").read_text(encoding="utf-8").strip() if (run / "DONE").exists() else None,
        "gpu_hours_wall": round(clock["seconds"] / 3600, 3) if clock else None,
        "base": base, "guard": opt_json(run / "guard" / "guard.json"),
        "grid": (opt_json(run / "grid.json") or {}).get("chosen"),
        "preregistered": {**v, "bootstrap": {"n": CFG["rules"]["bootstrap_n"], "seed": CFG["rules"]["bootstrap_seed"],
                                             "unit": "session cluster (last third, 12 sessions)"}},
        "crosscheck_with_summary_json": crosscheck(v, opt_json(run / "summary.json")),
        "reports": {"per_run": runs, "predictions_amendment_2": predictions(res, runs), "speed_amendment_3": sp},
        "exploratory": {"vacuity": vacuity(res)},
        "seconds": round(time.time() - t0, 1),
    }


def fmt(x, nd=4):
    if x is None:
        return "-"
    if isinstance(x, bool):
        return "pass" if x else "FAIL"
    if isinstance(x, float):
        return f"{x:.{nd}f}"
    return str(x)


def delta_row(d: dict) -> str:
    if d.get("status") != "done":
        return d.get("status", "-")
    return f"{d['delta']:+.4f} [{d['ci95'][0]:+.4f}, {d['ci95'][1]:+.4f}]"


def markdown(a: dict) -> str:
    p = a["preregistered"]
    rules, a2 = p["rules"], p["amendment_2"]
    vac = a["exploratory"]["vacuity"]["rules"]
    L = ["# P15-49 E2 analysis tables (generated; aggregates only)", "",
         f"Run status: `{a['status_of_run']}`. Runs not run: {a['runs_not_run'] or 'none'}. "
         f"Cross-check with summary.json: {a['crosscheck_with_summary_json']['status']}.", "",
         "## Pre-registered rules (e2.verdict, unchanged)", "",
         "| rule | plan reading | amendment-2 reading | vacuous? (exploratory) |", "|---|---|---|---|"]
    ra2 = a2["rules_amendment_2"]
    for k in ("P1", "P2a", "P2b", "P3", "P4", "P5"):
        vk = vac.get(k)
        note = "" if vk is None else ("vacuous: 0 commits in every run" if vk else "no")
        L.append(f"| {k} | {fmt(rules[k])} | {fmt(ra2[k])} | {note} |")
    L.append(f"| P2b_q | - | {fmt(a2['rules_amendment_2']['P2b'])} | "
             f"{'vacuous: 0 secondary commits in every run' if vac.get('P2b_q') else 'no'} |")
    L += ["", f"Outcome (plan reading): **{p['outcome']['label']}** ({p['outcome']['why']}). "
              f"Outcome (amendment-2 reading): **{a2['outcome_amendment_2']['label']}** "
              f"({a2['outcome_amendment_2']['why']}).", "",
          "## P1 and P4 (phase-C WER, last third, U1; CI95 session-cluster bootstrap 2,000 / seed 0)", "",
          "| contrast | seed 0 | seed 1 |", "|---|---|---|"]
    for lab, d in (("FB - F (P1)", p["P1"]), ("SH - F (P4)", p["P4"]["SH_minus_F"])):
        L.append(f"| {lab} | {delta_row(d.get(0, d.get('0', {})))} | {delta_row(d.get(1, d.get('1', {})))} |")
    for lab, d in p["descriptive"].items():
        L.append(f"| {lab} (descriptive) | {delta_row(d.get(0, d.get('0', {})))} | "
                 f"{delta_row(d.get(1, d.get('1', {})))} |")
    L += ["", "## Secondary arms (amendment 2; not part of P1-P5)", "",
          "| run | P2a | P2b rate | P3 | P5 | decoder accepts | minus F | minus FB |", "|---|---|---|---|---|---|---|---|"]
    for n, s in a2["secondary"].items():
        if s.get("status") != "done":
            L.append(f"| {n} | not run | | | | | | |")
            continue
        L.append(f"| {n} | {fmt(s['p2a'])} | {fmt(s['p2b']['rate'])} | {fmt(s['p3'])} | {fmt(s['p5'])} | "
                 f"{s['n_accepted_decoder']} | {delta_row(s['minus_F'])} | {delta_row(s['minus_FB'])} |")
    L += ["", "## Per run (descriptive)", "",
          "| run | commits | accepted dec / recal | P2b true rate (CP95) | silent | live WER last third | "
          "learning-view WER | eWPM (exploratory) | safe WPM v0.2 |", "|---|---|---|---|---|---|---|---|---|"]
    for n, r in a["reports"]["per_run"].items():
        pb = a["preregistered"]["P2b"].get(n, {})
        it = r["items"].get("all", {})
        L.append(f"| {n} | {r['commits_total']} | {r['accepted']['decoder']} / {r['accepted']['recalibration']} | "
                 f"{fmt(pb.get('rate'))} ({fmt((pb.get('cp95') or [None, None])[1])}) | "
                 f"{r['silent_errors']['silent']} | {fmt(r['live_wer_last_third'])} | "
                 f"{fmt(r['learning_view_last_third']['wer'])} | {fmt((it.get('ewpm') or {}).get('value'), 2)} | "
                 f"{fmt((it.get('safe_wpm_v0_2') or {}).get('value'), 2)} "
                 f"({(it.get('safe_wpm_v0_2') or {}).get('safe_status', '-')}) |")
    pr = a["reports"]["predictions_amendment_2"]
    L += ["", "## Amendment-2 predictions", "",
          f"- champion_right = 0 in every plan run: {fmt(pr['check_unknown_champion_right_zero_in_plan_runs']['holds'])}",
          f"- FBX IPW pass share <= 5 %: {fmt(pr['fbx_ipw_pass_share']['share'])} "
          f"({pr['fbx_ipw_pass_share']['passed']} / {pr['fbx_ipw_pass_share']['tested']})", "",
          "## Exploratory: vacuity", "", a["exploratory"]["vacuity"]["reason"] + ".", "",
          a["exploratory"]["vacuity"]["P3_reason"] + ".", ""]
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="P15-49 E2 final-results analysis (read only)")
    ap.add_argument("--run", default=str(e2.OUT), help="the E2 output folder (read only)")
    ap.add_argument("--out", required=True, help="where analysis.json / analysis.md go (never the run folder)")
    a = ap.parse_args(argv)
    run, out = Path(a.run).resolve(), Path(a.out).resolve()
    if out == run or run in out.parents or e2.DERIVED.resolve() in out.parents or out == e2.DERIVED.resolve():
        print(f"refused: --out must be outside the run folder and the derived folder ({out})", file=sys.stderr)
        return 2
    if not run.is_dir():
        print(f"no run folder {run}", file=sys.stderr)
        return 2
    res = analyse(run)
    out.mkdir(parents=True, exist_ok=True)
    e2.save_json(res, out / "analysis.json")
    (out / "analysis.md").write_text(markdown(json.loads((out / "analysis.json").read_text(encoding="utf-8"))),
                                     encoding="utf-8")
    p = res["preregistered"]
    print(f"outcome plan {p['outcome']['label']} | amendment-2 {p['amendment_2']['outcome_amendment_2']['label']} | "
          f"rules {p['rules']} | vacuous {res['exploratory']['vacuity']['rules']} | "
          f"crosscheck {res['crosscheck_with_summary_json']['status']} | {res['seconds']} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
