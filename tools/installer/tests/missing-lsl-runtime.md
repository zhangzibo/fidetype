# Verify the Windows LSL installer prerequisite

The `missing-lsl-runtime` case checks the public x64 Setup with `/COMPONENTS=base,lsl`. A qualifying refusal has exit code 7 and the full prerequisite message logged by `PrepareToInstall`. The generated logic cases cover the exact record, a present DLL, a registered runtime, an unrelated failure and misleading or incomplete log lines.

## Offline batch

From the checkout root, run the generated checks in Windows PowerShell:

```powershell
powershell.exe -NoProfile -File tools\installer\tests\test_missing_lsl_runtime_logic.ps1
```

This command uses generated log lines and runtime facts, plus the prerequisite string in the checked-out Inno source. It reads no registry settings and does not start Setup.

## Disposable VM batch

Use a fresh snapshot of an x64 Windows VM with a new ordinary local user, no prior Fidetype install or settings, and no x64 Visual C++ v14 runtime. The runner recognizes Hyper-V, VMware and VirtualBox guest models. Use a non-elevated native 64-bit Windows PowerShell session. Provision the three PowerShell files together, the public Setup executable on a local drive, and its SHA-256 from the trusted build record. Use the same build revision for the executable and the offline source check. A machine name and VM model check supplement the operator's clean-snapshot confirmation.

Run only inside that guest. Replace the three example values with the reserved guest name, artifact path and independently recorded digest:

```powershell
powershell.exe -NoProfile -File tools\installer\tests\test_missing_lsl_runtime_vm.ps1 -DisposableVm -ExpectedComputerName FT-VM-01 -Installer C:\artifacts\fidetype-setup.exe -InstallerSha256 "REPLACE_WITH_TRUSTED_SHA256"
```

The preflight enumerates the native system directory for `MSVCP140.dll`, checks the x64 runtime registration in both registry views and rejects prior app traces. A present runtime, inconsistent image or unreadable prerequisite state stops the test. Select another clean snapshot if any check fails. Removing or renaming runtime files invalidates the case.

The runner uses a fresh target, disables the installer PATH task, and checks the raw per-user PATH value and registry type before and after Setup. It checks the target, standard installation and settings directories, Start menu and uninstall keys. It leaves the unique evidence directory and Setup log in the guest. Record the snapshot identity, installer digest, exit status and log path. Unexpected success, timeout or residue is a failure. Preserve the guest evidence without uninstalling or restoring settings from the script.

The existing installer install/reinstall, installed LSL and PATH edge cases remain separate positive checks. A passing generated check does not supply the missing-runtime VM result.
