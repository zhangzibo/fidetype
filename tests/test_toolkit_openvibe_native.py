"""Opt-in replay from the Windows OpenViBE 3.5.0 scenario player over loopback."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid
import xml.etree.ElementTree as ET

import pytest

from fidetype.conformance import check_file
from fidetype.conformance.binding_producers import LSL_LOOPBACK_CFG
from test_adapter_files_real import _toy_model


def _signal_scenario(template, output, stream_name):
    # Keep the native signal port IDs from the operator's installed tutorial.
    tree = ET.parse(template)
    boxes = tree.find("Boxes")
    kept = {}
    for box in list(boxes):
        name = box.findtext("Name")
        if name in ("Time signal", "Send LSL"):
            kept[name] = box
        else:
            boxes.remove(box)
    sender = kept["Send LSL"]
    for group in ("Inputs", "Settings"):
        entries = sender.find(group)
        for unused in list(entries)[1:]:
            entries.remove(unused)
    sender.find("Settings/Setting/Value").text = stream_name
    for box in kept.values():
        box.remove(box.find("Attributes"))
    links = tree.find("Links")
    for link in list(links):
        if (link.findtext("Target/BoxIdentifier") == sender.findtext("Identifier")
                and link.findtext("Target/BoxInputIdentifier") == sender.findtext("Inputs/Input/Identifier")):
            link.find("Source/BoxIdentifier").text = kept["Time signal"].findtext("Identifier")
        else:
            links.remove(link)
    assert len(links) == 1
    for group in ("Metadata", "Comments", "Attributes"):
        element = tree.find(group)
        if element is not None:
            tree.getroot().remove(element)
    tree.write(output, encoding="utf-8", xml_declaration=True)


def test_native_signal_reaches_decoder(tmp_path):
    location = os.environ.get("FIDETYPE_OPENVIBE_350_ROOT")
    if not location:
        pytest.skip("set FIDETYPE_OPENVIBE_350_ROOT to the Windows 3.5.0 distribution")
    root = Path(location).resolve()
    player = root / "bin/openvibe-scenario-player.exe"
    tutorial = root / "share/openvibe/scenarios/box-tutorials/lsl-communication.xml"
    for path, digest in (
        (player, "3f2f9adf076b6c8cce07833c1e16e42b41fdae01a1b8c7497bfbd7d472187852"),
        (tutorial, "aa25066fb006444b2ae5c48b27f32a65648729221575fb2856522222b0c2f9c5"),
    ):
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest

    name = "fidetype-generated-" + uuid.uuid4().hex
    scenario = tmp_path / "signal.xml"
    _signal_scenario(tutorial, scenario, name)
    cfg = tmp_path / "lsl.cfg"
    cfg.write_text(LSL_LOOPBACK_CFG, encoding="utf-8")
    env = dict(os.environ, LSLAPICFG=str(cfg))
    native_env = dict(env, OV_PATH_ROOT=str(root), OV_PATH_USERDATA=str(tmp_path),
                      APPDATA=str(tmp_path), LOCALAPPDATA=str(tmp_path), USERPROFILE=str(tmp_path),
                      PATH=str(player.parent) + os.pathsep + env["PATH"])
    model = _toy_model(tmp_path / "generated", ch=1, fs=256)
    output = tmp_path / "decoded.jsonl"
    with (tmp_path / "player.log").open("wb") as log:
        player_args = [str(player), "--mode=x", "--scenario-file=" + str(scenario),
                       "--play-mode=std", "--max-time=12"]
        with subprocess.Popen(player_args, cwd=player.parent, env=native_env, stdout=log,
                              stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW) as producer:
            try:
                subprocess.run(
                    [sys.executable, "-IBm", "fidetype.toolkit_inputs.openvibe", "--stream-name", name,
                     "--model", str(model), "--guard", "builtin:synthetic-keys", "--segment-s", "1",
                     "--max-decisions", "1", "--out", str(output)],
                    env=env, capture_output=True, check=True, timeout=25,
                )
                assert producer.wait(timeout=20) == 0
            finally:
                if producer.poll() is None:
                    producer.kill()

    rows = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
    frames = [row["t"] for row in rows if row["type"] == "frame"]
    assert len(frames) > 1 and all(a < b for a, b in zip(frames, frames[1:]))
    assert sum(row["type"] == "hypothesis" and row["is_final"] for row in rows) == 1
    assert [row["type"] for row in rows[-2:]] == ["segment_end", "end"]
    assert not check_file(output).failures("trust-ready")
