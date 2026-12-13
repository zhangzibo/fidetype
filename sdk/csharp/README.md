# Validate an NTS stream from C#

`Fidetype.StreamValidator` checks JSON Lines records through the Fidetype native library. Give each independent stream its own validator, and supply records in producer order.

```csharp
using (var validator = new Fidetype.StreamValidator())
{
    foreach (string line in System.IO.File.ReadLines("input.jsonl"))
    {
        if (string.IsNullOrWhiteSpace(line)) continue;
        var item = validator.Push(line);
        if (item.Kind == Fidetype.StreamEventKind.Frame)
            System.Console.WriteLine("{0} seconds, {1} tokens", item.Time, item.LogProbabilities.Length);
    }
}
```

A frame owns its dense log probabilities, including rows expanded from sparse input. You can retain the array after later pushes and after disposal. The native state machine determines which validations apply and which events it ignores. A final hypothesis carries `IsFinal`. An `End` record closes the input stream. Disposing the validator releases native memory and can be called more than once.

`Push` reports a rejected record with a `ValidatorException` containing the native status and its UTF-8 message. A literal NUL or ill-formed UTF-16 string raises `ArgumentException` before native validation. JSON escape sequences are passed through to the native parser. A call after disposal raises `ObjectDisposedException`. Calls on one handle are serialized; the application supplies the order.

## Read decisions for a text editor

Give each ordered decision stream its own `Fidetype.DecisionTracker`. Feed it every decision, including previews and offers, so the native tracker can check order and repeated finals. This example collects text in memory.

```csharp
var buffer = new System.Collections.Generic.List<string>();
using (var tracker = new Fidetype.DecisionTracker())
{
    foreach (string line in System.IO.File.ReadLines("decisions.jsonl"))
    {
        var decision = tracker.Push(line);
        if (decision.Kind == Fidetype.DecisionKind.Invalid)
            throw new System.IO.InvalidDataException(string.Join("; ", decision.Errors));
        if (decision.ForwardableText != null)
            buffer.Add(decision.ForwardableText);
    }
}
```

`ForwardableText` contains the first shown string only when the native tracker permits a final text commit. A committed prefix supplies exactly its shown text. Offers, previews, unknown actions and non-text profiles give `null`. The result owns its strings, choices and diagnostics. The C ABI maps embedded NUL in an output string to U+FFFD.

A Windows Text Services Framework host still owns user consent, the selected document and the writable edit session. The tracker makes an in-memory decision for each push. It does not persist delivery across a restart or establish the source's identity.

## Build and run

The managed library project targets .NET Standard 2.0. The example and conformance runner target .NET 8. Build the shared library for the process architecture from the same checkout as the header. This preview requires a local native build. [C ABI build instructions](../c/README.md)

From the repository root on Windows x64 with the Rust toolchain and .NET 8 SDK installed:

```powershell
cargo build --release --locked --manifest-path sdk/c/Cargo.toml
dotnet build sdk/csharp/examples/Validate.csproj -c Release
dotnet build sdk/csharp/tests/Conformance.csproj -c Release
Copy-Item sdk/c/target/release/fidetype_c.dll sdk/csharp/examples/bin/Release/net8.0/
Copy-Item sdk/c/target/release/fidetype_c.dll sdk/csharp/tests/bin/Release/net8.0/
dotnet sdk/csharp/examples/bin/Release/net8.0/Validate.dll spec/conformance/v0.1/v42-sparse-valid.jsonl
dotnet sdk/csharp/tests/bin/Release/net8.0/Conformance.dll spec/conformance
```

If Cargo uses a custom target directory, copy the DLL from its release folder. The example exits with 0 when the input passes, 1 for an invalid stream and 2 for usage, input access or native-library loading errors. It checks stream events as they arrive. Dataset-level checks, decision-log validation and certification are separate operations.

On Windows x64 with the .NET Framework compiler, you can also build and run the same source without an SDK. Set `$out` to a new private build directory and put the matching x64 `fidetype_c.dll` there. Run these commands from the repository root:

```powershell
$csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
& $csc /nologo /platform:x64 /target:library "/out:$out\Fidetype.dll" sdk\csharp\src\StreamValidator.cs sdk\csharp\src\DecisionTracker.cs
& $csc /nologo /platform:x64 "/reference:$out\Fidetype.dll" "/out:$out\Validate.exe" sdk\csharp\examples\Validate.cs
& $csc /nologo /platform:x64 "/reference:$out\Fidetype.dll" "/out:$out\Conformance.exe" sdk\csharp\tests\Conformance.cs
& "$out\Validate.exe" spec\conformance\v0.1\v42-sparse-valid.jsonl
& "$out\Conformance.exe" spec\conformance
```

## Test the local NuGet package

The project packs the managed assembly as `Fidetype` with a local prerelease
version. Its package readme describes the required native library. Build
`fidetype_c` from the same checkout for the consumer's OS and process
architecture. On Windows x64, supply that DLL explicitly to the test.

With Python, the .NET 8 SDK and runtime, and a local NuGet feed containing the
.NET Standard 2.0 targeting dependencies, run from the repository root:

```powershell
.venv\Scripts\python.exe -I sdk/csharp/package-test/check.py --native sdk/c/target/release/fidetype_c.dll --dependency-feed <local-feed-directory>
```

The test runs `dotnet pack` in temporary storage, checks the archive contents,
and restores a fresh .NET 8 application from the resulting local feed. It
checks that the application's copy of `Fidetype.dll` matches the packaged assembly,
binds the assembly's native calls to the absolute path of your staged library,
then validates a generated header and handles an offer. A second process must
reject an invalid library while the working copy is still beside the application.
The test uses separate temporary package caches
and removes the package and application on exit.

The checked C# path is Windows x64. Managed loading and layout on Linux and macOS, trust-core inference, file writers and public package distribution remain open. The Kotlin binding has its own platform coverage. [Kotlin binding](../kotlin/README.md) · [Draft binding proposal](binding-proposal.md)
