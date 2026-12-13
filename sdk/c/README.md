# Fidetype C API

This folder holds a C API for the [Fidetype Rust SDK](../rust/README.md).
C and C++ programs link one library and include one header.
The API is a thin layer: each function calls the Rust SDK and returns plain C types.

Status: first version. The API can change before 1.0.

## What the API does

| Task | Functions |
|---|---|
| Get the SDK version | `ft_version` |
| Decide commit, offer or withhold for an n-best list | `ft_trust_core_new`, `ft_trust_core_needs_n_frames`, `ft_trust_core_decide`, `ft_decision_free`, `ft_trust_core_free` |
| Read `trust_decision` events and find what a consumer may act on | `ft_tracker_new`, `ft_tracker_push`, `ft_handled_decision_free`, `ft_tracker_free` |
| Check a NeuralTextStream event by event | `ft_validator_new`, `ft_validator_push`, `ft_validator_last_row`, `ft_validator_copy_last_row`, `ft_validator_free` |
| Read the last error message | `ft_last_error` |

The header [`include/fidetype.h`](include/fidetype.h) documents each function and struct.

## Rules

- Handles (`FtTrustCore`, `FtTracker`, `FtValidator`) are opaque. Make a handle with its `*_new` function. Free it with its `*_free` function.
- A function that can fail returns an `FtStatus`. `FT_STATUS_OK` is 0. For any other value, `ft_last_error()` gives the message.
- The message of `ft_last_error()` belongs to the library. Do not free it. It is valid until the next failed call on the same thread.
- All strings are UTF-8 and end with a NUL byte. A NUL character inside an output text becomes U+FFFD (the replacement character).
- An output struct (`FtDecision`, `FtHandledDecision`) owns its strings. Free them with `ft_decision_free` or `ft_handled_decision_free`. Never call `free()` on them. A second call to the free function is safe.
- A function overwrites its `*out` argument. It does not free the old contents. Free an old result before you pass the same struct again, or the old strings leak.
- Set every `FtHypothesis` to zero before you fill it (`FtHypothesis h = {0};` or `memset`). Then the optional fields are off. The `has_*` fields are bytes: 0 means false, any other value means true.
- Every function checks its pointer arguments for NULL. A NULL argument gives `FT_STATUS_NULL_POINTER`. There are these exceptions:
  - The free functions accept NULL and do nothing.
  - `ft_validator_push` accepts `out` = NULL. It then only checks the event.
  - `ft_validator_last_row` returns NULL (and sets `*n` to 0) if the handle is NULL or no frame was read yet.
  - `ft_trust_core_needs_n_frames` returns false for a NULL handle.
- Call `ft_trust_core_needs_n_frames` once after loading a bundle. If it returns true, `ft_trust_core_decide` needs `n_frames` >= 0.
- A Rust panic never crosses into C. The function returns `FT_STATUS_PANIC`. Please report it as a bug.
- A handle is not thread-safe. Use one handle on one thread at a time.

## Reading frame rows in C

After a successful push with `event.kind == FT_EVENT_KIND_FRAME`, `event.t` is the timestamp and `event.n_row` is the number of doubles in the row. Both dense and sparse frames give one log probability per vocabulary entry, in vocabulary order.

- To process the frame immediately, borrow the read-only pointer from `ft_validator_last_row(v, &n)`. Use it before the next push or freeing the validator. The validator owns it.
- To keep a row or hand it to another thread, call `ft_validator_copy_last_row(v, buffer, capacity)` before the next frame. Supply your own buffer, with capacity in doubles. You can allocate it once using the header's `vocab_size`. On success the first `event.n_row` entries hold the copy. Its lifetime is the buffer's lifetime.

The validator stores only the most recent valid row. A non-frame or rejected push leaves that row available through a fresh accessor call. Copying before the first valid frame or into a short buffer returns `FT_STATUS_INVALID` and writes nothing. Applications that need several frames choose which rows to copy and how much history to keep. The C++ wrapper's `Validator::last_row()` already returns an owned vector.

## Build the library

You need Rust (stable, 1.81 or newer). Run these commands in this folder:

```sh
cargo build --release
```

The build makes two libraries in `target/release/`:

| Platform | Shared library | Static library |
|---|---|---|
| Linux | `libfidetype_c.so` | `libfidetype_c.a` |
| macOS | `libfidetype_c.dylib` | `libfidetype_c.a` |
| Windows (MSVC) | `fidetype_c.dll` + `fidetype_c.dll.lib` | `fidetype_c.lib` |
| Windows (GNU) | `fidetype_c.dll` + `libfidetype_c.dll.a` | `libfidetype_c.a` |

