# test_ReposTool: the original test of repos.py (probar_repos.py, 26 checks against a fake GitHub on localhost).
# The program lives in a SIBLING repository (src_ReposTool); the documentation (LEEME.tex, repos.json) in doc_ReposTool.
# No real network, no real token. REPOS_CREATE_PAUSE=0 removes the 20 s pause repos.py makes between creations.
#
#   cmake -S test_ReposTool -B build && ctest --test-dir build --output-on-failure
cmake_minimum_required(VERSION 3.22)
project(repostool_tests VERSION 1.0.0 LANGUAGES NONE)

set(RT_SRC_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../src_ReposTool" CACHE PATH
    "Path of the ReposTool program repository (src_ReposTool)")
set(RT_DOC_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../doc_ReposTool" CACHE PATH
    "Path of the ReposTool documentation repository (doc_ReposTool)")
get_filename_component(RT_SRC_DIR "${RT_SRC_DIR}" ABSOLUTE BASE_DIR "${CMAKE_BINARY_DIR}")
get_filename_component(RT_DOC_DIR "${RT_DOC_DIR}" ABSOLUTE BASE_DIR "${CMAKE_BINARY_DIR}")
if(NOT EXISTS "${RT_SRC_DIR}/repos.py")
  message(FATAL_ERROR
    "test_ReposTool: the program (src_ReposTool) was not found at '${RT_SRC_DIR}'.\n"
    "Clone/place src_ReposTool next to test_ReposTool, or pass -DRT_SRC_DIR=/path/to/src_ReposTool.")
endif()
if(NOT EXISTS "${RT_DOC_DIR}/LEEME.tex")
  message(STATUS "test_ReposTool: doc_ReposTool not found at '${RT_DOC_DIR}' (no test needs it).")
endif()

find_package(Python3 REQUIRED COMPONENTS Interpreter)
enable_testing()

# Same name as the original script; the 26 checks run inside this one test.
add_test(NAME probar_repos
         COMMAND ${Python3_EXECUTABLE} -I ${CMAKE_CURRENT_SOURCE_DIR}/probar_repos.py)
set_tests_properties(probar_repos PROPERTIES
  ENVIRONMENT "REPOS_CREATE_PAUSE=0;REPOS_SRC_DIR=${RT_SRC_DIR}"
  TIMEOUT 300)
