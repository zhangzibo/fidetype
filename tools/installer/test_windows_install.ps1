<#
.SYNOPSIS
  Installs the Fidetype Windows installer silently, checks it, and uninstalls it again.

.DESCRIPTION
  Default mode. Checks, in order:
    1. an install into a foreign folder that is not empty is refused (exit code not 0), and the folder,
       the uninstaller entry and the user PATH do not change;
    2. the silent install (per user) succeeds and writes the launchers, the marker file, the Start-menu entries,
       the uninstaller entry and the user PATH entry (the PATH value type does not change);
    3. isolation: with a fake APPDATA and PYTHONUSERBASE that hold a planted user-site .pth file, a hostile
       PYTHONPATH and PYTHONHOME, and a hostile current folder, the launchers and the bundled Python use none of them;
    4. `fidetype --version`, `fidetype ui --help`, `fidetype-collector --help`, `nts-conform --help`,
       `fidetype-prompt.cmd`, and `fidetype --version` found through the user PATH;
    5. headless: `fidetype ui --no-browser` with the demo source serves the page and at least one
       final trust decision (GET / and GET /api/state); the collector shortcut replays its example, stops
       and writes a final decision and metrics;
    6. `fidetype demo --fast` runs;
    7. an install into a different folder while Fidetype is installed is refused;
    8. an install over the same folder removes stale runtime files, keeps foreign files in bin\ and in the
       install folder, and keeps the user PATH as it was after the first install;
    9. the silent uninstall exits with code 0 and removes the folder, the Start-menu entries, the uninstaller
       entry and the PATH entry, and the user PATH is exactly as before (value, value type, and missing or not).
  If the user PATH differs after the uninstall, the script restores the old value and type, and fails.

  -PathEdgeCases mode (CI runners only; it refuses to run elsewhere): sets the user PATH to edge cases
  (REG_SZ, REG_EXPAND_SZ, trailing ';', empty value, no value, %VAR% entries, a value that is not a string),
  installs and uninstalls for each, and checks the value and its type after each step. It also checks that an
  install into a new folder removes the stale PATH entry of an earlier install whose folder was deleted by hand.
  At the end it restores the PATH value of the runner.

.PARAMETER Installer
  The setup .exe from build_windows.ps1.

.PARAMETER InstallDir
  Install folder for the test. Default: a new folder in %TEMP%.

.PARAMETER Version
  Expected version. Default: from the installer file name.

.PARAMETER HostPython
  Optional build venv interpreter. Also check its installed pip against the build marker.

.PARAMETER PathEdgeCases
  Run the PATH edge cases instead of the default checks. Only on a CI runner (GITHUB_ACTIONS=true).

.PARAMETER ExpectKtModel
  In the default VM test, verify a private installer omits the KT model on the base install,
  selects ktsemg on reinstall, runs the bundled model and guard, then withdraws it on a base reinstall.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Installer,
    [string]$InstallDir = (Join-Path $env:TEMP ("fidetype-install-test-" + [guid]::NewGuid().ToString('N').Substring(0, 8))),
    [string]$Version = '',
    [switch]$PathEdgeCases,
    [string]$HostPython = '',
    [switch]$ExpectKtModel
)

$ErrorActionPreference = 'Stop'
if ($ExpectKtModel -and $PathEdgeCases) { throw '-ExpectKtModel requires the default install/reinstall test.' }
$AppId = '{7C87686E-2A8A-42BE-B564-D77AAAC8B825}_is1'
$UninstKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\$AppId"
$StartMenu = Join-Path ([Environment]::GetFolderPath('Programs')) 'Fidetype'
$MarkerName = 'fidetype-install.marker'
$Launchers = @('fidetype.exe', 'fidetype-collector.exe', 'nts-conform.exe', 'fidetype-prompt.cmd')
$Installer = (Resolve-Path $Installer).Path
if (-not $Version) {
    $pattern = if ($ExpectKtModel) { '^fidetype-(.+)-windows-x64-setup(?:-local-kt-semg-lda)?\.exe$' } else { '^fidetype-(.+)-windows-x64-setup\.exe$' }
    if ((Split-Path $Installer -Leaf) -notmatch $pattern) { throw 'pass -Version' }
    $Version = $Matches[1]
}

function Assert-True { param([bool]$Cond, [string]$What) if (-not $Cond) { throw "FAIL: $What" } ; Write-Host "ok: $What" }

