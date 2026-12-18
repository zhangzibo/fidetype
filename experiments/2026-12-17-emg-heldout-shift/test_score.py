"""Generated opaque rosters and flags only."""

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

SCRIPT = Path(__file__).with_name("score.py")
spec = importlib.util.spec_from_file_location("shift_score", SCRIPT)
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def session(user, name, n):
    return dict(user=user, session=name, prompts=[f"{name}-{i}" for i in range(n)])


def fixture(n=20):
    roster = {role: [session("old", role, 1)] for role in S.HISTORY}
    roster["margin"] = [session("old", "margin-a", 1), session("old", "margin-b", 1)]
    roster.update(mode="held_out_users", calibration=[session("u", "c", 8)],
                  test=[session("u", "t", n)])
    evidence = {"draws": [], "roster_sha256": sha(json.dumps(roster).encode())}
    for k in range(1, 41):
        seed = int(sha(f"p11-18|emg|cal|{k}".encode())[:8], 16)
        perm = np.random.default_rng(seed).permutation(8).tolist()
        pair = {"k": k}
        for name, level in (("S", .0455), ("S2", .0314)):
            pair[name] = dict(status="guard", seed=seed, ltt_alpha=level,
                              draw_info=dict(split=[2, 3, 3], distinct_per_part=[2, 3, 3],
                                             sha_desired=sha(json.dumps(perm).encode())[:16]),
                              ltt={f"c-{i}": [j == 0, False] for j, i in enumerate(perm[-3:])},
                              test={f"t-{i}": [False, False] for i in range(n)})
        evidence["draws"].append(pair)
    return roster, evidence


def run(roster, evidence):
    raw = json.dumps(roster).encode()
    return S.score(raw, sha(raw), evidence)


def wrong(draw, name, n):
    for i in range(n):
        draw[name]["test"][f"t-{i}"] = [True, False]


def test_all_prompts_and_exact_boundary():
    r, e = fixture()
    for d in e["draws"]:
        wrong(d, "S", 1)
        d["S"]["test"]["t-1"] = [True, True]
    out = run(r, e)
    a = out["arms"]["S"]
    assert a["mean_test_rate"] == .05 and a["mean_commits"] == 2
    assert a["mean_ltt_rate"] == 1 / 3 and a["above_alpha"] == 0
    assert a["above_ltt_alpha"] == 40 and a["prompt_decisions"] == 800
    assert out["comparison"] == "both" and out["paired_above"]["mcnemar_two_sided"] == 1


def test_original_sizes_and_two_sided_discordance():
    assert S.partition(list(range(1224)), 1)[1] == [306, 459, 459]
    r, e = fixture(1221)
    for i, pair in enumerate(e["draws"]):
        wrong(pair, "S", 62 if i < 4 else 61)
        wrong(pair, "S2", 62 if i in (0, 4) else 61)
    out = run(r, e)
    assert out["arms"]["S"]["above_alpha"] == 4
    assert out["arms"]["S2"]["above_alpha"] == 2
    assert out["paired_above"] == dict(S_only=3, S2_only=1, mcnemar_two_sided=.625)


def test_different_user_sizes_pool_by_prompt():
    r, e = fixture(19)
    r["test"].append(session("v", "vtest", 1))
    r["calibration"][0]["prompts"].pop()
    r["calibration"].append(dict(user="v", session="vcal", prompts=["c-7"]))
    e["roster_sha256"] = sha(json.dumps(r).encode())
    for d in e["draws"]:
        for name in S.LEVELS:
            d[name]["test"]["vtest-0"] = [True, False]
    assert run(r, e)["arms"]["S2"]["mean_test_rate"] == .05


@pytest.mark.parametrize("k,expected", [(1, "both"), (4, "both"), (5, "S2"), (6, "S2")])
def test_exceedance_and_pairing(k, expected):
    r, e = fixture()
    for d in e["draws"][:k]:
        wrong(d, "S", 2)
    e["draws"].reverse()
    out = run(r, e)
    assert out["comparison"] == expected
    assert out["arms"]["S"]["above_fraction"] == k / 40
    assert out["paired_above"] == dict(S_only=k, S2_only=0, mcnemar_two_sided=2 / 2**k)


def test_no_excess_claim_without_unadjusted_baseline():
    r, e = fixture()
    for pair in e["draws"]:
        wrong(pair, "S", 1)
    wrong(e["draws"][0], "S", 2)
    out = run(r, e)
    s, s2 = out["arms"]["S"], out["arms"]["S2"]
    assert s["mean_test_rate"] == 41 / 800 and s["above_alpha"] == 1
    assert s["assumption"] == "fails" and out["comparison"] == "S2"
    assert s2["mean_commits"] == 0 and s2["above_alpha"] == 0
    assert s2["assumption"] == "not contradicted"
    assert "excess" not in json.dumps(out)


