"""Render draw_holdout's completed summary, or an explicitly terminated draw bank.

Run report_holdout.py DRAW_DIRECTORY for aggregate JSON or add --format markdown.
Use --final-overlaps to count final sentence overlaps from bound split metadata.
Use --terminal-short-run only after the operator has ended the draw run.
"""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re
import statistics
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import holdout as H

ARMS = ("A", "B", "R")
EVAL_COUNT = 701
GAZE = 4.0153
ALPHA = 0.05
PROJECTED_SD = 0.47
STATUSES = {"certified", "refused", "not-certified", "above-alpha", "vacuous"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def number(x, *, high=math.inf):
    require(type(x) in (int, float) and math.isfinite(x) and 0 <= x <= high,
            "invalid numerical aggregate")
    return x


def count(x, maximum):
    require(type(x) is int and 0 <= x <= maximum, "invalid count")
    return x


def interval(xs):
    require(isinstance(xs, list) and len(xs) == 2, "invalid interval")
    lo, hi = map(number, xs)
    require(lo <= hi, "inverted interval")
    return [lo, hi]


def digest(value):
    require(isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value), "invalid digest")
    return value


def arm_report(name, arm):
    p = arm["primary"]
    require(p["n_draws"] == H.N_DRAWS and p["n_trials"] == EVAL_COUNT and
            p["draw_scheme"] == "partition" and p["definition"] == "safe-wpm/0.2" and
            p["adopted_headline"] is True and p["B"] == 2000 and p["seed"] == 0 and
            p["level"] == .95 and p["reference"] == GAZE and
            p["credit_statuses"] == ["certified"], "unexpected draw protocol")
    records, scored = arm["draws"], p["draws"]
    require(len(records) == len(scored) == H.N_DRAWS, "incomplete draw series")
    statuses = Counter()
    groups, wrong_counts, values = [], [], []
    for k, (r, s) in enumerate(zip(records, scored), 1):
        require((r["arm"], r["k"], r["seed"]) == (name, k, H.draw_seed(name, k)),
                "draw order or seed mismatch")
        groups.append(count(r["ltt_groups"], r["part_sizes"][-1]))
        status = s["status"]
        require(status in STATUSES, "unknown draw status")
        statuses[status] += 1
        value = number(s["value"])
        require(status == "certified" or value == 0, "noncertified draw received credit")
        values.append(value)
        wrong_counts.append(0 if status == "refused" else count(s["n_wrong_commits"], EVAL_COUNT))
    passed = H.N_DRAWS - statuses["refused"]
    wrong_total = sum(wrong_counts)
    exposures = H.N_DRAWS * EVAL_COUNT
    wrong_rate = wrong_total / exposures
    above = sum(20 * w > EVAL_COUNT for w in wrong_counts)
    require(dict(statuses) == p["statuses"] and passed == arm["null_pass"] and
            math.isclose(wrong_rate, arm["mean_wrong_rate"], abs_tol=1e-14) and
            above == arm["above_alpha"], "draw counts disagree with arm summary")
    primary = interval(p["interval"])
    require(math.isclose(statistics.mean(values), p["value"], abs_tol=1e-12) and
            math.isclose(statistics.stdev(values), p["sd_between_draws"], abs_tol=1e-12),
            "draw values disagree with arm summary")
    require(p["lower_above_reference"] is (primary[0] > GAZE), "inconsistent lower bound")
    return dict(draws=H.N_DRAWS, evaluation_trials=EVAL_COUNT, mean_wpm=number(p["value"]),
                interval_wpm=primary, sentence_cluster_interval_wpm=interval(arm["sentence_cluster_interval"]),
                sd_between_draws_wpm=number(p["sd_between_draws"]), statuses=dict(statuses),
                null_pass=passed, wrong_commits=wrong_total, trial_draw_pairs=exposures,
                mean_wrong_rate=wrong_rate, above_alpha=above,
                ltt_groups_by_draw=groups)


