# Read NeuralTextStream records on mobile

Kotlin and Swift use the Rust stream validator through the C ABI. Create one validator per input stream and push one UTF-8 JSON record at a time. Each returned frame owns its log-probability row. You can keep the row after the next push or after closing the validator. A native error includes the C status and its diagnostic. An `end` record is an event. Closing a validator releases its memory.

| Source binding | Build target | Test route |
|---|---|---|
| Kotlin with JNA | Android API 24+, one native ABI per APK | API 34 x86-64 headless emulator, Android instrumentation |
| Swift Package Manager | iOS 13+, arm64 device archive and a simulator archive for the Mac's architecture | XCTest in a new iPhone simulator |

Both routes use public generated inputs. They check each outcome in the streaming suite, including continuing after a refusal and ignoring a decision after `end`. The file cases include the accepted JSON Lines vectors and six structural rejects. The streaming header check rejects the unknown vocabulary type in V66 as specified for trust-layer readers. Dense and sparse inputs exercise the same C entry point. The sparse test also checks the copied values after close. NPZ, decision-log consumption and transport profiles use other APIs. These source builds carry no physical-device or input-method certification. [Shared vectors](../spec/conformance/) · [Mobile test workflow](../.github/workflows/mobile-conformance.yml)

## Android

The test APK contains the Kotlin binding, JNA's Android dispatch library and `libfidetype_c.so` for the chosen ABI. It requests no permissions. Use a JDK with `keytool`, Python 3.10+, Rust, Kotlin 2.1.20 and the JNA 5.17.0 Android AAR. Set `ANDROID_HOME` to an SDK containing platform 34, Build Tools 36.0.0 and NDK 27.1.12297006. The build verifies the AAR's SHA-256 and uses a disposable APK signing key. [Kotlin consumer example](../sdk/kotlin/examples/Validate.kt) · [NDK target names](https://developer.android.com/ndk/guides/other_build_systems)

From the repository root, supply a new build path. Set `KOTLIN_HOME` to the extracted Kotlin distribution and `JNA_AAR` to the downloaded archive.

```sh
scratch=$(mktemp -d)
rustup target add x86_64-linux-android
python3 sdk/kotlin/android/build.py --work "$scratch/android-check" \
  --kotlinc "$KOTLIN_HOME/bin/kotlinc" --stdlib "$KOTLIN_HOME/lib/kotlin-stdlib.jar" \
  --jna "$JNA_AAR"
```

The workflow creates its own emulator on a disposable Linux runner. To use an emulator you created for this test, pass its name and serial explicitly. The script checks both before installing the APK. A pass requires the instrumentation success marker and Android result code. The build also accepts `--abi arm64-v8a` with the `aarch64-linux-android` Rust target.

```sh
bash sdk/kotlin/android/test-emulator.sh "$scratch/android-check/mobile-check.apk" "$AVD_NAME" "$EMULATOR_SERIAL"
```

## iOS

On a Mac with Xcode, an iOS simulator runtime, Python 3.10+ and Rust, build the local package in a new directory. These commands target an Apple silicon simulator. On an Intel Mac, use `x86_64-apple-ios` for the simulator target.

```sh
scratch=$(mktemp -d)
rustup target add aarch64-apple-ios aarch64-apple-ios-sim
bash sdk/swift/prepare.sh "$scratch/ios-check"
bash sdk/swift/test-simulator.sh "$scratch/ios-check/Fidetype"
```

Add the generated `Fidetype` directory as a local Swift package. It contains the XCFramework built from this checkout and the public C header. The simulator check creates and removes its own device. It runs without an Apple account.

```swift
import Fidetype

func readRecords(_ records: [String]) throws -> [[Double]] {
    let stream = try StreamValidator()
    defer { stream.close() }
    return try records.compactMap { try stream.push($0).row }
}
```
