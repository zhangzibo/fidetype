"""CPU-only commands must hide the GPU with -1, not with an empty value.

On the ROCm build we use, HIP_VISIBLE_DEVICES="" does NOT hide the GPU (torch.cuda.is_available() stays True).
HIP_VISIBLE_DEVICES=-1 and CUDA_VISIBLE_DEVICES=-1 hide it. This test scans the tracked code and docs that
people copy commands from: src/, tools/, tests/, docs/, the top-level docs and the experiment folders from
2026-11-28 on. Older experiment folders are a finished record and are not changed.
A line that states the rule itself (it contains "not hide", also as "**not** hide") is allowed.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCAN_DIRS = ("src/", "tools/", "tests/", "docs/", "examples/", "tutorials/")
TOP_FILES = ("README.md", "CONTRIBUTING.md", "RESEARCH.md")
FIRST_CHECKED_EXPERIMENT = "2026-11-28"
SUFFIXES = {".py", ".md", ".ps1", ".sh", ".json", ".js", ".toml", ".yml", ".yaml", ".txt", ".cmd", ".bat"}

VAR = r"(?:HIP|CUDA)_VISIBLE_DEVICES"
EMPTY = re.compile(
    VAR + r"""["']?\]?\s*[=:,]\s*["']{2}(?!["'\w-])"""   # VAR="" / ["VAR"] = "" / VAR: '' / ("VAR", "")
    + r"""|(?<![\w"'])""" + VAR + r"=(?:$|\s|;)"           # shell: VAR= cmd
    + r"|Remove-Item\s+Env:" + VAR                          # PowerShell: removing the variable
)
RULE_TEXT = re.compile(r"not\**\s+hide")


def tracked() -> list[str]:
    try:
        out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("git is not available")
    files = []
    for f in out.splitlines():
        if Path(f).suffix.lower() not in SUFFIXES:
            continue
        if f in TOP_FILES or f.startswith(SCAN_DIRS):
            files.append(f)
        elif f.startswith("experiments/20") and f.split("/")[1][:10] >= FIRST_CHECKED_EXPERIMENT:
            files.append(f)
    return files


def test_pattern_finds_empty_values():
    bad = ['$env:HIP_VISIBLE_DEVICES=""', "HIP_VISIBLE_DEVICES= python x.py", 'os.environ["HIP_VISIBLE_DEVICES"] = ""',
           'dict(os.environ, CUDA_VISIBLE_DEVICES="", X=1)', 'os.environ.setdefault("HIP_VISIBLE_DEVICES", "")',
           "Remove-Item Env:HIP_VISIBLE_DEVICES"]
    good = ['$env:HIP_VISIBLE_DEVICES="-1"', "HIP_VISIBLE_DEVICES=-1 python x.py",
            'os.environ["CUDA_VISIBLE_DEVICES"] = "-1"', 'os.environ.setdefault("HIP_VISIBLE_DEVICES", "-1")',
            'env.get("HIP_VISIBLE_DEVICES")']
    assert all(EMPTY.search(s) for s in bad), [s for s in bad if not EMPTY.search(s)]
    assert not any(EMPTY.search(s) for s in good), [s for s in good if EMPTY.search(s)]


def test_no_empty_gpu_hiding_value():
    hits = []
    for f in tracked():
        p = ROOT / f
        if f == "tests/test_cpu_only_env.py" or not p.is_file():
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for i, line in enumerate(text.splitlines(), 1):
            if EMPTY.search(line) and not RULE_TEXT.search(line):
                hits.append(f"{f}:{i}: {line.strip()[:120]}")
    assert not hits, "use -1 to hide the GPU (an empty value does not hide it):\n" + "\n".join(hits)