def complete(summary, signature):
    provenance = {k: digest(summary["provenance"][k]) for k in (
        "input_signature", "split_sha256", "fit_sha256", "holdout_checkpoint_sha256",
        "reference_checkpoint_sha256")}
    require(provenance["input_signature"] == signature, "wrong summary directory")
    arms = {name: arm_report(name, summary[name]) for name in ARMS}
    a = arms["A"]
    first = summary["A"]["draws"][0]
    swapped = first.get("swapped")
    if swapped is not None:
        require(swapped["n"] == EVAL_COUNT and swapped["verdict"] in
                ("pass", "fail", "insufficient evidence"), "invalid swapped test")
        swapped = dict(verdict=swapped["verdict"], n=EVAL_COUNT,
                       real_commits=count(swapped["real_commits"], EVAL_COUNT),
                       unsupported_commits=count(swapped["swapped_unsupported_commits"], EVAL_COUNT))
    require(swapped is not None or summary["A"]["primary"]["draws"][0]["status"] == "refused",
            "missing swapped test for the draw-1 guard")
    rates = first.get("pool_wrong_rate")
    if rates is not None:
        rates = {part: number(rates[part], high=1) for part in ("train", "val_select")}
    per = number(summary["greedy_per"])
    rules = dict(P1=a["interval_wpm"][0] > GAZE, P2=per <= .1410,
                 P3=a["null_pass"] >= 114 and swapped is not None and swapped["verdict"] == "pass",
                 S=20 * a["wrong_commits"] <= a["trial_draw_pairs"])
    stored = summary["rules"]
    require(all(stored[k] is rules[k] for k in ("P1", "P2", "P3")), "stored rules disagree")
    correction = None
    if stored["S"] is not rules["S"]:
        # Earlier draw summaries thresholded a floating mean of per-draw fractions.
        observed = summary["A"]["mean_wrong_rate"]
        require(20 * a["wrong_commits"] == a["trial_draw_pairs"] and stored["S"] is False and
                ALPHA < observed <= ALPHA + 1e-15, "stored safety rule disagrees with counts")
        correction = "Stored S failed on a rounded mean. Exact counts meet the inclusive 0.05 boundary."
    reason = None
    if not (rules["P3"] and rules["S"]):
        outcome = "X"
    elif rules["P1"] and a["mean_wpm"] <= GAZE:
        outcome = None
        primary_label = "A" if rules["P2"] else "A'"
        reason = (f"The registered conditions match both {primary_label} and C. "
                  "The lower endpoint exceeds the reference and the mean does not.")
    elif rules["P1"]:
        outcome = "A" if rules["P2"] else "A'"
    else:
        outcome = "B" if a["mean_wpm"] > GAZE else "C"
    return dict(outcome=outcome, reason=reason, rules=rules, stored_rule_correction=correction,
                greedy_per=per, gaze_wpm=GAZE, arms=arms,
                draw_1_swapped=swapped, draw_1_pool_wrong_rates=rates,
                measured_between_draw_sd_wpm=a["sd_between_draws_wpm"],
                projected_between_draw_sd_wpm=PROJECTED_SD, provenance=provenance)


def stopped(directory):
    # A stopped run may have no summary. Count only consecutive, checksum-bound
    # records in the registered order. A refusal is a completed zero-credit draw.
    counts = dict.fromkeys(ARMS, 0)
    files = {p.name for p in directory.glob("*.json")}
    finished_prefix = False
    for arm in ARMS:
        for k in range(1, H.N_DRAWS + 1):
            filename = f"{arm}-{k}.json"
            if filename not in files:
                finished_prefix = True
                continue
            require(not finished_prefix, "nonconsecutive saved draws")
            files.remove(filename)
            saved = json.loads((directory / filename).read_bytes())
            row = saved["record"]
            expected = hashlib.sha256(json.dumps([directory.name, row], sort_keys=True,
                                      separators=(",", ":")).encode()).hexdigest()
            require(saved["sha256"] == expected and (row["arm"], row["k"], row["seed"]) ==
                    (arm, k, H.draw_seed(arm, k)), "invalid saved draw")
            score = row["score"]
            if score.get("refused") is not True:
                require(all(isinstance(score.get(key), list) and len(score[key]) == EVAL_COUNT
                            for key in ("committed", "correct", "committed_words")) and
                        isinstance(score.get("guarantee"), dict), "incomplete saved draw")
            counts[arm] += 1
    require(not files, "unexpected file in draw directory")
    short = counts["A"] < 80
    reason = ("Fewer than 80 arm A draws finished." if short else
              "A terminal draw count is available. The registered full summary is missing.")
    return dict(outcome="N" if short else None, reason=reason, completed_draws=counts,
                rules=None, arms=None, input_signature=directory.name)


