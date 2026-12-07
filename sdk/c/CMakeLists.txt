# CMake package for the Fidetype C API.
#
# This file calls cargo to build the Rust crate. It downloads nothing beyond what cargo needs for Cargo.lock.
# It defines two imported targets:
#   fidetype::fidetype_c         the static library (+ the system libraries that Rust std needs)
#   fidetype::fidetype_c_shared  the shared library
# Use it with add_subdirectory(), or install it and use find_package(fidetype CONFIG).
# Install also writes fidetype.pc for pkg-config.

cmake_minimum_required(VERSION 3.16)

# The version comes from Cargo.toml (the first "version = ..." line is the [package] version).
file(STRINGS "${CMAKE_CURRENT_SOURCE_DIR}/Cargo.toml" _fidetype_version_line
     REGEX "^version *= *\"[^\"]+\"" LIMIT_COUNT 1)
string(REGEX REPLACE "^version *= *\"([0-9]+\\.[0-9]+\\.[0-9]+).*\"$" "\\1" FIDETYPE_VERSION "${_fidetype_version_line}")
if(NOT FIDETYPE_VERSION MATCHES "^[0-9]+\\.[0-9]+\\.[0-9]+$")
  message(FATAL_ERROR "fidetype: cannot read the version from Cargo.toml")
endif()

project(fidetype VERSION ${FIDETYPE_VERSION} LANGUAGES C
        DESCRIPTION "C API for the Fidetype SDK"
        HOMEPAGE_URL "https://github.com/zhangzibo/fidetype")

include(GNUInstallDirs)
include(CMakePackageConfigHelpers)

# --- Options ---------------------------------------------------------------------------------------------------
if(CMAKE_VERSION VERSION_LESS 3.21)
  if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
    set(_fidetype_top_level ON)
  else()
    set(_fidetype_top_level OFF)
  endif()
else()
  set(_fidetype_top_level ${PROJECT_IS_TOP_LEVEL})
endif()
option(FIDETYPE_INSTALL "Add the install rules (default: ON only for a top-level build)" ${_fidetype_top_level})

find_program(FIDETYPE_CARGO cargo HINTS "$ENV{CARGO_HOME}/bin" "$ENV{HOME}/.cargo/bin" "$ENV{USERPROFILE}/.cargo/bin")
if(NOT FIDETYPE_CARGO)
  message(FATAL_ERROR "fidetype: cargo not found. Install Rust (https://rustup.rs) or set FIDETYPE_CARGO.")
endif()
get_filename_component(_fidetype_cargo_bin "${FIDETYPE_CARGO}" DIRECTORY)
find_program(FIDETYPE_RUSTC rustc HINTS "${_fidetype_cargo_bin}")
if(NOT FIDETYPE_RUSTC)
  message(FATAL_ERROR "fidetype: rustc not found. Install Rust (https://rustup.rs) or set FIDETYPE_RUSTC.")
endif()

# Cargo profile. The default is set at the first configure and then stays in the cache:
# to change it later, set FIDETYPE_CARGO_PROFILE. Multi-config generators (Visual Studio, Xcode) have no
# CMAKE_BUILD_TYPE, so they use release for every configuration.
if(CMAKE_BUILD_TYPE STREQUAL "Debug")
  set(_fidetype_default_profile "debug")
else()
  set(_fidetype_default_profile "release")
endif()
set(FIDETYPE_CARGO_PROFILE "${_fidetype_default_profile}" CACHE STRING "Cargo profile: release or debug")
set_property(CACHE FIDETYPE_CARGO_PROFILE PROPERTY STRINGS release debug)
set(FIDETYPE_RUST_TARGET "" CACHE STRING "Optional Rust target triple (cargo --target), for cross builds")
set(FIDETYPE_CARGO_TARGET_DIR "${CMAKE_CURRENT_BINARY_DIR}/cargo" CACHE PATH "Cargo target directory")
option(FIDETYPE_CARGO_LOCKED "Pass --locked to cargo (use the versions in Cargo.lock)" ON)

# --- Rust target -----------------------------------------------------------------------------------------------
# The file names and the system libraries depend on the Rust target, not on the C compiler.
execute_process(COMMAND "${FIDETYPE_RUSTC}" -vV OUTPUT_VARIABLE _fidetype_rustc_vv RESULT_VARIABLE _fidetype_rustc_rc)
if(NOT _fidetype_rustc_rc EQUAL 0 OR NOT _fidetype_rustc_vv MATCHES "host: ([^\r\n]+)")
  message(FATAL_ERROR "fidetype: '${FIDETYPE_RUSTC} -vV' failed")
