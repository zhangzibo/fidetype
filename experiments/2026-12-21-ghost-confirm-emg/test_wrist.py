"""Generated-only checks for the locked offline replay."""
import hashlib
import importlib.util
import io
import json
import math
from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

import numpy as np
import pytest

spec = importlib.util.spec_from_file_location("_g422_test_runner", Path(__file__).with_name("run.py"))
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)
w = run.w


def test_uci_causal_hold_duplicate_clock_and_cutoff():
    t = np.array([401, 401, 407, 440])
    data = np.column_stack([t, np.repeat(np.arange(4)[:, None], 8, axis=1), [1, 2, 3, 4]])
    x, ok, labels = run.uci_grid(data)
    np.testing.assert_array_equal(labels, [2, 2, 3, 3, 3, 3, 3, 3])
    np.testing.assert_array_equal(x[:, 0], labels - 1)
    np.testing.assert_array_equal(ok, [True] * 7 + [False])
    data[2, 0] = 406
    assert run.uci_grid(data)[1][6]  # age exactly 25 ms
    data[0, -1] = 8
    with pytest.raises(w.Invalid):
        run.uci_grid(data)


@pytest.mark.parametrize("unit", [1, 1000, 10**6, 10**9])
@pytest.mark.parametrize("n", [13000, 14000, 15000])
def test_external_time_units_and_buffers(unit, n):
    t = np.arange(n) * (unit / 200)
    t[1001:1021] = t[1000]
    data = np.column_stack((t, np.arange(n)))
    x, valid, duration = run.native(data)
    np.testing.assert_array_equal(x[:, 0], np.arange(1000, min(13000, n - 1000)))
    assert np.flatnonzero(~valid).tolist() == [21]
    assert duration == pytest.approx((n - 1) / 200)
    data[-1, 0] *= 1.06
    with pytest.raises(w.Invalid, match="clock"):
        run.native(data)


def test_external_gap_boundary_and_duration_gate():
    data = np.arange(14000)[:, None] / 200
    data[1201:1220] = 6
    data[1401:1421] = 7
    assert np.flatnonzero(~run.native(data)[1]).tolist() == [421]
    with pytest.raises(w.Invalid, match="duration"):
        run.native(data[:12999])


