[CmdletBinding()]
param(
    [switch]$DisposableVm,
    [string]$ExpectedComputerName,
    [string]$Installer,
    [string]$InstallerSha256
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if (-not $DisposableVm -or -not $ExpectedComputerName -or
    $ExpectedComputerName -ine [Environment]::MachineName) {
    throw 'Opt in explicitly on the named disposable guest.'
}
if ($env:OS -ne 'Windows_NT' -or -not [Environment]::Is64BitProcess -or
    $env:PROCESSOR_ARCHITECTURE -ne 'AMD64') { throw 'Use native x64 Windows PowerShell.' }
$machine = Get-CimInstance Win32_ComputerSystem
$supportedGuest = ($machine.Manufacturer -eq 'Microsoft Corporation' -and $machine.Model -eq 'Virtual Machine') -or
    ($machine.Manufacturer -eq 'VMware, Inc.' -and $machine.Model -like 'VMware Virtual Platform*') -or
    ($machine.Model -eq 'VirtualBox' -and $machine.Manufacturer -in @('innotek GmbH', 'Oracle Corporation'))
if (-not $supportedGuest) { throw 'Unrecognized VM guest model.' }
$user = [Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
if ($user.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'Use a non-elevated account.' }

. (Join-Path $PSScriptRoot 'missing_lsl_runtime_checks.ps1')
if ($InstallerSha256 -notmatch '^[a-fA-F0-9]{64}$' -or $Installer -notmatch '^[a-zA-Z]:\\') {
    throw 'Supply a trusted local installer and its separately recorded SHA-256.'
}
$setup = Get-Item -LiteralPath $Installer
if ($setup.PSIsContainer -or $setup.Extension -ine '.exe' -or
    (Get-FileHash -LiteralPath $setup.FullName -Algorithm SHA256).Hash -ine $InstallerSha256) {
    throw 'Installer identity mismatch.'
}

function Get-PathState {
    $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Environment', $false)
    try {
        if ($null -eq $key -or $key.GetValueNames() -notcontains 'Path') { return 'absent' }
        $raw = $key.GetValue('Path', $null, [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
        if ($raw -isnot [string]) { throw 'Unexpected user PATH type.' }
        return "$($key.GetValueKind('Path')):$raw"
    } finally { if ($null -ne $key) { $key.Dispose() } }
}

$local = [Environment]::GetFolderPath('LocalApplicationData')
$work = Join-Path $local ('Temp\missing-lsl-runtime-' + [guid]::NewGuid())
$destination = Join-Path $work 'app'
$log = Join-Path $work 'missing-lsl-runtime.log'
$appId = '{7C87686E-2A8A-42BE-B564-D77AAAC8B825}_is1'
$appTraces = @(
    $destination
    (Join-Path $local 'Programs\Fidetype')
    (Join-Path $local 'Fidetype')
    (Join-Path ([Environment]::GetFolderPath('ApplicationData')) 'Fidetype')
    (Join-Path ([Environment]::GetFolderPath('Programs')) 'Fidetype')
    (Join-Path ([Environment]::GetFolderPath('CommonPrograms')) 'Fidetype')
    (Join-Path $env:ProgramFiles 'Fidetype')
)
foreach ($hive in 'HKCU:', 'HKLM:') {
    foreach ($software in 'Software', 'Software\WOW6432Node') {
        $appTraces += "$hive\$software\Microsoft\Windows\CurrentVersion\Uninstall\$appId"
        $appTraces += "$hive\$software\Fidetype"
    }
}
function Assert-CleanApp {
    foreach ($path in $appTraces) {
        if (Test-Path -LiteralPath $path -ErrorAction Stop) { throw "Existing Fidetype state: $path" }
    }
    if (Get-Command fidetype.exe, fidetype.cmd, fidetype-collector.exe, nts-conform.exe -CommandType Application -ErrorAction SilentlyContinue) {
        throw 'A Fidetype launcher is already on PATH.'
    }
}

$systemDir = [Environment]::SystemDirectory
$dll = @(Get-ChildItem -LiteralPath $systemDir -Filter 'MSVCP140.dll' -Force -ErrorAction Stop)
$registered = $false
foreach ($software in 'SOFTWARE', 'SOFTWARE\WOW6432Node') {
    if (Test-Path -LiteralPath "HKLM:\$software\Microsoft\VisualStudio\14.0\VC\Runtimes\x64" -ErrorAction Stop) {
        $registered = $true
    }
}
Assert-MissingLslRuntime ($dll.Count -gt 0) $registered
Assert-CleanApp
$before = Get-PathState
if ($before -match '(?i)(^|[;:\\])Fidetype(?:[\\;"]|$)') { throw 'User PATH contains a previous Fidetype entry.' }
New-Item -ItemType Directory -Path $work -ErrorAction Stop | Out-Null
$arguments = @('/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/COMPONENTS=base,lsl',
    '/MERGETASKS=!addtopath', "/DIR=`"$destination`"", "/LOG=`"$log`"")
$process = Start-Process -FilePath $setup.FullName -WorkingDirectory $work -ArgumentList $arguments -PassThru -WindowStyle Hidden
try {
    if (-not $process.WaitForExit(120000)) { throw 'Setup timed out. Preserve the guest for inspection.' }
    Assert-CleanApp
    if ((Get-PathState) -cne $before) { throw 'User PATH changed.' }
    Assert-LslSetupRefusal $process.ExitCode (Get-Content -LiteralPath $log)
} finally { $process.Dispose() }
Write-Output "PASS missing-lsl-runtime. Evidence: $log"
