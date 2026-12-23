"""Generated checks. No access to recordings, historical caches, GGUF or neural weights."""
from contextlib import nullcontext
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace as NS
from zipfile import ZipFile

import h5py
import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import control
import inputs
import recipes

runner = recipes.module("edit8_runner", HERE / "run.py")


@pytest.fixture
def scratch():
    with tempfile.TemporaryDirectory(dir=HERE) as d:
        yield Path(d)


def lp(n=3):
    return np.full((n, 41), -np.log(41), np.float32)


def test_projection_uses_only_eligible_sorted_validation(scratch):
    roster = [dict(session="sample", n_val_select=2, n_val_select_oov=0,
                   n_val_eval=2, n_val_eval_oov=1)]
    val = io.BytesIO()
    with h5py.File(val, "w") as groups:
        for key in "dbac":
            group = groups.create_group(key)
            if key != "b":  # OOV, no label to read
                group.attrs["sentence_label"] = key.upper() + "!"
    with ZipFile(io.BytesIO(), "w") as archive:
        archive.writestr("sample/data_val.hdf5", val.getvalue())
        archive.writestr("sample/data_train.hdf5", b"forbidden")
        archive.writestr("sample/data_test.hdf5", b"forbidden")
        opened = []
        read = archive.read

        def only(entry):
            opened.append(entry.filename)
            return read(entry)

        archive.read = only
        eligible = dict(val_select={"sample|val_select|0|L0", "sample|val_select|1|L0"},
                        val_eval={"sample|val_eval|1|L0"})
        refs = inputs.references(archive, roster, lambda t: (["AA"], True), eligible)
        assert opened == ["sample/data_val.hdf5"]
        assert [t for _, t, _ in refs["val_select"]] == ["a", "c"]
        assert refs["val_eval"][0][:2] == ("sample|val_eval|1|L0", "d")
        with pytest.raises(ValueError, match="split and decoder"):
            inputs.references(archive, roster, lambda t: pytest.fail("unauthorized label"),
                              dict(val_select=set()))
    path = scratch / "logits.npz"
    a, b = refs["val_select"]
    np.savez(path, **{b[0]: lp(4), a[0]: lp(2), "sample|val_eval|1|L0": np.array([None])})
    x, _, _, keys = inputs.frames(path, "val_select", [a, b])
    assert keys == [a[0], b[0]] and list(map(len, x)) == [2, 4]
    for bad in ([a, a], [a], [(a[0].replace("L0", "L1"), *a[1:]), b]):
        with pytest.raises(ValueError):
            inputs.frames(path, "val_select", bad)
    np.savez(path, **{a[0]: np.zeros_like(lp())})
    with pytest.raises(ValueError):
        inputs.frames(path, "val_select", [a])


def test_metadata_and_cpu(monkeypatch):
    meta = dict(run="m4-13-long0", checkpoint_sha256="bound", lookahead_bins=[0], which="dedicated_0",
                n_items=701, part="val_eval")
    inputs.metadata(meta, "m4-13", "val_eval", "bound")
    for change in (dict(checkpoint_sha256="stale"), dict(lookahead_bins=[1]), dict(n_items=700),
                   dict(which="shared"), dict(part="val_select"), dict(limit=701)):
        with pytest.raises(ValueError):
            inputs.metadata(meta | change, "m4-13", "val_eval", "bound")
    runner.check_env()
    for key in control.ENV:
        with monkeypatch.context() as m:
            m.setenv(key, "")
            with pytest.raises(ValueError):
                runner.check_env()


