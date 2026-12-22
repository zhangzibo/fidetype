"""Combine aggregate proxies with the enforced, memory-only firewall replay."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import platform
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "src"), str(ROOT / "tools" / "ghost")]

from ledger import count_cases, evaluate, fraction, require


def sha(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def verify(name):
    pins = json.loads((HERE / name).read_bytes())["sha256_lf"]
    require(pins and all(sha(ROOT / path) == digest for path, digest in pins.items()))
    return pins


def margins(p300, emg):
    require(all(report["verdict"] in ("pass", "fail") for report in (p300, emg)))
    require(not emg["invalid_reasons"])
    n = p300["opportunities"]
    seven = p300["budgets"]["7"]
    require(n == 468 and seven["flashes_per_trial"] == 119)
    h, w, u, hard = (seven["counts"][key] for key in ("H", "W", "U", "shared_axis_wrong"))
    require(h + w + u == n and hard <= w)
    fraction(u, n)

    def muscle(kind):
        row = emg["uci"]["test"][kind]
        hits, total, fires = row["episodes_with_trigger"], row["episodes"], row["triggers"]
        rate = fraction(hits, total)
        # The frozen coverage gate requires at least 90% of 24 test series.
        require(type(row["series_present"]) is int and 22 <= row["series_present"] <= min(24, total))
        require(type(fires) is int and hits <= fires and (hits == 0) == (fires == 0))
        require(row["detection_fraction"] == float(rate))
        return rate

    return ((fraction(h, n), muscle("extension")), (fraction(hard, 15 * n), muscle("flexion")),
            fraction(w, n), muscle("rest"))


def combine(counts, p300, emg):
    correct, wrong, pessimistic, rest = margins(p300, emg)
    cases = {"primary": wrong, "all_wrong_match": (pessimistic, wrong[1]),
             "rest": (wrong[0], rest)}
    results = {name: evaluate(counts, correct, case) for name, case in cases.items()}
    return dict(counts=counts, evidence_slots=2 * sum(c["eligible"] for c in counts.values()),
                scenarios=results, verdict="pass" if results["primary"]["independent_pass"] else "fail")


def main():
    verify("freeze.json")
    receipts = verify("inputs.json")
    names = [f"experiments/2026-12-21-ghost-confirm-{arm}/results/aggregate.json"
             for arm in ("p300", "emg")]
    require(set(receipts) == set(names))
    inputs = [json.loads((ROOT / path).read_bytes()) for path in names]
    import firewall_comparison as script
    require(Path(script.__file__).resolve() == ROOT / "tools/ghost/firewall_comparison.py")
    trace = script.replay(script.SCRIPT)
    counts = count_cases(script.SCRIPT, script.KEY, script.TIERS, trace)
    result = combine(counts, *inputs)
    result.update(scope="Counterfactual expected actions only. No paired participants or consent labels.",
                  python=platform.python_version(),
                  sha256_lf={name: sha(HERE / name) for name in ("run.py", "ledger.py", "freeze.json", "inputs.json")})
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