def test_mean_can_fail_with_only_one_exceedance():
    r, e = fixture()
    for d in e["draws"]:
        wrong(d, "S2", 1)
    wrong(e["draws"][0], "S2", 2)
    out = run(r, e)
    assert out["comparison"] == "S"
    assert out["arms"]["S2"]["above_alpha"] == 1
    for d in e["draws"]:
        wrong(d, "S", 2)
    assert run(r, e)["comparison"] == "neither"


def test_refusal_not_zero_or_dropped():
    r, e = fixture()
    d = e["draws"][0]["S"]
    d["status"] = "refused"
    del d["test"], d["ltt"]
    wrong(e["draws"][1], "S", 2)
    out = run(r, e)
    assert out["comparison"] == "incomplete" and "paired_above" not in out
    a = out["arms"]["S"]
    assert a["refused"] == 1 and a["mean_test_rate"] == 2 / (39 * 20)
    assert a["above_fraction"] == 1 / 39 and a["assumption"] == "incomplete"


@pytest.mark.parametrize("role", [*S.HISTORY, "calibration"])
@pytest.mark.parametrize("field", ["session", "prompts"])
def test_no_reuse_in_either_mode(role, field):
    r, e = fixture()
    r["test"][0][field] = r[role][0][field]
    for mode in ("new_sessions", "held_out_users"):
        r["mode"] = mode
        e["roster_sha256"] = sha(json.dumps(r).encode())
        with pytest.raises(ValueError, match="reused"):
            run(r, e)


def test_new_sessions_allow_returning_users_only_with_separate_sessions():
    r, e = fixture()
    for role in ("calibration", "test"):
        r[role][0]["user"] = "old"
    e["roster_sha256"] = sha(json.dumps(r).encode())
    with pytest.raises(ValueError, match="seen user"):
        run(r, e)
    r["mode"] = "new_sessions"
    e["roster_sha256"] = sha(json.dumps(r).encode())
    assert run(r, e)["comparison"] == "both"
    r["test"][0]["user"] = "different"
    with pytest.raises(ValueError, match="unpaired"):
        run(r, e)


@pytest.mark.parametrize("fault", ["order", "seed", "level", "missing", "duplicate", "pin", "label",
                                  "flag", "extra", "ltt", "test", "resample", "split", "missing_arm"])
def test_reject_bad_pairs(fault):
    r, e = fixture()
    d = e["draws"][-1]["S2"]
    if fault == "order":
        d["draw_info"]["sha_desired"] = "0" * 16
    if fault == "seed":
        d["seed"] += 1
    if fault == "level":
        d["ltt_alpha"] = .0315
    if fault == "missing":
        e["draws"].pop()
    if fault == "duplicate":
        e["draws"][-1]["k"] = 1
    if fault == "pin":
        e["roster_sha256"] = "0" * 64
    if fault == "label":
        d["test"]["t-1"] = [False, True]
    if fault == "flag":
        d["test"]["t-1"] = [1, 0]
    if fault == "extra":
        d["text"] = "fixture"
    if fault == "ltt":
        d["ltt"]["t-1"] = d["ltt"].pop(next(iter(d["ltt"])))
    if fault == "test":
        d["test"].pop("t-1")
    if fault == "resample":
        d["draw_info"]["distinct_per_part"][1] = 2
    if fault == "split":
        d["draw_info"]["split"] = [3, 2, 3]
    if fault == "missing_arm":
        del e["draws"][-1]["S2"]
    with pytest.raises(ValueError):
        run(r, e)


def test_entry(tmp_path):
    r, e = fixture()
    raw = json.dumps(r).encode()
    (tmp_path / "r").write_bytes(raw)
    path = tmp_path / "e"
    path.write_text(json.dumps(e), encoding="ascii")

    def cli(pin):
        return subprocess.run([sys.executable, "-I", "-B", str(SCRIPT.resolve()), "r", "e",
                               "--roster-sha256", pin], cwd=tmp_path, capture_output=True, text=True)

    ok = cli(sha(raw))
    assert ok.returncode == 0 and json.loads(ok.stdout)["comparison"] == "both"
    assert "t-1" not in ok.stdout
    assert cli("0" * 64).returncode == 2
    for pair in e["draws"]:
        d = pair["S2"]
        d["status"] = "refused"
        del d["test"], d["ltt"]
    path.write_text(json.dumps(e), encoding="ascii")
    incomplete = cli(sha(raw))
    assert incomplete.returncode == 3
    assert json.loads(incomplete.stdout)["arms"]["S2"]["guards"] == 0
    path.write_text('{"draws":[],' + json.dumps(e)[1:], encoding="ascii")
    fail = cli(sha(raw))
    assert fail.returncode == 2 and not fail.stdout and "t-1" not in fail.stderr
