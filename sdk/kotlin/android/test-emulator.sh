#!/usr/bin/env bash
# The caller must have created this disposable emulator for the current test.
set -euo pipefail
: "${1:?Usage: bash test-emulator.sh APK EXPECTED_AVD_NAME EMULATOR_SERIAL}"
: "${2:?Supply the new AVD name}" "${3:?Supply its emulator serial}"
[[ $3 =~ ^emulator-[0-9]+$ ]]
adb=(adb -s "$3")
name=$("${adb[@]}" emu avd name | tr -d '\r' | head -1)
[[ "$name" == "$2" ]] || { echo "Unexpected emulator name" >&2; exit 1; }
[[ $("${adb[@]}" shell getprop ro.build.version.sdk | tr -d '\r') == 34 ]]
"${adb[@]}" install "$1"
result=$("${adb[@]}" shell am instrument -w -r org.fidetype.mobilecheck/.VectorInstrumentation | tr -d '\r')
echo "$result"
grep -Fxq 'INSTRUMENTATION_RESULT: vectors=PASS' <<< "$result"
grep -Fxq 'INSTRUMENTATION_CODE: -1' <<< "$result"