## Build and run the example

[`examples/minimal.c`](examples/minimal.c) loads a trust-core bundle, decides two n-best lists, and reads three decision events.

Linux (static library):

```sh
cargo build --release
cc -std=c99 -Iinclude examples/minimal.c target/release/libfidetype_c.a -lpthread -ldl -lm -o minimal
./minimal
```

macOS (static library):

```sh
cargo build --release
cc -std=c99 -Iinclude examples/minimal.c target/release/libfidetype_c.a -o minimal
./minimal
```

Windows (MSVC, shared library):

```bat
cargo build --release
cl /Iinclude examples\minimal.c target\release\fidetype_c.dll.lib
copy target\release\fidetype_c.dll .
minimal.exe
```

### C++11

Include [fidetype.hpp](include/fidetype.hpp) and link the C library. The wrapper is header-only. See the [minimal C++ consumer](examples/minimal.cpp) for a complete program.

| Class | Operations |
|---|---|
| `fidetype::TrustCore` | Load bundle JSON in the constructor. Call `needs_n_frames()` and `decide(hypotheses, count, n_frames)`. |
| `fidetype::Tracker` | Call `push(json)` for each trust decision. Check `result->forward` before forwarding a commit. |
| `fidetype::Validator` | Call `push(json)` for each stream event. `last_row()` returns an independent copy of the latest frame row. |

Handles and decision results own their C allocations. Move them to transfer ownership. Read decision fields through `->`. Strings and lists belong to the result and expire when its owner is destroyed or overwritten. Use a moved-from object only for destruction or reassignment.

A failed C call throws `fidetype::Error`. Its `status()` holds the original `FtStatus` and `what()` holds a copy of the library message. A tracker rule violation returns a handled decision with kind `FT_DECISION_KIND_INVALID` and an error list.

From this folder, build and run the example and test with CMake and a C++ compiler:

```sh
cmake -S examples/cmake-consumer -B build-consumer -DFIDETYPE_SOURCE_DIR=/path/to/sdk/c -DCMAKE_BUILD_TYPE=Release
cmake --build build-consumer --config Release
./build-consumer/minimal_cpp
./build-consumer/wrapper_test
```

With a multi-configuration generator, both executables are under `build-consumer/Release/`. On Windows they have the `.exe` extension. For an installed package, pass `-DCMAKE_PREFIX_PATH=/path/to/prefix` in place of `-DFIDETYPE_SOURCE_DIR`.

A static library needs the system libraries that Rust uses. To list them for your platform, run:

```sh
cargo rustc --release --lib --crate-type staticlib -- --print native-static-libs
```

## Use with CMake / pkg-config

You need CMake 3.16 or newer, a C compiler and Rust. CMake calls cargo to build the library.

### Install

Run these commands in this folder:

```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/path/to/prefix
cmake --build build --config Release
cmake --install build --config Release
```

The install puts these files in the prefix.
`<libdir>` is `CMAKE_INSTALL_LIBDIR`: usually `lib`, on some Linux systems `lib64`.

| File | Linux / macOS | Windows (MSVC) | Windows (MinGW) |
|---|---|---|---|
| Headers | `include/fidetype.h`, `include/fidetype.hpp` | same | same |
| Static library | `<libdir>/libfidetype_c.a` | `lib/fidetype_c.lib` | `lib/libfidetype_c.a` |
| Shared library | `<libdir>/libfidetype_c.so` or `.dylib` | `bin/fidetype_c.dll` | `bin/fidetype_c.dll` |
| Import library | (none) | `lib/fidetype_c.dll.lib` | `lib/libfidetype_c.dll.a` |
| CMake package | `<libdir>/cmake/fidetype/` | `lib/cmake/fidetype/` | `lib/cmake/fidetype/` |
| pkg-config file | `<libdir>/pkgconfig/fidetype.pc` | `lib/pkgconfig/fidetype.pc` | `lib/pkgconfig/fidetype.pc` |

You can move the installed prefix to a different folder. The CMake package and the pkg-config file find their files relative to their own location.

Options:

| Option | Default | Use |
|---|---|---|
| `FIDETYPE_CARGO_PROFILE` | `release`, or `debug` if `CMAKE_BUILD_TYPE` is `Debug` | The cargo profile |
| `FIDETYPE_RUST_TARGET` | the Rust host | A Rust target triple, for a cross build |
| `FIDETYPE_CARGO` | `cargo` on the `PATH` | The path to cargo |
| `FIDETYPE_INSTALL` | `ON` for a top-level build, `OFF` in `add_subdirectory` | Add the install rules |

The first configure sets `FIDETYPE_CARGO_PROFILE` and the CMake cache keeps it. A later change of `CMAKE_BUILD_TYPE` does not change it. Set `FIDETYPE_CARGO_PROFILE` yourself, or use a new build folder.
Multi-config generators (Visual Studio, Xcode) have no `CMAKE_BUILD_TYPE`. They use the release profile for every configuration.

The Rust target sets the file names and the system libraries, not the C compiler.
With MSVC (or clang-cl), the Rust target must be a `*-windows-msvc` target. That is the default on Windows.
With a MinGW compiler, CMake uses the `*-windows-gnu` target of the same CPU. Install it first, for example `rustup target add x86_64-pc-windows-gnu`.

The [cross-toolchain CI workflow](../../.github/workflows/c-cross-consumers.yml) gives the build and run commands for the CMake consumer on Windows x64 with MinGW GCC and on Linux x64 targeting ARM64 GNU. Each job builds the static and shared versions of `examples/minimal.c`. Each executable checks the expected decisions and prints `OK` on success. The Linux job executes both ARM64 binaries under QEMU with the target sysroot.

### CMake

The CMake package gives two targets:

| Target | Library |
|---|---|
| `fidetype::fidetype_c` | Static. It also links the system libraries that Rust needs. |
| `fidetype::fidetype_c_shared` | Shared |

```cmake
find_package(fidetype CONFIG REQUIRED)
add_executable(app main.c)
target_link_libraries(app PRIVATE fidetype::fidetype_c)
```

Give CMake the install prefix: `-DCMAKE_PREFIX_PATH=/path/to/prefix`.
[`examples/cmake-consumer/CMakeLists.txt`](examples/cmake-consumer/CMakeLists.txt) is a full example.

You can also skip the install. Add this folder to your project with `add_subdirectory(path/to/sdk/c)`. The same two targets are then available.

Before version 1.0, `find_package(fidetype 0.1 CONFIG)` accepts only a 0.1.x release. A minor version can change the API.

The system must find the shared library at run time:

- Linux and macOS: CMake gives the program an rpath to the library folder in the build tree. For an installed program, set your own rpath (`INSTALL_RPATH`), or set `LD_LIBRARY_PATH` (Linux) or `DYLD_LIBRARY_PATH` (macOS).
- Windows: put `fidetype_c.dll` in the folder of the program, or in a folder on the `PATH`. The example copies it after the build.

Windows (MSVC): the Rust library uses the release DLL C runtime (`/MD`). Use `/MD` in your program too. This is the CMake default for a release build. A debug build with `/MDd` can give linker warning LNK4098.

### pkg-config

Shared library:

```sh
export PKG_CONFIG_PATH=/path/to/prefix/lib/pkgconfig
cc -std=c99 main.c $(pkg-config --cflags --libs fidetype) -o app
```

At run time, the system must find the shared library. On Linux, set `LD_LIBRARY_PATH=/path/to/prefix/lib` or add an rpath (`-Wl,-rpath,/path/to/prefix/lib`). On macOS, the `.pc` file adds an rpath to the library folder. If you move the program or the library, set `DYLD_LIBRARY_PATH`.

Static library: `pkg-config --static --libs fidetype` does not give a static link. It gives `-lfidetype_c`, and the linker then prefers the shared library. Give the path of the archive instead. The variable `static_libs` holds the archive path and the system libraries:

```sh
cc -std=c99 main.c $(pkg-config --cflags fidetype) $(pkg-config --variable=static_libs fidetype) -o app
```

`pkg-config --static --libs-only-l fidetype` gives `-lfidetype_c` and the system libraries (from `Libs.private`).

## Local vcpkg overlay or Conan 2 package

Both recipes use the CMake install described above. They package both imported
targets. Use a native x86-64 or ARM64 Release configuration with a matching
Rust target, C compiler and linker. Supported target families in the recipes
are glibc Linux, macOS and Windows MSVC with the release DLL runtime (`/MD`).
Use the static target to inherit the platform link dependencies, or the shared
target with the runtime library on the loader path.

From the repository root, run this command with Python 3.11 or newer. The
Windows example uses PowerShell. Choose a new directory outside the checkout.