def overlaps(directory, provenance, include_source):
    own = directory.parent.parent
    path = own / "split.json"
    if not path.exists():
        require(not include_source, "missing final split")
        return None
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == provenance["split_sha256"], "wrong final split")
    split = json.loads(raw)
    rule = split["rule"]
    require(rule["tune_rule"] == 5, "unexpected split rule")
    held_vs_kept = count(rule["holdout_sentences_also_in_kept_train"], rule["holdout"])
    result = {"holdout_groups_in_kept_train": held_vs_kept, "label_overlap_counts": None}
    if not include_source:
        return result
    receipt = json.loads((own / "draw-inputs/fit-receipt.json").read_bytes())
    binding = receipt["binding"]
    require(binding["split_sha256"] == provenance["split_sha256"] and
            binding["checkpoint_sha256"] == provenance["holdout_checkpoint_sha256"] and
            receipt["fit_sha256"] == provenance["fit_sha256"], "wrong fit receipt")
    source = own.parent / "m4-01-02-lookahead"
    require(H.tune_source_version(source) == binding["source"], "wrong source metadata")
    parts = H.load_parts(source)  # Reads text, known masks and counts only.
    require(H.tune_source_version(source) == binding["source"], "source metadata changed")
    held, cal, tune = (set(split[k]) for k in ("holdout", "calibration_holdout", "tune"))
    train = {k: H.normalize_text(t) for k, _, t in parts["train"]}
    require(held <= train.keys() and cal | tune == held and not cal & tune, "invalid split keys")
    kept_groups = {t for k, t in train.items() if k not in held}
    held_groups = {train[k] for k in held}
    select = set(H.pool_groups(parts["val_select"]))
    eval_texts = H.pool_groups(parts["val_eval"])
    require(len(eval_texts) == EVAL_COUNT and len(held_groups & kept_groups) == held_vs_kept,
            "final overlap populations disagree")
    pool = {train[k] for k in cal} | select
    result["label_overlap_counts"] = dict(
        eval_items_in_original_train=sum(t in held_groups or t in kept_groups for t in eval_texts),
        eval_groups_in_kept_train=len(set(eval_texts) & kept_groups),
        eval_items_in_kept_train=sum(t in kept_groups for t in eval_texts),
        pool_groups_in_eval=len(pool & set(eval_texts)),
        eval_items_in_pool=sum(t in pool for t in eval_texts),
        tune_groups_in_pool=len({train[k] for k in tune} & pool))
    return result


def report(directory, *, terminal_short_run=False, final_overlaps=False):
    directory = directory.resolve(strict=True)
    require(directory.is_dir() and directory.parent.name == "draws", "expected a draw run directory")
    signature = digest(directory.name)
    path = directory / "summary.json"
    if not path.is_file():
        require(terminal_short_run, "summary missing; a resumable run has no terminal verdict")
        return stopped(directory)
    result = complete(json.loads(path.read_bytes()), signature)
    result["final_split_overlap"] = overlaps(directory, result["provenance"], final_overlaps)
    return result


def markdown(r):
    label = r["outcome"] or "undetermined"
    lines = ["# T15 calibration holdout", "", f"Registered outcome **{label}**.", ""]
    if r["arms"] is None:
        return "\n".join(lines + [r["reason"], "", "Completed draws " +
                                 ", ".join(f"{k} = {n}" for k, n in r["completed_draws"].items()) + "."])
    if r["reason"]:
        lines.extend([r["reason"], ""])
    if r["stored_rule_correction"]:
        lines.extend([r["stored_rule_correction"], ""])
    lines.extend(["| Arm | Draws | Mean safe WPM | 95% trial interval | 95% sentence-cluster interval |",
                  "|---|---:|---:|---|---|"])
    for name, arm in r["arms"].items():
        low, high = arm["interval_wpm"]
        cluster_low, cluster_high = arm["sentence_cluster_interval_wpm"]
        lines.append(f"| {name} | {arm['draws']} | {arm['mean_wpm']:.4f} | "
                     f"[{low:.4f}, {high:.4f}] | [{cluster_low:.4f}, {cluster_high:.4f}] |")
    a = r["arms"]["A"]
    lines.extend(["", "Rules " + ", ".join(f"{key} {'pass' if v else 'fail'}" for key, v in r["rules"].items()) + ".",
                  f"Arm A used {a['evaluation_trials']} evaluation trials and the gaze reference was {GAZE} WPM.",
                  f"Greedy PER was {r['greedy_per']:.6g}. Both null controls passed on {a['null_pass']}/120 draws.",
                  f"Mean wrong-commit rate was {a['mean_wrong_rate']:.6g}. {a['above_alpha']} draws exceeded 0.05.",
                  f"Measured between-draw SD was {a['sd_between_draws_wpm']:.6g} WPM. The projection was 0.47 WPM.",
                  "The arms share one participant and one evaluation set. The intervals vary calibration and "
                  "evaluation samples. They do not measure variation across decoder training seeds.",
                  "", "Draw-1 swapped control, pool wrong-commit rates and final overlap counts follow.",
                  "A null field indicates unavailable evidence.", "", "```json",
                  json.dumps({k: r[k] for k in ("draw_1_swapped", "draw_1_pool_wrong_rates",
                                                "final_split_overlap")}, indent=2), "```"])
    return "\n".join(lines)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("draw_directory", type=Path)
    p.add_argument("--terminal-short-run", action="store_true")
    p.add_argument("--final-overlaps", action="store_true")
    p.add_argument("--format", choices=("json", "markdown"), default="json")
    args = p.parse_args(argv)
    try:
        r = report(args.draw_directory, terminal_short_run=args.terminal_short_run,
                   final_overlaps=args.final_overlaps)
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        p.exit(2, "Terminal report unavailable. Check the draw directory, evidence and terminal status.\n")
    print(markdown(r) if args.format == "markdown" else json.dumps(r, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