endif()
set(_fidetype_rust_host "${CMAKE_MATCH_1}")

if(MSVC OR CMAKE_C_SIMULATE_ID STREQUAL "MSVC")
  set(_fidetype_msvc_cc ON)
else()
  set(_fidetype_msvc_cc OFF)
endif()

set(_fidetype_cargo_target "${FIDETYPE_RUST_TARGET}")
if(NOT _fidetype_cargo_target AND WIN32 AND NOT _fidetype_msvc_cc AND _fidetype_rust_host MATCHES "-windows-msvc$")
  # A MinGW compiler cannot link the MSVC build of Rust std: build for the GNU target of the same CPU.
  string(REGEX REPLACE "-.*$" "" _fidetype_arch "${_fidetype_rust_host}")
  set(_fidetype_cargo_target "${_fidetype_arch}-pc-windows-gnu")
  message(STATUS "fidetype: MinGW compiler, so the Rust target is ${_fidetype_cargo_target} "
                 "(install it with: rustup target add ${_fidetype_cargo_target}; or set FIDETYPE_RUST_TARGET)")
endif()
if(_fidetype_cargo_target)
  set(_fidetype_rust_target "${_fidetype_cargo_target}")
else()
  set(_fidetype_rust_target "${_fidetype_rust_host}")
endif()
if(_fidetype_msvc_cc AND NOT _fidetype_rust_target MATCHES "-windows-msvc$")
  message(FATAL_ERROR "fidetype: an MSVC-compatible compiler needs a *-windows-msvc Rust target, "
                      "not ${_fidetype_rust_target}. Set FIDETYPE_RUST_TARGET.")
endif()
message(STATUS "fidetype: Rust target ${_fidetype_rust_target}, cargo profile ${FIDETYPE_CARGO_PROFILE}")

set(_fidetype_cargo_args build --lib --manifest-path "${CMAKE_CURRENT_SOURCE_DIR}/Cargo.toml"
    --target-dir "${FIDETYPE_CARGO_TARGET_DIR}")
if(FIDETYPE_CARGO_PROFILE STREQUAL "release")
  list(APPEND _fidetype_cargo_args --release)
elseif(NOT FIDETYPE_CARGO_PROFILE STREQUAL "debug")
  message(FATAL_ERROR "fidetype: FIDETYPE_CARGO_PROFILE must be release or debug")
endif()
if(FIDETYPE_CARGO_LOCKED)
  list(APPEND _fidetype_cargo_args --locked)
endif()
set(_fidetype_out "${FIDETYPE_CARGO_TARGET_DIR}")
if(_fidetype_cargo_target)
  list(APPEND _fidetype_cargo_args --target "${_fidetype_cargo_target}")
  string(APPEND _fidetype_out "/${_fidetype_cargo_target}")
endif()
string(APPEND _fidetype_out "/${FIDETYPE_CARGO_PROFILE}")

# --- File names and system libraries per Rust target -----------------------------------------------------------
# The system libraries are the ones that Rust std needs in a static library. To list them for your toolchain:
#   cargo rustc --release --lib --crate-type staticlib -- --print native-static-libs
# CI output (Rust stable, late 2026). Linux: -lgcc_s -lutil -lrt -lpthread -lm -ldl -lc (the C compiler adds
# gcc_s and c; util and rt are part of glibc 2.34+). Windows MSVC: kernel32 ntdll userenv ws2_32 dbghelp
# synchronization /defaultlib:msvcrt (the /MD C runtime).
# FIDETYPE_SYSTEM_LIBS is for the build tree, FIDETYPE_SYSTEM_LIBS_CONFIG for the installed CMake package
# (evaluated by the consumer) and FIDETYPE_PC_LIBS_PRIVATE for pkg-config.
set(_fidetype_implib "")
set(FIDETYPE_PC_LIBS_EXTRA "")
if(_fidetype_rust_target MATCHES "-windows-msvc$")
  set(_fidetype_static "fidetype_c.lib")
  set(_fidetype_shared "fidetype_c.dll")
  set(_fidetype_implib "fidetype_c.dll.lib")
  set(FIDETYPE_SYSTEM_LIBS kernel32 ntdll userenv ws2_32 dbghelp synchronization)
elseif(_fidetype_rust_target MATCHES "-windows-gnu")
  set(_fidetype_static "libfidetype_c.a")
  set(_fidetype_shared "fidetype_c.dll")
  set(_fidetype_implib "libfidetype_c.dll.a")
  set(FIDETYPE_SYSTEM_LIBS kernel32 ntdll userenv ws2_32 dbghelp synchronization)
