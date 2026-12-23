# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
#
# SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT

cmake_minimum_required(VERSION 3.16)

set(bench_local_board_profiles C5_CO5300 C5_BADGE P4_EYE_SPI S31_GC9503 S31_MOSAICO)
set(GSP_BENCH_BOARD_PROFILE "" CACHE STRING "Optional benchmark-local display adapter")
set_property(CACHE GSP_BENCH_BOARD_PROFILE PROPERTY STRINGS "" ${bench_local_board_profiles})
if(GSP_BENCH_BOARD_PROFILE)
    if(NOT GSP_BENCH_BOARD_PROFILE IN_LIST bench_local_board_profiles)
        message(FATAL_ERROR "Unknown GSP_BENCH_BOARD_PROFILE=${GSP_BENCH_BOARD_PROFILE}")
    endif()
    # Keep the established eight-board profiles on the shared common layer.
    # These extra fixtures replace only hw_init, without changing the core.
    set(EXTRA_COMPONENT_DIRS "boards/hw_init")
    if(GSP_BENCH_BOARD_PROFILE STREQUAL "S31_GC9503")
        # Published examples cannot rely on manifest override_path entries.
        list(APPEND EXTRA_COMPONENT_DIRS "boards/hw_init/esp_lcd_gc9503")
    endif()
else()
    set(EXTRA_COMPONENT_DIRS "common")
endif()
set(SUPPORTED_TARGETS esp32c3 esp32c61 esp32c5 esp32s3 esp32p4 esp32s31)

option(GSP_BENCH_SHOWCASE "Loop selected visuals without scoring" OFF)
set(GSP_BENCH_DRAWBUF_LINES "0" CACHE STRING
    "Override draw-buffer rows for tuning (0 preserves the board setting)")
if(NOT GSP_BENCH_DRAWBUF_LINES MATCHES "^(0|[1-9][0-9]*)$" OR
   GSP_BENCH_DRAWBUF_LINES GREATER 65535)
    message(FATAL_ERROR "GSP_BENCH_DRAWBUF_LINES must be a decimal integer in 0..65535")
endif()

set(GSP_BENCH_DRAWBUF_COUNT "0" CACHE STRING
    "Override the draw-buffer count (0 preserves the board setting)")
if(NOT GSP_BENCH_DRAWBUF_COUNT MATCHES "^[012]$")
    message(FATAL_ERROR "GSP_BENCH_DRAWBUF_COUNT must be 0, 1 or 2")
endif()

set(ESP_GSP_EXAMPLE_ASSETS_SUBTREE "performance/benchmark")
set(ESP_GSP_EXAMPLE_ASSETS_SENTINEL "scenes/bench_industrial.png")
set(ESP_GSP_EXAMPLE_ASSETS_FONTS "DejaVuSans.ttf")

include($ENV{IDF_PATH}/tools/cmake/project.cmake)
# Component requirements are expanded in a separate `cmake -P` process.
# Export the selection before project() so it reaches that process as well.
idf_build_set_property(GSP_BENCH_BOARD_PROFILE "${GSP_BENCH_BOARD_PROFILE}")
project(gsp_benchmark)

if(GSP_BENCH_BOARD_PROFILE)
    idf_component_get_property(bench_hw_init hw_init COMPONENT_DIR)
    get_filename_component(bench_hw_init "${bench_hw_init}" REALPATH)
    get_filename_component(bench_board_dir "${CMAKE_CURRENT_LIST_DIR}/boards/hw_init" REALPATH)
    if(NOT bench_hw_init STREQUAL bench_board_dir)
        message(FATAL_ERROR "${GSP_BENCH_BOARD_PROFILE} requires ${bench_board_dir}, "
                            "but IDF selected ${bench_hw_init}. Remove the conflicting hw_init.")
    endif()
endif()

option(GSP_BENCH_FULL_REPAINT
       "Continuously repaint every scene; OFF measures native dirty updates" ON)
idf_component_get_property(benchmark_main main COMPONENT_LIB)
# Size SPI transactions before the panel is created. IDF 6.2 submits
# color data as one transaction instead of splitting it in esp_lcd.
if(GSP_BENCH_DRAWBUF_LINES)
    idf_component_get_property(bench_hw_lib hw_init COMPONENT_LIB)
    target_compile_definitions(${bench_hw_lib} PRIVATE HW_LCD_DRAWBUF_LINES=${GSP_BENCH_DRAWBUF_LINES})
endif()
if(GSP_BENCH_SHOWCASE)
    if(GSP_BENCH_SOAK_CASE OR GSP_BENCH_PRESENT_METRICS)
        message(FATAL_ERROR "Showcase cannot be combined with soak or Presenter measurements")
    endif()
    set(GSP_BENCH_FULL_REPAINT OFF)
    target_compile_definitions(${benchmark_main} PRIVATE GSP_BENCH_SHOWCASE=1)
endif()
target_compile_definitions(${benchmark_main} PRIVATE
    GSP_BENCH_DRAWBUF_LINES=${GSP_BENCH_DRAWBUF_LINES}
    GSP_BENCH_DRAWBUF_COUNT=${GSP_BENCH_DRAWBUF_COUNT}
    GSP_BENCH_FULL_REPAINT=$<BOOL:${GSP_BENCH_FULL_REPAINT}>)
