"""Build and own a private copy of the packaged CPU kernel."""

from __future__ import annotations

import ctypes as ct
import os
import re
import subprocess
import sys
import tempfile
import weakref
from functools import cache
from pathlib import Path
from threading import Lock

import numpy as np

from ._scores import Batch, Scores, log_scores, scaled_scores


def _compiler(requested: str | os.PathLike[str] | None) -> Path:
    if sys.platform == "win32":
        defaults = ("clang",)
        if sys.version.lower().find("arm64") >= 0 or ct.sizeof(ct.c_void_p) != 8:
            raise RuntimeError("native Windows builds require x64 Python")
    elif sys.platform == "darwin":
        defaults = ("clang", "cc")
    elif sys.platform.startswith("linux"):
        defaults = ("cc", "gcc", "clang")
    else:
        raise RuntimeError("native CTC builds support Windows x64, Linux and macOS")

    # Resolve before changing to the private build directory. Never search
    # the current directory implicitly or run shell/batch command strings.
    roots = [Path(d) for d in os.get_exec_path() if os.path.isabs(d)]
    for name in defaults if requested is None else (os.fspath(requested),):
        tool = Path(name)
        if sys.platform == "win32" and not name.lower().endswith(".exe"):
            tool = Path(name + ".exe")
        base = tool.name.lower().removesuffix(".exe") if sys.platform == "win32" else tool.name
        if not re.fullmatch(r"(?:[\w.]+-)*(?:clang|gcc|cc)(?:-[0-9.]+)?", base):
            raise ValueError("expected a compiler executable path or name")
        candidates = [tool.absolute()] if os.path.dirname(name) else [p / tool for p in roots]
        for candidate in candidates:
            if candidate.is_file() and os.access(candidate, os.X_OK):
                return candidate
    raise FileNotFoundError("no supported C compiler found")


def _run(args: list[str], root: Path) -> None:
    try:
        subprocess.run(
            args, cwd=root, check=True, timeout=60, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError("native CTC build failed using " + Path(args[0]).name) from exc


def _build(cc: Path, root: Path) -> Path:
    source = Path(__file__).with_name("_kernel.c")
    (root / "kernel.c").write_bytes(source.read_bytes())
    flags = [str(cc), "-O3", "-std=c11", "-fno-fast-math", "-ffp-contract=off"]
    if sys.platform == "win32":
        linker = cc.with_name("lld-link.exe")
        if not linker.is_file():
            raise FileNotFoundError("Windows requires lld-link.exe beside clang.exe")
        output = root / "kernel.dll"
        _run(flags + [
            "--target=x86_64-pc-windows-msvc", "-ffreestanding", "-c", "kernel.c",
            "-o", "kernel.obj",
        ], root)
        _run([
            str(linker), "/dll", "/noentry", "/nodefaultlib", "/noimplib",
            "/timestamp:0", "/out:kernel.dll", "kernel.obj",
        ], root)
    else:
        mac = sys.platform == "darwin"
        output = root / ("kernel.dylib" if mac else "kernel.so")
        _run(flags + [
            "-dynamiclib" if mac else "-shared", "-fPIC", "kernel.c", "-lm", "-o", output.name,
        ], root)
    if not output.is_file() or output.is_symlink():
        raise RuntimeError("compiler did not produce a regular library")
    return output


@cache
def _system_math() -> ct.CDLL:
    # LOAD_LIBRARY_SEARCH_SYSTEM32 restricts the freestanding build's CRT.
    return ct.CDLL("ucrtbase.dll", winmode=0x800)


def _release(lib: ct.CDLL, directory: tempfile.TemporaryDirectory[str]) -> None:
    import _ctypes

    try:
        if sys.platform == "win32":
            _ctypes.FreeLibrary(lib._handle)
        else:
            _ctypes.dlclose(lib._handle)
    finally:
        directory.cleanup()


class Native:
    """Serialize close with native calls, which can release the GIL."""

    def __init__(self, compiler: str | os.PathLike[str] | None) -> None:
        cc = _compiler(compiler)
        self._lock = Lock()
        directory = tempfile.TemporaryDirectory(prefix="fidetype-ctc-")
        try:
            binary = _build(cc, Path(directory.name).resolve())
            self._lib = ct.CDLL(str(binary))
        except BaseException:
            directory.cleanup()
            raise
        self._cleanup = weakref.finalize(self, _release, self._lib, directory)
        try:
            ptr, integer = ct.c_void_p, ct.c_int
            common = (ptr, ct.c_int64, integer, integer, ptr, integer)
            self._lib.scaled.argtypes = common + (ptr, integer, ptr, integer, ptr, ptr, ptr)
            self._lib.scaled.restype = None
            self._lib.forward.argtypes = common + (ptr, ptr, ptr)
            self._lib.forward.restype = None
            crt = _system_math() if sys.platform == "win32" else None
            self._math = (crt.exp, crt.log1p) if crt is not None else (None, None)
        except BaseException:
            self.close()
            raise

    def _forward(self, *args: int) -> None:
        self._lib.forward(*args, *self._math)

    def score(self, x: Scores, batch: Batch, blank: int) -> Scores:
        with self._lock:
            if not self._cleanup.alive:
                raise RuntimeError("native CTC scorer is closed")
            result = scaled_scores(x, batch, blank, self._lib.scaled)
            if result is None:
                return log_scores(x, batch, blank, self._forward)
            retry = np.flatnonzero(np.isnan(result))
            if len(retry):
                result[retry] = log_scores(x, [batch[i] for i in retry], blank, self._forward)
            return result

    def close(self) -> None:
        with self._lock:
            self._cleanup()
