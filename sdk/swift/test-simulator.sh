#!/usr/bin/env bash
# Use the prepared package and create a separate iPhone simulator for the test.
set -euo pipefail
cd "${1:?Usage: bash test-simulator.sh PREPARED_PACKAGE}"
work=$(mktemp -d)
xcrun simctl list devices available -j > "$work/device-types.json"
read -r runtime model < <(python3 - "$work/device-types.json" <<'PY'
import json, sys
with open(sys.argv[1]) as data:
    devices = json.load(data)["devices"]
for runtime in reversed(sorted(devices)):
    for device in devices[runtime]:
        model = device.get("deviceTypeIdentifier", "")
        if ".iOS-" in runtime and ".iPhone-" in model and device["isAvailable"]:
            print(runtime, model)
            sys.exit(0)
sys.exit("Install an iOS simulator runtime with an iPhone device type")
PY
)
device=$(xcrun simctl create "Fidetype-$(uuidgen)" "$model" "$runtime")
trap 'xcrun simctl delete "$device"' EXIT
xcodebuild test -scheme Fidetype -destination "platform=iOS Simulator,id=$device" \
    -derivedDataPath "$work/derived" -resultBundlePath "$work/check.xcresult" \
    -parallel-testing-enabled NO -only-testing:FidetypeTests CODE_SIGNING_ALLOWED=NO
