<#
.SYNOPSIS
  Builds the Fidetype Windows installer (per user, no admin rights, no Python needed on the target computer).

.DESCRIPTION
  1. Downloads the python.org embeddable Python (pinned version, SHA-256 checked) into the cache folder.
  2. Builds the Fidetype wheel from a clean export of the current commit (git archive HEAD, so uncommitted
     changes never go into the installer). The host venv gets the hash-pinned build tools
     (build-requirements.txt) and pip builds with --no-build-isolation, so that no unpinned tool is fetched.
  3. Installs the wheel and the pinned third-party packages (requirements-windows.txt, hashes required)
     into the embeddable Python, removes test folders, and precompiles the .py files.
  4. Writes the launchers (bin\fidetype.exe and others), LICENSE.txt, THIRD-PARTY-NOTICES.txt and the
     install marker file.
  5. Checks the SHA-256 and upstream .issig signature of the cached Inno Setup installer and extracts a fresh
     copy on every build, unless -Iscc is given. Then compiles tools\installer\fidetype.iss.
  6. Writes <installer>.sha256 next to the installer and prints the sizes.

  The default installer contains code and the synthetic demo only.
  See docs/install-windows.md.

.PARAMETER OutDir
  Build folder. Default: %TEMP%\fidetype-installer. The installer goes to <OutDir>\dist.

.PARAMETER HostPython
  The python.exe of a throwaway venv (Python 3.12 or later). The script installs pip from its verified wheel
  and installs the pinned build tools into this venv. It refuses a Python that is not in a venv. Default: python.

.PARAMETER Iscc
  Path to an existing ISCC.exe (Inno Setup 6). Default: the pinned Inno Setup in <OutDir>\cache.

.PARAMETER VerifyInnoOnly
  Verify the pinned Inno Setup download in <OutDir>\cache and exit before building or installing anything.

.PARAMETER PrivateModelSource
  Opt into a local-only installer with the optional KT-sEMG model. Supply a private directory
  containing its manifest-pinned model, weights and guard files. The installer needs no model
  download. The private build uses a fresh subdirectory of OutDir outside the checkout.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File tools\installer\build_windows.ps1 -OutDir C:\temp\fi -HostPython C:\venv\Scripts\python.exe
