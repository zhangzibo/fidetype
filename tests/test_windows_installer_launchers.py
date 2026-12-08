"""Exercise the installer's console commands without installing anything."""

import ctypes
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

import pytest


pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows console fixture")
BUILD = Path(__file__).resolve().parents[1] / "tools" / "installer" / "build_windows_launchers.ps1"
COMMANDS = {
    "fidetype": "fidetype",
    "fidetype-collector": "fidetype.collector",
    "nts-conform": "fidetype.conformance.nts_conform",
}


@pytest.fixture
def installed(tmp_path):
    app = tmp_path / "generated app"
    bin_dir = app / "bin"
    bin_dir.mkdir(parents=True)
    subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
                    "-File", BUILD, "-Bin", bin_dir, "-VersionBanner", "fidetype fixture"], check=True)
    runtime = app / "runtime"
    runtime.mkdir()
    base = Path(sys.base_prefix)
    shutil.copy2(sys._base_executable, runtime / "python.exe")
    for pattern in ("python3*.dll", "vcruntime*.dll"):
        for dll in base.glob(pattern):
            shutil.copy2(dll, runtime)
    (runtime / "python._pth").write_text(f"{base / 'Lib'}\n{base / 'DLLs'}\n.\n", encoding="utf-8")
    pkg = runtime / "fidetype"
    (pkg / "conformance").mkdir(parents=True)
    (pkg / "__init__.py").touch()
    (pkg / "conformance" / "__init__.py").touch()
    probe = """import json, sys, time
from pathlib import Path
if sys.argv[1:] == ['wait']:
    try:
        Path('ready').touch()
        time.sleep(10)
    except KeyboardInterrupt:
        Path('stopped').touch()
        sys.exit(43)
    sys.exit(91)
print(json.dumps([sys.orig_argv[1:], sys.stdin.readline().rstrip()]))
print('fixture stderr', file=sys.stderr)
sys.exit(37)
"""
    for file in (pkg / "__main__.py", pkg / "collector.py", pkg / "conformance" / "nts_conform.py"):
        file.write_text(probe, encoding="ascii")
    return bin_dir


def test_command_arguments_streams_and_exit(installed, tmp_path):
    args = ["", "two words", 'a"b', "trailing slash \\", "a&b", "%temp%", "\u65e5"]
    for command, module in COMMANDS.items():
        result = subprocess.run([installed / (command + ".exe"), *args], cwd=tmp_path,
                                input=b"from stdin\n", capture_output=True, timeout=10)
        assert result.returncode == 37, result.stderr
        assert json.loads(result.stdout) == [["-I", "-m", module, *args], "from stdin"]
        assert result.stderr.strip() == b"fixture stderr"


def _interrupt_in_private_console(bin_dir, work):
    # Only this helper, its interactive prompt and their children share this console.
    # A test runner can inherit Windows' ignore-Ctrl+C flag. Restore the ordinary
    # interactive console state before the new prompt inherits it.
    assert ctypes.windll.kernel32.SetConsoleCtrlHandler(None, False)
    with (work / "console.txt").open("wb") as output:
        cmd = subprocess.Popen([os.environ["ComSpec"], "/d", "/q", "/k", str(bin_dir / "fidetype-prompt.cmd")],
                               cwd=work, stdin=subprocess.PIPE, stdout=output, stderr=output)
        try:
            cmd.stdin.write(b"fidetype wait\r\n")
            cmd.stdin.flush()
            until = time.monotonic() + 6
            while not (work / "ready").exists():
                assert cmd.poll() is None and time.monotonic() < until, "command did not start"
                time.sleep(0.02)
            signal.signal(signal.SIGINT, signal.SIG_IGN)
            assert ctypes.windll.kernel32.GenerateConsoleCtrlEvent(0, 0), "Ctrl+C delivery failed"
            until = time.monotonic() + 5
            while not (work / "stopped").exists():
                assert time.monotonic() < until, "Python did not handle Ctrl+C"
                time.sleep(0.02)
            cmd.stdin.write(b"echo launcher-result=%errorlevel%\r\nexit\r\n")
            cmd.stdin.close()
            cmd.wait(timeout=5)
        finally:
            if cmd.poll() is None:
                cmd.kill()
                cmd.wait()


def test_command_prompt_after_ctrl_c(installed, tmp_path):
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    subprocess.run([sys.executable, "-I", "-B", __file__, installed, tmp_path],
                   creationflags=subprocess.CREATE_NEW_CONSOLE, startupinfo=startup, timeout=20, check=True)
    output = (tmp_path / "console.txt").read_bytes()
    assert b"fidetype fixture" in output
    assert b"launcher-result=43" in output
    assert b"(Y/N)" not in output


if __name__ == "__main__":
    _interrupt_in_private_console(Path(sys.argv[1]), Path(sys.argv[2]))
