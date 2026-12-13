# Install the typing page on macOS or Linux

These unsigned packages contain Fidetype, CPython and NumPy. The typing page runs a synthetic decoder and its trust guard on your computer. You need a browser. The bundled interpreter runs both demos without a Python installation.

| Local package | Install and start | Stop |
|---|---|---|
| Apple Silicon Mac, macOS 14 or later, `.pkg` | Open the package in Installer. In Applications, open **Fidetype**, then double-click **Typing Page.command** or **Synthetic Demo.command**. Terminal shows the local page address or the text demo. | Press Control-C in the typing page's terminal. The text demo exits after its last decision. |
| Debian-compatible x86-64 Linux with glibc 2.28 or later, `.deb` | Use the system package installer or `sudo apt install ./fidetype_VERSION_amd64.deb` with the actual filename. Select **Fidetype Typing Page** or **Fidetype Synthetic Demo** from the application menu. The same launchers are available at `/opt/fidetype/ui` and `/opt/fidetype/demo`. | Press Control-C in the typing page's terminal. |

For Lab Streaming Layer input, choose the package with `-lsl.pkg` or `+lsl_amd64.deb` in its filename. This variant includes pylsl and its native library for offline use. The Linux LSL package requires glibc 2.35 or later and libstdc++ from GCC 12 or later. The base package keeps its existing requirements.

The packages are local builds. Public distribution, signing and notarization have separate release gates. macOS may block an unsigned package under your device policy.

## Build and check a package

Use an Apple Silicon macOS runner for the Mac package. Use an x86-64 Debian-compatible runner for the Linux install test. From the project root, use Python 3.12 or later in a disposable build environment. The build exports the current commit, builds the same project wheel used by the Windows installer, and verifies the runtime and NumPy downloads before assembly.

```sh
buildroot=$(mktemp -d)
python3 -m venv "$buildroot/host"
py="$buildroot/host/bin/python"
"$py" -m pip install --only-binary=:all: --require-hashes -r tools/installer/build-requirements.txt
target=linux-x64  # use mac-arm64 on an Apple Silicon Mac
"$py" -IB tools/installer/unix/payload.py "$target" --cache "$buildroot/cache" --out "$buildroot/build"
"$py" -IB tools/installer/unix/package.py "$target" "$buildroot/build"
```

To build the LSL variant, add `--with-lsl` to the `payload.py` command above and use a new build directory. The build verifies the platform wheel against the lockfile and includes upstream notices under `pylsl-1.18.6.dist-info/licenses/` in the installed runtime.

The package is in the build directory. The desktop-package workflow installs it on a disposable matching runner, starts the installed typing page, checks for a final synthetic decision, stops it, and runs the installed terminal demo. The workflow has read-only repository access.

Runtime notices are in the installed `notices` folder, the Python library and the NumPy distribution's `licenses` folder. The source revision is in `THIRD-PARTY-NOTICES.txt`. The build uses the portable CPython release and verifies its architecture-specific SHA-256. [Python Build Standalone](https://docs.astral.sh/python-build-standalone/), [CPython runtime digests](https://github.com/astral-sh/uv/blob/0.10.4/crates/uv-python/download-metadata.json)
