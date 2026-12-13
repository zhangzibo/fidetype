"""Run the generated device guide commands in an isolated scratch directory."""

import importlib.util
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import uuid

import pytest


DOCS = Path(__file__).resolve().parents[1] / "docs"


def command(page, prefix):
    lines = (DOCS / page).read_text(encoding="utf-8").splitlines()
    line, = [line for line in lines if line.startswith(prefix)]
    words = shlex.split(line, comments=True)
    if words[0] == "fidetype":
        words = ["-m", "fidetype", *words[1:]]
    else:
        assert words[0] == "python"
        words = words[1:]
    return [sys.executable, "-I", "-B", *words]


@pytest.fixture
def local(tmp_path):
    config = tmp_path / "lsl.cfg"
    guide = (DOCS / "lsl.md").read_text(encoding="utf-8")
    cfg, = re.findall(r"```ini\n(.*?)\n```", guide, re.S)
    assert cfg.splitlines() == ["[multicast]", "ResolveScope = machine", "[ports]", "IPv6 = disable"]
    config.write_text(cfg + "\n", encoding="ascii")
    env = dict(os.environ, TMP=str(tmp_path), TEMP=str(tmp_path), TMPDIR=str(tmp_path),
               LSLAPICFG=str(config), OMP_NUM_THREADS="1", HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1")
    return dict(cwd=tmp_path, env=env, text=True)


def test_generate_lsl_recipe_files(local):
    subprocess.run(command("lsl.md", "fidetype demo --write-streams"), **local,
                   capture_output=True, check=True, timeout=30)
    sender = command("lsl.md", "fidetype lsl replay-to-lsl")
    receiver = command("lsl.md", "fidetype lsl run --config")
    assert (local["cwd"] / sender[sender.index("replay-to-lsl") + 1]).is_file()
    assert (local["cwd"] / receiver[receiver.index("--config") + 1]).is_file()
    assert sender[sender.index("--name") + 1] == receiver[receiver.index("--stream-name") + 1]


def test_lsl_guide_loopback(local):
    if importlib.util.find_spec("pylsl") is None:
        pytest.skip("requires pylsl with liblsl")
    subprocess.run(command("lsl.md", "fidetype demo --write-streams"), **local,
                   capture_output=True, check=True, timeout=30)
    name = "howto." + uuid.uuid4().hex
    sender = command("lsl.md", "fidetype lsl replay-to-lsl")
    receiver = command("lsl.md", "fidetype lsl run --config")
    sender[sender.index("--name") + 1] = name
    receiver[receiver.index("--stream-name") + 1] = name
    with subprocess.Popen(sender, **local, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE) as replay:
        try:
            run = subprocess.run(receiver, **local, capture_output=True, check=True, timeout=45)
            _, err = replay.communicate(timeout=10)
            assert replay.returncode == 0, err
        finally:
            if replay.poll() is None:
                replay.kill()
    rows = [json.loads(line) for line in run.stdout.splitlines()]
    final, = [row for row in rows if row["is_final"]]
    assert (final["type"], final["action"]) == ("trust_decision", "ABSTAIN")


def test_brainflow_guide_synthetic_board(local):
    if importlib.util.find_spec("brainflow") is None:
        pytest.skip("requires BrainFlow")
    args = command("consumer-devices.md", "python -m fidetype.devices live brainflow-synthetic ")
    run = subprocess.run(args, **local, capture_output=True, check=True, timeout=35)
    assert re.search(r"stop \(.*?\): [1-9]\d* decisions \(0 commit,", run.stderr), run.stderr
