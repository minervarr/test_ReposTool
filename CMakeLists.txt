# test-repos-tool: the original test of repos.py (probar_repos.py, 26 checks against a fake GitHub on localhost).
# The program lives in a SIBLING repository (src-repos-tool); the documentation (LEEME.tex, repos.json) in doc-repos-tool.
# No real network, no real token. REPOS_CREATE_PAUSE=0 removes the 20 s pause repos.py makes between creations.
#
#   cmake -S test-repos-tool -B build && ctest --test-dir build --output-on-failure
cmake_minimum_required(VERSION 3.22)
project(repostool_tests VERSION 1.0.0 LANGUAGES NONE)

set(RT_SRC_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../src-repos-tool" CACHE PATH
    "Path of the ReposTool program repository (src-repos-tool)")
set(RT_DOC_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../doc-repos-tool" CACHE PATH
    "Path of the ReposTool documentation repository (doc-repos-tool)")
get_filename_component(RT_SRC_DIR "${RT_SRC_DIR}" ABSOLUTE BASE_DIR "${CMAKE_BINARY_DIR}")
get_filename_component(RT_DOC_DIR "${RT_DOC_DIR}" ABSOLUTE BASE_DIR "${CMAKE_BINARY_DIR}")
if(NOT EXISTS "${RT_SRC_DIR}/repos.py")
  message(FATAL_ERROR
    "test-repos-tool: the program (src-repos-tool) was not found at '${RT_SRC_DIR}'.\n"
    "Clone/place src-repos-tool next to test-repos-tool, or pass -DRT_SRC_DIR=/path/to/src-repos-tool.")
endif()
if(NOT EXISTS "${RT_DOC_DIR}/LEEME.tex")
  message(STATUS "test-repos-tool: doc-repos-tool not found at '${RT_DOC_DIR}' (no test needs it).")
endif()

find_package(Python3 REQUIRED COMPONENTS Interpreter)
enable_testing()

# Same name as the original script; the 26 checks run inside this one test.
add_test(NAME probar_repos
         COMMAND ${Python3_EXECUTABLE} -I ${CMAKE_CURRENT_SOURCE_DIR}/probar_repos.py)
set_tests_properties(probar_repos PROPERTIES
  ENVIRONMENT "REPOS_CREATE_PAUSE=0;REPOS_SRC_DIR=${RT_SRC_DIR}"
  TIMEOUT 300)