elseif(_fidetype_rust_target MATCHES "-apple-")
  set(_fidetype_static "libfidetype_c.a")
  set(_fidetype_shared "libfidetype_c.dylib")
  set(FIDETYPE_SYSTEM_LIBS "")  # libSystem holds pthread, dl, m and c; the linker adds it
  # The dylib has the install name @rpath/libfidetype_c.dylib: the program needs an rpath.
  set(FIDETYPE_PC_LIBS_EXTRA " -Wl,-rpath,\${libdir}")
else()
  set(_fidetype_static "libfidetype_c.a")
  set(_fidetype_shared "libfidetype_c.so")
  set(FIDETYPE_SYSTEM_LIBS pthread dl m)
endif()

set(FIDETYPE_SYSTEM_LIBS_CONFIG "${FIDETYPE_SYSTEM_LIBS}")
set(FIDETYPE_NEEDS_THREADS OFF)
set(_fidetype_build_libs "${FIDETYPE_SYSTEM_LIBS}")
if(FIDETYPE_SYSTEM_LIBS STREQUAL "pthread;dl;m")
  # Use the portable CMake names on Unix.
  set(FIDETYPE_NEEDS_THREADS ON)
  set(THREADS_PREFER_PTHREAD_FLAG ON)
  find_package(Threads REQUIRED)
  set(_fidetype_build_libs Threads::Threads ${CMAKE_DL_LIBS} m)
  set(FIDETYPE_SYSTEM_LIBS_CONFIG "Threads::Threads;\${CMAKE_DL_LIBS};m")
endif()

set(_fidetype_byproducts "${_fidetype_out}/${_fidetype_static}" "${_fidetype_out}/${_fidetype_shared}")
if(_fidetype_implib)
  list(APPEND _fidetype_byproducts "${_fidetype_out}/${_fidetype_implib}")
endif()

# --- Build: cargo runs on every build; it does nothing if no source changed --------------------------------
# The custom command has one symbolic (never existing) output, so it runs on every build. The cargo files are
# outputs of this one command and target, so the install rules can depend on them.
set(_fidetype_always "${CMAKE_CURRENT_BINARY_DIR}/fidetype_c_cargo.always")
set_source_files_properties("${_fidetype_always}" PROPERTIES SYMBOLIC TRUE)
add_custom_command(
  OUTPUT ${_fidetype_byproducts} "${_fidetype_always}"
  COMMAND "${FIDETYPE_CARGO}" ${_fidetype_cargo_args}
  WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}"
  COMMENT "cargo build (fidetype-c, ${_fidetype_rust_target}, ${FIDETYPE_CARGO_PROFILE})"
  USES_TERMINAL
  VERBATIM)
add_custom_target(fidetype_c_cargo ALL DEPENDS ${_fidetype_byproducts} "${_fidetype_always}")

# --- Imported targets for add_subdirectory() users ----------------------------------------------------------
add_library(fidetype::fidetype_c STATIC IMPORTED GLOBAL)
set_target_properties(fidetype::fidetype_c PROPERTIES
  IMPORTED_LOCATION "${_fidetype_out}/${_fidetype_static}"
  IMPORTED_LINK_INTERFACE_LANGUAGES "C"
  INTERFACE_INCLUDE_DIRECTORIES "${CMAKE_CURRENT_SOURCE_DIR}/include"
  INTERFACE_LINK_LIBRARIES "${_fidetype_build_libs}")
add_dependencies(fidetype::fidetype_c fidetype_c_cargo)

add_library(fidetype::fidetype_c_shared SHARED IMPORTED GLOBAL)
set_target_properties(fidetype::fidetype_c_shared PROPERTIES
  IMPORTED_LOCATION "${_fidetype_out}/${_fidetype_shared}"
  INTERFACE_INCLUDE_DIRECTORIES "${CMAKE_CURRENT_SOURCE_DIR}/include")
if(_fidetype_implib)
  set_property(TARGET fidetype::fidetype_c_shared PROPERTY IMPORTED_IMPLIB "${_fidetype_out}/${_fidetype_implib}")
elseif(NOT _fidetype_rust_target MATCHES "-apple-")
  set_property(TARGET fidetype::fidetype_c_shared PROPERTY IMPORTED_SONAME "${_fidetype_shared}")
endif()
add_dependencies(fidetype::fidetype_c_shared fidetype_c_cargo)

if(NOT FIDETYPE_INSTALL)
  return()
endif()