```powershell
$overlay = Join-Path $env:TEMP ("fidetype-overlay-" + [guid]::NewGuid())
$port = Join-Path $overlay fidetype
.venv\Scripts\python.exe -I sdk/c/packaging/stage.py $port
```

The command prints the commit it used. It copies the committed C build inputs
and sibling Rust crate sources from that commit, plus the local recipes.
Both package versions come from `sdk/c/Cargo.toml`. Stage again in a fresh
directory to pick up a different commit.

Have Cargo, rustc (Rust 1.81 or newer), the target standard library, CMake and
its native build program available locally. Cargo needs the crate index entry
and source for the `libm` version in the C crate's lockfile. Both recipes run
Cargo offline with that lockfile. A missing native tool, target or cached crate
must be provisioned separately.

**vcpkg.** Use a bootstrapped vcpkg installation with its helper ports
`vcpkg-cmake` and `vcpkg-cmake-config`, pkg-config tooling and build tools
already available locally. From outside a manifest project, use a fresh
installation root. For example, with the native x64 Windows dynamic triplet:

```powershell
$installed = Join-Path $overlay installed
vcpkg install fidetype:x64-windows "--overlay-ports=$overlay" "--x-install-root=$installed" --no-downloads --binarysource=clear
```

Configure your consumer with the vcpkg CMake toolchain and the same
`VCPKG_INSTALLED_DIR` and `VCPKG_TARGET_TRIPLET`. For example, use
`-DCMAKE_TOOLCHAIN_FILE=<vcpkg>/scripts/buildsystems/vcpkg.cmake`,
`-DVCPKG_INSTALLED_DIR=<installed>` and `-DVCPKG_TARGET_TRIPLET=x64-windows`.

**Conan 2.** Use a local Conan home with a native build and host profile.
From a configured developer shell, replace `native` with that profile's name:

```powershell
conan create $port -pr:b native -pr:h native -s:h build_type=Release --no-remote
```

In the consumer's `conanfile.txt`, add `fidetype/<version>` to `[requires]`
using the staged version. Add `CMakeToolchain` to `[generators]`. Run
`conan install . -of build -pr:b native -pr:h native -s:h build_type=Release --no-remote`
and configure CMake with the generated toolchain and Release configuration.
Conan exposes the installed CMake config through its build directories.

For either manager, use `find_package(fidetype CONFIG REQUIRED)` and link
`fidetype::fidetype_c` or `fidetype::fidetype_c_shared` as shown above.
To check an install, configure the existing `examples/cmake-consumer` with
that toolchain, build `minimal_static` and `minimal_shared` in Release, and
run both executables. Each prints `OK` after checking its decisions.

## Use it from C

```c
#include "fidetype.h"

FtTrustCore *core = NULL;
if (ft_trust_core_new(bundle_json, &core) != FT_STATUS_OK) {
    fprintf(stderr, "%s\n", ft_last_error());
    return 1;
}

FtHypothesis hyps[1] = {{0}};
hyps[0].text = "hello world";
hyps[0].score = 0.0;

FtDecision d;
if (ft_trust_core_decide(core, hyps, 1, -1, &d) == FT_STATUS_OK) {
    if (d.action == FT_ACTION_COMMIT) printf("type: %s\n", d.text);
    ft_decision_free(&d);
}
ft_trust_core_free(core);
```

Pass `-1` as `n_frames` if you do not know the number of signal frames.

## Tests

```sh
cargo test
```

The tests call the C functions from Rust. They check:

- every golden trust-core vector of the Rust SDK gives the same decision through the C API,
- the decision tracker and the stream validator give the same results as the Rust SDK,
- NULL and bad arguments give an error status, not a crash,
- the bundle in the example is valid,
- the header is up to date (see below).

## Regenerate the header

[cbindgen](https://github.com/mozilla/cbindgen) makes `include/fidetype.h` from `src/lib.rs`.
Do not edit the header by hand. After a change to `src/lib.rs`, run:

```sh
cargo install cbindgen --version 0.27.0 --locked
cbindgen --config cbindgen.toml --output include/fidetype.h
```

The test `tests/header.rs` runs cbindgen and fails if the committed header is different.
If cbindgen is not installed, the test prints a note and passes.
Set the environment variable `FIDETYPE_REQUIRE_CBINDGEN=1` to make a missing cbindgen a failure. CI sets it.

## Licence

Apache-2.0, the same as the Rust SDK.
