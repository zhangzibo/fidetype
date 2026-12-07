#!/usr/bin/env bash
# Check the CMake package and the pkg-config file of the C API. CI runs it on Linux, macOS and Windows (Git Bash).
#
#   bash scripts/cmake-check.sh [Debug|Release]
#
# Steps: configure, build and install into a temporary prefix; move the prefix (relocation); build
# examples/minimal.c with find_package (static + shared) against the moved prefix; build it again with
# add_subdirectory; on Linux and macOS also with pkg-config (shared + static). It runs every program.
# Work folders go to $RUNNER_TEMP (or the system temp folder). Cargo output goes to target/cmake-cargo.
set -euo pipefail

config="${1:-Release}"
here="$(cd "$(dirname "$0")/.." && pwd)"
work="${RUNNER_TEMP:-${TMPDIR:-/tmp}}/fidetype-cmake-check"

case "$(uname -s)" in
  MINGW* | MSYS* | CYGWIN*) os=windows ;;
  Darwin) os=macos ;;
  *) os=linux ;;
esac

# Native path for CMake and cargo (Git Bash paths like /d/a/... mean nothing to them on Windows).
native() { if [ "$os" = windows ]; then cygpath -m "$1"; else printf '%s\n' "$1"; fi; }
# A program from a single-config build (build/name) or a multi-config build (build/<config>/name).
program() {
  local p="$1/$2"
  [ "$os" = windows ] && p="$p.exe"
  if [ -f "$p" ]; then printf '%s\n' "$p"; else printf '%s\n' "$1/$config/$(basename "$p")"; fi
}
step() { printf '\n=== %s\n' "$*"; }

rm -rf "$work"
mkdir -p "$work"
src="$(native "$here")"
cargo_dir="$(native "$here/target/cmake-cargo")"

step "configure, build, install ($config)"
cmake -S "$src" -B "$(native "$work/build")" -DCMAKE_BUILD_TYPE="$config" \
  -DCMAKE_INSTALL_PREFIX="$(native "$work/prefix")" -DFIDETYPE_CARGO_TARGET_DIR="$cargo_dir"
cmake --build "$(native "$work/build")" --config "$config"
cmake --install "$(native "$work/build")" --config "$config"

step "move the prefix (the install must be relocatable)"
mv "$work/prefix" "$work/moved"
prefix="$work/moved"
(cd "$prefix" && find . -type f | sort)

step "find_package against the moved prefix"
cmake -S "$src/examples/cmake-consumer" -B "$(native "$work/consumer")" -DCMAKE_BUILD_TYPE="$config" \
  -DCMAKE_PREFIX_PATH="$(native "$prefix")"
cmake --build "$(native "$work/consumer")" --config "$config"
"$(program "$work/consumer" minimal_static)"
"$(program "$work/consumer" minimal_shared)"
"$(program "$work/consumer" minimal_cpp)"
"$(program "$work/consumer" wrapper_test)"

step "add_subdirectory"
cmake -S "$src/examples/cmake-consumer" -B "$(native "$work/subdir")" -DCMAKE_BUILD_TYPE="$config" \
  -DFIDETYPE_SOURCE_DIR="$src" -DFIDETYPE_CARGO_TARGET_DIR="$cargo_dir"
cmake --build "$(native "$work/subdir")" --config "$config"
"$(program "$work/subdir" minimal_static)"
"$(program "$work/subdir" minimal_shared)"
"$(program "$work/subdir" minimal_cpp)"
"$(program "$work/subdir" wrapper_test)"

if [ "$os" = windows ]; then
  echo "pkg-config: not checked on Windows"
  exit 0
fi
if ! command -v pkg-config > /dev/null; then
  echo "pkg-config: not installed, not checked"
  exit 0
fi

step "pkg-config"
libdir="lib"
[ -d "$prefix/lib/pkgconfig" ] || libdir="lib64"
export PKG_CONFIG_PATH="$prefix/$libdir/pkgconfig"
pkg-config --modversion fidetype
echo "cflags:      $(pkg-config --cflags fidetype)"
echo "libs:        $(pkg-config --libs fidetype)"
echo "static libs: $(pkg-config --static --libs-only-l fidetype)"
echo "static_libs: $(pkg-config --variable=static_libs fidetype)"
warn="-Wall -Wextra -Werror -pedantic"

# Shared library. Linux: the loader needs LD_LIBRARY_PATH. macOS: the .pc file adds an rpath.
# shellcheck disable=SC2046,SC2086
cc -std=c99 $warn "$here/examples/minimal.c" $(pkg-config --cflags --libs fidetype) -o "$work/pc-shared"
if [ "$os" = linux ]; then
  LD_LIBRARY_PATH="$(pkg-config --variable=libdir fidetype)" "$work/pc-shared"
else
  "$work/pc-shared"
fi

# Static library: the archive path and the system libraries, from the static_libs variable.
# shellcheck disable=SC2046,SC2086
cc -std=c99 $warn "$here/examples/minimal.c" $(pkg-config --cflags fidetype) \
  $(pkg-config --variable=static_libs fidetype) -o "$work/pc-static"
"$work/pc-static"
if [ "$os" = linux ]; then
  ! ldd "$work/pc-static" | grep -q libfidetype_c || { echo "pc-static links the shared library"; exit 1; }
else
  ! otool -L "$work/pc-static" | grep -q libfidetype_c || { echo "pc-static links the shared library"; exit 1; }
fi
echo "OK"
