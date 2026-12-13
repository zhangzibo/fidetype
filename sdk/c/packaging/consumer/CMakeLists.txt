cmake_minimum_required(VERSION 3.16)
project(fidetype_package_consumer LANGUAGES C)

if(VCPKG_INSTALLED_DIR AND VCPKG_TARGET_TRIPLET)
  set(_triplet_prefix "${VCPKG_INSTALLED_DIR}/${VCPKG_TARGET_TRIPLET}")
endif()
if(NOT IS_ABSOLUTE "${FIDETYPE_EXPECTED_PREFIX}" OR NOT IS_DIRECTORY "${FIDETYPE_EXPECTED_PREFIX}")
  message(FATAL_ERROR "Expected package prefix must be an existing absolute directory")
endif()
include("${CMAKE_CURRENT_LIST_DIR}/package-path.cmake")
find_package(fidetype 0.1.0 EXACT CONFIG REQUIRED)
require_package_file("${FIDETYPE_EXPECTED_PREFIX}" "${fidetype_CONFIG}")
if(_triplet_prefix)
  require_package_file("${_triplet_prefix}" "${fidetype_CONFIG}")
endif()
# Both local recipes ship the SDK's own config with generic imported locations.
get_target_property(_library fidetype::fidetype_c_shared IMPORTED_LOCATION)
set(_artifacts "${_library}")
if(WIN32)
  get_target_property(_implib fidetype::fidetype_c_shared IMPORTED_IMPLIB)
  list(APPEND _artifacts "${_implib}")
endif()
foreach(_file IN LISTS _artifacts)
  require_package_file("${FIDETYPE_EXPECTED_PREFIX}" "${_file}")
  if(_triplet_prefix)
    require_package_file("${_triplet_prefix}" "${_file}")
  endif()
endforeach()
message(STATUS "Using fidetype ${fidetype_VERSION} from ${fidetype_DIR}")

add_executable(package_consumer consumer.c)
target_compile_features(package_consumer PRIVATE c_std_99)
target_link_libraries(package_consumer PRIVATE fidetype::fidetype_c_shared ${CMAKE_DL_LIBS})
if(WIN32)
  add_custom_command(TARGET package_consumer POST_BUILD
    COMMAND "${CMAKE_COMMAND}" -E copy_if_different
            "$<TARGET_FILE:fidetype::fidetype_c_shared>" "$<TARGET_FILE_DIR:package_consumer>"
    VERBATIM)
endif()

enable_testing()
add_test(NAME installed_c_abi COMMAND "${CMAKE_COMMAND}"
  "-DPROGRAM=$<TARGET_FILE:package_consumer>" "-DVERSION=${fidetype_VERSION}"
  "-DPREFIX=${FIDETYPE_EXPECTED_PREFIX}" "-DTRIPLET_PREFIX=${_triplet_prefix}"
  "-DLIBRARY=$<TARGET_FILE:fidetype::fidetype_c_shared>"
  -P "${CMAKE_CURRENT_SOURCE_DIR}/check-loaded.cmake")
