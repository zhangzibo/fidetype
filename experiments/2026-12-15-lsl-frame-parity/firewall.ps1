# Read-only effective policy check for a local, unpackaged Python process.
# The parent supplies the image, venv and base paths. Print counts only.
$ErrorActionPreference = 'Stop'
$WarningPreference = 'Stop'
Set-StrictMode -Version Latest

function Test-LslPortOverlap($Filter) {
    if ([string]$Filter.Protocol -in @('ICMPv4','ICMPv6')) { return $false }
    if ([string]$Filter.Protocol -notin @('TCP','UDP','6','17')) { return $true }
    if (!$Filter.LocalPort) { return $true }
    foreach ($item in $Filter.LocalPort) {
        if ($item -notmatch '^(\d+)(?:-(\d+))?$') { return $true }
        $lo = [int]$Matches[1]
        $hi = if ($Matches.ContainsKey(2)) { [int]$Matches[2] } else { $lo }
        if ($lo -gt $hi -or $hi -gt 65535 -or ($lo -le 17647 -and $hi -ge 17631)) { return $true }
    }
    return $false
}

function Test-PackagedRule($Rule, $App, $Registry) {
    if ($App.Package -match '^S-1-15-2-\d+(-\d+){6}$') { return $true }
    # ActiveStore can omit the Package property for package-family rules.
    # Accept only an exact local record with a single, specific family name.
    if ($Rule.PolicyStoreSourceType -ne 'Local' -or !$Rule.Owner) { return $false }
    $raw = $Registry.GetValue($Rule.Name)
    if (!$raw) { return $false }
    $families = @($raw -split '\|' | Where-Object { $_ -match '^PFN=' })
    return ($families.Count -eq 1 -and $families[0] -match '^PFN=[a-z0-9.-]+_[a-z0-9]{13}$')
}

function Confirm-LslFirewall {
    $images = @($env:LSL_PROCESS_IMAGE, $env:LSL_VENV_IMAGE, $env:LSL_BASE_IMAGE)
    foreach ($exe in $images) {
        if (!$exe -or !(Test-Path -LiteralPath $exe -PathType Leaf)) { throw 'image' }
    }
    foreach ($service in 'MpsSvc','BFE') {
        if ((Get-Service -Name $service).Status -ne 'Running') { throw 'service' }
    }
    $profiles = @(Get-NetFirewallProfile -PolicyStore ActiveStore)
    if (($profiles.Name | Sort-Object) -join ',' -ne 'Domain,Private,Public') { throw 'profiles' }
    foreach ($p in $profiles) {
        if ([string]$p.Enabled -ne 'True' -or [string]$p.DefaultInboundAction -ne 'Block' -or
            $p.DisabledInterfaceAliases) { throw 'profile' }
    }
    $registry = Get-Item -LiteralPath 'HKLM:\SYSTEM\CurrentControlSet\Services\SharedAccess\Parameters\FirewallPolicy\FirewallRules'
    $rules = @(Get-NetFirewallRule -PolicyStore ActiveStore -Enabled True -Direction Inbound |
        Where-Object { $_.Action -ne 'Block' })
    if (!$rules.Count) { throw 'empty store' }
    $apps = @{}
    Get-NetFirewallApplicationFilter -PolicyStore ActiveStore | ForEach-Object {
        $apps.Add($_.InstanceID, $_)
    }
    $packages = 0
    foreach ($rule in $rules) {
        $app = $apps[$rule.InstanceID]
        if (!$app -or $rule.StatusCode -ne 65536 -or $rule.Action -ne 'Allow') { throw 'unknown rule' }
        $program = [string]$app.Program
        if ($program -eq 'System') { continue }
        if ($program -match '^[a-z]:\\' -and $program -notmatch '[*?%~]' -and
            [IO.Path]::GetFullPath($program) -notin $images) { continue }
        if (Test-PackagedRule $rule $app $registry) {
            $packages++
            continue
        }
        $filters = @($rule | Get-NetFirewallPortFilter)
        if ($filters.Count -ne 1 -or (Test-LslPortOverlap $filters[0])) { throw 'possible inbound permit' }
    }
    [pscustomobject]@{ permits = $rules.Count; packages = $packages; first = 17631; last = 17647 } |
        ConvertTo-Json -Compress
}

if ($MyInvocation.InvocationName -eq '.') { return }
try {
    Confirm-LslFirewall
} catch {
    Write-Output 'denied'
    exit 1
}
