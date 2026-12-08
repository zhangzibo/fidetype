# A small program that uses the Fidetype C API from CMake.
#
# Installed package (find_package):
#   cmake -S . -B build -DCMAKE_PREFIX_PATH=/path/to/install/prefix
# Source folder (add_subdirectory), no install:
#   cmake -S . -B build -DFIDETYPE_SOURCE_DIR=/path/to/sdk/c
# Then:
#   cmake --build build
#
# It builds the static and shared C examples, the C++ example and its ownership test.

cmake_minimum_required(VERSION 3.16)
project(fidetype_cmake_consumer LANGUAGES C CXX)

set(FIDETYPE_SOURCE_DIR "" CACHE PATH "Path to sdk/c: use add_subdirectory() instead of find_package()")
if(FIDETYPE_SOURCE_DIR)
  add_subdirectory("${FIDETYPE_SOURCE_DIR}" fidetype)
  message(STATUS "Using fidetype from ${FIDETYPE_SOURCE_DIR}")
else()
  find_package(fidetype CONFIG REQUIRED)
  message(STATUS "Found fidetype ${fidetype_VERSION} in ${fidetype_DIR}")
endif()

add_executable(minimal_static ../minimal.c)
target_link_libraries(minimal_static PRIVATE fidetype::fidetype_c)

add_executable(minimal_shared ../minimal.c)
target_link_libraries(minimal_shared PRIVATE fidetype::fidetype_c_shared)

set_target_properties(minimal_static minimal_shared PROPERTIES C_STANDARD 99 C_STANDARD_REQUIRED ON)

add_executable(first_stream ../first_stream.c)
target_compile_features(first_stream PRIVATE c_std_99)
target_link_libraries(first_stream PRIVATE fidetype::fidetype_c_shared)
add_custom_target(run_first_stream
  COMMAND first_stream "${CMAKE_CURRENT_BINARY_DIR}/first-c.jsonl"
  DEPENDS first_stream VERBATIM)

add_executable(minimal_cpp ../minimal.cpp)
add_executable(wrapper_test ../../tests/wrapper.cpp)
foreach(target minimal_cpp wrapper_test)
  target_compile_features(${target} PRIVATE cxx_std_11)
  target_link_libraries(${target} PRIVATE fidetype::fidetype_c)
endforeach()

# Windows has no rpath: put the DLL next to the program.
if(WIN32)
  foreach(target minimal_shared first_stream)
    add_custom_command(TARGET ${target} POST_BUILD
      COMMAND "${CMAKE_COMMAND}" -E copy_if_different
              "$<TARGET_FILE:fidetype::fidetype_c_shared>" "$<TARGET_FILE_DIR:${target}>"
      VERBATIM)
  endforeach()
endif()
