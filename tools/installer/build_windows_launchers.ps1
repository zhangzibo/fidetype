param(
    [Parameter(Mandatory = $true)][string]$Bin,
    [Parameter(Mandatory = $true)][string]$VersionBanner
)
$ErrorActionPreference = 'Stop'
$Compiler = Join-Path $env:SystemRoot 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$Launcher = Join-Path $Bin 'fidetype.exe'
& $Compiler /nologo /target:exe /platform:x64 /optimize+ "/out:$Launcher" (Join-Path $PSScriptRoot 'WindowsLauncher.cs')
if ($LASTEXITCODE -ne 0) { throw "Windows launcher compilation failed (exit $LASTEXITCODE)" }
foreach ($name in @('fidetype-collector.exe', 'nts-conform.exe')) {
    Copy-Item -LiteralPath $Launcher -Destination (Join-Path $Bin $name)
}

# cmd /k runs this once to prepare the interactive prompt. No program runs inside the batch file.
Set-Content -LiteralPath (Join-Path $Bin 'fidetype-prompt.cmd') -Encoding ascii -Value @(
    '@echo off',
    'set "PATH=%~dp0;%PATH%"',
    'title Fidetype',
    'echo Fidetype command prompt. Try:',
    'echo   fidetype ui          the typing page in your browser (demo)',
    'echo   fidetype demo --fast the trust layer demo in this window',
    'echo   fidetype --help      all commands',
    'echo.',
    "echo $VersionBanner")