function Assert-BuildPip {
    param([string]$Marker, [string]$Requirements, [string]$Python)
    $pipPin = @(Get-Content -LiteralPath $Requirements | Where-Object { $_ -clike 'pip==*' })
    $buildPip = @(Get-Content -LiteralPath $Marker | Where-Object { $_ -clike 'build_tool=pip==*' })
    Assert-True ($pipPin.Count -eq 1 -and $buildPip.Count -eq 1 -and $buildPip[0] -ceq "build_tool=$($pipPin[0])") 'installed marker records the pinned build pip version and wheel hash'
    if ($Python) {
        $actual = & $Python -I -c 'import pathlib, pip, sys; assert sys.prefix != sys.base_prefix and pathlib.Path(pip.__file__).resolve().is_relative_to(pathlib.Path(sys.prefix).resolve()); print(pip.__version__)'
        Assert-True ($LASTEXITCODE -eq 0 -and $pipPin[0].StartsWith("pip==$actual --hash=")) 'installed build-host pip matches the marker'
    }
}

function Test-CollectorShortcut {
    param([string]$Link, [string]$Python, [string]$Scratch)
    Assert-True (Test-Path -LiteralPath $Link) 'collector Start-menu entry exists'
    $shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($Link)
    Assert-True ($shortcut.TargetPath -ieq $Python) 'collector shortcut uses the bundled Python'
    $savedLocal = $env:LOCALAPPDATA
    try {
        $env:LOCALAPPDATA = $Scratch
        $proc = Start-Process -FilePath $Link -PassThru -WindowStyle Hidden
        if (-not $proc.WaitForExit(30000)) {
            $proc.Kill()
            throw 'Collector demo did not stop after the replay'
        }
        Assert-True ($proc.ExitCode -eq 0) 'collector shortcut ran and stopped successfully'
    } finally {
        $env:LOCALAPPDATA = $savedLocal
    }
    $runs = @(Get-ChildItem -LiteralPath (Join-Path $Scratch 'Fidetype\collector-demo') -Filter 'run-*' -Directory)
    Assert-True ($runs.Count -eq 1) 'collector created one new output folder'
    $metrics = Get-Content -Raw -LiteralPath (Join-Path $runs[0].FullName 'metrics.json') | ConvertFrom-Json
    Assert-True ($metrics.state -eq 'stopped' -and $metrics.pipelines.main.receivers.replay.ended_streams -eq 1) 'collector finished one stream'
    $decisions = @(Get-Content -LiteralPath (Join-Path $runs[0].FullName 'decisions.jsonl') | ForEach-Object { $_ | ConvertFrom-Json })
    $finals = @($decisions | Where-Object { $_.type -eq 'trust_decision' -and $_.is_final -and $_.redaction.mode -eq 'drop' })
    Assert-True ($finals.Count -gt 0) 'collector saved a final redacted trust decision'
}

