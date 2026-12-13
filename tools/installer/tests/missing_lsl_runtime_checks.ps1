# Pure checks shared by the disposable VM case and the offline generated examples.
function Assert-MissingLslRuntime {
    param([bool]$SystemDllPresent, [bool]$RuntimeRegistrationPresent)
    if ($SystemDllPresent -or $RuntimeRegistrationPresent) {
        throw 'Missing-runtime case requires an absent native MSVCP140.dll and no x64 runtime registration.'
    }
}

function Assert-LslSetupRefusal {
    param([int]$ExitCode, [string[]]$LogLines)
    $reason = 'Lab Streaming Layer needs the Microsoft Visual C++ v14 Redistributable (x64). ' +
        'Install or repair it from https://aka.ms/vc14/vc_redist.x64.exe and retry, ' +
        'or clear the Lab Streaming Layer component.'
    # Match the standalone Log(Result) record, including its Inno timestamp.
    $record = '^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d{3}\s+' + [regex]::Escape($reason) + '$'
    if ($ExitCode -ne 7 -or -not ($LogLines -cmatch $record)) {
        throw 'Expected Setup exit code 7 and the complete LSL prerequisite log record.'
    }
}
