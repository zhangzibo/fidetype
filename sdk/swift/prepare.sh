#!/usr/bin/env bash
# Assemble a source package with a local device/simulator XCFramework.
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$src/../.." && pwd)
: "${1:?Usage: bash prepare.sh NEW_BUILD_DIRECTORY}"
mkdir "$1"
work=$(cd "$1" && pwd)
package="$work/Fidetype"
mkdir -p "$package" "$work/include"
cp "$src/Package.swift" "$package"
cp -R "$src/Sources" "$src/Tests" "$package"
cp "$repo/sdk/c/include/fidetype.h" "$work/include/"
echo 'module CFidetype { header "fidetype.h" export * }' > "$work/include/module.modulemap"
python3 "$repo/sdk/kotlin/android/fixtures.py" "$package/Tests/FidetypeTests/Vectors"

case $(uname -m) in
    arm64) simulator=aarch64-apple-ios-sim ;;
    x86_64) simulator=x86_64-apple-ios ;;
    *) echo "Unsupported simulator architecture" >&2; exit 1 ;;
esac
for target in aarch64-apple-ios "$simulator"; do
    IPHONEOS_DEPLOYMENT_TARGET=13.0 cargo build --locked --release \
        --manifest-path "$repo/sdk/c/Cargo.toml" --target-dir "$work/cargo" --target "$target"
done
xcodebuild -create-xcframework \
    -library "$work/cargo/aarch64-apple-ios/release/libfidetype_c.a" -headers "$work/include" \
    -library "$work/cargo/$simulator/release/libfidetype_c.a" -headers "$work/include" \
    -output "$package/CFidetype.xcframework"
echo "$package"
