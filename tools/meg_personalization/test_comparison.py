"""Generated SDK blocks only. No file access or private inventory."""
from copy import deepcopy
from dataclasses import replace
from itertools import product
import json
from pathlib import Path
import sys
import traceback
from zipfile import BadZipFile

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.meg_personalization import blocks as b, cohort, comparison as m  # noqa: E402


def roster():
    # One extra eligible alias, then single unpaired blocks.
    pools = {1000: (1, 2, 3, 18), 2048: (4, 5, 6, 7, 8, 9, 11, 12, 13, 15)}
    eligible = {hz: {(f"S{n}", day, part) for n in group for part in cohort.PAIR
                     for day in ("ses1", "ses2") if day == "ses1" or n in (1, 4, 5, 6)}
                for hz, group in pools.items()}
    for n in range(1, 26):
        if n in b.sb.EXCLUDED_SUBJECTS:
            continue
        hz = 1000 if n in pools[1000] else 2048
        for day in ("ses1", "ses2"):
            if sum(map(len, eligible.values())) < 57:
                eligible[hz].add((f"S{n}", day, "block1"))
    return eligible


@pytest.fixture
def generated():
    eligible = roster()
    base, examples = b.generated()
    rng = np.random.default_rng(416)
    cache, refs, plans = {}, {}, []
    for j, fold in enumerate(cohort.select(eligible)):
        for key in fold.identities():
            if key in cache:
                continue
            sub, day, part = key
            block = deepcopy(examples[0])
            d = block.sidecar
            folder = f"{int(sub[1:]):02d}_demo/{day[-1]}"
            log = f"MEG/logs/{sub}-session{day[-1]}_{part}_list1.mat"
            d.update(subject=sub, participant=b.run.person(sub), session=day, block=part)
            d["source"].update(session_dir=folder, fif=f"MEG/FIF/{folder}/{part}.fif", log=log,
                               sfreq_raw=float(fold.hz), duration_s=13.5, n_times_raw=fold.hz*27//2)
            d["qc"]["log_used"] = log
            # Five train trials per first block. Vary the test denominator by target.
            segs = d["segments"]
            for i in range(3):
                row = deepcopy(segs[4 if day == "ses2" and i < j else 2])
                row.update(trial_idx=6+i, start_sample=920+150*i, end_sample=1031+150*i)
                segs.append(row)
            d["n_times"] = 1350
            for field in ("n_meg_events", "n_log_events", "n_seq_pairs", "n_matched", "n_keys"):
                d["qc"]["alignment"][field] = 18
            block.data = rng.normal(size=(2, 1350)).astype(np.float16)
            cache[key] = block
            refs[key] = b.Expected(key, 9, 1350, *b.fingerprints(block))
        plans.append(replace(base, sources=fold.sources, target=fold.target, raw_hz=float(fold.hz),
                             shots=8, test_trials=2*(j+1), blocks=tuple(refs[k] for k in fold.identities())))
    return eligible, tuple(plans), cache


def test_four_real_comparisons_and_lazy_release(generated, monkeypatch):
    eligible, plans, cache = generated
    assert len(cache) == 34
    assert [len(p.sources) for p in plans] == [2, 9, 9, 9]
    assert all("S18" not in p.sources for p in plans)
    calls, reads, reports = [], [], []
    original, compare_blocks = b.run.fit, b.compare_blocks

    def fit(x, y, initial=None):
        calls.append(len(y))
        return original(x, y, initial)

    def record(*args):
        reports.append(compare_blocks(*args))
        return reports[-1]

    def load(key):
        if key[1] == "ses2":
            assert len(calls) == 3 * (len(reports) + 1)
        reads.append(key)
        return cache[key]

    monkeypatch.setattr(b.run, "fit", fit)
    monkeypatch.setattr(b, "compare_blocks", record)
    out = m.compare(eligible, plans, load, expected_sha256=m.manifest_digest(eligible, plans))
    assert reads == [ref.identity for p in plans for ref in p.blocks]
    assert calls == [40, 16, 16] + [180, 16, 16]*3
    assert out["targets"] == 4 and out["shots_per_target"] == 8
    assert out["test_trials"] == 20 and out["test_keys"] == 40
    assert out["paired_target_draws"] == 256
    rates = {k: np.array([r["arms"][k]["key_error_rate"] for r in reports])
             for k in ("frozen", "personal", "target_only")}
    for arm, values in rates.items():
        assert out["mean_target_key_error_rate"][arm] == pytest.approx(values.mean())
    assert rates["personal"].mean() != pytest.approx(np.average(rates["personal"], weights=[1, 2, 3, 4]))
    indices = np.array(list(product(range(4), repeat=4)))
    for control in ("frozen", "target_only"):
        draws = rates["personal"][indices].mean(axis=1) - rates[control][indices].mean(axis=1)
        result = out["paired_key_error_rate_deltas"]["personal_minus_" + control]
        assert result["mean"] == pytest.approx(draws.mean())
        assert result["empirical_95_range"] == pytest.approx(
            np.quantile(draws, [.025, .975], method="inverted_cdf"))
    encoded = json.dumps(out, allow_nan=False)
    assert not any(k[0] in encoded for k in cache)
    assert not any(r.data_sha256 in encoded for p in plans for r in p.blocks)
    assert "overlapping source pools" in out["limits"]


@pytest.mark.parametrize("case", ["pin", "eligibility", "partial", "order", "alias", "budget",
                                  "clock", "missing_source", "shared_count", "shared_pin", "channels",
                                  "duplicate_data", "block_order", "version", "test_count"])
def test_manifest_failure_before_any_access(generated, case):
    eligible, plans, _ = generated
    pin = m.manifest_digest(eligible, plans)
    p = plans[-1]
    refs = p.blocks
    if case == "pin":
        p = replace(p, test_trials=p.test_trials + 1)
    elif case == "eligibility":
        eligible[1000].remove(("S18", "ses1", "block1"))
    elif case == "partial":
        plans = plans[1:]
    elif case == "order":
        plans = plans[::-1]
        p = plans[-1]
    elif case == "alias":
        first = plans[0]
        assert b.run.person("S18") == b.run.person(first.target)
        plans = (replace(first, sources=("S18", first.sources[1])), *plans[1:])
    elif case == "budget":
        p = replace(p, shots=7)
    elif case == "clock":
        p = replace(p, raw_hz=1000.)
    elif case == "missing_source":
        p = replace(p, sources=p.sources[1:], blocks=refs[2:])
    elif case == "shared_count":
        p = replace(p, blocks=(replace(refs[0], trials=10), *refs[1:]))
    elif case == "shared_pin":
        p = replace(p, blocks=(replace(refs[0], metadata_sha256="a"*64), *refs[1:]))
    elif case == "channels":
        p = replace(p, channels=p.channels[::-1])
    elif case == "duplicate_data":
        p = replace(p, blocks=(*refs[:-1], replace(refs[-1], data_sha256=plans[0].blocks[-1].data_sha256)))
    elif case == "block_order":
        p = replace(p, blocks=refs[::-1])
    elif case == "version":
        p = replace(p, mne_version="other")
    else:
        p = replace(p, test_trials=True)
    plans = (*plans[:-1], p)
    if case != "pin":
        pin = m.manifest_digest(eligible, plans)
    with pytest.raises(ValueError):
        m.compare(eligible, plans, lambda _: pytest.fail("early access"), expected_sha256=pin)


@pytest.mark.parametrize("case", ["changed", "masked", "missing", "role", "person", "practice", "count", "short"])
def test_no_partial_result_or_role_drift(generated, case):
    eligible, plans, cache = generated
    p = plans[-1]
    ref = p.blocks[-1]
    block = cache[ref.identity]
    d = block.sidecar
    if case == "changed":
        block.data[0, 0] += 1
    elif case == "masked":
        block.data = np.ma.array(block.data, mask=False)
    elif case == "missing":
        del cache[ref.identity]
    elif case == "count":
        p = replace(p, test_trials=p.test_trials - 1)
    else:
        if case == "role":
            d["segments"][-1]["split"] = "train"
        elif case == "person":
            d["participant"] = "foreign"
        elif case == "practice":
            d["segments"][0]["is_training"] = False
        else:
            d["segments"].pop()
        p = replace(p, blocks=(*p.blocks[:-1], b.Expected(ref.identity, 9, 1350, *b.fingerprints(block))))
    plans = (*plans[:-1], p)
    with pytest.raises(ValueError) as exc:
        m.compare(eligible, plans, cache.__getitem__, expected_sha256=m.manifest_digest(eligible, plans))
    assert exc.value.__context__ is None


def test_roster_pin_covers_unselected_alias_and_mapping(generated, monkeypatch):
    eligible, plans, _ = generated
    pin = m.manifest_digest(eligible, plans)
    key = ("S18", "ses1", "block1")
    eligible[1000].remove(key)
    eligible[2048].add(key)
    with pytest.raises(ValueError):
        m.compare(eligible, plans, lambda _: pytest.fail("early access"), expected_sha256=pin)
    eligible[2048].remove(key)
    eligible[1000].add(key)
    person = b.run.participant_id
    monkeypatch.setattr(b.run, "participant_id", lambda n: "other" if n == 2 else person(n))
    with pytest.raises(ValueError):
        m.compare(eligible, plans, lambda _: pytest.fail("early access"), expected_sha256=pin)


def test_shared_block_checked_again_when_role_changes(generated):
    eligible, plans, cache = generated
    key = plans[1].blocks[-4].identity
    seen = 0

    def load(identity):
        nonlocal seen
        if identity == key:
            seen += 1
            if seen == 2:
                cache[key].data[0, 0] += 1
        return cache[identity]

    with pytest.raises(ValueError):
        m.compare(eligible, plans, load, expected_sha256=m.manifest_digest(eligible, plans))
    assert seen == 2


@pytest.mark.parametrize("role", ["calibration", "test"])
def test_impossible_last_fold_capacity_rejected_before_reads(generated, role):
    eligible, plans, cache = generated
    last = plans[-1]
    if role == "calibration":
        # Preserve agreement with every fold sharing the final target's first session.
        ids = {ref.identity for ref in last.blocks[-4:-2]}
        plans = tuple(replace(p, blocks=tuple(
            replace(ref, trials=5) if ref.identity in ids else ref for ref in p.blocks
        )) for p in plans)
    else:
        plans = (*plans[:-1], replace(last, test_trials=15))
    reads = []

    def load(key):
        reads.append(key)
        return cache[key]

    with pytest.raises(ValueError):
        m.compare(eligible, plans, load, expected_sha256=m.manifest_digest(eligible, plans))
    assert reads == []


@pytest.mark.parametrize("error", [BadZipFile, RuntimeError])
def test_private_loader_exception_has_no_public_chain(generated, error):
    eligible, plans, _ = generated

    def load(key):
        raise error("private-member-marker") from OSError("private-cause-marker")

    with pytest.raises(ValueError) as exc:
        m.compare(eligible, plans, load, expected_sha256=m.manifest_digest(eligible, plans))
    assert exc.value.__cause__ is None and exc.value.__context__ is None
    assert "private-" not in repr(exc.value) + "".join(traceback.format_exception(exc.value))
