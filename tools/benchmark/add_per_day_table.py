r"""Add the per-day table to the B2T '25 "ours" CRC / LTT score cards (2026-11-30).

The "published" CRC / LTT cards got a per-day table with their per-day safety finding on 2026-11-25
(``tools/benchmark/add_pool_scope.py``). The "ours" CRC / LTT cards (tracks v0.1 and v0.2) pool the same 14 days
of one participant, but had no table. This tool adds the same table under the card key ``per_group``.

Rule (the same as for the "published" cards): a day whose two-sided Clopper-Pearson 95 % interval of the
wrong-commit rate has its lower end above alpha is a safety finding. The tool then also adds a
``safety_findings`` entry. If no day is above the rule, the card gets the table only.

The tool computes each day from the local per-unit decisions of the build step (``<derived>/p6-02b-v02-entries``:
``submissions/<card>/units.jsonl`` and ``truth/b2t25-t15.jsonl``, read only; they hold decoded and true text and
are never committed). It checks the table three ways: the sums equal the card totals (trials, commits, wrong
commits), and every day equals the per-day table of the pooled-guard check (local ``groups.json``) when that
file is there. The cards get aggregates only (counts per day). The data licence (CC0 1.0) allows this.

2026-12-01 wording fix: the first notes said "no safety finding". The pre-registered day rule of the pooled-guard
check (R3: the Clopper-Pearson 95 % upper end of each day with at least 36 test trials must be at most 2 alpha)
recorded these days as FAIL (CRC 12 of 12, LTT 9 of 12). The tool now writes both results on the card: no day is
proven above alpha (post-hoc rule), and by the pre-registered day rule the days fail, mostly a small-sample effect.
Cards that already have the table get the new wording (``reconcile``).

The tool changes no number on any card and is idempotent: a second run changes nothing.

    python -I tools/benchmark/add_per_day_table.py            # dry run: print what would change
    python -I tools/benchmark/add_per_day_table.py --write    # update the cards
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from add_pool_scope import ALPHA, SECTION4, cp_interval, finding_note, with_finding, with_note  # noqa: E402

from fidetype.benchmark.hub.recipe import card_json  # noqa: E402
from fidetype.decoders._paths import data_directory  # noqa: E402

DATE = "2026-11-30"
DER = Path(data_directory("derived"))
SUBS = DER / "p6-02b-v02-entries"
GROUPS = DER / "pooled-guard-check" / "groups.json"
CARDS = {("v0.1", "b2t25-t15-copytask"), ("v0.2", "b2t25-t15")}
RULE = ("a day is a safety finding if the lower end of its two-sided Clopper-Pearson 95 % interval of the "
        "wrong-commit rate is above alpha (the rule of the \"published\" cards)")
FIX_DATE = "2026-12-01"
R3_MIN_N = 36  # pre-registered day rule R3 of the pooled-guard check (experiments/2026-11-25-pooled-guard-check)
R3_MAX = 2 * ALPHA
POOLED_CHECK = "https://github.com/zhangzibo/fidetype/blob/main/experiments/2026-11-25-pooled-guard-check/results.md"
OLD_RESULT = "no day is above the rule, so there is no safety finding"


def same(a: str | None, b: str) -> bool:
    return a is not None and a.split() == b.split()


def read_jsonl(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def day_table(method: str, subs: Path = SUBS) -> list[dict]:
    """Per-day (n, commits, wrong) of the v0.2 'ours' entry, from the local submission and truth."""
    truth = {r["unit"]: r for r in read_jsonl(subs / "truth" / "b2t25-t15.jsonl")[1:]}
    units = read_jsonl(subs / "submissions" / f"b2t25-t15__ours__{method}" / "units.jsonl")[1:]
    by: dict[str, dict] = {}
    for u in units:
        if u["unit"] not in truth:
            continue
        t = truth[u["unit"]]
        row = by.setdefault(t["group"], {"group": t["group"], "n": 0, "commits": 0, "wrong": 0})
        row["n"] += 1
        if u["action"] == "commit":
            row["commits"] += 1
            row["wrong"] += int(not same(u["nbest"][0]["text"], t["text"]))
    return [by[k] for k in sorted(by)]


def table_block(card: dict, table: list[dict]) -> dict:
    sw = card["safe_wpm"]
    if not (card["n_trials"] == sum(r["n"] for r in table) and sw["n_commits"] == sum(r["commits"] for r in table)
            and sw["n_wrong_commits"] == sum(r["wrong"] for r in table)):
        raise SystemExit(f"{card['entry_id']}: the per-day table does not add up to the card totals")
    rows = []
    for r in table:
        lo, hi = cp_interval(r["wrong"], r["n"])
        rows.append({"group": r["group"], "n": r["n"], "commits": r["commits"], "wrong": r["wrong"],
                     "rate": r["wrong"] / r["n"], "cp_lower": lo, "cp_upper": hi})
    above = [r["group"] for r in rows if r["cp_lower"] > ALPHA]
    worst = max(rows, key=lambda r: r["cp_lower"])
    note = ("Each day is named by its post-implant day, as in the split file of the track. "
            + (f"Days above the rule: {', '.join(above)}. " if above else
               f"No day has an interval whose lower end is above alpha (largest lower end: {worst['group']}, "
               f"{worst['cp_lower']:.3f}). ")
            + "Days with few trials have wide intervals: an upper end above alpha alone is not proof of a rate "
              "above alpha.")
    return {"date": DATE, "unit": "day", "alpha": ALPHA, "interval": "Clopper-Pearson 95 % (two-sided)",
            "rule": RULE, "groups_above_rule": above, "note": note, "rows": rows, "numbers_changed": False}


def finding(card: dict, pg: dict) -> dict:
    k = card["guarantee"]["method"].upper()
    rows = [r for r in pg["rows"] if r["group"] in pg["groups_above_rule"]]
    days = "; ".join(f"{r['group']}: {r['wrong']} of {r['n']} test trials are wrong commits (rate {r['rate']:.2f}; "
                     f"Clopper-Pearson 95 % interval [{r['cp_lower']:.3f}, {r['cp_upper']:.3f}])" for r in rows)
    return {"date": DATE, "kind": "per-day-exceedance",
            "mark": f"SAFETY FINDING: {len(rows)} day{'s' if len(rows) > 1 else ''} above alpha",
            "summary": (f"The {k} bound covers the pool of all days, not each day (trust guarantee section 4: "
                        f"{SECTION4}). {days}. The key per_group of the card gives every day. No number changed."),
            "per_group": {kk: pg[kk] for kk in ("unit", "alpha", "interval", "note", "rows")}, "numbers_changed": False}


def table_note(pg: dict) -> str:
    res = (f"days above the rule: {', '.join(pg['groups_above_rule'])} (see safety_findings)"
           if pg["groups_above_rule"] else "no day is above this rule (no day is proven above alpha; see the "
                                           f"{FIX_DATE} note for the pre-registered day rule)")
    return (f"{DATE}: per-day table added (key per_group; the same table as on the \"published\" cards). Rule: "
            f"{RULE}. Result: {res}. No number changed.")


def r3_block(rows: list[dict]) -> dict:
    """The pre-registered day rule R3 of the pooled-guard check on the per-day rows of the card."""
    big = [r for r in rows if r["n"] >= R3_MIN_N]
    fail = [r["group"] for r in big if r["cp_upper"] > R3_MAX]
    return {"rule": (f"pre-registered day rule of the pooled-guard check: on each day with at least {R3_MIN_N} "
                     f"test trials, the Clopper-Pearson 95 % (two-sided) upper end of the wrong-commit rate must be "
                     f"at most 2 alpha ({R3_MAX:g})"),
            "source": POOLED_CHECK, "days_checked": len(big), "days_failing": fail,
            "outcome": "FAIL" if fail else "pass"}


def day_wording(pg: dict) -> str:
    rows = pg["rows"]
    r3 = r3_block(rows)
    worst = max(rows, key=lambda r: r["cp_lower"])
    big = [r["n"] for r in rows if r["n"] >= R3_MIN_N]
    post = (f"Days above the post-hoc rule (CP lower end above alpha): {', '.join(pg['groups_above_rule'])}. "
            if pg["groups_above_rule"] else
            f"No day is proven above alpha: no interval has its lower end above alpha (largest lower end: "
            f"{worst['group']}, {worst['cp_lower']:.3f}). ")
    pre = (f"By the pre-registered day rule (the pooled-guard check: CP upper end at most 2 alpha on each day "
           f"with at least {R3_MIN_N} test trials), {len(r3['days_failing'])} of {r3['days_checked']} days fail. "
           + (f"With {min(big)} to {max(big)} trials per day the intervals are wide, so this is mostly a "
              "small-sample effect, not proof of a rate above alpha on any day. " if r3["days_failing"] and big else ""))
    return ("Each day is named by its post-implant day, as in the split file of the track. " + post + pre
            + "Days with few trials have wide intervals: an upper end above alpha alone is not proof of a rate "
              "above alpha.")


def reconcile_note(pg: dict) -> str:
    r3 = r3_block(pg["rows"])
    return (f"{FIX_DATE}: wording of the per-day table corrected. The note of {DATE} said \"no safety finding\". "
            f"Correct reading: no day is proven above alpha (post-hoc rule: CP lower end above alpha), but by the "
            f"pre-registered day rule of the pooled-guard check (CP upper end at most 2 alpha on each day with "
            f"at least {R3_MIN_N} test trials) {len(r3['days_failing'])} of {r3['days_checked']} days fail, as "
            f"recorded there ({POOLED_CHECK}); mostly a small-sample effect. No number changed.")


def reconcile(card: dict) -> dict:
    """Bring the wording of an existing per-day table in line with the pre-registered day rule (idempotent)."""
    pg = card.get("per_group")
    if not pg or pg.get("unit") != "day":
        return card
    new_pg = {**pg, "note": day_wording(pg), "preregistered_day_rule": r3_block(pg["rows"])}
    notes = []
    for n in card.get("notes") or []:
        if n.startswith(f"{DATE}: per-day table added") and OLD_RESULT in n:
            n = n.replace(OLD_RESULT, "no day is above this rule (no day is proven above alpha; see the "
                                      f"{FIX_DATE} note for the pre-registered day rule)")
        notes.append(n)
    out = {k: (new_pg if k == "per_group" else v) for k, v in card.items()}
    out["notes"] = notes
    return with_note(out, reconcile_note(new_pg))


def update(card: dict, table: list[dict]) -> dict:
    if card.get("per_group"):
        return reconcile(card)
    pg = table_block(card, table)
    out: dict = {}
    for k, v in card.items():
        out[k] = v
        if k == "guarantee":
            out["per_group"] = pg
    out = with_note(out, table_note(pg))
    out = reconcile(out)
    if pg["groups_above_rule"]:
        f = finding(card, pg)
        out = with_note(with_finding(out, f), finding_note(f, card))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--subs", default=str(SUBS), help="the local build-step folder (submissions/ and truth/)")
    ap.add_argument("--groups", default=str(GROUPS), help="the local pooled-guard groups.json (cross-check)")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--reconcile-only", action="store_true",
                    help="only update the wording of cards that already have the table (no local data needed)")
    a = ap.parse_args(argv)
    if a.reconcile_only:
        return reconcile_cards(a.write)
    gp = Path(a.groups)
    groups = json.loads(gp.read_text(encoding="utf-8")) if gp.is_file() else None
    n_changed = 0
    for method in ("crc", "ltt"):
        table = day_table(method, Path(a.subs))
        if groups is not None:
            ref = [{k: r[k] for k in ("group", "n", "commits", "wrong")} for r in groups[f"S-B2T-ours-{method}"]["_table"]]
            if ref != table:
                raise SystemExit(f"ours {method}: the per-day table differs from the pooled-guard check")
            print(f"ours {method}: per-day table equals the pooled-guard check ({len(table)} days)")
        for v, stem in sorted(CARDS):
            f = REPO / "benchmark" / "results" / v / f"{stem}__ours__{method}.json"
            text = f.read_text(encoding="utf-8")
            card = json.loads(text)
            if card_json(card) != text:
                raise SystemExit(f"{f.name}: the card is not in the scorer's JSON form")
            new = card_json(update(card, table))
            if new == text:
                continue
            before, after = json.loads(text), json.loads(new)
            for k in ("metrics", "safe_wpm", "safe_wpm_v02", "controls", "n_trials", "guarantee"):
                if before.get(k) != after.get(k):
                    raise SystemExit(f"{f.name}: {k} would change (this tool must not change a number)")
            n_changed += 1
            pg = after["per_group"]
            print(f"{'WRITE' if a.write else 'would'} {v}/{f.name}: per_group ({len(pg['rows'])} days, above rule: "
                  f"{pg['groups_above_rule'] or 'none'})")
            if a.write:
                f.write_text(new, encoding="utf-8", newline="\n")
    print(f"{n_changed} cards {'changed' if a.write else 'would change'}")
    return 0


def reconcile_cards(write: bool) -> int:
    n = 0
    for method in ("crc", "ltt"):
        for v, stem in sorted(CARDS):
            f = REPO / "benchmark" / "results" / v / f"{stem}__ours__{method}.json"
            text = f.read_text(encoding="utf-8")
            new = card_json(reconcile(json.loads(text)))
            if new == text:
                continue
            before, after = json.loads(text), json.loads(new)
            for k in ("metrics", "safe_wpm", "safe_wpm_v02", "controls", "n_trials", "guarantee"):
                if before.get(k) != after.get(k):
                    raise SystemExit(f"{f.name}: {k} would change (this tool must not change a number)")
            if before["per_group"]["rows"] != after["per_group"]["rows"]:
                raise SystemExit(f"{f.name}: the per-day rows would change")
            n += 1
            r3 = after["per_group"]["preregistered_day_rule"]
            print(f"{'WRITE' if write else 'would'} {v}/{f.name}: R3 {len(r3['days_failing'])} of "
                  f"{r3['days_checked']} days fail")
            if write:
                f.write_text(new, encoding="utf-8", newline="\n")
    print(f"{n} cards {'changed' if write else 'would change'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
