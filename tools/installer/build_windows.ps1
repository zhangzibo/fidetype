<#
.SYNOPSIS
  Builds the Fidetype Windows installer (per user, no admin rights, no Python needed on the target computer).

.DESCRIPTION
  1. Downloads the python.org embeddable Python (pinned version, SHA-256 checked) into the cache folder.
  2. Builds the Fidetype wheel from this checkout with the host Python (pip wheel --no-deps).
  3. Installs the wheel and the pinned third-party packages (requirements-windows.txt, hashes required)
     into the embeddable Python, removes test folders, and precompiles the .py files.
  4. Writes the launchers (bin\fidetype.cmd and others), LICENSE.txt and THIRD-PARTY-NOTICES.txt.
  5. Downloads Inno Setup (pinned version, SHA-256 checked) into the cache folder, unless -Iscc is given,
     and compiles tools\installer\fidetype.iss.
  6. Writes <installer>.sha256 next to the installer and prints the sizes.

  The installer contains code and the synthetic demo only. It contains no model weights and no data.
  See docs/install-windows.md.

.PARAMETER OutDir
  Build folder. Default: %TEMP%\fidetype-installer. The installer goes to <OutDir>\dist.

.PARAMETER HostPython
  A Python 3.12 or later with pip, used only to build and download wheels. Default: python.

.PARAMETER Iscc
  Path to an existing ISCC.exe (Inno Setup 6). Default: the pinned Inno Setup in <OutDir>\cache.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File tools\installer\build_windows.ps1 -OutDir C:\temp\fi -HostPython C:\venv\Scripts\python.exe
#>
[CmdletBinding()]
param(
    [string]$OutDir = (Join-Path $env:TEMP 'fidetype-installer'),
    [string]$HostPython = 'python',
    [string]$Iscc = ''
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'   # Invoke-WebRequest is very slow with the progress bar in Windows PowerShell 5.1

# ---- Pinned inputs. Change a version and its hash together. ----
$PyVersion  = '3.14.10'
$PyTag      = '314'
$PyZip      = "python-$PyVersion-embed-amd64.zip"
$PyUrl      = "https://www.python.org/ftp/python/$PyVersion/$PyZip"
$PySha256   = '90905e64a840557d8c1bc4f5b74db3d7ee85e3ffb217611cac1c7813acea4159'   # python.org SPDX file of the release
$IsVersion  = '6.7.4'
$IsExe      = "innosetup-$IsVersion.exe"
$IsUrl      = "https://github.com/jrsoftware/issrc/releases/download/is-$($IsVersion -replace '\.', '_')/$IsExe"
$IsSha256   = 'a549929319f9120716677c685535ca4671e4b937b5fdc87e2585f32d8eb30e8c'   # GitHub release asset digest

function Invoke-Checked {
    param([string]$Exe, [string[]]$Arguments)
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) { throw "command failed (exit $LASTEXITCODE): $Exe $($Arguments -join ' ')" }
}

function Get-Pinned {
    param([string]$Url, [string]$Path, [string]$Sha256)
    if (-not (Test-Path $Path)) {
        Write-Host "download $Url"
        Invoke-WebRequest -Uri $Url -OutFile "$Path.part" -UseBasicParsing
        Move-Item "$Path.part" $Path -Force
    }
    $got = (Get-FileHash -Algorithm SHA256 $Path).Hash.ToLowerInvariant()
    if ($got -ne $Sha256) {
        Remove-Item $Path -Force
        throw "SHA-256 mismatch for $Path`n  expected $Sha256`n  got      $got"
    }
}

function Get-FolderMB {
    param([string]$Path)
    $bytes = (Get-ChildItem $Path -Recurse -File | Measure-Object -Property Length -Sum).Sum
    return [math]::Round($bytes / 1MB, 1)
}

$Repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$Init = Get-Content (Join-Path $Repo 'src\fidetype\__init__.py') -Raw
if ($Init -notmatch '(?m)^__version__\s*=\s*"([^"]+)"') { throw 'no __version__ in src\fidetype\__init__.py' }
$Version = $Matches[1]
Write-Host "Fidetype $Version, embeddable Python $PyVersion, Inno Setup $IsVersion"

