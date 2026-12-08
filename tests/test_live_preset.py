"""``fidetype live --preset`` (a fidetype.signal chain before the model) and ``fidetype aac-bridge``.

CPU only, no optional package, no data: the synthetic source and a small decision log.
"""

from __future__ import annotations

import json

import pytest

from fidetype.cli import main as cli_main
from fidetype.live.__main__ import PRESET_NAMES
from fidetype.live.__main__ import main as live_main

FAST = ["--source", "synthetic", "--utterances", "2", "--speed", "0", "--no-text"]


def _summary(tmp_path, args):
    summ = tmp_path / "s.json"
    rc = live_main([*FAST, *args, "--summary", str(summ)])
    return rc, (json.loads(summ.read_text(encoding="utf-8")) if summ.exists() else None)


# --- --preset -----------------------------------------------------------------------------------


def test_preset_names_match_fidetype_signal():
    from fidetype.signal import PRESETS

    assert PRESET_NAMES == tuple(PRESETS)


def test_preset_on_the_synthetic_source(tmp_path, capsys):
    from fidetype.conformance import check_file

    out = tmp_path / "s.nts.jsonl"
    rc, s = _summary(tmp_path, ["--preset", "eeg-consumer", "--preset-opt", "line_hz=60", "--unit", "uV",
                                "--out", str(out)])
    assert rc == 0
    header = json.loads(out.read_text(encoding="utf-8").splitlines()[0])
    assert '"fidetype.signal.pipeline": "eeg-consumer"' in json.dumps(header)
    assert not check_file(out).failures("trust-ready")
    err = capsys.readouterr().err
    assert err.count("signal pipeline eeg-consumer:") == 1  # printed once, at the start
    assert "250 Hz x 16 -> 250 Hz x 16" in err
    p = s["signal_pipeline"]
    assert p["pipeline"] == "eeg-consumer" and p["unit_in"] == "uV"
    notch = next(st for st in p["stages"] if st["stage"] == "notch")
    assert notch["line_hz"] == 60.0
    assert s["decisions"] == 2


def test_preset_auto_with_a_device_profile(tmp_path, capsys):
    rc, s = _summary(tmp_path, ["--preset", "auto", "--device-profile", "brainflow-synthetic"])
    assert rc == 0
    assert s["signal_pipeline"]["pipeline"] == "eeg-consumer"
    assert "chosen for device profile brainflow-synthetic" in capsys.readouterr().err


@pytest.mark.parametrize("pair, override, error", [
    (("V", "mV"), None, None),
    (("V", "counts"), None, "mixed physical and unknown"),
    (("counts", "mV"), None, "mixed physical and unknown"),
    (("counts", "mV"), "mV", "mixed physical and unknown"),
    (("V", "mV"), "counts", "source declares"),
    (("V", "T"), "counts", "source declares"),
    (("V", ""), None, "partially declared"),
    (("", "V"), "uV", "partially declared"),
    (("", ""), None, None),
    (("counts", "counts"), None, None),
])
def test_live_edf_channel_units(tmp_path, capsys, pair, override, error):
    import numpy as np
    from test_adapter_edf import _write_edf

    units = list(pair) * 8
    path, out = tmp_path / "generated.edf", tmp_path / "filtered.jsonl"
    summary = tmp_path / "summary.json"
    _write_edf(path, np.zeros((500, 16)), fs=250, units=units, ann=[(0.5, "keypress"), (1.5, "segment_end")])
    args = ["live", "--source", "file", "--path", str(path), "--preset", "eeg-consumer", "--speed", "0",
            "--no-text", "--out", str(out), "--summary", str(summary)]
    if override:
        args.extend(["--unit", override])
    rc = cli_main(args)
    if error:
        assert rc == 2
        assert error in capsys.readouterr().err
        assert not out.exists() and not summary.exists()
    else:
        assert rc == 0
        pipeline = json.loads(summary.read_bytes())["signal_pipeline"]
        scales = [s["factor"] for s in pipeline["stages"] if s["stage"] == "scale"]
        if pair == ("V", "mV"):
            assert pipeline["unit_in"] == units and scales == [[1e6, 1e3] * 8]
        else:
            assert pipeline["unit_in"] == (pair[0] or "uV") and not scales
        header, *events = map(json.loads, out.read_bytes().splitlines())
        assert header["meta"]["fidetype.signal.pipeline"] == "eeg-consumer"
        assert any(ev["type"] == "frame" for ev in events)


@pytest.mark.parametrize("opts, requested, used", [
    ([], 450, 112.5),
    (["--preset-opt", "high_hz=80"], 80, 80),
])
def test_live_band_edge_in_chain_and_nts_header(tmp_path, capsys, opts, requested, used):
    from fidetype.conformance import check_file

    out = tmp_path / "band.nts.jsonl"
    assert cli_main(["live", *FAST, "--preset", "wrist-semg", *opts, "--out", str(out)]) == 0
    chain, = (line for line in capsys.readouterr().err.splitlines() if "signal pipeline wrist-semg:" in line)
    if used < requested:
        assert f"bandpass (upper edge {used:g} Hz, requested {requested:g} Hz)" in chain
    else:
        assert " -> bandpass -> " in chain
    with out.open(encoding="utf-8") as stream:
        header = json.loads(stream.readline())
    assert header["type"] == "header"
    assert header["meta"]["fidetype.signal.bandpasses"] == [
        {"low_hz": 20, "high_hz": requested, "high_hz_used": used}
    ]
    assert not check_file(out).failures("trust-ready")


