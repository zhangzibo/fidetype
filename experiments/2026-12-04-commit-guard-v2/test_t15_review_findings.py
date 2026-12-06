"""Whole-runner review regressions. Every input is generated in the CPU fixtures."""

import copy
import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_harm_detection import row, save_run
from test_ht_policy_scenarios import S, generated_branch
from test_t15_inputs import cg2, inputs
from test_t15_summary import cache_run, command, summaries

E = cg2.E
ORIGINAL_MODEL_LOADER = cg2.Ctx.ensure_model


@pytest.mark.parametrize("exposures", [[0, 0, 0], [12, 0, 0]])
def test_unpublished_ht_without_frozen_evidence(inputs, exposures):
    _, out = inputs
    selected = "a" * 64
    rows = []
    for day, n in enumerate(exposures, 39):
        p = row(f"S{day}", rollback=(day == 39 and n == 0))
        p.update(harmful_phase_c_items=n, floor_only_harm=None,
                 harm_challenger={"offered": True, "accepted": True} if day == 39 else None)
        rows.append(p)
    save_run(out, "HT", 3, rows, post_start="S39", ht_accepted_session="S39", harm_sha256=selected)
    save_run(out, "FB", 3, [row(p["session"]) for p in rows])
    E.save_json({"seeds": {"s3": {"status": "ok", "chosen": {"sha256": selected}}}}, out / "harm" / "harm.json")
    assert command("summary", out) == cg2.REFUSED and not any(p.exists() for p in summaries(out))
    with pytest.raises(cg2.SummaryConflict):
        cg2.completed_run(out / "runs/HT-U1-s3/result.json", "HT", selected)


@pytest.mark.parametrize("both_absent", [True, False])
def test_hx_digest_on_cache_reuse_summary_and_restoration(inputs, both_absent):
    _, out = inputs
    selected = "a" * 64
    save_run(out, "HX", 3, [row("S39")], post_start=None, harm_sha256=selected,
             h_id={"ledger_verify_ok": True, "harm_hash_checked": True})
    E.save_json({"seeds": {"s3": {"status": "ok", "chosen": {"sha256": selected}}}}, out / "harm" / "harm.json")
    assert command("summary", out) == cg2.DONE_OK
    private, public = summaries(out)
    report = E.read_json(private)
    cache = out / "runs/HX-U1-s3/result.json"
    E.save_json(dict(E.read_json(cache), harm_sha256="0" * 64), cache)
    with pytest.raises(cg2.SummaryConflict):
        cg2.completed_run(cache, "HX", selected)
    assert command("summary", out) == cg2.REFUSED
    assert E.read_json(private) == E.read_json(public) == report
    report.update(status="cap", stop="cap")
    report["runs"]["HX-U1-s3"]["harm_sha256"] = None if both_absent else "0" * 64
    if both_absent:
        report["harm_stage"]["seeds"]["s3"]["chosen"]["sha256"] = None
    snapshot = out / "terminal.json"
    E.save_json(report, snapshot)
    survivor = snapshot.read_bytes()
    private.unlink()
    public.unlink()
    for stage in ("summary", "all"):
        assert command(stage, out) == cg2.REFUSED and not public.exists() and not private.exists()
        assert snapshot.read_bytes() == survivor


@pytest.mark.parametrize("changed", ["start_guard.json", "final.pt"])
def test_replacement_after_preflight_records_hash_fault(inputs, monkeypatch, changed):
    cfg, out = inputs
    path = next(cg2.resolve(k) for k in cfg["frozen"]["sha256"] if Path(k).name == changed)
    # The scratch input passes the registered digest check. Replace it at model preparation.
    def prepare(ctx, ckpt):
        path.write_bytes(b"replacement")
        if changed == "final.pt":
            ORIGINAL_MODEL_LOADER(ctx, ckpt)

    monkeypatch.setattr(cg2.Ctx, "ensure_model", prepare)
    monkeypatch.setattr(cg2.Ctx, "ensure_route", lambda self: None)
    monkeypatch.setattr(cg2, "stage_job", lambda ctx, *args, **kwargs: ctx.load_guard())
    assert command("all", out) == cg2.DATA_STOP
    report = E.read_json(summaries(out)[0])
    assert (out / "FAULT").is_file() and report["core"]["label"] == "X"
    assert "SHA-256" in report["fault"] and changed in report["fault"]


