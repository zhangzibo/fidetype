# Android committed-text input method

This source module connects an ordered local Collector decision stream to a cooperating Android editor. It calls Android's `InputConnection.commitText(text, 1)` on the focused field after the user allows delivery. The service requests no Internet permission. It keeps a private audit in memory for the current field. [Android input methods](https://developer.android.com/develop/ui/views/touch-and-input/creating-input-method)

## Connect an editor

1. In the editor app, adapt the [example field](example/CollectorField.kt). Have the app read the Collector's complete, ordered `trust_decision` JSON Lines output locally. Send each original record to `sendDecision` on the UI thread, including previews, offers and withholds. Start with new records for this field.
2. On a disposable Android system, explicitly select this input method and focus the cooperating editor. Tap **Allow committed text in this field**. The service sends the field an editor-private `org.fidetype.ime.READY` message with a fresh grant.
3. The field uses `InputMethodManager.sendAppPrivateCommand` with action `org.fidetype.ime.DECISION`. Its bundle carries that grant and one original record under `line`. Stop delivery with the same on-screen control. Hiding the input view, restarting input or changing editors also disarms delivery. A later grant invalidates earlier messages.

The receiver pushes decisions through the Kotlin SDK's native tracker. The record must satisfy the native decision format, including the score fields. Only a forwardable final text COMMIT can reach the editor. A properly shortened prefix arrives exactly as shown, including internal whitespace. If a legacy producer shows extra words, the editor limits insertion to the original substring ending at the last permitted word. Invalid counts suppress insertion. Sequences must increase per session. A final closes that utterance even when the decision is an offer or a withhold. The service consumes each final identity before asking the editor to insert it. The editor's return value controls whether the next successful insertion needs a leading space.

Messages are limited to 65,536 UTF-16 units and 64 source sessions per field. An unreadable record stops delivery for that field because it could have carried a final decision. The app must supply its own trusted local Collector input. Other keyboards and ordinary editors do not implement this private command protocol.

## Inspect delivery inside the IME

Before each editor call, the service pairs the exact incoming NTS JSON with the text it will send, including any leading space. The JSON can include candidates that the editor never receives. The result starts as `UNCERTAIN` and stays uncertain if the call throws. A return of `true` sets `ACCEPTED` and `false` sets `FAILED`. These results describe the callback. They do not confirm what the app saved. The service never retries a final decision.

Trusted code in this module can call `CollectorIme.inspectAudit { line, output, result -> … }` on the IME thread. Treat both strings as private. Do not retain, display, log or transmit them. The service exposes no audit command to the editor and writes no audit files.

The limit per field is 128 attempts or 524,288 UTF-16 units across JSON and output, whichever limit applies sooner. If an attempt will not fit, delivery stops before the editor call. Stop and rearm preserve the audit and replay protection. Ending the field or destroying the service releases the records.

## Build and exercise the service

Use JDK 17, Gradle 8.13 and Android SDK 34. Preserve `sdk/kotlin/src` alongside `sdk/kotlin/ime` in your build checkout. Supply the native library built from the matching C ABI. For example, on a Linux build host with the Android x86_64 Rust target installed, set `out` to an absolute scratch directory and run from the repository root:

```sh
export CARGO_TARGET_X86_64_LINUX_ANDROID_LINKER="$ANDROID_HOME/ndk/27.1.12297006/toolchains/llvm/prebuilt/linux-x86_64/bin/x86_64-linux-android24-clang"
cargo build --locked --release --manifest-path sdk/c/Cargo.toml --target x86_64-linux-android --target-dir "$out/cargo"
mkdir -p "$out/jni/x86_64"
cp "$out/cargo/x86_64-linux-android/release/libfidetype_c.so" "$out/jni/x86_64/"
gradle -p sdk/kotlin/ime -PfidetypeAbi=x86_64 -PfidetypeJniLibs="$out/jni" assembleDebug assembleDebugAndroidTest
```

The default ABI is `arm64-v8a` (Rust target `aarch64-linux-android`). Gradle packages the selected core and JNA's matching dispatcher from the 5.17.0 AAR. For an offline build, `-PfidetypeJnaDir` can point to a directory containing the official `jna-5.17.0.aar` and desktop `jna-5.17.0.jar`.

For `testDebugUnitTest`, give the host JVM a matching desktop core through its library search path or `jna.library.path`. Robolectric exercises the IME callback and `BaseInputConnection` with a process-owned field on a simulated API 34 framework. On a dedicated API 34 emulator, the instrumentation runner is `org.fidetype.ime.test/androidx.test.runner.AndroidJUnitRunner`. System-mediated IME selection, focus transitions and device delivery have separate commissioning checks.

### Run OwnedEditorTest on a disposable emulator

Use a fresh API 34 Android Virtual Device (AVD) with no accounts or personal input.
Boot only that AVD and disconnect all other devices. Check its name in Device
Manager and its serial and transport ID with `adb devices -l`. Use current Android
SDK Platform Tools on PATH and a local ADB server. Have the SDK, Gradle dependencies
and matching native core ready for an offline build.

Keep one uninterrupted ADB server and emulator boot for the whole run. Do not
restore snapshots or reconnect devices. The command checks the sole online
target, AVD, transport and kernel boot ID immediately before and after each
install and the test. A failed check stops the run. These checks cannot lock
the target during a command or undo an install.

From the repository root, substitute your serial, AVD name and primary ABI
(`x86_64` or `arm64-v8a`). This command includes the Gradle assembly step above.

```sh
python3 -I sdk/kotlin/ime/run_owned_editor.py --disposable-emulator \
  --serial emulator-5554 --avd Fidetype_API_34 --abi x86_64 --jni "$out/jni"
```

The command checks the target again after assembly, refuses existing IME packages
from this module, and installs both debug APKs on the selected [ADB transport](https://android.googlesource.com/platform/packages/modules/adb/+/refs/heads/main/docs/user/adb.1.md).
It runs [one instrumentation method](https://developer.android.com/studio/test/command-line),
`OwnedEditorTest#privateCommandEditsOnlyTheArmedField`. A skip, missing result or
unexpected test fails the command. The test uses generated decisions and a field
inside the test process. It leaves system IME selection unchanged. Discard the
AVD after use, including after failures. Installed APKs can remain on it.