@pytest.mark.parametrize("unit", [1, 1000, 10**6, 10**9])
@pytest.mark.parametrize("over", [False, True])
def test_csv_exact_100_ms_batches_and_sub_float_excess(unit, over):
    # Twenty rows per timestamp. The optional extra gap rounds away in float64.
    times = [Decimal(i // 20) * unit / 10 for i in range(14000)]
    if over:
        times[2000] += Decimal("1e-18") * unit
        assert float(times[2000]) == float(times[2001])
        times[2000:2020] = [times[2000]] * 20
    header = "TimeStamp," + ",".join(f"emg{i}" for i in range(1, 9))
    lines = [str(t) + (",1" if i % 2 else ",0") * 8 for i, t in enumerate(times)]
    raw = io.BytesIO()
    with ZipFile(raw, "w") as z:
        z.writestr("clock.csv", "\n".join([header, *lines]))
    with ZipFile(raw) as z:
        x, valid, _ = run.native(run.table(z, "clock.csv", header))
    assert x.dtype == np.float64
    assert np.flatnonzero(~valid).tolist() == ([1000] if over else [])
    features, ok = w.windows(x, valid)
    stats = w.exposure([episode("typing", features, ok)])
    assert stats["usable_seconds"] == (58.7 if over else 59.4)


@pytest.mark.parametrize("bad", ["header", "nonfinite", "order", "width"])
def test_malformed_tables(bad):
    header = "a,b"
    rows = {"header": "x,b\n0,1\n1,2", "nonfinite": "a,b\n0,nan\n1,1",
            "order": "a,b\n4,2\n3,1", "width": "a,b\n0,1,2\n1,2,3"}
    raw = io.BytesIO()
    with ZipFile(raw, "w") as z:
        z.writestr("data", rows[bad])
    with ZipFile(raw) as z, pytest.raises(ValueError):
        run.table(z, "data", header)


def test_windows_reference_invariances_and_exclusions():
    rng = np.random.default_rng(14)
    x = rng.normal(size=(219, 8))
    x[:, 0] = 0.1
    valid = np.ones(len(x), bool)
    valid[100] = False
    features, use = w.windows(x, valid)
    assert use.tolist() == [True, False, False, False, False, False]
    r = x[:100].std(axis=0)
    r[0] = 0
    d = np.linalg.norm(np.diff(x[:100], axis=0), axis=0) / np.sqrt(99)
    expected = np.r_[np.sort(r) / r.sum(), np.sort(np.divide(d, r, out=np.zeros(8), where=r > 0))]
    np.testing.assert_allclose(features[0], expected, atol=1e-14)
    changed = 7.2 * x[:, rng.permutation(8)] * rng.choice([-1, 1], 8)
    np.testing.assert_allclose(w.windows(changed, valid)[0], features, atol=1e-14)
    x[:] = 0.1
    assert not w.windows(x, ~valid)[1].any()
    assert not w.windows(x, np.ones_like(valid))[1].any()


def episode(kind, q, valid=None, person=0, series=1):
    return w.Episode(person, series, kind, np.asarray(q),
                     np.ones(len(q), bool) if valid is None else np.asarray(valid, bool))


def test_balanced_ridge_matches_augmented_least_squares():
    rng = np.random.default_rng(22)
    x = rng.normal(size=(24, 16))
    x[:, 0] = 4
    x[7] = 1e6
    valid = np.arange(24) != 7
    episodes = [episode("extension", x[:4]), episode("other", x[4:], valid[4:])]
    score = w.fit(episodes)
    y = (np.arange(24)[valid] < 4).astype(float)
    z = np.c_[(x - x[valid].mean(0)) / np.maximum(x[valid].std(0), 1e-6), np.ones(len(x))]
    weights = np.sqrt(np.where(y, 0.5 / 4, 0.5 / 19))
    design = np.vstack((z[valid] * weights[:, None], np.c_[np.eye(16) * .1, np.zeros(16)]))
    coef = np.linalg.lstsq(design, np.r_[y * weights, np.zeros(16)], rcond=None)[0]
    actual = np.concatenate([score(e) for e in episodes])
    np.testing.assert_allclose(actual[valid], z[valid] @ coef, atol=1e-12)
    with pytest.raises(w.Invalid, match="class"):
        w.fit(episodes[:1])


def test_threshold_ties_and_incomplete_triples():
    group = [episode("extension", [v, v, v + 1, 10]) for v in (9, 6, 4, 4)]
    group += [episode("extension", [99] * 4, [1, 0, 1, 1]), episode("rest", [70] * 3)]
    assert w.calibrate(group, lambda e: e.x) == 4
    group[0].valid[:] = False
    with pytest.raises(w.Invalid, match="calibration"):
        w.calibrate(group, lambda e: e.x)


def test_trigger_clock_rearm_invalid_and_episode_reset():
    def fire(s):
        return w.triggers(np.array([int(v == "+") for v in s]), [v != "?" for v in s], 1)
    assert fire("++?++") == []
    assert fire("+++") == [2] and fire("++") == []
    assert fire("+" * 30) == [2]
    assert fire("+++--" + "+" * 11) == [2, 15]
    assert fire("+++-?-" + "+" * 15) == [2]
    assert fire("+++--" + "+" * 7 + "?++++") == [2, 16]
    assert fire("+" * 12 + "--+++") == [2, 16]
    e = episode("rest", [1] * 20)
    stats = w.exposure([e])
    w.results(stats, [fire("+" * 20)])
    assert stats["usable_seconds"] == 1.8 and stats["triggers_per_hour"] == 2000
    e.valid[:] = False
    stats = w.exposure([e])
    w.results(stats, [[]])
    assert stats["episodes_without_triples"] == 1 and stats["triggers_per_hour"] is None


def test_exact_movement_control_and_screen_edges():
    c = w.movement(np.ones(12), np.zeros(12))
    assert c["tail"] == 1 / 4096 and c["assignments"] == 4096
    assert w.movement([1] * 6 + [0] * 6, np.zeros(12))["tail"] == 1 / 64
    assert w.movement(np.zeros(12), np.zeros(12))["tail"] == 1
    fields = dict(rest={"triggers_per_hour": 1}, typing={"triggers_per_hour": 1})
    c.update(mean_person_extension=0.8, tail=0.05)
    assert all(w.screen(c, fields, fields).values())
    for key, value in (("paired_difference", 0), ("tail", .0501), ("mean_person_extension", .799)):
        assert not all(w.screen({**c, key: value}, fields, fields).values())
    fields["typing"]["triggers_per_hour"] = 1.01
    assert not w.screen(c, fields, fields)["external_typing"]


def test_split_and_validity_boundaries():
    split = run.split()
    order = np.random.default_rng(422).permutation(36)
    assert split[order].tolist() == ["fit"] * 18 + ["calibration"] * 6 + ["test"] * 12
    roles = {key: [] for key in split}
    for i, role in enumerate(split):
        for kind in ("extension", "flexion", "rest"):
            for j in (1, 2):
                roles[role].append(episode(kind, [1] * 12, person=i, series=j))
    external = [episode(k, [1] * 527) for k in ("rest", "typing") for _ in range(4)]
    errors = lambda: w.inventory(roles, external)[2]
    assert not errors()  # exactly 210 s
    for e in roles["test"]:
        e.valid[0] = False
    assert not errors()  # exactly 90%
    roles["test"][0].valid[1] = False
    assert errors()
    roles["test"][0].valid[1] = True
    external[0].valid[0] = False
    assert errors() == ["external rest usable exposure"]
    external[0].valid[:60] = False
    assert "external rest file coverage" in errors()
    external[0].valid[:] = True
    for i in (1, 7):
        roles["test"][i].series = 1
    assert not errors()  # 22 of 24, duplicates capped
    roles["test"][13].series = 1
    assert w.analyse(roles, external)["verdict"] == "invalid"


def test_person_weighting_and_no_triple_misses(monkeypatch):
    roles = {r: [] for r in ("fit", "calibration", "test")}
    for i, role in enumerate(run.split()):
        for k in ("extension", "flexion", "rest"):
            for j in (1, 2):
                roles[role].append(episode(k, [float(k == "extension")] * 8, person=i, series=j))
    test = roles["test"]
    test[0].valid[:] = False
    test.append(episode("extension", [0.] * 8, person=test[0].person))
    external = [episode(k, [0.] * 527) for k in ("rest", "typing") for _ in range(4)]

    def only_fit(episodes):
        assert episodes is roles["fit"]
        return lambda e: e.x

    monkeypatch.setattr(w, "fit", only_fit)
    report = w.analyse(roles, external)
    stats = report["uci"]["test"]["extension"]
    assert stats["detection_fraction"] == 23 / 25
    assert stats["episodes_without_triples"] == 1
    assert report["control"]["mean_person_extension"] == pytest.approx((11 + 1 / 3) / 12)
    assert report["verdict"] == "pass"
    external[0].x[:] = 1.
    failed = w.analyse(roles, external)
    assert failed["verdict"] == "fail" and not failed["checks"]["external_rest"]
    assert failed["checks"]["external_typing"]


def workbook(ambiguous=False):
    strings = ["Folder Name", "Action", "Resting", "Typing", "Other"]
    if ambiguous:
        strings[2] = "Rest typing"
    cells = ['<c r="J2" t="s"><v>0</v></c><c r="K2" t="s"><v>1</v></c>']
    for i in range(16):
        strings.append(f"file_{16 - i:02}")
        cells.append(f'<c r="J{i+3}" t="s"><v>{len(strings)-1}</v></c>')
        if i % 4 == 0:
            cells.append(f'<c r="K{i+3}" t="s"><v>{min(4,2+i//4)}</v></c>')
    cells.extend(f'<mergeCell ref="K{r}:K{r+3}"/>' for r in range(3, 19, 4))
    raw = io.BytesIO()
    with ZipFile(raw, "w") as z:
        z.writestr("xl/worksheets/sheet1.xml", "<sheet>" + "".join(cells) + "</sheet>")
        z.writestr("xl/sharedStrings.xml",
                   "<sst>" + "".join(f"<si><t>{s}</t></si>" for s in strings) + "</sst>")
    return raw.getvalue()


def test_action_key_uses_folder_mapping():
    headers = {"J2": "Folder Name", "K2": "Action"}
    actions = run.actions(workbook(), headers)
    assert actions[16] == "rest" and actions[10] == "typing" and actions[1] is None
    with pytest.raises(w.Invalid, match="ambiguous"):
        run.actions(workbook(True), headers)


def make_fixture(folder):
    pins, info = run.provenance()
    folder.mkdir(parents=True)
    for name, pin in pins.items():
        path = folder / name
        with ZipFile(path, "w", compression=ZIP_DEFLATED) as z:
            if name.startswith("uci"):
                lines = [pin["header"]]
                for code, steps in [(1, 200), (0, 10), (3, 200), (2, 199), (4, 200), (6, 200)]:
                    for j in range(steps):
                        channels = [j % 2] * 8 if code != 4 else [j % 2] + [0] * 7
                        lines.append("\t".join(map(str, [5 * (len(lines)-1), *channels, code])))
                for i in reversed(range(36)):
                    for series in (2, 1):
                        z.writestr(f"EMG_data_for_gestures-master/g{i:02}/{series}_raw_data_fake.txt",
                                   "\r\n".join(lines))
            else:
                z.writestr(pin["mapping"], workbook())
                text = pin["header"] + "\n" + "\n".join(
                    str(5*i) + (",1" if i % 2 else ",0") * 8 for i in range(14000))
                for i in range(1, 17):
                    z.writestr(f"Dataset/subject_x/file_{i}/emg-0.csv", text if i > 8 else "unused")
            pin["entries"] = pin["files"] = len(z.infolist())
        pin["bytes"] = path.stat().st_size
        pin["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    return pins, info


def test_generated_cli_and_integrity(tmp_path, monkeypatch, capsys):
    folder = tmp_path / "raw/g4-emg-transfer"
    pins, info = make_fixture(folder)
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    monkeypatch.setattr(run, "provenance", lambda: (pins, info))
    assert run.main() == 0
    output = capsys.readouterr()
    report = json.loads(output.out)
    assert report["verdict"] == "pass" and not output.err
    for token in ("subject_x", "raw_data_fake", "file_", "g00", "threshold", "beta", str(tmp_path)):
        assert token not in output.out
    test = report["uci"]["test"]
    for k in ("extension", "flexion", "rest", "other"):
        assert test[k]["episodes"] == 24
        assert test[k]["episodes_with_trigger"] == test[k]["triggers"] == (24 if k == "extension" else 0)
    assert test["extension"]["median_initial_seconds"] == 0.7
    assert report["accounting"]["uci"]["test"]["short_episodes"] == 24
    assert report["accounting"]["uci"]["test"]["short_seconds"] == pytest.approx(24 * .995)
    for k in ("rest", "typing"):
        v = report["physical_action"][k]
        assert v["episodes"] == 4 and v["episodes_with_trigger"] == 0
        assert v["usable_seconds"] == v["planned_seconds"] == 237.6
        assert v["zero_poisson_upper95_per_hour"] == pytest.approx(-math.log(.05)*3600/237.6)
    path = folder / "physical-action-v2.zip"
    path.write_bytes(path.read_bytes()[:-1] + b"X")
    assert run.main() == 1
    assert json.loads(capsys.readouterr().out)["verdict"] == "invalid"
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path / "missing"))
    assert run.main() == 1
    assert str(tmp_path) not in capsys.readouterr().out


def test_invalid_input_never_prints_member_name(monkeypatch, capsys):
    def malformed(_):
        raw = io.BytesIO()
        with ZipFile(raw, "w") as z:
            z.writestr("private_member", "a,b\n")
        with ZipFile(raw) as z:
            run.table(z, "private_member", "a,b")

    monkeypatch.setattr(run, "replay", malformed)
    assert run.main() == 1
    output = capsys.readouterr()
    assert json.loads(output.out)["verdict"] == "invalid"
    assert "private_member" not in output.out and not output.err
