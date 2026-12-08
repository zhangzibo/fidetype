"""Generated reciprocal swaps. Historical flag files never enter the new scorer."""
import hashlib
import json
from math import comb
from pathlib import Path

import pytest

from fidetype.benchmark import hallucination as old
from fidetype.benchmark import hallucination_v03 as new
from fidetype.utils.binomial import binom_cdf, cp_upper


def files(tmp_path, *, n, wrong):
    blocks = [[f"a{i}", f"b{i}"] for i in range(n)]
    reg = {"admitted": True, "protocol": new.PROTOCOL, "design": new.DESIGN, "system": "generated",
           "dataset": "artificial", "blocks": blocks, "independent_unit_ids": [f"block{i}" for i in range(n)]}
    path = tmp_path / "registration.json"
    path.write_bytes(json.dumps(reg).encode())
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    ids = [i for block in blocks for i in block]
    records = []
    for i, trial in enumerate(ids):
        donor = i ^ 1
        records.append(old.Record("real", i, i, i, "commit", trial, trial))
        action = "commit" if i < 2*wrong else "abstain"
        records.append(old.Record("swapped", i, i, donor, action, ids[donor], trial, ids[donor]))
    doc = new.from_records(path.read_bytes(), digest, ids, reversed(records), dataset=reg["dataset"], system=reg["system"])
    outcomes = tmp_path / "outcomes.json"
    outcomes.write_bytes(json.dumps(doc).encode())
    return [str(path), str(outcomes), "--registration-sha256", digest], outcomes, doc


@pytest.mark.parametrize(("wrong", "absolute"), [(0, old.PASS), (20, old.FAIL)])
def test_cli_separates_absolute_risk_from_relative_suppression(tmp_path, capsys, wrong, absolute):
    args, _, _ = files(tmp_path, n=150, wrong=wrong)
    new.main(args)
    card = json.loads(capsys.readouterr().out)
    assert card["n_trials"] == 300 and card["n_blocks"] == 150
    assert all(d["paired"]["verdict"] == old.PASS for d in card["directions"])
    assert card["absolute_verdict"] == card["verdict"] == absolute


def test_admission_and_order_before_scoring(tmp_path):
    args, outcomes, doc = files(tmp_path, n=3, wrong=1)
    with pytest.raises(ValueError, match="digest"):
        new.main([args[0], str(tmp_path / "never-opened"), args[2], "unapproved"])
    doc["rows"].reverse()
    outcomes.write_text(json.dumps(doc))
    with pytest.raises(ValueError, match="reciprocal"):
        new.main(args)
    del doc["registration_sha256"]
    outcomes.write_text(json.dumps(doc))
    with pytest.raises(ValueError, match="unbound"):
        new.main(args)
    reg = json.loads(Path(args[0]).read_bytes())
    reg["independent_unit_ids"] = ["duplicate"] * 3
    data = json.dumps(reg).encode()
    with pytest.raises(ValueError, match="distinct registered"):
        new.admission(data, hashlib.sha256(data).hexdigest())


def test_observed_assignments_override_claimed_metadata(tmp_path):
    args, outcomes, doc = files(tmp_path, n=2, wrong=0)
    raw = Path(args[0]).read_bytes()
    ids = [row["source"] for row in doc["rows"]]
    real = [old.Record("real", i, i, i, "commit", key, key) for i, key in enumerate(ids)]
    self_swaps = [old.Record("swapped", i, i, i, "abstain", None, key, key) for i, key in enumerate(ids)]
    def reduce(rows, roster=ids):
        return new.from_records(raw, args[-1], roster, rows, dataset="artificial", system="generated")
    with pytest.raises(ValueError, match="assignment"):
        reduce(real+self_swaps)
    with pytest.raises(ValueError, match="duplicate"):
        reduce(real+[real[0]])
    with pytest.raises(ValueError, match="roster"):
        reduce(real+self_swaps, list(reversed(ids)))
    with pytest.raises(ValueError, match="missing"):
        reduce(real)
    forged = old.to_outcomes(real+self_swaps, dataset="artificial", system="generated",
                            meta={"registration_sha256": args[-1], "source_ids": ids,
                                  "swap_donor_ids": [ids[i ^ 1] for i in range(len(ids))]})
    outcomes.write_text(json.dumps(forged))
    with pytest.raises(ValueError, match="outcomes differ"):
        new.main(args)


@pytest.mark.parametrize("version", ["0.1", "0.2"])
def test_legacy_card_reader(version):
    folder = Path(__file__).resolve().parents[1] / "benchmark" / "results" / f"halluc-v{version}"
    card = json.loads(next(iter(sorted(folder.glob("*.card.json")))).read_bytes())
    assert card["protocol"] == f"fidetype.halluc/{version}"
    assert old.summary_line(card)


def probability(n, k, p):
    return comb(n, k) * p**k * (1-p)**(n-k)


def test_exact_dependence_and_one_sided_coverage():
    # Both directions share a block-level Bernoulli outcome. At the ratio
    # boundary the active blocks are swapped-only with probability 1/3.
    # 18 active rows is a published activity count, not a historical verdict.
    n, p = 9, 1/3
    def false_pass(repeats):
        return sum(probability(n, k, p) for k in range(n+1)
                   if old.paired_swap_test("1"*int((n-k)*repeats)+"0"*(k*repeats),
                                           "0"*int((n-k)*repeats)+"1"*(k*repeats))["verdict"] == old.PASS)
    assert false_pass(2) == pytest.approx(0.1430676218)
    assert false_pass(1) == pytest.approx(0.0260122949)

    # Source-vertex model: each trial independently has a Bernoulli latent
    # marker. Both directions commit unsupported when either vertex has it.
    # Choose its probability as 1-sqrt(.95), so each direction's risk is .05.
    n = 100
    def abs_error(repeats, tail):
        return sum(probability(n, k, .05) for k in range(n+1)
                   if binom_cdf(repeats*k, repeats*n, .05) < tail)
    assert abs_error(2, .05) == pytest.approx(.1182629812)
    assert abs_error(1, .025) == pytest.approx(.0059205292)

    # Unequal directional risks with positive within-block dependence.
    # Multinomial cells: both .02, reverse only .06, neither .92.
    upper = [cp_upper(k, n, .025) for k in range(n+1)]
    miss = 0.
    for both in range(n+1):
        for reverse_only in range(n-both+1):
            if (upper[both] + upper[both+reverse_only])/2 < .05:
                miss += (probability(n, both, .02)
                         * probability(n-both, reverse_only, .06/.98))
    assert miss <= .05
