# Install on Windows (no Python needed)

Install Fidetype on Windows with one installer. You do not need Python, admin rights or a command line.

**Status:** Alpha ([status levels](glossary.md#status-levels)). The installer is a **beta**. It is **not signed** yet, so Windows shows a warning before it runs. This page tells you how to check the file and continue.

## What you get

| Item | What it does |
|---|---|
| Start menu: **Fidetype typing page (demo)** | Opens the [typing page](typing-ui.md) in your browser with made-up decoder output and a real trust guard. Close its window to stop it |
| Start menu: **Fidetype command prompt** | A command prompt where the `fidetype` command works. It prints a few commands to try |
| `fidetype` on your PATH | After the install, the `fidetype` command works in every new terminal (Command Prompt or PowerShell). You can turn this off in the installer |
| Start menu: **Uninstall Fidetype** | Removes everything that the installer added |

The installer contains its own Python (the embeddable package from python.org), the Fidetype package and numpy. It does not change any other Python on your computer, and other Pythons do not change it.

**Not included:**

- **No model weights.** The pretrained decoders are not released yet ([pretrained decoders](pretrained-decoders.md)). The demo, the typing page and `fidetype live --source synthetic` work without weights.
- **No optional extras** (LSL, BrainFlow, WebSocket, HDF5, dataset loaders). For these, install the Python package: [getting started](getting-started.md#1-install).
- No recordings and no participant data.

## Requirements

| Item | Need |
|---|---|
| Windows | Windows 10 or 11, 64-bit (x64) |
| Disk | about 80 MB |
| Rights | a normal user account. The installer needs no admin rights. It installs for your user account only |
| Network | only to download the installer. Fidetype itself runs offline |

## 1. Download

There is no release page for the installer yet. Each build of the main branch makes the installer as a download of the GitHub Actions workflow **installer**:

1. Open the [installer workflow runs](https://github.com/zhangzibo/fidetype/actions/workflows/installer.yml). You must be signed in to GitHub to download a workflow file.
2. Open the newest run with a green check.
3. Under **Artifacts**, download `fidetype-windows-installer-unsigned`. It is a ZIP file.
4. Extract the ZIP file. It contains two files:
   - `fidetype-<version>-windows-x64-setup.exe`: the installer (about 22 MB)
   - `fidetype-<version>-windows-x64-setup.exe.sha256`: its SHA-256 checksum

A workflow download stays available for 14 days.

## 2. Check the SHA-256

The checksum shows that the file is complete and not changed. Open PowerShell in the folder with the two files and run:

```powershell
Get-FileHash .\fidetype-0.1.0-windows-x64-setup.exe -Algorithm SHA256
Get-Content .\fidetype-0.1.0-windows-x64-setup.exe.sha256
```

The two hash values must be the same (upper or lower case does not matter). Without PowerShell, use `certutil -hashfile fidetype-0.1.0-windows-x64-setup.exe SHA256` in Command Prompt.

The `.sha256` file comes from the same download. It finds a broken download, but not a changed workflow file. For a second check, open the workflow run, then the step **Build the installer**: its log prints the same `sha256` line.

If the values are different, do not run the installer. Download it again.

## 3. Install

1. Double-click the `-setup.exe` file.
2. Your browser or Windows can warn you first:
   - **Browser:** "This file is not commonly downloaded". Select **Keep** (or **Keep anyway**).
   - **Windows SmartScreen:** "Windows protected your PC". Select **More info**, check that the app name is `fidetype-<version>-windows-x64-setup.exe`, then select **Run anyway**.
3. Read and accept the licence (Apache-2.0).
4. Keep the default folder (`%LOCALAPPDATA%\Programs\Fidetype`) or select another one.
5. Keep **Add the fidetype command to PATH** selected if you want the command in every terminal.
6. Select **Install**, then **Finish**.

**Why the warning?** Windows trusts an installer when a known publisher signs it. A signing certificate costs money. This beta is not signed. The project plans to apply to a free code-signing programme for open-source projects (for example SignPath Foundation). Until then, the SHA-256 check in step 2 is your check.

**Silent install** (for example for an IT department or a test machine):

```powershell
.\fidetype-0.1.0-windows-x64-setup.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART
# other folder:      /DIR="D:\Apps\Fidetype"
# no PATH change:    /MERGETASKS="!addtopath"
```

## 4. Start

- Open the Start menu and select **Fidetype typing page (demo)**. The page opens in your browser at `http://127.0.0.1:8780/`. Only your computer can open it.
- Or open a **new** terminal (the PATH change applies to new windows only) and run:

```powershell
fidetype --version
fidetype ui                     # the typing page (demo)
fidetype demo --fast            # the trust layer demo in the terminal
fidetype live --source synthetic --duration 20
```

Read [typing page](typing-ui.md) and [live decode](live-decode.md) for the options.

**Stop a command** with Ctrl+C. The launcher is a `.cmd` file, so Command Prompt can then ask "Terminate batch job (Y/N)?". Type `Y`.

## 5. Uninstall

Use one of these:

- **Settings → Apps → Installed apps → Fidetype → Uninstall**.
- Start menu: **Uninstall Fidetype**.
- Silent: `"%LOCALAPPDATA%\Programs\Fidetype\unins000.exe" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART`

The uninstaller removes the install folder, the Start menu entries, the uninstall entry and the PATH entry. It keeps all other PATH entries. It does not remove files that you saved in other folders (for example decision logs in your Documents folder).

## Files and folders

| Path (in the install folder) | Content |
|---|---|
| `bin\` | `fidetype.cmd`, `fidetype-collector.cmd`, `nts-conform.cmd`, `fidetype-prompt.cmd` |
| `runtime\` | the bundled Python and its packages (`Lib\site-packages`) |
| `LICENSE.txt` | the Fidetype licence (Apache-2.0) |
| `THIRD-PARTY-NOTICES.txt` | the bundled parts and where their licences are |
| `unins000.exe` | the uninstaller |

## Build the installer yourself

The build is one script. It needs Windows, PowerShell and a Python 3.12 or later with pip (only to build the wheel). It needs no admin rights and no paid tool.

```powershell
python -m venv C:\temp\hostvenv
powershell -ExecutionPolicy Bypass -File tools\installer\build_windows.ps1 -OutDir C:\temp\fidetype-installer -HostPython C:\temp\hostvenv\Scripts\python.exe
powershell -ExecutionPolicy Bypass -File tools\installer\test_windows_install.ps1 -Installer C:\temp\fidetype-installer\dist\fidetype-0.1.0-windows-x64-setup.exe
```

| File | Purpose |
|---|---|
| [`tools/installer/build_windows.ps1`](../tools/installer/build_windows.ps1) | Downloads the pinned embeddable Python and Inno Setup (SHA-256 checked), builds the payload and the installer, writes the `.sha256` file |
| [`tools/installer/fidetype.iss`](../tools/installer/fidetype.iss) | The Inno Setup script: per-user install, Start menu entries, PATH entry, uninstaller |
| [`tools/installer/requirements-windows.txt`](../tools/installer/requirements-windows.txt) | The bundled third-party packages, pinned with hashes |
| [`tools/installer/test_windows_install.ps1`](../tools/installer/test_windows_install.ps1) | Silent install, smoke test (`fidetype --version`, `fidetype ui --help`, the typing page with the demo source, `fidetype demo`), silent uninstall, PATH check |
| [`.github/workflows/installer.yml`](../.github/workflows/installer.yml) | The same build and test on a clean Windows runner for each change, and the workflow download |

**Why this approach.** The python.org embeddable package is the normal CPython, so Fidetype runs exactly as from `pip install`, with its package files (web page, conformance vectors) in place. A freezer (PyInstaller, Nuitka) changes how Python finds modules and files and needs extra rules for each of them. Inno Setup is free, maintained and makes per-user installers with an uninstaller. Both tools are pinned and checked by hash.

**Licences of the bundled parts:** Python (PSF License), numpy (BSD-3-Clause, with the licences of its bundled libraries), Fidetype (Apache-2.0). Inno Setup (Inno Setup License) only makes the installer; it is not part of Fidetype.

## Limits and next steps

- **Not signed.** SmartScreen warns until the installer is signed (see step 3).
- **Windows x64 only.** Installers for macOS and Linux come later. On these systems, use `pip install fidetype` ([getting started](getting-started.md#1-install)).
- **No release page yet.** Publishing the installer as a release is a maintainer step.
- **No automatic updates.** To update, uninstall and install the new version (or install over it).
- **No extras and no weights** (see [What you get](#what-you-get)).
- The launchers are `.cmd` files, not `.exe` files (see the Ctrl+C note in step 4).