New-Item -ItemType Directory -Force $OutDir | Out-Null
$OutDir   = (Resolve-Path $OutDir).Path
$Cache    = Join-Path $OutDir 'cache'
$Payload  = Join-Path $OutDir 'payload'
$WheelDir = Join-Path $OutDir 'wheel'
$Dist     = Join-Path $OutDir 'dist'
foreach ($d in @($Payload, $WheelDir, $Dist)) { if (Test-Path $d) { Remove-Item $d -Recurse -Force } }
foreach ($d in @($Cache, $Payload, $WheelDir, $Dist)) { New-Item -ItemType Directory -Force $d | Out-Null }

# ---- 1. Embeddable Python ----
$ZipPath = Join-Path $Cache $PyZip
Get-Pinned -Url $PyUrl -Path $ZipPath -Sha256 $PySha256
$Runtime = Join-Path $Payload 'runtime'
Expand-Archive -Path $ZipPath -DestinationPath $Runtime
$Site = Join-Path $Runtime 'Lib\site-packages'
New-Item -ItemType Directory -Force $Site | Out-Null
# The ._pth file fixes sys.path. It also makes Python ignore PYTHONPATH, PYTHONHOME and the user site folder,
# so the installed Fidetype never mixes with another Python on the computer.
$Pth = Join-Path $Runtime "python$PyTag._pth"
if (-not (Test-Path $Pth)) { throw "missing $Pth (embeddable layout changed?)" }
Set-Content -Path $Pth -Encoding ascii -Value @("python$PyTag.zip", '.', 'Lib\site-packages', 'import site')

# ---- 2. Fidetype wheel from this checkout ----
Invoke-Checked $HostPython @('-m', 'pip', 'wheel', '--no-deps', '--disable-pip-version-check', '--wheel-dir', $WheelDir, $Repo)
$Wheel = Get-ChildItem $WheelDir -Filter 'fidetype-*.whl' | Select-Object -First 1
if (-not $Wheel) { throw 'pip wheel made no fidetype wheel' }

# ---- 3. Packages into the embeddable Python ----
$PipCommon = @('-m', 'pip', 'install', '--disable-pip-version-check', '--no-compile', '--no-warn-script-location',
               '--target', $Site)
Invoke-Checked $HostPython ($PipCommon + @('--no-deps', '--only-binary=:all:', '--platform', 'win_amd64',
    '--python-version', $PyVersion.Substring(0, 4), '--implementation', 'cp', '--abi', "cp$PyTag",
    '--require-hashes', '-r', (Join-Path $PSScriptRoot 'requirements-windows.txt')))
# pip --target writes console-script .exe files that point at the host Python. The installer has its own launchers.
$StrayBin = Join-Path $Site 'bin'
if (Test-Path $StrayBin) { Remove-Item $StrayBin -Recurse -Force }
Invoke-Checked $HostPython ($PipCommon + @('--no-deps', $Wheel.FullName))
if (Test-Path $StrayBin) { Remove-Item $StrayBin -Recurse -Force }
# Test folders of third-party packages are not needed at run time.
Get-ChildItem $Site -Recurse -Directory -Filter 'tests' | Where-Object { $_.FullName -notlike '*\fidetype\*' } |
    Remove-Item -Recurse -Force
# Precompile with the bundled Python itself. unchecked-hash: the .pyc files do not depend on file times.
$Py = Join-Path $Runtime 'python.exe'
Invoke-Checked $Py @('-m', 'compileall', '-q', '-j', '2', '--invalidation-mode', 'unchecked-hash', $Site)
# A first check of the payload: the bundled Python imports Fidetype and prints the version.
$got = & $Py -c 'import fidetype, numpy; print(fidetype.__version__)'
if ($LASTEXITCODE -ne 0 -or $got -ne $Version) { throw "payload check failed: got '$got', expected '$Version'" }

