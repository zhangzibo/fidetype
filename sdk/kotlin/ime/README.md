# Android committed-text input method

This source module connects an ordered local Collector decision stream to a cooperating Android editor. It calls Android's `InputConnection.commitText(text, 1)` on the focused field after the user allows delivery. The service requests no Internet permission and writes no decision log. [Android input methods](https://developer.android.com/develop/ui/views/touch-and-input/creating-input-method)

## Connect an editor

1. In the editor app, adapt the [example field](example/CollectorField.kt). Have the app read the Collector's complete, ordered `trust_decision` JSON Lines output locally. Send each original record to `sendDecision` on the UI thread, including previews, offers and withholds. Start with new records for this field.
2. On a disposable Android system, explicitly select this input method and focus the cooperating editor. Tap **Allow committed text in this field**. The service sends the field an editor-private `org.fidetype.ime.READY` message with a fresh grant.
3. The field uses `InputMethodManager.sendAppPrivateCommand` with action `org.fidetype.ime.DECISION`. Its bundle carries that grant and one original record under `line`. Stop delivery with the same on-screen control. Hiding the input view, restarting input or changing editors also disarms delivery. A later grant invalidates earlier messages.

The receiver pushes decisions through the Kotlin SDK's native tracker. The record must satisfy the native decision format, including the score fields. Only a forwardable final text COMMIT can reach the editor. A properly shortened prefix arrives exactly as shown, including internal whitespace. If a legacy producer shows extra words, the editor limits insertion to the original substring ending at the last permitted word. Invalid counts suppress insertion. Sequences must increase per session. A final closes that utterance even when the decision is an offer or a withhold. The service consumes each final identity before asking the editor to insert it. The editor's return value controls whether the next successful insertion needs a leading space.

Each field retains only ordering state across stop and rearm. A new editing session starts fresh. Messages are limited to 65,536 UTF-16 units and 64 source sessions per field. An unreadable record stops delivery for that field because it could have carried a final decision. The app must supply its own trusted local Collector input. Other keyboards and ordinary editors do not implement this private command protocol.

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
