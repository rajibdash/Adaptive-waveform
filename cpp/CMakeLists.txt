# Author: Rajib Dash
cmake_minimum_required(VERSION 3.20)
project(adaptive_waveform LANGUAGES CXX)

# The library has only headers so far, so there is nothing to compile for it
add_library(adaptive_waveform INTERFACE)
target_include_directories(adaptive_waveform INTERFACE include)
target_compile_features(adaptive_waveform INTERFACE cxx_std_17)

# Turn the tests off with -DBUILD_TESTING=OFF
include(CTest)
if(BUILD_TESTING)
  add_executable(test_numerology tests/test_numerology.cpp)
  target_link_libraries(test_numerology PRIVATE adaptive_waveform)
  target_compile_options(test_numerology PRIVATE -Wall -Wextra -Wpedantic)
  # The Python tests read the same reference file, so both languages must agree
  add_test(NAME numerology COMMAND test_numerology
           ${CMAKE_CURRENT_SOURCE_DIR}/../tests/reference/numerology.csv)
endif()