def test_missing_selected_decoder_records_recoverable_x(generated_branch, tmp_path):
    source, _, harm = generated_branch
    ctx = copy.copy(source)
    ctx.out, ctx.cfg = tmp_path, dict(source.cfg, seeds=[2])
    shutil.copytree(cg2.branch_dir(source.out, 2), cg2.branch_dir(ctx.out, 2))
    for arm in ("F", "FB", "HX0"):
        cache_run(ctx.out, 2, 500, arm=arm)
    E.save_json({"seeds": {"s2": {"status": "ok", "chosen": {"path_name": "absent.pt", "sha256": harm["sha256"]}}}},
                tmp_path / "harm/harm.json")
    clock = E.Clock(tmp_path / "gpu_clock.json")
    clock.save()
    code = cg2.run_job(ctx, clock, None, S.GRID, speed=E.Speed())
    assert code == cg2.DATA_STOP
    path = tmp_path / "summary.json"
    original = path.read_bytes()
    report = json.loads(original)
    assert report["core"]["label"] == "X" and "absent.pt" in report["fault"]
    assert report["fault"] in (tmp_path / "FAULT").read_text()
    path.unlink()
    cg2.stage_summary(ctx, None)
    assert path.read_bytes() == original


def test_original_guard_bytes_at_library_load(generated_branch, tmp_path, monkeypatch):
    source, _, _ = generated_branch
    ctx = copy.copy(source)
    ctx.guard_dir = tmp_path
    original = source.guard_dir / "start_guard.json"
    path = tmp_path / original.name
    path.write_bytes(original.read_bytes())
    ctx.cfg = dict(source.cfg, frozen={"sha256": {str(path): cg2.sha256_file(path)}})
    load = cg2.ft.load

    def load_after_replacement(snapshot, **kwargs):
        path.write_bytes(b"changed after verification")
        assert snapshot.read_bytes() == original.read_bytes()
        return load(snapshot, **kwargs)

    monkeypatch.setattr(cg2.ft, "load", load_after_replacement)
    assert ctx.load_guard().config_id


def test_checked_branch_bytes_used_after_source_replacement(generated_branch, tmp_path, monkeypatch):
    source, _, _ = generated_branch
    ctx = copy.copy(source)
    ctx.out = tmp_path
    bd = cg2.branch_dir(tmp_path, 2)
    shutil.copytree(cg2.branch_dir(source.out, 2), bd)
    registered = E.read_json(bd / "branch.json")["hash"]
    hash_dir = cg2.dir_hash

    def hash_then_replace(snapshot):
        digest = hash_dir(snapshot)
        (bd / "ckpt/state.pt").write_bytes(b"changed")
        (bd / "ckpt/live_guard.json").write_bytes(b"changed")
        return digest

    def restore(snapshot, state):
        assert hash_dir(snapshot) == registered
        assert snapshot != bd / "ckpt" and state["rows"][-1]["session"] == "S10"

    monkeypatch.setattr(cg2, "dir_hash", hash_then_replace)
    digest, _ = cg2.verified_branch(ctx, 2, restore)
    assert digest == registered


@pytest.mark.parametrize("refuse", [True, False])
def test_paired_private_block_scores(generated_branch, tmp_path, monkeypatch, refuse):
    ctx, settings, harm = generated_branch
    run = cg2.Run2(ctx, "HT", "U1", 2, settings, [E.SessionSpec(39)], tmp_path / "ht", harm=harm)
    original = run.update_gate
    expected = []

    def gate(lp_ch, lp_cp, cp, items, day, session):
        other = run.views(lp_ch, ctx.cfg["loop"]["offer_k"])
        expected.extend(zip(cp, other))
        decision = original(lp_ch, lp_cp, cp, items, day, session)
        return dict(decision, passed=False) if refuse else decision

    monkeypatch.setattr(run, "update_gate", gate)
    result = run.run()
    assert result["per_session"][0]["harm_challenger"]["accepted"] is (not refuse)
    records = [json.loads(s) for s in (run.out / "items/S39.jsonl").read_text().splitlines()]
    block = [r for r in records if r["phase"] == "B"]
    assert len(block) == len(expected) == 45
    for r, (champ, challenger) in zip(block, expected):
        assert r["version_role"] == "champion" and r["alt_role"] == "challenger" and r["alt_version"] == "faulty"
        for prefix, view in (("", champ), ("alt_", challenger)):
            assert r[prefix + "mono"] == E.jsonable(view["mono"])
            assert r[prefix + "risk_parts"] == E.jsonable(view["risk_parts"])
            assert "low_evidence_frac" in r[prefix + "risk_parts"]
            assert r[prefix + "gate_ok"] is cg2.gate_ok(run.loop, view)
        assert {"lambda_session", "lam_aci", "e_wealth"} <= r.keys()
    for r in (r for r in records if r["phase"] == "C"):
        assert {r["shown"], r["alt_version"]} == {r["champion_version"], r["challenger_version"]}
        assert all(k in r for k in ("alt_risk_parts", "alt_gate_ok", "aci_lambda_before", "aci_lambda_after"))