def test_project_cross_checks_both_sources_before_archive_access(scratch, monkeypatch):
    monkeypatch.setattr(inputs, "ROOT", scratch)
    monkeypatch.setattr(inputs, "COUNTS", {"val_select": 2, "val_eval": 2})
    monkeypatch.setattr(inputs, "WORDS", 2)
    monkeypatch.setattr(inputs, "ARCHIVE", "fixture.zip")
    sources, provenance = {}, {}
    roster = [dict(session="s", n_val_select=2, n_val_select_oov=0, n_val_eval=2, n_val_eval_oov=0)]
    for source, run in (("m4-12", "m4-12-fixed0"), ("m4-13", "m4-13-long0")):
        prov = provenance if source == "m4-12" else provenance.setdefault(source, {})
        src = sources[source] = {}
        for role, part in inputs.PARTS.items():
            prov[role] = dict(checkpoint_sha256=source)
            meta = dict(run=run, checkpoint_sha256=source, which="dedicated_0", lookahead_bins=[0],
                        n_items=2, part=part, parts=inputs.COUNTS)
            src[role + "_meta"] = scratch / f"{source}-{role}.json"
            src[role + "_meta"].write_text(json.dumps(meta))
            src[role] = scratch / f"{source}-{role}.npz"
            np.savez(src[role], **{f"s|{part}|{i}|L0": lp(i + 3) for i in range(2)})
    common = NS(DATA_ROOT=scratch, M413_OWN=scratch, SOURCES=sources)
    t15 = NS(CONFIG=dict(cmudict=None), load_cmudict=lambda _: {}, phonemize=lambda *a: (["AA"], True))
    val = io.BytesIO()
    with h5py.File(val, "w") as groups:
        for key in "abcd":
            groups.create_group(key).attrs["sentence_label"] = key
    with ZipFile(scratch / "fixture.zip", "w") as archive:
        archive.writestr("s/data_val.hdf5", val.getvalue())
    ids = ["s|val|0", "s|val|1"]
    ctl = inputs.hb.make_controls([lp(), lp(4)], ["b", "d"], seed=0, n_null=300, vocab_size=41)
    split = inputs.hb.split_definition("fixture", ids, ["b", "d"], ctl, licence="", rule="")
    split["id_sessions"] = [dict(session="s", n_val_eval=2)]
    files = {inputs.EXP / "2026-11-17-p15-03-f1-m4-13/results/results.json": dict(provenance=provenance),
             inputs.PREP / "results/prep.json": dict(sessions=roster), inputs.SPLIT: split}
    read = inputs.read
    monkeypatch.setattr(inputs, "read", lambda p: read(p) if p.parent == scratch else files[p])
    rows, keys, _, signature = inputs.project(common, t15)
    assert len(signature) == 64 and keys == ids
    assert rows["m4-13"][0][1] == ["a", "c"] and rows["m4-12"][1][1] == ["b", "d"]
    split["trials"][1]["text_sha256"] = "wrong"
    with pytest.raises(ValueError, match="benchmark split"):
        inputs.project(common, t15)
    np.savez(sources["m4-12"]["cal"], **{"s|val_select|1|L0": lp(), "s|val_select|2|L0": lp()})
    monkeypatch.setattr(inputs, "ZipFile", lambda *_: pytest.fail("early archive access"))
    with pytest.raises(ValueError, match="archive roster"):
        inputs.project(common, t15)


def test_admission_and_watchdog(scratch, monkeypatch):
    assert control.health(7, 16, 256, 3, 10, True) == "low-memory"
    assert control.health(7, 16, 256, 3, 10) == "running"
    assert control.health(8, 16, 6144, 3, 10) == "private-memory"
    assert control.health(8, 16, 400, 1, 10) == "low-disk"
    assert control.health(8, 16, 400, 3, 36 * 3600) == "time-limit"
    monkeypatch.setattr(control, "available", lambda: (10, 16))
    monkeypatch.setattr(control.shutil, "disk_usage", lambda _: NS(free=5 * control.GIB))
    m = control.Monitor(scratch, lambda: 256)
    assert m.tick(start=True) == "running"
    assert control.status(scratch, stop=True) == "stop requested"
    assert m.tick() == "stopped"
    assert control.Monitor(scratch, lambda: 256).tick() == "running"
    if sys.platform == "win32":
        with control.exclusive(scratch), pytest.raises(OSError), control.exclusive(scratch):
            pytest.fail("concurrent lock allowed")
        with control.exclusive(scratch):
            pass