# --- Install --------------------------------------------------------------------------------------------------
install(FILES include/fidetype.h include/fidetype.hpp DESTINATION "${CMAKE_INSTALL_INCLUDEDIR}")
install(FILES "${_fidetype_out}/${_fidetype_static}" DESTINATION "${CMAKE_INSTALL_LIBDIR}")
if(_fidetype_implib)
  install(PROGRAMS "${_fidetype_out}/${_fidetype_shared}" DESTINATION "${CMAKE_INSTALL_BINDIR}")
  install(FILES "${_fidetype_out}/${_fidetype_implib}" DESTINATION "${CMAKE_INSTALL_LIBDIR}")
else()
  install(PROGRAMS "${_fidetype_out}/${_fidetype_shared}" DESTINATION "${CMAKE_INSTALL_LIBDIR}")
endif()

# CMake package: <prefix>/<libdir>/cmake/fidetype/fidetypeConfig.cmake (+ ConfigVersion). It is relocatable.
set(FIDETYPE_STATIC_NAME "${_fidetype_static}")
set(FIDETYPE_SHARED_NAME "${_fidetype_shared}")
set(FIDETYPE_IMPLIB_NAME "${_fidetype_implib}")
set(_fidetype_cmake_dir "${CMAKE_INSTALL_LIBDIR}/cmake/fidetype")
configure_package_config_file(cmake/fidetypeConfig.cmake.in
  "${CMAKE_CURRENT_BINARY_DIR}/fidetypeConfig.cmake"
  INSTALL_DESTINATION "${_fidetype_cmake_dir}"
  PATH_VARS CMAKE_INSTALL_INCLUDEDIR CMAKE_INSTALL_LIBDIR CMAKE_INSTALL_BINDIR)
# Before 1.0, a minor version can break the API: accept only the same major.minor.
write_basic_package_version_file("${CMAKE_CURRENT_BINARY_DIR}/fidetypeConfigVersion.cmake"
  VERSION "${PROJECT_VERSION}" COMPATIBILITY SameMinorVersion)
install(FILES "${CMAKE_CURRENT_BINARY_DIR}/fidetypeConfig.cmake" "${CMAKE_CURRENT_BINARY_DIR}/fidetypeConfigVersion.cmake"
  DESTINATION "${_fidetype_cmake_dir}")

# pkg-config: <prefix>/<libdir>/pkgconfig/fidetype.pc. The prefix is relative to the .pc file (${pcfiledir}),
# so the install can move. An absolute CMAKE_INSTALL_LIBDIR gives an absolute prefix.
set(_fidetype_pc_dir "${CMAKE_INSTALL_LIBDIR}/pkgconfig")
if(IS_ABSOLUTE "${CMAKE_INSTALL_LIBDIR}" OR IS_ABSOLUTE "${CMAKE_INSTALL_INCLUDEDIR}")
  set(FIDETYPE_PC_PREFIX "${CMAKE_INSTALL_PREFIX}")
else()
  file(RELATIVE_PATH _fidetype_pc_up "/fidetype-root/${_fidetype_pc_dir}" "/fidetype-root")
  string(REGEX REPLACE "/+$" "" _fidetype_pc_up "${_fidetype_pc_up}")
  set(FIDETYPE_PC_PREFIX "\${pcfiledir}/${_fidetype_pc_up}")
endif()
if(IS_ABSOLUTE "${CMAKE_INSTALL_LIBDIR}")
  set(FIDETYPE_PC_LIBDIR "${CMAKE_INSTALL_LIBDIR}")
else()
  set(FIDETYPE_PC_LIBDIR "\${prefix}/${CMAKE_INSTALL_LIBDIR}")
endif()
if(IS_ABSOLUTE "${CMAKE_INSTALL_INCLUDEDIR}")
  set(FIDETYPE_PC_INCLUDEDIR "${CMAKE_INSTALL_INCLUDEDIR}")
else()
  set(FIDETYPE_PC_INCLUDEDIR "\${prefix}/${CMAKE_INSTALL_INCLUDEDIR}")
endif()
set(FIDETYPE_PC_LIBS_PRIVATE "")
foreach(_lib IN LISTS FIDETYPE_SYSTEM_LIBS)
  string(APPEND FIDETYPE_PC_LIBS_PRIVATE " -l${_lib}")
endforeach()
string(STRIP "${FIDETYPE_PC_LIBS_PRIVATE}" FIDETYPE_PC_LIBS_PRIVATE)
configure_file(fidetype.pc.in "${CMAKE_CURRENT_BINARY_DIR}/fidetype.pc" @ONLY)
install(FILES "${CMAKE_CURRENT_BINARY_DIR}/fidetype.pc" DESTINATION "${_fidetype_pc_dir}")
