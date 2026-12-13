# Generated data only. This script loads no VM runner and starts no process.
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'missing_lsl_runtime_checks.ps1')

function Must-Reject([string]$Case, [scriptblock]$Check) {
    try { & $Check } catch { Write-Output "PASS $Case"; return }
    throw "False acceptance in $Case"
}

# Read the Pascal strings from the installer so the exact-message check catches drift.
$iss = Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot '..\fidetype.iss')
$match = [regex]::Match($iss, "(?s)if not FileExists\(ExpandConstant\('\{sys\}\\MSVCP140\.dll'\)\) then\s+Result := (?<message>'[^']*'(?:\s*\+\s*'[^']*')*);")
if (-not $match.Success) { throw 'Cannot identify the installer prerequisite refusal.' }
$reason = ([regex]::Matches($match.Groups['message'].Value, "'([^']*)'") | ForEach-Object { $_.Groups[1].Value }) -join ''
$timestamp = '2026-01-01 09:08:07.006   '
$record = $timestamp + $reason
Assert-MissingLslRuntime $false $false
Assert-LslSetupRefusal 7 @('generated setup log', $record)
Write-Output 'PASS missing-lsl-runtime'

Must-Reject 'native-dll-present' { Assert-MissingLslRuntime $true $false }
Must-Reject 'runtime-registered' { Assert-MissingLslRuntime $false $true }
Must-Reject 'base-install-succeeded' { Assert-LslSetupRefusal 0 @($record) }
Must-Reject 'unrelated-setup-error' { Assert-LslSetupRefusal 7 @($timestamp + 'Folder is not empty.') }
Must-Reject 'remedy-url-only' { Assert-LslSetupRefusal 7 @($timestamp + 'https://aka.ms/vc14/vc_redist.x64.exe') }
Must-Reject 'quoted-command-line' { Assert-LslSetupRefusal 7 @($timestamp + 'Parameter: ' + $reason) }
Must-Reject 'truncated-reason' { Assert-LslSetupRefusal 7 @($record.Substring(0, $record.Length - 1)) }
Must-Reject 'extra-message-suffix' { Assert-LslSetupRefusal 7 @($record + ' (ignored)') }
