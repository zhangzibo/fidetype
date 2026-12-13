# Kotlin stream validation and decision tracking

`org.fidetype.StreamValidator` accepts one NTS JSON record per call. It delegates stream state, validation and sparse-frame expansion to the Fidetype C library through JNA. Use one validator per input stream. The binding uses the published `ft_validator_new`, `ft_validator_push`, `ft_validator_last_row`, `ft_validator_free` and `ft_last_error` functions. [C API](../c/README.md)

```kotlin
import org.fidetype.EventKind
import org.fidetype.StreamValidator

fun countFrames(lines: Sequence<String>): Int =
    StreamValidator().use { validator ->
        lines.filter { it.isNotBlank() }
            .count { validator.push(it).kind == EventKind.FRAME }
    }
```

`push` accepts a Kotlin string or a UTF-8 byte array. The returned event includes its kind, header vocabulary size, frame time, frame log probabilities and hypothesis final flag where applicable. Frame arrays belong to the caller and survive the next push or close. `use` releases the native handle even when validation throws. Closing twice is safe. Push and close are serialized on each instance.

A native failure throws `ValidationException` with the numeric C status, its `NativeError` category and a copy of the diagnostic. The string overload rejects unpaired UTF-16 surrogates. Both overloads reject an embedded NUL because the C input is NUL-terminated. The validator returns the C library's `END` and `IGNORED` events. Closing releases resources and supplies no additional end-of-file check.

## Consume text decisions

Use one `DecisionTracker` for the full ordered decision stream. Push previews, offers and refusals as well as commits. The native tracker checks ordering and repeated finals. An invalid record returns `DecisionKind.INVALID` and diagnostics. Only a forwardable final text commit supplies `forwardableText`, including the exact shown text of a committed prefix.

```kotlin
import org.fidetype.DecisionTracker

fun committedText(records: Sequence<String>): List<String> =
    DecisionTracker().use { tracker ->
        records.mapNotNull { tracker.push(it).forwardableText }.toList()
    }
```

The strings, choices and diagnostics survive later pushes and closing the tracker. The C ABI translates an embedded NUL in output text to U+FFFD. Tracker state lasts for the instance's lifetime. The Android input method adds editor consent, stable identity and bounded delivery. [Android IME](ime/README.md)

## Build and run

Use a Kotlin/JVM compiler, a JDK, the JNA JAR and a matching native Fidetype shared library. The following PowerShell commands run from the repository root. Set `JNA_JAR` to the JAR path and `FIDETYPE_NATIVE_DIR` to the directory containing the shared library. On Linux and macOS, use a colon between classpath entries.

```powershell
$out = Join-Path $env:TEMP 'fidetype-kotlin.jar'
kotlinc -jvm-target 1.8 -classpath $env:JNA_JAR -include-runtime -d $out sdk/kotlin/src/StreamValidator.kt sdk/kotlin/src/DecisionTracker.kt sdk/kotlin/examples/Validate.kt sdk/kotlin/tests/Conformance.kt
$cp = "$out;$env:JNA_JAR"
java "-Djna.library.path=$env:FIDETYPE_NATIVE_DIR" -cp $cp org.fidetype.tests.ConformanceKt
java "-Djna.library.path=$env:FIDETYPE_NATIVE_DIR" -cp $cp org.fidetype.examples.ValidateKt spec/conformance/v0.1/v42-sparse-valid.jsonl
```

The consumer reads one UTF-8 JSONL file, skips blank lines and prints accepted record and frame counts. It rejects an empty file. A stream error exits with status 1. Usage and file access errors exit with status 2.

## Build and consume a local Maven package

The offline builder compiles the two binding sources for JVM 1.8 and prints the path to a new Maven-layout repository under the system temporary directory. The thin JAR includes the project license. Its companion POM declares Kotlin stdlib 2.1.20 and the **desktop JNA JAR** 5.17.0. The coordinate `org.fidetype:fidetype-jvm:0.1.0-local` is for local builds.

Use Python 3.10+, Kotlin/JVM 2.1.20, and the versioned dependency JARs named in the POM. Set `KOTLINC` to the compiler executable, `KOTLIN_STDLIB_JAR` and `JNA_JAR` to those JARs, and `FIDETYPE_NATIVE_DIR` to a directory containing the matching shared library built from this checkout's `sdk/c`. The native library must match the JVM's OS and architecture and provide both the validator and decision tracker ABI. JNA loads `fidetype_c.dll`, `libfidetype_c.so`, or `libfidetype_c.dylib` at runtime.

Run from the repository root in PowerShell. The separate Gradle consumer uses a JDK 17 and a local Gradle executable. It resolves the SDK by coordinate, reads its dependencies from the POM, and exercises both bindings on generated invalid input.

```powershell
$nativeDir = (Resolve-Path -LiteralPath $env:FIDETYPE_NATIVE_DIR -ErrorAction Stop).ProviderPath
$repo = .venv\Scripts\python.exe -I sdk/kotlin/package_jvm.py --kotlinc $env:KOTLINC --stdlib $env:KOTLIN_STDLIB_JAR --jna $env:JNA_JAR
if ($LASTEXITCODE -ne 0) { throw 'Kotlin package build failed' }
$consumer = Join-Path $env:TEMP ("fidetype-jvm-consumer-" + [guid]::NewGuid())
Copy-Item sdk/kotlin/package-test $consumer -Recurse
$deps = New-Item -ItemType Directory -Path (Join-Path $consumer 'deps')
Copy-Item -LiteralPath $env:KOTLIN_STDLIB_JAR,$env:JNA_JAR -Destination $deps
gradle --offline --no-daemon --max-workers=1 -g "$consumer/gradle-home" -p $consumer "-PsdkRepo=$repo" "-PdependencyDir=$deps" "-PnativeDir=$nativeDir" run
```

## Target coverage

The JVM binding and consumer ran on Windows x64 with JDK 17, Kotlin 2.1.20, JNA 5.6.0 and the Rust-built C DLL. Android apps need both the JNA Android dispatcher and a matching `libfidetype_c.so` for their ABI. Trust-core inference and file writers remain outside this binding. The input-method guide describes the Android build and its test boundaries.
