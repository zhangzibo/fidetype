# Install on Windows (no Python needed)

Install Fidetype on Windows with one installer. The base installation works without Python, admin rights or a command line.

**Status:** Alpha ([status levels](glossary.md#status-levels)). The installer is a **beta**. It is **not signed** yet, so Windows shows a warning before it runs. This page tells you how to check the file and continue.

## What you get

| Item | What it does |
|---|---|
| Start menu: **Fidetype typing page (demo)** | Opens the [typing page](typing-ui.md) in your browser with made-up decoder output and a real trust guard. Close its window to stop it |
| Start menu: **Fidetype collector (demo)** | Replays one synthetic stream through an example trust configuration, saves the decisions and stops |
| Start menu: **Fidetype command prompt** | A command prompt where the `fidetype` command works. It prints a few commands to try |
| `fidetype` on your PATH | After the install, the `fidetype` command works in every new terminal (Command Prompt or PowerShell). You can turn this off in the installer |
| Start menu: **Uninstall Fidetype** | Removes everything that the installer added |

The installer contains its own Python (the embeddable package from python.org), the Fidetype package and numpy. It does not change any other Python on your computer, and other Pythons do not change it: the bundled Python ignores `PYTHONPATH`, `PYTHONHOME` and the user site folder (`%APPDATA%\Python`).

**Not included:**

- **No model weights.** The pretrained decoders are not released yet ([pretrained decoders](pretrained-decoders.md)). The demo, the typing page and `fidetype live --source synthetic` work without weights.
- For BrainFlow, HDF5 and dataset loaders, install the [Python package](getting-started.md#1-install).
- No recordings and no participant data.

## Requirements

| Item | Need |
|---|---|
| Windows | Windows 10 or 11, 64-bit (x64) |
| Disk | about 80 MB for the base installation. Setup shows the space required for the selected components |
| Rights | a normal user account. The installer needs no admin rights. It installs for your user account only |
| Network | for the installer download and, if needed, the optional LSL prerequisite. Fidetype itself runs offline |

**Optional LSL input.** Install the latest supported Microsoft Visual C++ v14 Redistributable for **x64** before selecting the Lab Streaming Layer component. Installing or repairing the Microsoft runtime may require administrator approval. If Setup reports a missing runtime, install it and retry, or clear the LSL component to continue with the base installation. [Microsoft's supported downloads](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist)

## 1. Download

**From a release (from version 0.2.0).** The GitHub Actions workflow **release-installer** builds the installer from the release tag `py-vX.Y.Z` and attaches it to the GitHub release of that tag. It is still an unsigned preview. The workflow checks that the version in the installer file is the version of the tag. It makes only a draft release; a maintainer checks the draft and publishes it by hand.

1. Open the [releases page](https://github.com/zhangzibo/fidetype/releases) and the release `py-vX.Y.Z` that you want.
2. Under **Assets**, download the two files `fidetype-<version>-windows-x64-setup.exe` and `fidetype-<version>-windows-x64-setup.exe.sha256`.
3. Continue with step 2. To compare the hash with the log, open the **release-installer** run of the tag: the step **Write the SHA-256 file** prints the hash.

**From a build of the main branch** (newer than the last release, for testing). The GitHub Actions workflow **installer** makes the installer as a workflow download. It runs when a push to the main branch changes the package or the installer files (not on every push), and when a maintainer starts it by hand. Pull request runs build and test the installer, but they do not upload it.

1. Open the [installer runs for pushes to main](https://github.com/zhangzibo/fidetype/actions/workflows/installer.yml?query=branch%3Amain+event%3Apush). This link shows only runs of the event **push** on the branch **main**. Do not use a run of a pull request. You must be signed in to GitHub to download a workflow file.
2. Open the newest run with a green check. Make sure that the run page shows the branch `main` and the event `push`.
3. Under **Artifacts**, download `fidetype-windows-installer-unsigned`. It is a ZIP file.
4. Extract the ZIP file. It contains two files:
   - `fidetype-<version>-windows-x64-setup.exe`: the installer
   - `fidetype-<version>-windows-x64-setup.exe.sha256`: its SHA-256 checksum

A workflow download stays available for 14 days. After that, it is deleted. If no run of the last 14 days has a download, there is no installer to download until the next run.

## 2. Check the SHA-256

The checksum shows that the file is complete and not changed. Open PowerShell in the folder with the two files and run:

```powershell
Get-FileHash .\fidetype-0.2.0-windows-x64-setup.exe -Algorithm SHA256
Get-Content .\fidetype-0.2.0-windows-x64-setup.exe.sha256
```

The two hash values must be the same (upper or lower case does not matter). Without PowerShell, use `certutil -hashfile fidetype-0.2.0-windows-x64-setup.exe SHA256` in Command Prompt.

The `.sha256` file comes from the same ZIP file as the installer. It finds a broken or incomplete file. It does not show that the file comes from the Fidetype project: a person who changes the installer can also change the `.sha256` file.

For a better check, compare the hash with the log of the run:

1. Open the same run (event **push**, branch **main**).
2. Open the job, then the step **Build the installer**. Its log prints the line `sha256    : <hash>`. The run summary shows the same hash.
3. The hash in the log must be the same as your `Get-FileHash` result.

GitHub also shows a **digest** (SHA-256) for each artifact on the run page, next to the artifact name. The step **Artifact digest** prints it in the log. This digest is the hash of the ZIP file that you downloaded, not of the `.exe` file. To check it, run `Get-FileHash .\fidetype-windows-installer-unsigned.zip -Algorithm SHA256` on the ZIP file before you extract it.

If the values are different, do not run the installer. Download it again.

## 3. Install

1. Double-click the `-setup.exe` file.
2. Your browser or Windows can warn you first:
   - **Browser:** "This file is not commonly downloaded". Select **Keep** (or **Keep anyway**).
   - **Windows SmartScreen:** "Windows protected your PC". Select **More info**. Check that the app name is `fidetype-<version>-windows-x64-setup.exe`. The publisher is **Unknown publisher**, because the installer is not signed. Then select **Run anyway**.
3. Read and accept the licence (Apache-2.0).
4. Keep the default folder (`%LOCALAPPDATA%\Programs\Fidetype`) or select another one. The folder must be new or empty (or an earlier Fidetype install). The installer refuses a folder that contains other files, so that it never replaces or deletes files that are not its own.
5. Select **WebSocket device connection** to connect a decoder that sends NeuralTextStream over WebSocket. Select **Accelerated EEG and EMG signal filters** to use SciPy with [signal processing presets](signal-processing.md). Select **Lab Streaming Layer device connection** for LSL input. Setup includes these three optional components for offline use. The base installation leaves them unchecked. The LSL component includes the Python and native libraries and their notices in `pylsl-1.18.6.dist-info/licenses/` under the installed runtime.
6. Keep **Add the fidetype command to PATH** selected if you want the command in every terminal.
   To remove the entry added by Setup, run the installer again and clear this option. Open a new terminal after Setup finishes.
   Some older installs have no record of who added the entry. Setup preserves it in that case. To remove it yourself, open **Edit environment variables for your account** and remove only the Fidetype install's `bin` directory from your user **Path**.
7. Select **Install**, then **Finish**.

**Why the warning?** Windows trusts an installer when a known publisher signs it. A signing certificate costs money. This beta is not signed. The project plans to apply to SignPath Foundation (see the [code signing policy](code-signing-policy.md)). Until then, the SHA-256 check in step 2 is your check. The policy also states who approves releases and what the installer does with your data.

**Silent install** (for example for an IT department or a test machine):

```powershell
.\fidetype-0.2.0-windows-x64-setup.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART
# other folder:      /DIR="D:\Apps\Fidetype"   (a new or empty folder)
# deselect PATH:     /MERGETASKS="!addtopath"
# include all optional components: /COMPONENTS="base,websocket,signal,lsl"
```

A silent install that cannot continue (for example, the folder is not empty) exits with code 7 and changes nothing.

**Install over an earlier version.** Run the new installer. It uses the folder of the earlier install and does not ask for a folder. It replaces the `runtime\` folder and the launchers in `bin\`. It keeps other files in the install folder. If you give a different folder (`/DIR`) while Fidetype is installed, the installer stops with a message: uninstall Fidetype first, or use the same folder. If you deleted the earlier install folder by hand, the installer removes its old PATH entry and installs into the new folder.

## 4. Start

- Open the Start menu and select **Fidetype typing page (demo)**. The page opens in your browser at `http://127.0.0.1:8780/`. If port 8780 is in use, Fidetype uses a free port and opens the page there. The window shows the address. Only your computer can open the page.
- Select **Fidetype collector (demo)** to run the bundled collector example. Open `%LOCALAPPDATA%\Fidetype\collector-demo` in File Explorer. Each run creates a folder with `decisions.jsonl` and `metrics.json`. The example removes decoded text from the decisions. See the [collector guide](collector.md) to use your own configuration.
- Or open a **new** terminal (the PATH change applies to new windows only) and run:

```powershell
fidetype --version
fidetype ui                     # the typing page (demo)
fidetype demo --fast            # the trust layer demo in the terminal
fidetype live --source synthetic --duration 20
```

Read [typing page](typing-ui.md) and [live decode](live-decode.md) for the options.

**Stop a command** with Ctrl+C. The program receives the interrupt directly and can finish its cleanup. In the Fidetype command prompt, you can then enter another command.

## 5. Uninstall

Use one of these:

- **Settings → Apps → Installed apps → Fidetype → Uninstall**.
- Start menu: **Uninstall Fidetype**.
- Silent: `"%LOCALAPPDATA%\Programs\Fidetype\unins000.exe" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART`

The uninstaller removes the files that the installer added, the `runtime\` folder, the Start menu entries, the uninstall entry and the PATH entry. It removes the install folder if it is then empty. It keeps all other PATH entries, their order and the type of the PATH value. If you remove the other entries after installation and only the setup-added entry remains, uninstall deletes the user PATH value. If your user PATH was empty before the install, it stays as an empty value. It does not remove files that you saved in other folders (for example decision logs in your Documents folder).

## Files and folders

| Path (in the install folder) | Content |
|---|---|
| `bin\` | `fidetype.exe`, `fidetype-collector.exe`, `nts-conform.exe`, and the one-time command prompt setup script `fidetype-prompt.cmd` |
| `runtime\` | the bundled Python and its packages (`Lib\site-packages`) |
| `collector-demo\` | the collector launcher, example configuration, toy trust configuration and synthetic input |
| `LICENSE.txt` | the Fidetype licence (Apache-2.0) |
| `THIRD-PARTY-NOTICES.txt` | the bundled parts and where their licences are |
| `fidetype-install.marker` | shows that the folder is a Fidetype install. The installer replaces `runtime\` and `bin\` only in a folder with this file. Do not delete it |
| `fidetype-path-state.txt` | the state of your user PATH before the install (for the uninstaller) |
| `unins000.exe` | the uninstaller |

## Build the installer yourself

The default build verifies the pinned Inno Setup installer before running it, including on a cache hit. It checks the SHA-256 of the executable, its detached signature, the standalone verifier and the upstream installer signing key. It then runs `ISSigTool verify` with that key. To run just this check, use `./tools/installer/build_windows.ps1 -VerifyInnoOnly`. The explicit `-Iscc` option uses a compiler you supply and trust. [Upstream verification guide](https://jrsoftware.org/inno-setup/downloads/verify)

The build is one script. It needs 64-bit Windows with the .NET Framework C# compiler, PowerShell, git and a throwaway venv with Python 3.12 or later (only to build the wheel). The script installs the pinned build tools into that venv. It builds the wheel from the last commit (`git archive HEAD`), so uncommitted changes are not in the installer. It needs no admin rights and no paid tool.

```powershell
python -m venv --without-pip C:\temp\hostvenv
powershell -ExecutionPolicy Bypass -File tools\installer\build_windows.ps1 -OutDir C:\temp\fidetype-installer -HostPython C:\temp\hostvenv\Scripts\python.exe
powershell -ExecutionPolicy Bypass -File tools\installer\test_windows_install.ps1 -Installer C:\temp\fidetype-installer\dist\fidetype-0.2.0-windows-x64-setup.exe -HostPython C:\temp\hostvenv\Scripts\python.exe
```

| File | Purpose |
|---|---|
| [`tools/installer/build_windows.ps1`](../tools/installer/build_windows.ps1) | Downloads the pinned embeddable Python and Inno Setup (SHA-256 checked), builds the payload and the installer, writes the `.sha256` file |
| [`tools/installer/fidetype.iss`](../tools/installer/fidetype.iss) | The Inno Setup script: per-user install, Start menu entries, PATH entry, uninstaller |
| [`tools/installer/requirements-windows.txt`](../tools/installer/requirements-windows.txt) | The bundled third-party packages, pinned with hashes |
| [`tools/installer/build-requirements.txt`](../tools/installer/build-requirements.txt) | Wheel versions and hashes for pip, hatchling and its dependencies. The build verifies the pip wheel before running it in the throwaway venv. For an offline build, keep that wheel in the build folder's `cache` directory alongside the other cached inputs. |
| [`tools/installer/test_windows_install.ps1`](../tools/installer/test_windows_install.ps1) | Refused install into a foreign folder, silent install, isolation check, smoke test (all launchers, `fidetype` through PATH, the typing page with the demo source, `fidetype demo`), install over the same folder, silent uninstall, exact PATH check (value and type). With `-PathEdgeCases` (CI runners only): PATH edge cases |
| [`.github/workflows/installer.yml`](../.github/workflows/installer.yml) | The same build and test on a clean Windows runner. Only pushes to main and manual runs on main upload the workflow download |
| [`.github/workflows/release-installer.yml`](../.github/workflows/release-installer.yml) | On a release tag `py-vX.Y.Z`: runs the same build and test on the tag, checks the installer version against the tag, and attaches the installer and its `.sha256` file to a draft release |

**Why this approach.** The python.org embeddable package is the normal CPython, so Fidetype runs exactly as from `pip install`, with its package files (web page, conformance vectors) in place. A freezer (PyInstaller, Nuitka) changes how Python finds modules and files and needs extra rules for each of them. Inno Setup is free, maintained and makes per-user installers with an uninstaller. Both tools are pinned and checked by hash on every build.

The test script changes your user PATH during the test and restores it at the end. The `-PathEdgeCases` mode runs only on a CI runner.

**Licences of the bundled parts:** Python (PSF License), numpy (BSD-3-Clause, with the licences of its bundled libraries), Fidetype (Apache-2.0). Inno Setup (Inno Setup License) only makes the installer; it is not part of Fidetype.

## Limits and next steps

- **Not signed.** SmartScreen warns until the installer is signed (see step 3).
- **Windows x64 only.** Installers for macOS and Linux come later. On these systems, use `pip install fidetype` ([getting started](getting-started.md#1-install)).
- **Releases are drafts first.** The release workflow attaches the installer to a draft release. A maintainer publishes each release by hand.
- **No automatic updates.** To update, uninstall and install the new version (or install over it).
