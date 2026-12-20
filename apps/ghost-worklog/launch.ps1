# Run from a trusted source checkout. No system Python or administrator rights.
[CmdletBinding()]
param([switch]$SmokeTest)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
if ($env:OS -ne 'Windows_NT' -or $env:PROCESSOR_ARCHITECTURE -ne 'AMD64') {
    throw 'Use 64-bit PowerShell on Windows x64.'
}
$env:HIP_VISIBLE_DEVICES = '-1'
$env:CUDA_VISIBLE_DEVICES = '-1'
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:PIP_CONFIG_FILE = 'nul'
$env:TCL_LIBRARY = $null
$env:TK_LIBRARY = $null

$app = Join-Path $PSScriptRoot 'app.py'
$requirements = Join-Path $PSScriptRoot 'windows-requirements.txt'
$source = Join-Path $PSScriptRoot '..\..\src\fidetype\ghost\io\local.cfg'
if (-not (Test-Path -LiteralPath $source -PathType Leaf)) {
    throw 'Keep the launcher in the full Fidetype source checkout.'
}

# SHA-256 from the official Python Build Standalone release asset.
$url = 'https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.12.16%2B20261215-x86_64-pc-windows-msvc-install_only.tar.gz'
$sha = 'b5bd28026facbca690b9bd546d98e638a1fa9351298de0896f0d31073c4e7a81'
$lock = (Get-FileHash -LiteralPath $requirements -Algorithm SHA256).Hash
$base = Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'Fidetype\Worklog'
if ($SmokeTest) {
    # Even a runner with a populated cache must bootstrap a clean runtime.
    $base = Join-Path ([IO.Path]::GetTempPath()) ('worklog-' + [guid]::NewGuid().ToString('N'))
}
$runtime = Join-Path $base ($sha.Substring(0, 12) + '-' + $lock.Substring(0, 12))
$python = Join-Path $runtime 'python.exe'
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    Write-Host 'Preparing private Python and verified Windows wheels...'
    $stage = Join-Path $base ([guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $stage | Out-Null
    $archive = Join-Path $stage 'python.tar.gz'
    $unpacked = Join-Path $stage 'python'
    $exe = Join-Path $unpacked 'python.exe'
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $archive -TimeoutSec 180
    if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $sha) {
        throw 'Unexpected Python archive digest. Stopping before extraction.'
    }
    & "$env:SystemRoot\System32\tar.exe" -xzf $archive -C $stage
    if ($LASTEXITCODE) { throw 'Python extraction failed.' }
    if (-not (Test-Path -LiteralPath (Join-Path $unpacked 'Lib\site-packages\pip'))) {
        & $exe -I -B -m ensurepip
        if ($LASTEXITCODE) { throw 'Could not prepare pip.' }
    }
    & $exe -I -B -m pip --isolated --disable-pip-version-check --no-cache-dir --no-input install --only-binary=:all: --no-compile --require-hashes -r $requirements
    if ($LASTEXITCODE) { throw 'Could not install the verified dependencies.' }
    # Publish only a complete private runtime. Never overwrite another launch.
    [IO.Directory]::Move($unpacked, $runtime)
    Remove-Item -LiteralPath $archive
    [IO.Directory]::Delete($stage)
}

if ($SmokeTest) {
    & $python -I -B $app --smoke-test
} else {
    & $python -I -B $app
}
exit $LASTEXITCODE
