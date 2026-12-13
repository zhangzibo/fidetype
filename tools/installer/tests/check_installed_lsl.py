"""Check the selected desktop runtime, without opening an outlet or inlet."""
from importlib.metadata import distribution
from pathlib import Path
import sys

import pylsl
from pylsl.lib import lib


def main():
    runtime = Path(sys.executable).resolve().parent
    if sys.platform != "win32":
        runtime = runtime.parent
    package = Path(pylsl.__file__).resolve().parent
    assert package.is_relative_to(runtime)
    native = Path(lib._name)
    assert native.is_absolute() and native.resolve().parent == package / "lib"
    assert pylsl.library_version() > 0
    dist = distribution("pylsl")
    assert dist.version == "1.18.6"
    notices = package.parent / f"pylsl-{dist.version}.dist-info" / "licenses"
    for name in ("pylsl", "liblsl", "boost", "loguru", "pugixml"):
        assert (notices / f"{name}.txt").stat().st_size > 0


if __name__ == "__main__":
    main()
