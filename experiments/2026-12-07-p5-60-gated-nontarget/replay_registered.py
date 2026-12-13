"""Run score.py with the local Fidetype package from the registration commit."""
import io
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import zipfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REV = "867b9e2538e6f668c2a393802ef8309d5625a714"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def main():
    for name in ("plan.md", "score.py", "test_score.py"):
        path = HERE / name
        registered = git("show", f"{REV}:{path.relative_to(ROOT).as_posix()}")
        if path.read_bytes().replace(b"\r\n", b"\n") != registered:
            raise SystemExit(f"Registration mismatch: {name}")
    archive = git("archive", "--format=zip", REV, "src/fidetype")
    with tempfile.TemporaryDirectory(prefix="fidetype-p560-") as tmp:
        with zipfile.ZipFile(io.BytesIO(archive)) as package:
            package.extractall(tmp)
        sys.path.insert(0, str(Path(tmp) / "src"))
        runpy.run_path(str(HERE / "score.py"), run_name="__main__")


if __name__ == "__main__":
    main()
