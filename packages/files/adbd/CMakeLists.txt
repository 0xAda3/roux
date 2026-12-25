cmake_minimum_required(VERSION 3.16)
project(adbd C CXX)

set(ANDROID_VERSION @VERSION@)
set(ANDROID_VENDOR MustardOS)

file(MAKE_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/vendor/build")
configure_file(version.h.in "${CMAKE_CURRENT_BINARY_DIR}/vendor/build/version.h" @ONLY)
configure_file(platform_tools_version.h.in "${CMAKE_CURRENT_BINARY_DIR}/vendor/platform_tools_version.h" @ONLY)

add_subdirectory(vendor)
