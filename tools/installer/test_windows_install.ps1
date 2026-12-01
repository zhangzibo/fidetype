<#
.SYNOPSIS
  Installs the Fidetype Windows installer silently, checks it, and uninstalls it again.

.DESCRIPTION
  Checks, in order:
    1. the silent install (per user) succeeds and writes the launchers, the Start-menu entries,
       the uninstaller entry and the user PATH entry;
    2. `fidetype --version` prints the expected version;
    3. `fidetype ui --help` works;
    4. headless: `fidetype ui --no-browser` with the demo source serves the page and at least one
       final trust decision (GET / and GET /api/state);
    5. `fidetype demo --fast` runs;
    6. the silent uninstall removes the folder, the Start-menu entries, the uninstaller entry and the
       PATH entry, and the user PATH is exactly as before.
  If the user PATH differs after the uninstall, the script restores the old value and fails.

.PARAMETER Installer
  The setup .exe from build_windows.ps1.

.PARAMETER InstallDir
  Install folder for the test. Default: a new folder in %TEMP%.

.PARAMETER Version
  Expected version. Default: from the installer file name.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Installer,
    [string]$InstallDir = (Join-Path $env:TEMP ("fidetype-install-test-" + [guid]::NewGuid().ToString('N').Substring(0, 8))),
    [string]$Version = ''
)

$ErrorActionPreference = 'Stop'
$AppId = '{7C87686E-2A8A-42BE-B564-D77AAAC8B825}_is1'
$UninstKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\$AppId"
$StartMenu = Join-Path ([Environment]::GetFolderPath('Programs')) 'Fidetype'
$Installer = (Resolve-Path $Installer).Path
if (-not $Version) {
    if ((Split-Path $Installer -Leaf) -notmatch '^fidetype-(.+)-windows-x64-setup\.exe$') { throw 'pass -Version' }
    $Version = $Matches[1]
}

function Get-UserPath { (Get-Item 'HKCU:\Environment').GetValue('Path', $null, 'DoNotExpandEnvironmentNames') }
function Assert-True { param([bool]$Cond, [string]$What) if (-not $Cond) { throw "FAIL: $What" } ; Write-Host "ok: $What" }

$PathBefore = Get-UserPath
if (Test-Path $UninstKey) { throw 'Fidetype is already installed for this user; uninstall it first' }
$Bin = Join-Path $InstallDir 'bin'
$Fidetype = Join-Path $Bin 'fidetype.cmd'
$Log = "$InstallDir.install.log"
New-Item -ItemType Directory -Force (Split-Path $InstallDir -Parent) | Out-Null

try {
    # ---- 1. Silent install ----
    $p = Start-Process -FilePath $Installer -Wait -PassThru -ArgumentList @(
        '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', "/DIR=`"$InstallDir`"", "/LOG=`"$Log`"")
    Assert-True ($p.ExitCode -eq 0) "silent install exit code 0 (got $($p.ExitCode))"
    Assert-True (Test-Path $Fidetype) 'bin\fidetype.cmd exists'
    Assert-True (Test-Path (Join-Path $InstallDir 'runtime\python.exe')) 'runtime\python.exe exists'
    Assert-True (Test-Path $UninstKey) 'uninstaller entry in HKCU'
    Assert-True (Test-Path (Join-Path $StartMenu 'Fidetype typing page (demo).lnk')) 'Start-menu entry: typing page (demo)'
    Assert-True (Test-Path (Join-Path $StartMenu 'Fidetype command prompt.lnk')) 'Start-menu entry: command prompt'
    $entries = (Get-UserPath) -split ';'
    Assert-True ($entries -contains $Bin) 'bin folder is on the user PATH'

    # Run with a clean environment for Python: no PYTHONPATH or PYTHONHOME from the runner.
    Remove-Item Env:PYTHONPATH, Env:PYTHONHOME -ErrorAction SilentlyContinue

    # ---- 2. fidetype --version ----
    $out = & $Fidetype --version
    Assert-True ($LASTEXITCODE -eq 0 -and "$out" -match [regex]::Escape("fidetype $Version")) "fidetype --version: $out"

    # ---- 3. fidetype ui --help ----
    $help = (& $Fidetype ui --help) -join "`n"
    Assert-True ($LASTEXITCODE -eq 0 -and $help -match '--no-browser') 'fidetype ui --help'

    # ---- 4. Headless typing page with the demo source ----
    $port = Get-Random -Minimum 20000 -Maximum 40000
    $errLog = "$InstallDir.ui.err.txt"
    $ui = Start-Process -FilePath (Join-Path $InstallDir 'runtime\python.exe') -PassThru -WindowStyle Hidden `
        -RedirectStandardError $errLog -RedirectStandardOutput "$InstallDir.ui.out.txt" `
        -ArgumentList @('-m', 'fidetype', 'ui', '--no-browser', '--port', "$port", '--speed', '0', '--duration', '90')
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
            if (@($state.entries).Count -ge 1) { break }   # entries = final trust decisions
        }
        Assert-True ([bool]$url) "typing page started ($url)"
        $page = Invoke-WebRequest -Uri "$url/" -UseBasicParsing -TimeoutSec 20
        Assert-True ($page.StatusCode -eq 200 -and $page.Content -match '<html') 'GET / returns the page'
        Assert-True (@($state.entries).Count -ge 1) "demo source produced decisions ($(@($state.entries).Count) entries)"
    } finally {
        if (-not $ui.HasExited) { Stop-Process -Id $ui.Id -Force }
        Get-Content $errLog -ErrorAction SilentlyContinue | Select-Object -First 20 | ForEach-Object { Write-Host "  ui: $_" }
    }

    # ---- 5. fidetype demo --fast ----
    $demo = (& $Fidetype demo --fast) -join "`n"
    Assert-True ($LASTEXITCODE -eq 0 -and $demo -match 'COMMIT|ABSTAIN') 'fidetype demo --fast'
}
finally {
    # ---- 6. Silent uninstall ----
    $unins = Join-Path $InstallDir 'unins000.exe'
    if (Test-Path $unins) {
        $p = Start-Process -FilePath $unins -Wait -PassThru -ArgumentList @('/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART')
        # The uninstaller copies itself to %TEMP% and exits; the copy does the work. Wait for it.
        $deadline = (Get-Date).AddSeconds(120)
        while ((Get-Date) -lt $deadline -and ((Test-Path $InstallDir) -or (Test-Path $UninstKey))) { Start-Sleep -Milliseconds 500 }
    }
    $PathAfter = Get-UserPath
    $pathOk = ("$PathAfter" -eq "$PathBefore")
    if (-not $pathOk) {
        Write-Host "user PATH changed; restoring it`n  before: $PathBefore`n  after:  $PathAfter"
        if ($null -eq $PathBefore) { Remove-ItemProperty 'HKCU:\Environment' -Name Path }
        else { Set-ItemProperty 'HKCU:\Environment' -Name Path -Value $PathBefore -Type ExpandString }
    }
}
Assert-True (-not (Test-Path $InstallDir)) 'uninstall removed the install folder'
Assert-True (-not (Test-Path $StartMenu)) 'uninstall removed the Start-menu entries'
Assert-True (-not (Test-Path $UninstKey)) 'uninstall removed the uninstaller entry'
Assert-True $pathOk 'user PATH is exactly as before'
Write-Host "PASS: install, smoke test and uninstall of $(Split-Path $Installer -Leaf)"