def test_preset_auto_without_a_profile_is_refused(capsys):
    assert live_main([*FAST, "--preset", "auto"]) == 2
    assert "--preset auto needs a device profile" in capsys.readouterr().err


def test_preset_is_off_by_default(tmp_path, capsys, monkeypatch):
    import fidetype.signal.stream as stream

    def boom(*a, **k):
        raise AssertionError("ProcessedSource used without --preset")

    monkeypatch.setattr(stream.ProcessedSource, "__init__", boom)
    out = tmp_path / "s.nts.jsonl"
    rc, s = _summary(tmp_path, ["--out", str(out)])
    assert rc == 0
    assert "signal pipeline" not in capsys.readouterr().err
    assert "signal_pipeline" not in s
    header = json.loads(out.read_text(encoding="utf-8").splitlines()[0])
    assert "fidetype.signal.pipeline" not in json.dumps(header)


@pytest.mark.parametrize("args, msg", [
    (["--preset", "nope"], "unknown preset 'nope'; known: auto, wrist-semg"),
    (["--preset", "meg", "--preset-opt", "foo=1"], "unknown option(s) foo"),
    (["--preset", "eeg-consumer", "--preset-opt", "line_hz"], "--preset-opt needs KEY=VALUE"),
    (["--preset", "eeg-consumer", "--unit", "T"], "does not fit this preset"),
    (["--preset", "auto", "--device-profile", "nope"], "unknown device profile 'nope'"),
    (["--preset-opt", "line_hz=60"], "need --preset NAME"),
])
def test_bad_preset_input_gives_a_clear_error(args, msg, capsys):
    assert live_main([*FAST, *args]) == 2
    assert msg in capsys.readouterr().err


def test_preset_through_the_fidetype_entry(capsys):
    assert cli_main(["live", *FAST, "--preset", "eeg-consumer"]) == 0
    assert "signal pipeline eeg-consumer" in capsys.readouterr().err


def test_live_help_lists_the_preset_options(capsys):
    assert cli_main(["live", "--help"]) == 0
    out = capsys.readouterr().out
    for opt in ("--preset NAME", "--preset-opt KEY=VALUE", "--unit", "--device-profile", "eeg-consumer"):
        assert opt in out


def test_devices_live_passes_its_profile_for_a_preset(capsys):
    from fidetype.devices.__main__ import main as dev_main

    assert dev_main(["live", "muse-lsl", "--dry-run", "--", "--preset", "auto"]) == 0
    assert capsys.readouterr().out.strip().endswith("--device-profile muse-lsl --preset auto")
    assert dev_main(["live", "muse-lsl", "--dry-run", "--", "--model", "m.json"]) == 0
    assert "--device-profile" not in capsys.readouterr().out


# --- fidetype aac-bridge ------------------------------------------------------------------------


def test_aac_bridge_subcommand_help(capsys):
    from fidetype.cli import COMMANDS

    assert "aac-bridge" in COMMANDS
    assert cli_main(["aac-bridge", "--help"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("usage: fidetype aac-bridge")
    for opt in ("--decisions", "--ws", "--follow", "--allow-origin", "--refuse-research-only"):
        assert opt in out
    assert cli_main(["--help"]) == 0
    assert "aac-bridge" in capsys.readouterr().out


def test_aac_bridge_passes_the_arguments_through(monkeypatch):
    import fidetype.aac_bridge.__main__ as M

    seen = {}

    def fake(argv=None, prog="python -m fidetype.aac_bridge"):
        seen.update(argv=list(argv), prog=prog)
        return 0

    monkeypatch.setattr(M, "main", fake)
    args = ["--decisions", "d.jsonl", "--follow", "--port", "0", "--allow-origin", "http://localhost:9095"]
    assert cli_main(["aac-bridge", *args]) == 0
    assert seen == {"argv": args, "prog": "fidetype aac-bridge"}


def test_aac_bridge_runs_a_decision_log(tmp_path, capsys):
    log = tmp_path / "d.jsonl"
    events = [{"type": "trust_decision", "action": "COMMIT", "is_final": True, "shown": ["yes please"],
               "complete": True, "n_words_committed": 2, "n_words_top1": 2},
              {"type": "trust_decision", "action": "OFFER", "is_final": True, "shown": ["maybe"]}]
    log.write_text("".join(json.dumps(e) + "\n" for e in events), encoding="utf-8")
    assert cli_main(["aac-bridge", "--decisions", str(log), "--port", "0", "--echo", "--exit-when-done"]) == 0
    cap = capsys.readouterr()
    assert "sent 1 (full): yes please" in cap.out and "maybe" not in cap.out
    assert "1 full and 0 partial commits sent" in cap.err


def test_aac_bridge_usage_errors_keep_their_exit_code(tmp_path, capsys):
    assert cli_main(["aac-bridge"]) == 2  # --decisions or --ws is required
    log = tmp_path / "d.jsonl"
    log.write_text("", encoding="utf-8")
    assert cli_main(["aac-bridge", "--decisions", str(log), "--host", "0.0.0.0", "--port", "0"]) == 2
    assert "refused" in capsys.readouterr().err