#>
[CmdletBinding()]
param(
    [string]$OutDir = (Join-Path $env:TEMP 'fidetype-installer'),
    [string]$HostPython = 'python',
    [string]$Iscc = '',
    [switch]$VerifyInnoOnly,
    [ValidateNotNullOrEmpty()][string]$PrivateModelSource
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'   # Invoke-WebRequest is very slow with the progress bar in Windows PowerShell 5.1

# ---- Pinned inputs. Change a version and its hash together. ----
$PyVersion  = '3.14.10'
$PyTag      = '314'
$PyZip      = "python-$PyVersion-embed-amd64.zip"
$PyUrl      = "https://www.python.org/ftp/python/$PyVersion/$PyZip"
$PySha256   = '90905e64a840557d8c1bc4f5b74db3d7ee85e3ffb217611cac1c7813acea4159'   # python.org SPDX file of the release
# Windows x64 wheel from uv.lock. This wheel has no runtime dependencies.
$WsWheel = 'websockets-17.4-cp314-cp314-win_amd64.whl'
$WsUrl = "https://files.pythonhosted.org/packages/6d/85/2496a24de80c215b55a15f037bc368a2ed0ce7ecb1e909039ff4e76395de/$WsWheel"
$WsSha256 = '70293c25d79d1f084fdd665894481547575e429d2a75e8d72caec2f6b6b07af8'
$ScipyWheel = 'scipy-1.18.1-cp314-cp314-win_amd64.whl'
$ScipyUrl = "https://files.pythonhosted.org/packages/52/94/d73da0d28f16c45bb9b0a5691b91610b0275c5ef0eb5e43c87cf2dc1bf31/$ScipyWheel"
$ScipySha256 = '78a0d7c918e74a232394117160e7e3db503377572a45bcef8826e4ab8a35feba'
$IsVersion  = '6.7.4'
$IsExe      = "innosetup-$IsVersion.exe"
$IsUrl      = "https://github.com/jrsoftware/issrc/releases/download/is-$($IsVersion -replace '\.', '_')/$IsExe"
$IsSha256   = 'a549929319f9120716677c685535ca4671e4b937b5fdc87e2585f32d8eb30e8c'   # GitHub release asset digest
# The marker file proves that a folder is a Fidetype install. fidetype.iss gets the same name (/DMarkerName).
$MarkerName = 'fidetype-install.marker'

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

function Confirm-InnoDownload([string]$CacheDir) {
    $setup = Join-Path $CacheDir $IsExe
    $tool = Join-Path $CacheDir 'ISSigTool.exe'
    $key = Join-Path $CacheDir 'def02.ispublickey'
    # Upstream's standalone verifier and installer signing key. Authenticate both before invoking the verifier.
    Get-Pinned -Url 'https://github.com/jrsoftware/issrc/releases/download/is-6_7_3/ISSigTool.exe' -Path $tool -Sha256 'aea490d45665a88c0c832d25647d21c1b87962efedb25668caec05678e0fd7c6'
    Get-Pinned -Url 'https://raw.githubusercontent.com/jrsoftware/issrc/is-6_7_4/def02.ispublickey' -Path $key -Sha256 '32bea6bceb4ac7c4e6b3becdf3fb38de77378c5e76d494ab907d87cfab9e597b'
    Get-Pinned -Url "$IsUrl.issig" -Path "$setup.issig" -Sha256 'da04c2bd518c3c316f8783560ede99bd74973721c20d316f25370408673cc036'
    Get-Pinned -Url $IsUrl -Path $setup -Sha256 $IsSha256
    Invoke-Checked $tool @("--key-file=$key", 'verify', $setup)
}

function Install-BuildPip {
    param([string]$Python, [string]$CacheDir, [string]$Requirements)
    $pins = @(Select-String -LiteralPath $Requirements -Pattern '^pip==')
    if ($pins.Count -ne 1 -or $pins[0].Line -cnotmatch '^pip==(\d+\.\d+(?:\.\d+)?) --hash=sha256:([a-f0-9]{64})$') {
        throw 'Expected one pip version and wheel SHA-256 in the build requirements'
    }
    $version, $sha = $Matches[1], $Matches[2]
    $name = "pip-$version-py3-none-any.whl"
    $wheel = Join-Path $CacheDir $name
    if (!(Test-Path -LiteralPath $wheel) -and [IO.Directory]::Exists($env:PIP_FIND_LINKS)) {
        $local = Join-Path $env:PIP_FIND_LINKS $name
        if (Test-Path -LiteralPath $local -PathType Leaf) { Copy-Item -LiteralPath $local -Destination $wheel }
    }
    if (!(Test-Path -LiteralPath $wheel) -and $env:PIP_NO_INDEX -match '^(1|true|yes|on|y|t)$') {
        throw "Offline build needs $name in the build cache or a local PIP_FIND_LINKS directory"
    }
    Get-Pinned -Url "https://files.pythonhosted.org/packages/py3/p/pip/$name" -Path $wheel -Sha256 $sha
    # Run the verified wheel as a module, including in an unseeded venv.
    $bootstrap = 'import runpy, sys; sys.path.insert(0, sys.argv.pop(1)); runpy.run_module(''pip'', run_name=''__main__'', alter_sys=True)'
    & $Python -I -c $bootstrap $wheel --isolated --disable-pip-version-check install --no-index --no-deps --force-reinstall $wheel | Out-Host
    if ($LASTEXITCODE -ne 0) { throw 'Could not install the verified build pip wheel' }
    $observed = & $Python -I -c 'import pathlib, pip, sys; assert pathlib.Path(pip.__file__).resolve().is_relative_to(pathlib.Path(sys.prefix).resolve()); print(pip.__version__)'
    if ($LASTEXITCODE -ne 0 -or $observed -cne $version) { throw "Host venv did not load the pinned pip $version" }
    return "pip==$observed --hash=sha256:$sha"
}

if ($VerifyInnoOnly) {
    if ($PrivateModelSource) { throw 'Choose either Inno verification or a private model build' }
    if ($Iscc) { throw '-VerifyInnoOnly checks the pinned download and cannot be combined with -Iscc' }
    $cacheDir = New-Item -ItemType Directory -Force (Join-Path $OutDir 'cache')
    Confirm-InnoDownload $cacheDir.FullName
    return
}

$Repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$ModelArgs = @()
if ($PSBoundParameters.ContainsKey('PrivateModelSource')) {
    if ([string]::IsNullOrWhiteSpace($PrivateModelSource)) { throw 'Explicit local model source required' }
    $PrivateModelSource = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($PrivateModelSource)
    $OutDir = Join-Path $OutDir ('private-kt-semg-lda-' + [guid]::NewGuid())
    & $HostPython -I -B (Join-Path $PSScriptRoot 'model_component.py') check-paths $Repo $PrivateModelSource $OutDir
    if ($LASTEXITCODE -ne 0) { throw 'Invalid private build paths' }
}
$inVenv = & $HostPython -I -c 'import sys; print(int(sys.prefix != sys.base_prefix))'
if ($LASTEXITCODE -ne 0 -or "$inVenv" -ne '1') { throw "-HostPython must be the python.exe of a throwaway venv (got: $HostPython)" }

New-Item -ItemType Directory -Force $OutDir | Out-Null
$OutDir   = (Resolve-Path $OutDir).Path
$Cache    = Join-Path $OutDir 'cache'
$Payload  = Join-Path $OutDir 'payload'
$WheelDir = Join-Path $OutDir 'wheel'
$Src      = Join-Path $OutDir 'src-export'
$Dist     = Join-Path $OutDir 'dist'
foreach ($d in @($Payload, $WheelDir, $Src, $Dist)) { if (Test-Path $d) { Remove-Item $d -Recurse -Force } }
foreach ($d in @($Cache, $Payload, $WheelDir, $Src, $Dist)) { New-Item -ItemType Directory -Force $d | Out-Null }

# ---- 0. Clean export of the current commit (the wheel never sees uncommitted files) ----
$Commit = (& git -C $Repo rev-parse HEAD)
if ($LASTEXITCODE -ne 0) { throw 'git rev-parse HEAD failed (the build needs a git checkout)' }
$ExportPaths = @('uv.lock', 'tools/installer/lsl_component.py', 'pyproject.toml', 'README.md', 'LICENSE', 'src/fidetype', 'spec/conformance',
                 'benchmark/results/v0.1', 'benchmark/results/v0.2', 'tools/installer/collector_demo.py',
                 'tools/installer/build_windows_launchers.ps1', 'tools/installer/WindowsLauncher.cs',
                 'examples/collector/collector.toml', 'examples/collector/trust-example.json')
$ExportZip = Join-Path $OutDir 'src-export.zip'
if ($PrivateModelSource) {
    $ExportPaths += @('tools/installer/model_component.py', 'tools/installer/check_local_model.py',
                      'tools/installer/local-model.md')
}
Invoke-Checked git (@('-C', $Repo, 'archive', '--format=zip', '-o', $ExportZip, $Commit, '--') + $ExportPaths)
Expand-Archive -Path $ExportZip -DestinationPath $Src
Remove-Item $ExportZip -Force
$dirty = & git -C $Repo status --porcelain -- @ExportPaths
if ($dirty) { Write-Warning "uncommitted changes are NOT in this build (it uses commit $Commit):`n$($dirty -join "`n")" }

$Init = Get-Content (Join-Path $Src 'src\fidetype\__init__.py') -Raw
if ($Init -notmatch '(?m)^__version__\s*=\s*"([^"]+)"') { throw 'no __version__ in src\fidetype\__init__.py' }
$Version = $Matches[1]
# The .exe version resource needs four numbers (for example 0.2.0 -> 0.2.0.0; 0.2.0rc1 -> 0.2.0.0).
if ($Version.Contains('!')) { throw "version '$Version' has a PEP 440 epoch ('!'); the .exe version resource cannot show it" }
if ($Version -notmatch '^(\d+(?:\.\d+){0,3})') { throw "version '$Version' does not start with a number" }
$NumParts = @($Matches[1].Split('.'))
foreach ($part in $NumParts) {
    if ([long]$part -gt 65535) { throw "version '$Version' has a part above 65535; the .exe version resource cannot show it" }
}
while ($NumParts.Count -lt 4) { $NumParts += '0' }
$FileVersion = $NumParts -join '.'
Write-Host "Fidetype $Version (commit $Commit), embeddable Python $PyVersion, Inno Setup $IsVersion"

# ---- 1. Embeddable Python ----
$ZipPath = Join-Path $Cache $PyZip
Get-Pinned -Url $PyUrl -Path $ZipPath -Sha256 $PySha256
$Runtime = Join-Path $Payload 'runtime'
Expand-Archive -Path $ZipPath -DestinationPath $Runtime
$Site = Join-Path $Runtime 'Lib\site-packages'
New-Item -ItemType Directory -Force $Site | Out-Null
# The ._pth file fixes sys.path and makes Python ignore PYTHONPATH and PYTHONHOME. It has no 'import site' line:
# with 'import site', Python still adds the user site folder (%APPDATA%\Python\Python3xx\site-packages) and runs
# its .pth files. Lib\site-packages is on sys.path directly; the bundled packages need no .pth files (checked
# below). The launchers also pass -I (isolated mode), so the user site folder stays off even without the ._pth.
$Pth = Join-Path $Runtime "python$PyTag._pth"
if (-not (Test-Path $Pth)) { throw "missing $Pth (embeddable layout changed?)" }
Set-Content -Path $Pth -Encoding ascii -Value @("python$PyTag.zip", '.', 'Lib\site-packages')

# ---- 2. Fidetype wheel from the clean export, with the hash-pinned build tools ----
$BuildRequirements = Join-Path $PSScriptRoot 'build-requirements.txt'
$BuildPip = Install-BuildPip $HostPython $Cache $BuildRequirements
Invoke-Checked $HostPython @('-I', '-m', 'pip', 'install', '--disable-pip-version-check', '--no-warn-script-location',
    '--only-binary=:all:', '--require-hashes', '-r', $BuildRequirements)
Invoke-Checked $HostPython @('-I', '-m', 'pip', 'wheel', '--no-deps', '--no-build-isolation', '--disable-pip-version-check',
    '--wheel-dir', $WheelDir, $Src)
$Wheel = Get-ChildItem $WheelDir -Filter 'fidetype-*.whl' | Select-Object -First 1
if (-not $Wheel) { throw 'pip wheel made no fidetype wheel' }

# ---- 3. Packages into the embeddable Python ----
$PipCommon = @('-I', '-m', 'pip', 'install', '--disable-pip-version-check', '--no-compile', '--no-warn-script-location',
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
# The ._pth file has no 'import site', so .pth files in site-packages would not run. Fail if a package has one.
$PthFiles = @(Get-ChildItem $Site -Filter '*.pth' -File)
if ($PthFiles.Count -gt 0) { throw "site-packages has .pth files ($($PthFiles.Name -join ', ')); the ._pth layout does not run them" }
# Precompile with the bundled Python itself. unchecked-hash: the .pyc files do not depend on file times.
$Py = Join-Path $Runtime 'python.exe'
Invoke-Checked $Py @('-m', 'compileall', '-q', '-j', '2', '--invalidation-mode', 'unchecked-hash', $Site)
# A first check of the payload: the bundled Python imports Fidetype and prints the version.
$got = & $Py -I -c 'import fidetype, numpy; print(fidetype.__version__)'
if ($LASTEXITCODE -ne 0 -or $got -ne $Version) { throw "payload check failed: got '$got', expected '$Version'" }

# ---- 4. Launchers, licences ----
$Bin = Join-Path $Payload 'bin'
New-Item -ItemType Directory -Force $Bin | Out-Null
$VersionBanner = & $Py -I -m fidetype version
if ($LASTEXITCODE -ne 0) { throw 'Could not read the bundled CLI version' }
& (Join-Path $Src 'tools\installer\build_windows_launchers.ps1') -Bin $Bin -VersionBanner $VersionBanner

Copy-Item (Join-Path $Src 'LICENSE') (Join-Path $Payload 'LICENSE.txt')
Set-Content -Path (Join-Path $Payload $MarkerName) -Encoding ascii -Value @(
    'This folder is a Fidetype install. The Fidetype installer and uninstaller look for this file:',
    'they replace or delete the runtime and bin folders only in a folder that has it. Do not delete it.',
    "version=$Version",
    "build_tool=$BuildPip",
    "commit=$Commit")
$NumpyLic = Get-ChildItem $Site -Directory -Filter 'numpy-*.dist-info' | Select-Object -First 1
$ContentNotice = 'The installer contains code and a synthetic demo only. It contains no model weights and no recordings.'
if ($PrivateModelSource) {
    $ModelDir = Join-Path $OutDir 'kt-semg-lda'
    & $HostPython -I -B (Join-Path $Src 'tools\installer\model_component.py') stage $Repo $PrivateModelSource $ModelDir
    if ($LASTEXITCODE -ne 0) { throw 'Private model verification failed' }
    $ModelArgs = @("/DPrivateModelDir=$ModelDir")
    $ContentNotice = 'Optional KT-sEMG model and guard: see models\kt-semg-lda\NOTICE.txt for attribution and limitations.'
}
Set-Content -Path (Join-Path $Payload 'THIRD-PARTY-NOTICES.txt') -Encoding utf8 -Value @(
    "Fidetype $Version for Windows (x64): bundled components",
    '',
    'Fidetype            Apache-2.0                      LICENSE.txt',
    "Python $PyVersion       PSF License (embeddable package from python.org)   runtime\LICENSE.txt",
    "numpy               BSD-3-Clause and bundled libraries   runtime\Lib\site-packages\$($NumpyLic.Name)\",
    'WebSocket component (optional): websockets 17.4, BSD-3-Clause. See runtime\Lib\site-packages\websockets-17.4.dist-info\licenses\LICENSE.',
    'Lab Streaming Layer (optional): pylsl and its native libraries. See runtime\Lib\site-packages\pylsl-1.18.6.dist-info\licenses\.',
    'Signal filters (optional): SciPy 1.18.1 and bundled libraries. See runtime\Lib\site-packages\scipy-1.18.1.dist-info\LICENSE.txt.',
    '',
    $ContentNotice,
    'Source code: https://github.com/zhangzibo/fidetype')

# ---- 5. Inno Setup ----
# Stage pinned wheels outside the base payload. Setup selects the requested package trees
# and their unmodified licence notices. SciPy uses the numpy already in the base install.
Add-Type -AssemblyName System.IO.Compression.FileSystem
function Expand-ComponentWheel($Name, $Url, $Sha256, $Component) {
    $wheelPath = Join-Path $Cache $Name
    Get-Pinned -Url $Url -Path $wheelPath -Sha256 $Sha256
    [IO.Compression.ZipFile]::ExtractToDirectory($wheelPath, (Join-Path $WheelDir $Component))
}
Invoke-Checked $HostPython @('-I', '-B', (Join-Path $Src 'tools\installer\lsl_component.py'), 'windows',
    (Join-Path $Src 'uv.lock'), $Cache, (Join-Path $WheelDir 'lsl'))
Expand-ComponentWheel $WsWheel $WsUrl $WsSha256 'websocket'
Expand-ComponentWheel $ScipyWheel $ScipyUrl $ScipySha256 'signal'
if (-not $Iscc) {
    # The SHA-256 of the cached setup .exe is checked on every build, and the extracted tree is made new on
    # every build, so a changed file in the cache folder never gets into the installer.
    $IsPath = Join-Path $Cache $IsExe
    Confirm-InnoDownload $Cache
    $IsHome = Join-Path $OutDir 'innosetup'
    $Iscc = Join-Path $IsHome 'ISCC.exe'
    $IsLog = Join-Path $OutDir 'innosetup-install.log'
    # Per user, portable (no uninstaller entry, no Start-menu entries), into the build folder.
    # One retry: the Inno Setup installer sometimes ends with an access violation (seen once in a local build).
    foreach ($attempt in 1..2) {
        if (Test-Path $IsHome) { Remove-Item $IsHome -Recurse -Force }
        $p = Start-Process -FilePath $IsPath -Wait -PassThru -ArgumentList @(
            '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/CURRENTUSER', '/PORTABLE=1', '/NOICONS',
            "/DIR=`"$IsHome`"", "/LOG=`"$IsLog`"")
        if ($p.ExitCode -eq 0 -and (Test-Path $Iscc)) { break }
        Write-Warning "Inno Setup install attempt $attempt failed (exit $($p.ExitCode)); log: $IsLog"
        if ($attempt -eq 2) { throw "Inno Setup install failed (exit $($p.ExitCode))" }
    }
}
Invoke-Checked $Iscc (@('/Q', "/DAppVersion=$Version", "/DFileVersion=$FileVersion", "/DPayloadDir=$Payload", "/DOutputDir=$Dist", "/DRepoDir=$Src",
                       "/DMarkerName=$MarkerName", "/DWheelDir=$WheelDir") + $ModelArgs + @((Join-Path $PSScriptRoot 'fidetype.iss')))

# ---- 6. Checksum and sizes ----
$SetupName = "fidetype-$Version-windows-x64-setup.exe"
if ($PrivateModelSource) { $SetupName = "fidetype-$Version-windows-x64-setup-local-kt-semg-lda.exe" }
$Setup = Get-Item -LiteralPath (Join-Path $Dist $SetupName)
if (-not $Setup) { throw 'ISCC made no installer' }
$Hash = (Get-FileHash -Algorithm SHA256 $Setup.FullName).Hash.ToLowerInvariant()
Set-Content -Path "$($Setup.FullName).sha256" -Encoding ascii -Value "$Hash *$($Setup.Name)"
Write-Host ''
Write-Host "installer : $($Setup.FullName)"
Write-Host ("size      : {0:N1} MB (installed: {1} MB)" -f ($Setup.Length / 1MB), (Get-FolderMB $Payload))
Write-Host "sha256    : $Hash"