@pytest.fixture
def synthetic_cli(scratch, monkeypatch):
    monkeypatch.setattr(control, "output", lambda: scratch)
    monkeypatch.setattr(control, "exclusive", lambda root: nullcontext())
    monkeypatch.setattr(control.Monitor, "active", lambda m: nullcontext())
    monkeypatch.setattr(inputs, "ROOT", scratch)
    for name in ("preprint1-audit", "p15-49"):
        marker = scratch / "derived" / name / "DONE"
        marker.parent.mkdir(parents=True)
        marker.touch()
    monkeypatch.setattr(recipes, "original", lambda: NS(t=None, k=NS(private_mb=lambda: 200),
                                                      previous=NS(clean=lambda v: v)))
    monkeypatch.setattr(inputs, "project", lambda *args: (None, [], None, "fixture"))


@pytest.mark.parametrize("family,eligible", [
    ("precision", True), ("updates", True), ("all", False), ("m4-12", False), ("m4-13", False),
])
def test_scheduling_through_cli(scratch, monkeypatch, synthetic_cli, family, eligible):
    # Exercise argument dispatch and actual ticks, then stop before any input work.
    class Checked(Exception):
        pass

    monkeypatch.setattr(control.shutil, "disk_usage", lambda _: NS(free=3 * control.GIB))

    def inspect(monitor):
        floor, cap, poll = (6.5, 2048, 3) if eligible else (8, 6144, 15)
        for total, minimum in ((32, floor), (40, 8 if eligible else 10)):
            for free, expected in ((minimum - .001, "low-memory"), (minimum, "running")):
                monkeypatch.setattr(control, "available", lambda: (free, total))
                assert monitor.tick(start=True) == expected
        monkeypatch.setattr(control, "available", lambda: (7.3, 32))
        assert monitor.tick(start=True) == ("running" if eligible else "low-memory")
        monkeypatch.setattr(control, "available", lambda: (10, 32))
        for start in (True, False):
            monitor.private_mb = lambda: cap - 1
            assert monitor.tick(start=start) == "running"
            monitor.private_mb = lambda: cap
            assert monitor.tick(start=start) == "private-memory"
        waits = []
        monitor.done = NS(wait=lambda seconds: waits.append(seconds) or True)
        monitor.watch()
        assert waits == [poll]
        raise Checked

    monkeypatch.setattr(control.Monitor, "active", inspect)
    with pytest.raises(Checked):
        runner.main(["run", family])


def test_single_family_retains_other_stops():
    def watch(free=7, total=32, private=1024, disk=2, elapsed=0):
        return control.health(free, total, private, disk, elapsed, single_non_llm=True)

    assert watch(free=4) == "running"
    assert watch(free=3.99) == "low-memory"
    assert watch(free=5, total=40) == "running"
    assert watch(free=4.99, total=40) == "low-memory"
    assert watch(private=0) == "private-memory"
    assert watch(disk=1.99) == "low-disk"
    assert watch(elapsed=36 * 3600) == "time-limit"


def test_normal_cli_rechecks_reference_before_resuming(scratch, monkeypatch, synthetic_cli):
    import compare
    monkeypatch.setattr(runner, "identity", lambda *args: "bound")
    calls = []

    def execute(r, family, edit, projected, ck):
        calls.append(edit)
        return {"edit": edit}

    monkeypatch.setattr(runner, "execute", execute)
    monkeypatch.setattr(compare, "compare", lambda family, before, after: {"effect": False})

    def fail(family, rows):
        raise ValueError("drift")

    monkeypatch.setattr(compare, "reference", fail)
    with pytest.raises(ValueError, match="drift"):
        runner.main(["run", "precision"])
    assert calls == [12] and not (scratch / "precision-8.json").exists()
    monkeypatch.setattr(compare, "reference", lambda family, before: calls.append("gate"))
    runner.main(["run", "precision"])
    runner.main(["run", "precision"])
    assert calls == [12, "gate", 8, "gate"]
    (scratch / "precision-8.json").write_text("invalid")
    monkeypatch.setattr(compare, "reference", fail)
    with pytest.raises(ValueError, match="drift"):
        runner.main(["run", "precision"])
    monkeypatch.setattr(runner, "identity", lambda *args: "changed")
    with pytest.raises(ValueError, match="checkpoint"):
        runner.main(["run", "precision"])


