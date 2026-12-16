# Check a local Fidetype C package

This standalone project requires Fidetype 0.1.0. CMake finds the installed package config and links its `fidetype::fidetype_c_shared` target. CTest passes the discovered version to the executable, which compares it with `ft_version()` from the loaded library. It then sends a generated header, a two-symbol frame and an end event through one validator and checks the returned event kinds and sizes. The [first C stream example](../../examples/first_stream.c) shows how to save a similar stream.

Use a native Release C compiler, CMake 3.16 or newer with CTest, and the build program for your generator. The compiler, target architecture and runtime must match the existing package. For the Windows recipes use MSVC with the release DLL runtime. The project copies the imported DLL next to the executable on Windows.

Start with a package built from the [local staging procedure](../../README.md#local-vcpkg-overlay-or-conan-2-package). Use a fresh build directory for each manager. The following PowerShell commands start at the repository root. Set `$scratch` to an absolute scratch directory.

```powershell
$app = (Resolve-Path sdk/c/packaging/consumer).Path
```

### vcpkg

Set `$installed` to the existing classic install root containing the staged package, and `$triplet` to its native triplet (for example, `x64-windows`). Set `VCPKG_ROOT` to the bootstrapped vcpkg checkout. In the matching compiler shell:

```powershell
$build = Join-Path $scratch vcpkg-consumer
cmake -S $app -B $build "-DCMAKE_TOOLCHAIN_FILE=$env:VCPKG_ROOT/scripts/buildsystems/vcpkg.cmake" `
  "-DVCPKG_INSTALLED_DIR=$installed" "-DVCPKG_TARGET_TRIPLET=$triplet" `
  "-DFIDETYPE_EXPECTED_PREFIX=$installed/$triplet" -DVCPKG_MANIFEST_MODE=OFF -DCMAKE_BUILD_TYPE=Release
```

The consumer takes the expected package prefix from the install root and triplet. It checks the resolved config and shared target files against that directory.

### Conan 2

Use the Conan home that contains the staged recipe **and its native Release binary**. Use the same build and host profiles used to create that binary. The example assumes both profiles are named `native`. Generate the downstream toolchain offline:

```powershell
$gen = Join-Path $scratch conan-generators
$build = Join-Path $scratch conan-consumer
$graph = conan install $app -of $gen -pr:b native -pr:h native -s:h build_type=Release --no-remote --build=never --format=json
if ($LASTEXITCODE) { throw "Conan dependency resolution failed" }
$nodes = ($graph -join "`n" | ConvertFrom-Json).graph.nodes.PSObject.Properties.Value
$sdk = @($nodes | Where-Object { $_.name -eq 'fidetype' -and $_.context -eq 'host' })
if ($sdk.Count -ne 1 -or !$sdk[0].package_folder) { throw "Missing host package folder" }
$prefix = $sdk[0].package_folder
cmake -S $app -B $build "-DCMAKE_TOOLCHAIN_FILE=$gen/conan_toolchain.cmake" `
  "-DFIDETYPE_EXPECTED_PREFIX=$prefix" -DCMAKE_BUILD_TYPE=Release
```

Use the generator selected by your Conan profile (`-G` if it differs from your CMake default). The configure message should name the selected package's `lib/cmake/fidetype` directory. The recipe exposes its own config there.

### Build and run

```powershell
cmake --build $build --config Release --parallel 1
cmake -E chdir $build ctest -C Release -V
```

Expect `Fidetype 0.1.0 accepted the generated two-symbol frame` and a passing test. A different package version fails discovery. A different loaded library version fails the executable.

CTest also checks the path of the library that supplied the version symbol. On Linux and macOS it compares the canonical loaded path with the imported target. On Windows it checks the executable-local DLL path and compares its SHA-256 with the installed DLL.

The [focused pytest checks](../../tests/test_package_consumer.py) exercise the wrong runtime version and redirected discovery through an ambient installation. Set `FIDETYPE_TEST_PACKAGE_TOOLCHAIN` to the toolchain file. For vcpkg also set `VCPKG_INSTALLED_DIR` and `VCPKG_TARGET_TRIPLET`. For Conan set `FIDETYPE_TEST_PACKAGE_PREFIX` to the host package folder from the graph above. For a standalone install use its absolute prefix and, if needed, a compiler toolchain. The pin check stages files in a fresh temporary directory outside the checkout.

When a standalone compiler toolchain supplies no package search paths, set `CMAKE_PREFIX_PATH` to the same installed prefix. Manager tests use their toolchain's own discovery paths.

### Build and consume the staged sources offline

To check the source bundle before testing either package manager, use a fresh
compiler shell at the repository root. Install pytest in the repository
environment beforehand. Use a native C compiler, CMake with CTest, a build
program and a matching Rust toolchain with the locked crates already cached.
Leave the package prefix and vcpkg settings unset. If needed, set
`FIDETYPE_TEST_PACKAGE_TOOLCHAIN` to a local compiler-only toolchain file.

```powershell
$env:FIDETYPE_TEST_STAGED_INSTALL = '1'
try {
    .venv\Scripts\python.exe -I -B -m pytest -q -s -p no:cacheprovider sdk/c/tests/test_package_consumer.py
    if ($LASTEXITCODE) { throw 'Staged C package check failed' }
} finally {
    Remove-Item Env:FIDETYPE_TEST_STAGED_INSTALL
}
```

The test prints the source commit selected by [stage.py](../stage.py).
It builds the staged C and Rust crates in Release mode with locked, offline
Cargo, installs the package in a temporary directory and moves the install
before configuring the separate consumer. Expect four passing tests. They
check the version pins, run the generated frame through the loaded library,
reject an incorrect runtime version and reject missing or redirected prefixes.

This checks the shared source bundle and the installed CMake package.
Run the manager-specific steps above to verify vcpkg or Conan discovery.
Windows GNU builds can exercise the standalone check. The Windows recipes
require MSVC and the dynamic release runtime.