option(GSP_BENCH_PRESENT_METRICS "Measure Presenter wait and scanout counters per case" OFF)
if(GSP_BENCH_PRESENT_METRICS)
    target_compile_definitions(${benchmark_main} PRIVATE GSP_BENCH_PRESENT_METRICS=1)
    target_link_libraries(${benchmark_main} INTERFACE "-Wl,--wrap=esp_display_presenter_create")
endif()
option(GSP_BENCH_TOUCH_INPUT
       "Enable physical touch for diagnostics (touch invalidates measurement)" OFF)
target_compile_definitions(${benchmark_main} PRIVATE
    GSP_BENCH_TOUCH_INPUT=$<BOOL:${GSP_BENCH_TOUCH_INPUT}>)

set(GSP_BENCH_SOAK_CASE "" CACHE STRING
    "Run one stable benchmark case ID continuously (for example P_STORM)")
set(GSP_BENCH_SOAK_DWELL_MS "60000" CACHE STRING
    "Measured duration of each soak cycle in milliseconds")
if(GSP_BENCH_SOAK_CASE)
    if(NOT GSP_BENCH_SOAK_DWELL_MS MATCHES "^[1-9][0-9]*$" OR
       GSP_BENCH_SOAK_DWELL_MS GREATER 86400000)
        message(FATAL_ERROR
            "GSP_BENCH_SOAK_DWELL_MS must be 1..86400000 milliseconds")
    endif()
    target_compile_definitions(${benchmark_main} PRIVATE
        GSP_BENCH_SOAK_CASE="${GSP_BENCH_SOAK_CASE}"
        GSP_BENCH_SOAK_DWELL_MS=${GSP_BENCH_SOAK_DWELL_MS}U)
endif()

# One timer interval per service loop plus exact drained-command counts.
# This is the minimum instrumentation required for auditable svc/cmd columns
# and is distinct from the much heavier per-opcode profiler below.
get_property(gsp_framework GLOBAL PROPERTY ESP_GSP_COMPONENT_LIB)
target_compile_definitions(${gsp_framework} PRIVATE GSP_PROFILE_SERVICE=1)

# Per-opcode profiling adds two timer reads around every command and therefore
# is deliberately excluded from the official throughput score. Enable it only
# for diagnostic runs; the mode is fingerprinted in the benchmark log.
option(GSP_BENCH_DIAGNOSTICS
       "Enable intrusive per-opcode render profiling" OFF)
if(GSP_BENCH_DIAGNOSTICS)
    get_target_property(gsp_prebuilt ${gsp_framework} ESP_GSP_PREBUILT)
    if(gsp_prebuilt)
        message(FATAL_ERROR
            "GSP_BENCH_DIAGNOSTICS requires an ESP-GSP source build; the prebuilt library has no per-opcode profiler")
    endif()
    target_compile_definitions(${gsp_framework} PRIVATE GSP_PROFILE_RENDER=1)
    target_compile_definitions(${benchmark_main} PRIVATE
        GSP_BENCH_DIAGNOSTICS=1)
endif()

option(GSP_BENCH_RGB888
       "Run a native RGB888 benchmark bundle and panel" OFF)
if(GSP_BENCH_RGB888)
    if(GSP_BENCH_BOARD_PROFILE)
        message(FATAL_ERROR "Benchmark-local board profiles use RGB565")
    endif()
    if(NOT CONFIG_EXAMPLE_LCD_INTERFACE_MIPI_DSI AND
       NOT CONFIG_EXAMPLE_LCD_INTERFACE_RGB24)
        message(FATAL_ERROR "GSP_BENCH_RGB888 needs MIPI-DPI or 24-bit RGB")
    endif()
    target_compile_definitions(${benchmark_main} PRIVATE GSP_BENCH_RGB888=1)
endif()

option(GSP_BENCH_DEPLOYABLE
       "Load self-describing bundle metadata instead of generated directories" OFF)
if(GSP_BENCH_DEPLOYABLE)
    target_compile_definitions(${benchmark_main} PRIVATE
        GSP_BENCH_DEPLOYABLE=1)
endif()

option(GSP_BENCH_DISABLE_TRANSITION_SNAPSHOTS
       "Measure zero-snapshot surface transitions" OFF)
if(GSP_BENCH_DISABLE_TRANSITION_SNAPSHOTS)
    target_compile_definitions(${benchmark_main} PRIVATE
        GSP_BENCH_DISABLE_TRANSITION_SNAPSHOTS=1)
endif()

# Benchmark-only A/B switch.  This is deliberately a CMake option, not
# a product Kconfig: shipped firmware should always select the fastest
# supported decoder automatically.
option(GSP_BENCH_FORCE_JPEG_SOFTWARE
       "Disable hardware JPEG for same-board benchmark A/B" OFF)
if(GSP_BENCH_FORCE_JPEG_SOFTWARE)
    target_compile_definitions(${gsp_framework} PRIVATE
        GSP_CODEC_JPEG_FORCE_SOFTWARE=1)
endif()
