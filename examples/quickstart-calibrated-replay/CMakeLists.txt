cmake_minimum_required(VERSION 3.16)
project(calibrated_replay LANGUAGES C)
add_subdirectory("../../sdk/c" fidetype)
add_executable(replay_c replay.c)
target_compile_features(replay_c PRIVATE c_std_99)
target_link_libraries(replay_c PRIVATE fidetype::fidetype_c_shared)
if(WIN32)
  add_custom_command(TARGET replay_c POST_BUILD COMMAND "${CMAKE_COMMAND}" -E copy_if_different
    "$<TARGET_FILE:fidetype::fidetype_c_shared>" "$<TARGET_FILE_DIR:replay_c>" VERBATIM)
endif()
set(REPLAY_INPUT "${CMAKE_CURRENT_SOURCE_DIR}/../../../speller-output/native.txt"
    CACHE FILEPATH "Native input written by replay.py")
add_custom_target(run_replay COMMAND replay_c "${REPLAY_INPUT}" DEPENDS replay_c VERBATIM)