# ---- 4. Launchers, licences ----
$Bin = Join-Path $Payload 'bin'
New-Item -ItemType Directory -Force $Bin | Out-Null
function Write-Launcher {
    param([string]$Name, [string]$Module)
    Set-Content -Path (Join-Path $Bin "$Name.cmd") -Encoding ascii -Value @(
        '@echo off',
        "rem $Name launcher, installed by the Fidetype installer. It uses the Python in ..\runtime only.",
        "`"%~dp0..\runtime\python.exe`" -m $Module %*",
        'exit /b %ERRORLEVEL%')
}
Write-Launcher -Name 'fidetype' -Module 'fidetype'
Write-Launcher -Name 'fidetype-collector' -Module 'fidetype.collector'
Write-Launcher -Name 'nts-conform' -Module 'fidetype.conformance.nts_conform'
Set-Content -Path (Join-Path $Bin 'fidetype-prompt.cmd') -Encoding ascii -Value @(
    '@echo off',
    'rem The "Fidetype command prompt" Start-menu entry runs this file.',
    'set "PATH=%~dp0;%PATH%"',
    'title Fidetype',
    'echo Fidetype command prompt. Try:',
    'echo   fidetype ui          the typing page in your browser (demo)',
    'echo   fidetype demo --fast the trust layer demo in this window',
    'echo   fidetype --help      all commands',
    'echo.',
    'call fidetype version')

Copy-Item (Join-Path $Repo 'LICENSE') (Join-Path $Payload 'LICENSE.txt')
$NumpyLic = Get-ChildItem $Site -Directory -Filter 'numpy-*.dist-info' | Select-Object -First 1
Set-Content -Path (Join-Path $Payload 'THIRD-PARTY-NOTICES.txt') -Encoding utf8 -Value @(
    "Fidetype $Version for Windows (x64): bundled components",
    '',
    'Fidetype            Apache-2.0                      LICENSE.txt',
    "Python $PyVersion       PSF License (embeddable package from python.org)   runtime\LICENSE.txt",
    "numpy               BSD-3-Clause and bundled libraries   runtime\Lib\site-packages\$($NumpyLic.Name)\",
    '',
    'The installer contains code and a synthetic demo only. It contains no model weights and no recordings.',
    'Source code: https://github.com/zhangzibo/fidetype')

# ---- 5. Inno Setup ----
if (-not $Iscc) {
    $IsHome = Join-Path $Cache "innosetup-$IsVersion"
    $Iscc = Join-Path $IsHome 'ISCC.exe'
    if (-not (Test-Path $Iscc)) {
        $IsPath = Join-Path $Cache $IsExe
        Get-Pinned -Url $IsUrl -Path $IsPath -Sha256 $IsSha256
        # Per user, portable (no uninstaller entry, no Start-menu entries), into the cache folder.
        $p = Start-Process -FilePath $IsPath -Wait -PassThru -ArgumentList @(
            '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/CURRENTUSER', '/PORTABLE=1', '/NOICONS',
            "/DIR=`"$IsHome`"")
        if ($p.ExitCode -ne 0 -or -not (Test-Path $Iscc)) { throw "Inno Setup install failed (exit $($p.ExitCode))" }
    }
}
Invoke-Checked $Iscc @('/Q', "/DAppVersion=$Version", "/DPayloadDir=$Payload", "/DOutputDir=$Dist", "/DRepoDir=$Repo",
                       (Join-Path $PSScriptRoot 'fidetype.iss'))

# ---- 6. Checksum and sizes ----
$Setup = Get-ChildItem $Dist -Filter '*-setup.exe' | Select-Object -First 1
if (-not $Setup) { throw 'ISCC made no installer' }
$Hash = (Get-FileHash -Algorithm SHA256 $Setup.FullName).Hash.ToLowerInvariant()
Set-Content -Path "$($Setup.FullName).sha256" -Encoding ascii -Value "$Hash *$($Setup.Name)"
Write-Host ''
Write-Host "installer : $($Setup.FullName)"
Write-Host ("size      : {0:N1} MB (installed: {1} MB)" -f ($Setup.Length / 1MB), (Get-FolderMB $Payload))
Write-Host "sha256    : $Hash"