@pytest.mark.parametrize("drift_edit", [12, 8])
def test_asset_drift_after_final_row_retires_only_affected_setting(
        scratch, monkeypatch, synthetic_cli, drift_edit):
    import compare
    reference = compare._published("updates")
    current = "original"
    computed = []

    def updates(r, edit, data, work, step):
        nonlocal current
        result = {}
        for key, row in reference.items():
            def compute():
                computed.append((edit, key))
                return row

            result[key] = step(key, compute)
        if edit == drift_edit and len([e for e, _ in computed if e == edit]) == 4:
            current = "changed"
        return result

    monkeypatch.setattr(runner, "identity", lambda *args: current)
    monkeypatch.setattr(recipes, "decoder", lambda bt, edit: edit)
    monkeypatch.setattr(recipes, "updates", updates)
    fake = recipes.original()
    fake.bt = None
    monkeypatch.setattr(recipes, "original", lambda: fake)
    with pytest.raises(ValueError, match="asset drift"):
        runner.main(["run", "updates"])
    folder = scratch / f"updates-{drift_edit}-parts-0"
    assert (folder / "INVALID").exists() and len(list(folder.glob("*.json"))) == 4
    assert not (scratch / "updates-8.json").exists()
    assert not (scratch / "updates-comparison.json").exists()
    if drift_edit == 12:
        assert not any(e == 8 for e, _ in computed)
    current = "original"
    runner.main(["run", "updates"])
    runner.main(["run", "updates"])
    for edit in (12, 8):
        assert [k for e, k in computed if e == edit] == list(reference) * (2 if edit == drift_edit else 1)
    report = inputs.read(scratch / "updates-comparison.json")["payload"][2]
    assert report["reference_passed"] and report["n_decided"] == 16


def test_transient_drift_before_row_save_is_sticky(scratch):
    ck = control.Checkpoints(scratch, "ok", NS())
    with pytest.raises(ValueError, match="asset drift"), ck.setting("example", lambda: "bad") as unit:
        unit.step("row", lambda: 1)
    assert not (unit.root / "row.json").exists()
    with ck.setting("example", lambda: "ok") as resumed:
        assert resumed.root != unit.root
        assert resumed.step("row", lambda: 2) == 2


def test_interrupted_clean_setting_keeps_verified_rows(scratch):
    ck = control.Checkpoints(scratch, "ok", NS())
    with pytest.raises(RuntimeError), ck.setting("example", lambda: "ok") as unit:
        unit.step("row", lambda: 1)
        raise RuntimeError("interrupted")
    with ck.setting("example", lambda: "ok") as resumed:
        assert resumed.root == unit.root
        assert resumed.step("row", lambda: pytest.fail("recomputed verified row")) == 1


def test_language_module_digest_changes_binding(monkeypatch):
    r = recipes.original()
    lang = runner.EXP.parent / "src/fidetype/lang.py"
    monkeypatch.setattr(r.k, "sha256_file", lambda p: "00" * 32)
    before = runner.identity(r, "precision", "fixture")
    monkeypatch.setattr(r.k, "sha256_file", lambda p: ("11" if p == lang else "00") * 32)
    assert runner.identity(r, "precision", "fixture") != before


def test_atomic_retry_is_silent(scratch, monkeypatch, capsys):
    replace = control.os.replace
    attempts = []

    def held_once(src, dst):
        attempts.append(1)
        if len(attempts) == 1:
            raise PermissionError("private detail")
        replace(src, dst)

    monkeypatch.setattr(control.os, "replace", held_once)
    target = scratch / "checkpoint.json"
    control.save(target, {"ok": True})
    assert len(attempts) == 2 and inputs.read(target) == {"ok": True}
    captured = capsys.readouterr()
    assert captured.err == captured.out == ""


