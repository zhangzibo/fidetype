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
| Check a NeuralTextStream event by event | `ft_validator_new`, `ft_validator_push`, `ft_validator_last_row`, `ft_validator_free` |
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

C++ programs use the same header. It has `extern "C"` guards.

A static library needs the system libraries that Rust uses. To list them for your platform, run:

```sh
cargo rustc --release --lib --crate-type staticlib -- --print native-static-libs
```

## Use with CMake / pkg-config

You need CMake 3.16 or newer, a C compiler and Rust. CMake calls cargo to build the library.

### Install

Run these commands in this folder:

```sh
cmake -S . -B build -DCMAKE_INSTALL_PREFIX=/path/to/prefix
cmake --build build
cmake --install build
```

The install puts these files in the prefix:

| File | Use |
|---|---|
| `include/fidetype.h` | The header |
| `lib/libfidetype_c.a`, `lib/libfidetype_c.so` (or `.dylib`, `.dll`) | The static and the shared library |
| `lib/cmake/fidetype/fidetypeConfig.cmake` | The CMake package |
| `lib/pkgconfig/fidetype.pc` | The pkg-config file |

The default is a release build. To make a debug build, add `-DCMAKE_BUILD_TYPE=Debug` (or `-DFIDETYPE_CARGO_PROFILE=debug`).
Other options: `FIDETYPE_RUST_TARGET` (a Rust target triple for a cross build) and `FIDETYPE_CARGO` (the path to cargo).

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

### pkg-config

```sh
export PKG_CONFIG_PATH=/path/to/prefix/lib/pkgconfig
cc -std=c99 main.c $(pkg-config --cflags --libs fidetype) -o app
```

This links the shared library. At run time, the system must find it. For example, on Linux set `LD_LIBRARY_PATH=/path/to/prefix/lib`.
`pkg-config --static --libs fidetype` also gives the system libraries for a static link.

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
