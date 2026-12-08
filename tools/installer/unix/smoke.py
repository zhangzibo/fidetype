"""Exercise the installed typing launcher and terminal demo with generated input."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import time
from urllib.request import build_opener, ProxyHandler


def smoke(root):
    mac = (root / "Typing Page.command").is_file()
    ui, demo = ("Typing Page.command", "Synthetic Demo.command") if mac else ("ui", "demo")
    # The installed launcher must use its bundled interpreter even with no Python on PATH.
    env = dict(os.environ, PATH="/usr/bin:/bin", PYTHONHOME="/unusable", PYTHONPATH="/unusable",
               CUDA_VISIBLE_DEVICES="-1", HIP_VISIBLE_DEVICES="-1", OMP_NUM_THREADS="1")
    with TemporaryDirectory() as tmp:
        cwd = Path(tmp)
        result = subprocess.run([root / demo, "--fast"], cwd=cwd, env=env, capture_output=True, timeout=45, check=True)
        if not re.search(rb"COMMIT|ABSTAIN", result.stdout):
            raise RuntimeError("installed demo did not make a decision")
        log = cwd / "ui.log"
        opener = build_opener(ProxyHandler({}))
        with log.open("wb") as stream:
            proc = subprocess.Popen([root / ui, "--no-browser", "--port", "0", "--speed", "0", "--duration", "45"],
                                    cwd=cwd, env=env, stdout=stream, stderr=stream)
            try:
                deadline = time.monotonic() + 40
                while proc.poll() is None and time.monotonic() < deadline:
                    found = re.search(rb"typing page: (http://127\.0\.0\.1:[0-9]+)", log.read_bytes())
                    if found:
                        url = found.group(1).decode("ascii")
                        with opener.open(url + "/api/state", timeout=3) as response:
                            ready = bool(json.load(response).get("entries"))
                        if ready:
                            with opener.open(url + "/", timeout=3) as response:
                                if b"<html" not in response.read().lower():
                                    raise RuntimeError("installed UI returned an invalid page")
                            break
                    time.sleep(.2)
                else:
                    raise RuntimeError("installed typing UI did not produce a demo decision")
            finally:
                if proc.poll() is None:
                    import signal
                    proc.send_signal(signal.SIGINT)
                code = proc.wait(timeout=10)
                if code != 0:
                    raise RuntimeError(f"installed typing UI exited with status {code}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    smoke(p.parse_args().root.resolve())