def test_interruption_and_corruption(scratch):
    state = control.Checkpoints(scratch, "v1", NS())
    with pytest.raises(ZeroDivisionError):
        state.step("arm", lambda: 1 / 0)
    assert not (scratch / "arm.json").exists()
    assert state.step("arm", lambda: 42) == 42
    record = inputs.read(scratch / "arm.json")
    record["payload"][2] = 1
    control.save(scratch / "arm.json", record)
    with pytest.raises(ValueError, match="checkpoint"):
        state.step("arm", lambda: 42)


def test_grounded_order_and_empty_output():
    r = recipes.original()
    pipe = NS(grounding=NS(apply=lambda items: (items[::-1], None)))

    def run(items):
        scored, _ = pipe.grounding.apply(items)
        pipe.last = dict(items=scored, base=items)
        return scored

    pipe.run = run

    def evaluate():
        pipe.run([])  # non-held controls do not touch pipe.last
        assert pipe.run([{"text": "a"}, {"text": "b"}])[0]["text"] == "b"
        assert pipe.last["items"][0]["text"] == "b"
        pipe.run([])
        assert pipe.last["items"] == []
        return dict(status="ok", wer=.5, sentence_acc=.5, top1_changed_vs_base=1)

    row = recipes.measured(pipe, evaluate, ["b", "a"], r.f, r.previous)
    assert (row["wer"], row["sentence_acc"], row["top1_changed_vs_base"]) == (1, 0, 0)
    assert row["sorted_wer"] == row["sorted_sentence_acc"] == row["wer_half_width"] == .5
    assert pipe.run is run


def test_update_dispatch_and_memory_ledger(scratch, monkeypatch):
    r = recipes.original()
    pair = (([lp()], ["a"], ["x"], ["cal"]), ([lp()], ["b"], ["y"], ["held"]))
    data = dict.fromkeys(("m4-12", "m4-13"), pair)
    fns, ledgers = [], []

    def check(s, user, dec, fn):
        assert dec["m4-13-rev"][1][-1] == ["held"]
        ledger = r.updates.ProvenanceLedger(scratch / "forbidden")
        assert r.updates.verify(None, expected_head=ledger.anchor()).ok
        fns.append(fn)
        ledgers.append(ledger)
        return dict(ledger_verify_ok=True, every_proposal_decided=True, guard_unchanged_on_reject=True)

    monkeypatch.setattr(r.updates, "run_one", check)
    rows = recipes.updates(r, None, data, scratch, lambda k, f: f())
    assert len(rows) == len(set(ledgers)) == 4 and len(set(fns)) == 1
    assert not list(scratch.iterdir())


def test_saved_cards_preserve_guards_and_protocol(scratch, monkeypatch):
    import compare
    r = recipes.original()
    refs = compare._published("m4-12")["p15-07"]
    expected = {spec["guard"]("t15"): refs[name]["llm"]["meta"]["guard_config_id"]
                for name, spec in r.b.SYSTEMS.items()}
    loads = []

    def load(path, decode_fn, **kw):
        loads.append(path)
        return NS(config=NS(frame_temperature=1.), config_id=expected[path],
                  decide=lambda x, **opts: NS(action="withhold", text=None))

    monkeypatch.setattr(r.b.ft, "load", load)
    sc = r.f.CachedScorer(None, recipes.Memo())
    pipe = NS(dec=NS(lex=NS(prons={})), scorer=sc, base_nbest=lambda x: [])
    held = ([lp(), lp(4)], ["a", "b"], [])
    ctl = r.b.HB.make_controls(*held[:2], seed=0, n_null=2, vocab_size=41)
    cards = recipes.cards(r.b, pipe, [1, 2], held, ctl, scratch)
    assert len(loads) == 6 and set(loads) == expected.keys()
    assert cards.keys() == refs.keys()
    for name, pair in cards.items():
        assert set(pair) == {"conservative", "llm"}
        for mode, card in pair.items():
            for k in ("schema", "protocol", "dataset", "rules", "system", "controls_run"):
                assert card[k] == refs[name][mode][k]
            assert card["controls_passed"]
            assert card["tracks"]["real"]["commit_rate"]["n"] == 2
    assert not list(scratch.iterdir())


