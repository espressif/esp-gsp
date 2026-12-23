# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
#
# SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT
cmake_minimum_required(VERSION 3.20)
project(benchmark_backend LANGUAGES C)
# The example can live inside the component or be copied into an IDF project.
# The runner passes this cache variable; direct CMake also accepts the env var.
if(NOT ESP_GSP_COMPONENT_DIR AND DEFINED ENV{ESP_GSP_COMPONENT_DIR})
    set(ESP_GSP_COMPONENT_DIR "$ENV{ESP_GSP_COMPONENT_DIR}")
endif()
if(NOT ESP_GSP_COMPONENT_DIR)
    foreach(candidate IN ITEMS
            "../managed_components/espressif__esp-gsp"
            "../components/espressif__esp-gsp"
            "../../../..")
        get_filename_component(candidate "${candidate}" ABSOLUTE)
        if(EXISTS "${candidate}/tools/sim_bridge/CMakeLists.txt")
            set(ESP_GSP_COMPONENT_DIR "${candidate}")
            break()
        endif()
    endforeach()
endif()
if(NOT EXISTS "${ESP_GSP_COMPONENT_DIR}/tools/sim_bridge/CMakeLists.txt")
    message(FATAL_ERROR "Install espressif/esp-gsp first, or set ESP_GSP_COMPONENT_DIR to its component directory")
endif()
set(ESP_GSP_EXAMPLE_ASSETS_SUBTREE "performance/benchmark")
set(ESP_GSP_EXAMPLE_ASSETS_SENTINEL "scenes/bench_industrial.png")
set(ESP_GSP_EXAMPLE_ASSETS_DESTINATION "${CMAKE_CURRENT_LIST_DIR}/..")
set(ESP_GSP_EXAMPLE_ASSETS_FONTS "DejaVuSans.ttf")
add_subdirectory("${ESP_GSP_COMPONENT_DIR}/tools/sim_bridge" sim_bridge)
find_package(Python3 REQUIRED COMPONENTS Interpreter)
include(../scenes/benchmark.cmake)
bench_prepare_scene("${Python3_EXECUTABLE}" ../scenes/bench_800.json primary_scene)
add_compile_definitions(BENCH_PC_BRIDGE=1)
gsp_add_backend(benchmark_backend
    SOURCES ../main/bench_apps.c platform_pc.c
    INCLUDE_DIRECTORIES ../main
    SCENES "${primary_scene}" ../scenes/bench_alt_800.json)
if(UNIX)
    target_link_libraries(benchmark_backend PRIVATE m)
    target_link_libraries(benchmark_backend_module PRIVATE m)
endif()