# ---- User PATH: value, value type, and missing or not ----
function Get-UserPathState {
    $k = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Environment')
    try {
        if ($null -eq $k -or -not ($k.GetValueNames() -contains 'Path')) { return [pscustomobject]@{ Exists = $false; Kind = ''; Value = '' } }
        $kind = $k.GetValueKind('Path')
        $v = $k.GetValue('Path', $null, [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
        if ($v -is [array]) { $v = ($v -join "`0") }
        return [pscustomobject]@{ Exists = $true; Kind = "$kind"; Value = "$v" }
    } finally { if ($k) { $k.Close() } }
}
function Format-PathState { param($S) if (-not $S.Exists) { 'missing' } else { "$($S.Kind):'$($S.Value)'" } }
function Test-SamePathState { param($A, $B) ($A.Exists -eq $B.Exists) -and ($A.Kind -ceq $B.Kind) -and ($A.Value -ceq $B.Value) }
function Set-UserPathState {
    param($S)
    $k = [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey('Environment')
    try {
        if (-not $S.Exists) { if ($k.GetValueNames() -contains 'Path') { $k.DeleteValue('Path') } ; return }
        $kind = [Microsoft.Win32.RegistryValueKind]$S.Kind
        if ($kind -eq [Microsoft.Win32.RegistryValueKind]::MultiString) {
            # A typed variable: an if-expression would unroll the array into object[], which SetValue refuses.
            [string[]]$multi = $S.Value -split "`0"
            $k.SetValue('Path', $multi, $kind)
        } else {
            $k.SetValue('Path', [string]$S.Value, $kind)
        }
    } finally { $k.Close() }
}
function Get-UserPathEntries { $s = Get-UserPathState ; if ($s.Exists) { @($s.Value -split ';') } else { @() } }

# ---- Install and uninstall ----
function Invoke-Setup {
    param([string]$Dir, [string]$LogName, [string[]]$Options = @())
    $arguments = @(
        '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', "/DIR=`"$Dir`"", "/LOG=`"$Dir.$LogName.log`"")
    $p = Start-Process -FilePath $Installer -Wait -PassThru -ArgumentList ($arguments + $Options)
    return $p.ExitCode
}
function Invoke-Uninstall {
    param([string]$Dir)
    $unins = Join-Path $Dir 'unins000.exe'
    if (-not (Test-Path $unins)) { return $null }
    $p = Start-Process -FilePath $unins -Wait -PassThru -ArgumentList @('/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', "/LOG=`"$Dir.uninstall.log`"")
    # The uninstaller runs a copy of itself from %TEMP%. The exit code comes back before the copy has finished
    # all its work, so wait for the folder and the uninstaller entry to go.
    $deadline = (Get-Date).AddSeconds(120)
    while ((Get-Date) -lt $deadline -and ((Test-Path $Dir) -or (Test-Path $UninstKey))) { Start-Sleep -Milliseconds 500 }
    return $p.ExitCode
}
function Get-TreeHash {
    param([string]$Dir)
    (Get-ChildItem $Dir -Recurse -File | Sort-Object FullName | ForEach-Object {
        $_.FullName.Substring($Dir.Length) + '=' + (Get-FileHash $_.FullName -Algorithm SHA256).Hash }) -join "`n"
}

$PathBefore = Get-UserPathState
if (Test-Path $UninstKey) { throw 'Fidetype is already installed for this user; uninstall it first' }
New-Item -ItemType Directory -Force (Split-Path $InstallDir -Parent) | Out-Null

# =====================================================================================================
# -PathEdgeCases: CI runner only
# =====================================================================================================
if ($PathEdgeCases) {
    if ($env:GITHUB_ACTIONS -ne 'true') { throw '-PathEdgeCases changes the user PATH many times. It runs only on a CI runner (GITHUB_ACTIONS=true).' }
    $Dir = $InstallDir
    $Bin = Join-Path $Dir 'bin'
    $cases = @(
        @{ Name = 'REG_EXPAND_SZ, trailing ;';  S = [pscustomobject]@{ Exists = $true;  Kind = 'ExpandString'; Value = 'C:\ft-a;%USERPROFILE%\ft-b;' } },
        @{ Name = 'REG_SZ';                     S = [pscustomobject]@{ Exists = $true;  Kind = 'String';       Value = 'C:\ft-a;C:\ft-b' } },
        @{ Name = 'only setup-owned bin remains'; S = [pscustomobject]@{ Exists = $true; Kind = 'String'; Value = 'C:\ft-other' } },
        @{ Name = 'REG_SZ, trailing ;;';        S = [pscustomobject]@{ Exists = $true;  Kind = 'String';       Value = 'C:\ft-a;;' } },
        @{ Name = 'REG_EXPAND_SZ, empty';       S = [pscustomobject]@{ Exists = $true;  Kind = 'ExpandString'; Value = '' } },
        @{ Name = 'REG_SZ, empty';              S = [pscustomobject]@{ Exists = $true;  Kind = 'String';       Value = '' } },
        @{ Name = 'no value';                   S = [pscustomobject]@{ Exists = $false; Kind = '';             Value = '' } },
        @{ Name = 'manual bin before install';  S = [pscustomobject]@{ Exists = $true; Kind = 'String'; Value = $Bin } },
        @{ Name = 'only a %VAR% entry';         S = [pscustomobject]@{ Exists = $true;  Kind = 'ExpandString'; Value = '%SystemRoot%\ft-x' } },
        @{ Name = 'REG_MULTI_SZ (not changed)'; S = [pscustomobject]@{ Exists = $true;  Kind = 'MultiString';  Value = "C:\ft-a`0C:\ft-b" } }
    )
    try {
        foreach ($c in $cases) {
            $s = $c.S
            Write-Host "--- PATH case: $($c.Name) [$(Format-PathState $s)]"
            Set-UserPathState $s
            Assert-True (Test-SamePathState (Get-UserPathState) $s) "case set up: $(Format-PathState (Get-UserPathState))"
            Assert-True ((Invoke-Setup $Dir 'install') -eq 0) 'install exit code 0'
            $after = Get-UserPathState
            if ($s.Kind -eq 'MultiString') {
                Assert-True (Test-SamePathState $after $s) "a PATH that is not a string is not changed: $(Format-PathState $after)"
            } else {
                $expKind = if ($s.Exists) { $s.Kind } else { 'ExpandString' }
                $expValue = if ($s.Value -eq $Bin -or $s.Value -eq '') { $Bin } elseif ($s.Value.EndsWith(';')) { $s.Value + $Bin + ';' } else { $s.Value + ';' + $Bin }
                $exp = [pscustomobject]@{ Exists = $true; Kind = $expKind; Value = $expValue }
                Assert-True (Test-SamePathState $after $exp) "after install: $(Format-PathState $after) (expected $(Format-PathState $exp))"
            }
            if ($c.Name -in @('REG_EXPAND_SZ, trailing ;', 'no value')) {
                Assert-True ((Invoke-Setup $Dir 'deselect-path' @('/MERGETASKS=!addtopath')) -eq 0) 'reinstall without PATH succeeded'
                Assert-True (Test-SamePathState (Get-UserPathState) $s) 'deselecting PATH restored the original value and type'
                if ($s.Exists) {
                    # The user adds the same directory independently while the task is off.
                    $s = [pscustomobject]@{ Exists = $true; Kind = 'ExpandString'; Value = "$($s.Value)$Bin;" }
                    Set-UserPathState $s
                } else {
                    # Re-enabling the task must save the baseline at this point.
                    $s = [pscustomobject]@{ Exists = $true; Kind = 'String'; Value = '' }
                    Set-UserPathState $s
                    Assert-True ((Invoke-Setup $Dir 'reselect-path' @('/MERGETASKS=addtopath')) -eq 0) 'reinstall with PATH succeeded'
                    Assert-True (Test-SamePathState (Get-UserPathState) ([pscustomobject]@{ Exists = $true; Kind = 'String'; Value = $Bin })) 'reselected task added one entry'
                }
            }
            if ($c.Name -eq 'only setup-owned bin remains') {
                Set-UserPathState ([pscustomobject]@{ Exists = $true; Kind = 'String'; Value = $Bin })
                $s = [pscustomobject]@{ Exists = $false; Kind = ''; Value = '' }
            }
            $code = Invoke-Uninstall $Dir
            Assert-True ($code -eq 0) "uninstall exit code 0 (got $code)"
            Assert-True (-not (Test-Path $Dir)) 'uninstall removed the install folder'
            $final = Get-UserPathState
            Assert-True (Test-SamePathState $final $s) "after uninstall: $(Format-PathState $final) (expected $(Format-PathState $s))"
        }

        # Stale entry: an earlier install folder deleted by hand, then an install into a new folder.
        Write-Host '--- PATH case: earlier install folder deleted by hand, new install into another folder'
        $s = [pscustomobject]@{ Exists = $true; Kind = 'ExpandString'; Value = 'C:\ft-a' }
        Set-UserPathState $s
        $DirA = "$Dir-a"; $DirB = "$Dir-b"
        Assert-True ((Invoke-Setup $DirA 'install') -eq 0) 'install A exit code 0'
        Remove-Item $DirA -Recurse -Force
        Assert-True ((Invoke-Setup $DirB 'install') -eq 0) 'install B exit code 0'
        $exp = [pscustomobject]@{ Exists = $true; Kind = 'ExpandString'; Value = "C:\ft-a;$DirB\bin" }
        $after = Get-UserPathState
        Assert-True (Test-SamePathState $after $exp) "the stale entry of A is gone, B is added: $(Format-PathState $after)"
        $code = Invoke-Uninstall $DirB
        Assert-True ($code -eq 0) "uninstall B exit code 0 (got $code)"
        $final = Get-UserPathState
        Assert-True (Test-SamePathState $final $s) "after uninstall: $(Format-PathState $final)"
        Assert-True (-not (Test-Path $UninstKey)) 'uninstaller entry removed'
    } finally {
        foreach ($d in @($Dir, "$Dir-a", "$Dir-b")) { if (Test-Path (Join-Path $d 'unins000.exe')) { Invoke-Uninstall $d | Out-Null } }
        Set-UserPathState $PathBefore
    }
    Assert-True (Test-SamePathState (Get-UserPathState) $PathBefore) 'runner user PATH restored'
    Write-Host 'PASS: PATH edge cases'
    exit 0
}

# =====================================================================================================
# Default mode
# =====================================================================================================
$Bin = Join-Path $InstallDir 'bin'
$Fidetype = Join-Path $Bin 'fidetype.exe'
$Py = Join-Path $InstallDir 'runtime\python.exe'
$Work = "$InstallDir.work"
if (Test-Path $Work) { Remove-Item $Work -Recurse -Force }
New-Item -ItemType Directory -Force $Work | Out-Null
# Run with a clean environment for Python: no PYTHONPATH or PYTHONHOME from the runner.
Remove-Item Env:PYTHONPATH, Env:PYTHONHOME -ErrorAction SilentlyContinue

try {
    # ---- 1. A foreign folder that is not empty is refused ----
    $Foreign = Join-Path $Work 'foreign'
    New-Item -ItemType Directory -Force (Join-Path $Foreign 'bin'), (Join-Path $Foreign 'runtime') | Out-Null
    Set-Content (Join-Path $Foreign 'bin\my-tool.cmd') '@echo my tool'
    Set-Content (Join-Path $Foreign 'runtime\keep.txt') 'mine'
    Set-Content (Join-Path $Foreign 'LICENSE.txt') 'my own licence'
    $treeBefore = Get-TreeHash $Foreign
    $code = Invoke-Setup $Foreign 'install'
    Assert-True ($code -ne 0) "install into a foreign folder that is not empty is refused (exit $code)"
    Assert-True ((Get-TreeHash $Foreign) -ceq $treeBefore) 'the foreign folder did not change'
    Assert-True (-not (Test-Path $UninstKey)) 'no uninstaller entry after the refused install'
    Assert-True (Test-SamePathState (Get-UserPathState) $PathBefore) 'user PATH did not change after the refused install'

    # ---- 2. Silent install ----
    # On a clean image without the prerequisite, exercise the actual component gate.
    $systemDir = if ([Environment]::Is64BitProcess) { 'System32' } else { 'Sysnative' }
    if (-not (Test-Path -LiteralPath (Join-Path $env:SystemRoot "$systemDir\MSVCP140.dll") -PathType Leaf)) {
        $code = Invoke-Setup $InstallDir 'missing-lsl-runtime' @('/COMPONENTS=base,lsl')
        Assert-True ($code -eq 7) 'missing x64 runtime stops setup before installation'
        Assert-True (Select-String -LiteralPath "$InstallDir.missing-lsl-runtime.log" -SimpleMatch 'vc_redist.x64.exe' -Quiet) 'silent setup logged the runtime remedy'
        Assert-True (-not (Test-Path $InstallDir)) 'refused LSL install left no payload'
        Assert-True (-not (Test-Path $UninstKey)) 'refused LSL install left no uninstaller'
        Assert-True (Test-SamePathState (Get-UserPathState) $PathBefore) 'refused LSL install preserved PATH'
    }
    $code = Invoke-Setup $InstallDir 'install'
    Assert-True ($code -eq 0) "silent install exit code 0 (got $code)"
    foreach ($l in $Launchers) { Assert-True (Test-Path (Join-Path $Bin $l)) "bin\$l exists" }
    Assert-True (Test-Path $Py) 'runtime\python.exe exists'
    & $Py -I -c "import importlib.util; assert all(importlib.util.find_spec(n) is None for n in ('websockets', 'scipy', 'pylsl'))"
    Assert-True ($LASTEXITCODE -eq 0) 'fresh base install omits optional components'
    if ($ExpectKtModel) {
        $KtDir = Join-Path $InstallDir 'models\kt-semg-lda'
        Assert-True (-not (Test-Path -LiteralPath $KtDir)) 'base install omits the private KT model'
        $userWeight = Join-Path $KtDir 'kt-semg-lda.weights.json'
        $modelsRoot = Split-Path -Parent $KtDir
        $modelsExisted = Test-Path -LiteralPath $modelsRoot
        New-Item -ItemType Directory -Path $KtDir -Force | Out-Null
        Set-Content -LiteralPath $userWeight -Value 'generated unmanaged file'
        $code = Invoke-Setup $InstallDir 'base-with-unmanaged-model' @('/COMPONENTS=base')
        Assert-True ($code -eq 0) 'base-only reinstall succeeded'
        Assert-True ((Get-Content -LiteralPath $userWeight) -ceq 'generated unmanaged file') 'base reinstall preserved a same-name user file'
        Remove-Item -LiteralPath $userWeight
        [IO.Directory]::Delete($KtDir)
        if (-not $modelsExisted) { [IO.Directory]::Delete($modelsRoot) }
    }
    Assert-True (Test-Path (Join-Path $InstallDir $MarkerName)) "$MarkerName exists"
    Assert-BuildPip (Join-Path $InstallDir $MarkerName) (Join-Path $PSScriptRoot 'build-requirements.txt') $HostPython
    Assert-True (Test-Path $UninstKey) 'uninstaller entry in HKCU'
    Assert-True (Test-Path (Join-Path $StartMenu 'Fidetype typing page (demo).lnk')) 'Start-menu entry: typing page (demo)'
    Assert-True (Test-Path (Join-Path $StartMenu 'Fidetype command prompt.lnk')) 'Start-menu entry: command prompt'
    $PathInstalled = Get-UserPathState
    Assert-True (@(Get-UserPathEntries | Where-Object { $_ -eq $Bin }).Count -eq 1) 'bin folder is on the user PATH once'
    if ($PathBefore.Exists) { Assert-True ($PathInstalled.Kind -ceq $PathBefore.Kind) "user PATH value type kept ($($PathInstalled.Kind))" }

    # ---- 3. Isolation: no user site, no PYTHONPATH, no PYTHONHOME, no current folder ----
    $iso = Join-Path $Work 'iso'
    $hits = Join-Path $iso 'hits'
    New-Item -ItemType Directory -Force $hits | Out-Null
    $pyTag = ((Get-ChildItem (Join-Path $InstallDir 'runtime') -Filter 'python3*._pth').BaseName -replace '^python', '')
    $hitCode = { param($name) "import pathlib; pathlib.Path(r'$hits\$name').write_text('hit')" }
    foreach ($base in @('appdata\Python', 'userbase')) {
        $us = Join-Path $iso "$base\Python$pyTag\site-packages"
        New-Item -ItemType Directory -Force $us | Out-Null
        Set-Content (Join-Path $us 'zz_planted.pth') -Encoding ascii -Value (& $hitCode ('usersite-' + ($base -replace '\\', '-')))
        Set-Content (Join-Path $us 'fidetype.py') -Encoding ascii -Value (& $hitCode 'usersite-module')
    }
    $pp = Join-Path $iso 'pythonpath'
    New-Item -ItemType Directory -Force $pp | Out-Null
    Set-Content (Join-Path $pp 'fidetype.py') -Encoding ascii -Value ((& $hitCode 'pythonpath') + "`nprint('HOSTILE')")
    Set-Content (Join-Path $pp 'sitecustomize.py') -Encoding ascii -Value (& $hitCode 'sitecustomize')
    $cwd = Join-Path $iso 'cwd'
    New-Item -ItemType Directory -Force $cwd | Out-Null
    Set-Content (Join-Path $cwd 'fidetype.py') -Encoding ascii -Value ((& $hitCode 'cwd-module') + "`nprint('HOSTILE')")
    Set-Content (Join-Path $cwd 'fidetype.cmd') -Encoding ascii -Value @('@echo off', "echo hit> `"$hits\cwd-cmd`"", 'echo HOSTILE')
    $saved = @{}
    foreach ($n in @('APPDATA', 'PYTHONUSERBASE', 'PYTHONPATH', 'PYTHONHOME', 'PYTHONSTARTUP')) { $saved[$n] = [Environment]::GetEnvironmentVariable($n, 'Process') }
    Push-Location $cwd
    try {
        $env:APPDATA = Join-Path $iso 'appdata'
        $env:PYTHONUSERBASE = Join-Path $iso 'userbase'
        $env:PYTHONPATH = $pp
        $env:PYTHONHOME = Join-Path $iso 'no-such-home'
        $out = (& $Fidetype --version) -join "`n"
        $okLauncher = ($LASTEXITCODE -eq 0 -and $out -match [regex]::Escape("fidetype $Version") -and $out -notmatch 'HOSTILE')
        # The bundled Python without -I: the ._pth file alone must keep it isolated.
        # No double quotes in the code: Windows PowerShell 5.1 does not escape them for native commands.
        $probe = 'import sys, json, fidetype; print(json.dumps(dict(path=sys.path, file=fidetype.__file__, site=(''site'' in sys.modules))))'
        $raw = & $Py -c $probe
        $okRaw = ($LASTEXITCODE -eq 0)
        $prompt = (& cmd.exe /d /c (Join-Path $Bin 'fidetype-prompt.cmd')) -join "`n"
        $okPrompt = ($LASTEXITCODE -eq 0 -and $prompt -match [regex]::Escape("fidetype $Version") -and $prompt -notmatch 'HOSTILE')
    } finally {
        Pop-Location
        foreach ($n in $saved.Keys) { [Environment]::SetEnvironmentVariable($n, $saved[$n], 'Process') }
    }
    $hitList = @(Get-ChildItem $hits -File | ForEach-Object Name)
    Assert-True ($hitList.Count -eq 0) "isolation: no planted file ran ($($hitList -join ', '))"
    Assert-True $okLauncher "isolation: fidetype.exe --version with hostile APPDATA, PYTHONUSERBASE, PYTHONPATH, PYTHONHOME and current folder: $out"
    Assert-True $okPrompt 'isolation: prompt displays the bundled version from a hostile current folder'
    Assert-True $okRaw 'isolation: runtime\python.exe (without -I) starts with a hostile PYTHONHOME'
    $info = $raw | ConvertFrom-Json
    $rt = (Join-Path $InstallDir 'runtime')
    $foreignPaths = @($info.path | Where-Object { -not ("$_".StartsWith($rt, [StringComparison]::OrdinalIgnoreCase)) })
    Assert-True ($foreignPaths.Count -eq 0) "isolation: sys.path has only runtime folders ($($foreignPaths -join '; '))"
    Assert-True ("$($info.file)".StartsWith($rt, [StringComparison]::OrdinalIgnoreCase)) "isolation: import fidetype loads the installed package ($($info.file))"
    Assert-True (-not $info.site) "isolation: the site module is not imported ($($raw))"

    # ---- 4. Commands ----
    $out = & $Fidetype --version
    Assert-True ($LASTEXITCODE -eq 0 -and "$out" -match [regex]::Escape("fidetype $Version")) "fidetype --version: $out"
    $help = (& $Fidetype ui --help) -join "`n"
    Assert-True ($LASTEXITCODE -eq 0 -and $help -match '--no-browser') 'fidetype ui --help'
    $help = (& (Join-Path $Bin 'fidetype-collector.exe') --help) -join "`n"
    Assert-True ($LASTEXITCODE -eq 0 -and $help -match '--config') 'fidetype-collector.exe --help'
    $help = (& (Join-Path $Bin 'nts-conform.exe') --help) -join "`n"
    Assert-True ($LASTEXITCODE -eq 0 -and $help -match 'usage: nts-conform') 'nts-conform.exe --help'
    # Through PATH, as a new terminal sees it: the user PATH from the registry, then the system PATH.
    $neutral = Join-Path $Work 'neutral'
    New-Item -ItemType Directory -Force $neutral | Out-Null
    $savedPath = $env:Path
    Push-Location $neutral
    try {
        $userPath = [Environment]::ExpandEnvironmentVariables((Get-UserPathState).Value)
        $machinePath = [Environment]::GetEnvironmentVariable('Path', 'Machine')
        $env:Path = "$machinePath;$userPath"
        $where = @(& where.exe fidetype 2>$null)
        $out = (& cmd.exe /d /c 'fidetype --version') -join "`n"
        $okPath = ($LASTEXITCODE -eq 0 -and $out -match [regex]::Escape("fidetype $Version"))
    } finally { Pop-Location; $env:Path = $savedPath }
    Assert-True ($where.Count -ge 1 -and $where[0] -ieq $Fidetype) "PATH lookup finds the installed fidetype.exe ($($where -join '; '))"
    Assert-True $okPath "fidetype --version through PATH: $out"

    # ---- 5. Headless typing page with the demo source ----
    $port = Get-Random -Minimum 20000 -Maximum 40000
    $errLog = Join-Path $Work 'ui.err.txt'
    $ui = Start-Process -FilePath $Py -PassThru -WindowStyle Hidden `
        -RedirectStandardError $errLog -RedirectStandardOutput (Join-Path $Work 'ui.out.txt') `
        -ArgumentList @('-I', '-m', 'fidetype', 'ui', '--no-browser', '--port', "$port", '--speed', '0', '--duration', '90')
    function Get-EntryCount { param($State)
        if ($null -eq $State -or -not ($State.PSObject.Properties.Name -contains 'entries') -or $null -eq $State.entries) { return 0 }
        return @($State.entries | Where-Object { $null -ne $_ }).Count
    }
    try {
        $url = $null; $state = $null
        $deadline = (Get-Date).AddSeconds(80)
        while ((Get-Date) -lt $deadline -and -not $ui.HasExited) {
            Start-Sleep -Milliseconds 500
            if (-not $url) {
                $line = Get-Content $errLog -ErrorAction SilentlyContinue | Select-String -Pattern 'typing page: (http://\S+)'
                if ($line) { $url = $line.Matches[0].Groups[1].Value.TrimEnd('/') } else { continue }
            }
            try { $state = Invoke-RestMethod -Uri "$url/api/state" -TimeoutSec 25 -UseBasicParsing } catch { continue }
            if ((Get-EntryCount $state) -ge 1) { break }   # entries = final trust decisions
        }
        Assert-True ([bool]$url) "typing page started ($url)"
        $page = Invoke-WebRequest -Uri "$url/" -UseBasicParsing -TimeoutSec 20
        Assert-True ($page.StatusCode -eq 200 -and $page.Content -match '<html') 'GET / returns the page'
        Assert-True ((Get-EntryCount $state) -ge 1) "demo source produced decisions ($(Get-EntryCount $state) entries)"
    } finally {
        if (-not $ui.HasExited) { Stop-Process -Id $ui.Id -Force }
        Get-Content $errLog -ErrorAction SilentlyContinue | Select-Object -First 20 | ForEach-Object { Write-Host "  ui: $_" }
    }

    Test-CollectorShortcut (Join-Path $StartMenu 'Fidetype collector (demo).lnk') $Py (Join-Path $Work 'collector-output')

    # ---- 6. fidetype demo --fast ----
    $demo = (& $Fidetype demo --fast) -join "`n"
    Assert-True ($LASTEXITCODE -eq 0 -and $demo -match 'COMMIT|ABSTAIN') 'fidetype demo --fast'

    # ---- 7. Another folder while Fidetype is installed is refused ----
    $Other = Join-Path $Work 'other'
    $code = Invoke-Setup $Other 'install'
    Assert-True ($code -ne 0) "install into another folder while installed is refused (exit $code)"
    Assert-True (-not (Test-Path (Join-Path $Other 'bin'))) 'nothing was installed into the other folder'
    Assert-True (Test-SamePathState (Get-UserPathState) $PathInstalled) 'user PATH did not change after the refused install'

    # ---- 8. Install over the same folder ----
    $stale = Join-Path $InstallDir 'runtime\Lib\site-packages\zz_stale_pkg'
    New-Item -ItemType Directory -Force $stale | Out-Null
    Set-Content (Join-Path $stale '__init__.py') 'stale = True'
    Set-Content (Join-Path $Bin 'user-tool.cmd') '@echo user tool'
    Set-Content (Join-Path $InstallDir 'notes.txt') 'user notes'
    $components = if ($ExpectKtModel) { '/COMPONENTS=base,websocket,signal,ktsemg' } else { '/COMPONENTS=base,websocket,signal' }
    $code = Invoke-Setup $InstallDir 'reinstall' @($components)
    Assert-True ($code -eq 0) "install over the same folder exit code 0 (got $code)"
    & $Py -I (Join-Path $PSScriptRoot 'check_windows_components.py')
    Assert-True ($LASTEXITCODE -eq 0) 'installed components filtered generated samples and received a loopback stream'
    if ($ExpectKtModel) {
        & $Py -I -B (Join-Path $PSScriptRoot 'tests\installed_kt_model.py') $InstallDir
        Assert-True ($LASTEXITCODE -eq 0) 'bundled KT model and matching guard processed generated input with valid provenance'
        $ktOwned = @(
            (Join-Path $InstallDir 'check_local_model.py')
            (Join-Path $StartMenu 'Fidetype local model check.lnk')
            foreach ($name in @('kt-semg-lda.model.json', 'kt-semg-lda.weights.json',
                                'kt-semg-lda.guard.json', 'NOTICE.txt', 'Local model guide.txt')) {
                Join-Path $KtDir $name
            }
        )
        foreach ($path in $ktOwned) { Assert-True (Test-Path -LiteralPath $path -PathType Leaf) "KT installed: $path" }
        $sentinel = Join-Path $KtDir ('user-' + [guid]::NewGuid() + '.txt')
        Set-Content -LiteralPath $sentinel -Value 'generated user file'
        $code = Invoke-Setup $InstallDir 'withdraw-kt' @('/COMPONENTS=base')
        Assert-True ($code -eq 0) 'reinstall from KT to base succeeded'
        foreach ($path in $ktOwned) { Assert-True (-not (Test-Path -LiteralPath $path)) "KT withdrawn: $path" }
        Assert-True ((Get-Content -LiteralPath $sentinel) -ceq 'generated user file') 'KT withdrawal preserved a sibling file'
        Remove-Item -LiteralPath $sentinel
        $code = Invoke-Setup $InstallDir 'reselect-kt' @('/COMPONENTS=base,ktsemg')
        Assert-True ($code -eq 0) 'reselected KT before uninstall'
        foreach ($path in $ktOwned) { Assert-True (Test-Path -LiteralPath $path -PathType Leaf) "KT reselected: $path" }
    }
    Assert-True (-not (Test-Path $stale)) 'install over: stale runtime package removed'
    Assert-True (Test-Path (Join-Path $Bin 'user-tool.cmd')) 'install over: a foreign file in bin\ is kept'
    Assert-True (Test-Path (Join-Path $InstallDir 'notes.txt')) 'install over: a foreign file in the install folder is kept'
    foreach ($l in $Launchers) { Assert-True (Test-Path (Join-Path $Bin $l)) "install over: bin\$l exists" }
    $out = & $Fidetype --version
    Assert-True ($LASTEXITCODE -eq 0 -and "$out" -match [regex]::Escape("fidetype $Version")) "install over: fidetype --version: $out"
    Assert-True (Test-SamePathState (Get-UserPathState) $PathInstalled) 'install over: user PATH is as after the first install'
    Remove-Item (Join-Path $Bin 'user-tool.cmd'), (Join-Path $InstallDir 'notes.txt') -Force
}
finally {
    # ---- 9. Silent uninstall ----
    $uninstCode = Invoke-Uninstall $InstallDir
    $PathAfter = Get-UserPathState
    $pathOk = Test-SamePathState $PathAfter $PathBefore
    if (-not $pathOk) {
        Write-Host "user PATH changed; restoring it`n  before: $(Format-PathState $PathBefore)`n  after:  $(Format-PathState $PathAfter)"
        Set-UserPathState $PathBefore
    }
}
Assert-True ($uninstCode -eq 0) "uninstaller exit code 0 (got $uninstCode)"
if ($ExpectKtModel) { Assert-True (-not (Test-Path -LiteralPath $KtDir)) 'uninstall removed the private KT payload' }
Assert-True (-not (Test-Path $InstallDir)) 'uninstall removed the install folder'
Assert-True (-not (Test-Path $StartMenu)) 'uninstall removed the Start-menu entries'
Assert-True (-not (Test-Path $UninstKey)) 'uninstall removed the uninstaller entry'
Assert-True $pathOk "user PATH is exactly as before (value and type: $(Format-PathState $PathAfter))"
Remove-Item $Work -Recurse -Force -ErrorAction SilentlyContinue
Write-Host "PASS: install, smoke test and uninstall of $(Split-Path $Installer -Leaf)"
