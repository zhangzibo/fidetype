# A small program that uses an installed Fidetype C API through find_package().
#
#   cmake -S . -B build -DCMAKE_PREFIX_PATH=/path/to/install/prefix
#   cmake --build build
#
# It builds examples/minimal.c twice: once with the static library and once with the shared library.

cmake_minimum_required(VERSION 3.16)
project(fidetype_cmake_consumer LANGUAGES C)

find_package(fidetype CONFIG REQUIRED)
message(STATUS "Found fidetype ${fidetype_VERSION}")

add_executable(minimal_static ../minimal.c)
target_link_libraries(minimal_static PRIVATE fidetype::fidetype_c)

add_executable(minimal_shared ../minimal.c)
target_link_libraries(minimal_shared PRIVATE fidetype::fidetype_c_shared)

set_target_properties(minimal_static minimal_shared PROPERTIES C_STANDARD 99 C_STANDARD_REQUIRED ON)

# Windows has no rpath: put the DLL next to the program.
if(WIN32)
  add_custom_command(TARGET minimal_shared POST_BUILD
    COMMAND "${CMAKE_COMMAND}" -E copy_if_different
            "$<TARGET_FILE:fidetype::fidetype_c_shared>" "$<TARGET_FILE_DIR:minimal_shared>"
    VERBATIM)
endif()