def test_precision_adapter_and_word_point(scratch, monkeypatch):
    r = recipes.original()
    counts = scratch / "counts.json"
    counts.write_text("{}")
    monkeypatch.setitem(r.bt.CONFIG, "word_counts_cache", str(counts))
    monkeypatch.setattr(r.bt, "Decoders", lambda _, cfg: NS(wdec=NS(**cfg)))
    for edit in (12, 8):
        assert recipes.decoder(r.bt, edit).wdec.edit_penalty == edit
    with pytest.raises(ValueError):
        recipes.decoder(r.bt, 9)
    cal, held = ([lp()], ["a"], ["x"], ["cal"]), ([lp()], ["b"], ["y"], ["held"])

    def run_set(name, adapter):
        assert name == "t15"
        c, h, decoder, _, _ = adapter.data_t15()
        assert (c, h, decoder) == (cal[:3], held[:3], "fixture")
        with r.precision._staged(scratch / "decisions-t15.json") as out:
            out.write_text("synthetic")
        assert adapter.make_decode_fn is r.replay.make_decode_fn
        return {"ok": True}

    monkeypatch.setattr(r.precision, "run_set", run_set)
    assert recipes.precision(r, "fixture", {"m4-13": (cal, held)}, scratch)["ok"]
    assert not (scratch / "decisions-t15.json").exists()


def test_f2_generated_arms_and_resume(scratch, monkeypatch):
    r = recipes.original()
    r.f.NULL_TRIALS = r.h.P5["null_trials"] = 2
    monkeypatch.setattr(recipes, "language", lambda f: (
        f.CachedScorer(NS(score=lambda ts: [-2.] * len(ts)), recipes.Memo()),
        f.CachedRewriter(None, recipes.Memo())))
    monkeypatch.setattr(r.f, "stage_ground_prep", lambda *a: dict(tau=1., llm_weight=1., frame_temperature=1.))
    monkeypatch.setattr(r.f.Pipeline, "base_nbest", lambda self, x: [])
    single = []
    monkeypatch.setattr(r.variant, "variant_guard", lambda h, g, gate: single.append(1) or g)
    sheet = dict(config_id="fixture", commit_threshold=1., halluc=dict(base_config_id="fixture"))

    def guard(*args, decode_fn, **kw):
        def decide(x, **kwargs):
            decode_fn(x)
            return NS(action="withhold", text="", choices=[], p_top1=0., guard_risk=0., reason="")

        return NS(config_id="fixture", sheet=NS(to_dict=lambda: sheet, halluc=sheet["halluc"]),
                  config=NS(frame_temperature=1.), decide=decide, halluc_items={},
                  save=lambda p: p.write_text(json.dumps(dict(sheet=sheet))))

    monkeypatch.setattr(r.f.ft, "calibrate", guard)
    monkeypatch.setattr(r.f.ft, "load", guard)
    dec = NS(lex=NS(prons={}))
    item = ([lp(), lp(4)], ["fixturealpha", "fixturebeta"], ["x", "y"], ["a", "b"])
    data = {"m4-13": (item, item)}
    ck = control.Checkpoints(scratch, "bound", NS())
    for _ in range(2):
        with tempfile.TemporaryDirectory(dir=scratch) as d:
            rows = recipes.f2(r, "m4-13", dec, data, [], None, Path(d), ck.step)
            assert len(rows["p15-05"]["arms"]) == 8 and len(rows["p15-06"]["arms"]) == 18
            assert all(p.name.startswith("guard-") for p in Path(d).iterdir())
    assert len(single) == 8
    assert all("fixturealpha" not in p.read_text() for p in scratch.iterdir())
