# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
#
# SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT

# Source checkouts may have a worktree-specific directory name. Registry
# packages omit the compiler source and use the canonical component name.
set(gsp_component esp-gsp)
get_filename_component(gsp_source_root "${CMAKE_CURRENT_LIST_DIR}/../../../.." ABSOLUTE)
if(EXISTS "${gsp_source_root}/tools/gspc/Cargo.toml")
    get_filename_component(gsp_component "${gsp_source_root}" NAME)
endif()

set(bench_console_requires "")
idf_build_get_property(bench_idf_target IDF_TARGET)
if(bench_idf_target STREQUAL "esp32c3")
    list(APPEND bench_console_requires esp_driver_usb_serial_jtag)
endif()
if(bench_idf_target STREQUAL "esp32s31")
    list(APPEND bench_console_requires esp_driver_gpio esp_driver_ledc)
endif()

idf_component_register(
    SRCS "app_main.c" "bench_apps.c" "bench_workload.c" "bench_cpu.c" "bench_mosaico_power.c"
    INCLUDE_DIRS "."
    PRIV_REQUIRES ${gsp_component} esp_timer esp_lcd hw_init esp_display_present ${bench_console_requires}
)

# P4-EYE can fail while creating main_task, before app_main. Recheck the
# startup HAL and esp-idf#19369 before expanding the tested SDK range.
if(GSP_BENCH_BOARD_PROFILE STREQUAL "P4_EYE_SPI" AND CONFIG_IDF_TARGET_ESP32P4
   AND CONFIG_ESP32P4_REV_MIN_FULL GREATER_EQUAL 300 AND CONFIG_SPIRAM_XIP_FROM_PSRAM
   AND NOT CONFIG_FREERTOS_UNICORE AND NOT CONFIG_APP_BUILD_TYPE_PURE_RAM_APP
   AND NOT CONFIG_CACHE_ARBITER_LIVELOCK_FIX AND IDF_VERSION_MAJOR EQUAL 6
   AND ((IDF_VERSION_MINOR EQUAL 1 AND IDF_VERSION_PATCH EQUAL 1)
        OR (IDF_VERSION_MINOR EQUAL 2 AND IDF_VERSION_PATCH EQUAL 0)))
    option(GSP_BENCH_P4_EYE_L1D_WORKAROUND "Use conservative L1D preload arbitration on P4-EYE" ON)
    if(GSP_BENCH_P4_EYE_L1D_WORKAROUND)
        target_sources(${COMPONENT_LIB} PRIVATE "bench_p4_eye_cache.c")
        target_compile_definitions(${COMPONENT_LIB} PRIVATE GSP_BENCH_P4_EYE_L1D_WORKAROUND=1)
        target_link_options(${COMPONENT_LIB} INTERFACE "-Wl,--wrap=cache_hal_init")
    endif()
endif()

# Only square profiles and RGB565 on 800x480 RGB panels have a matching
# benchmark scene for a quarter turn.
if((CONFIG_EXAMPLE_DISPLAY_ROTATION_90 OR CONFIG_EXAMPLE_DISPLAY_ROTATION_270)
   AND (CONFIG_EXAMPLE_LCD_INTERFACE_ST77926 OR CONFIG_EXAMPLE_LCD_INTERFACE_MIPI_DSI
        OR CONFIG_EXAMPLE_LCD_INTERFACE_SPI_WITH_PSRAM
        OR (CONFIG_EXAMPLE_LCD_INTERFACE_RGB24 AND GSP_BENCH_RGB888)))
    message(FATAL_ERROR
        "No rotated benchmark scene for this panel and format. "
        "Select 0 or 180 degrees, or use Hello World for 90 or 270 degrees.")
endif()

set(bench_pixel_format rgb565)
if(GSP_BENCH_BOARD_PROFILE STREQUAL "C5_CO5300")
    set(bench_scene ../scenes/bench_square_466.json)
    set(bench_alt_scene ../scenes/bench_alt_square_466.json)
elseif(GSP_BENCH_BOARD_PROFILE STREQUAL "P4_EYE_SPI")
    set(bench_scene ../scenes/bench_240.json)
    set(bench_alt_scene ../scenes/bench_alt_240.json)
elseif(GSP_BENCH_BOARD_PROFILE STREQUAL "C5_BADGE" OR
       GSP_BENCH_BOARD_PROFILE STREQUAL "S31_MOSAICO" OR
       GSP_BENCH_BOARD_PROFILE STREQUAL "S31_GC9503" OR
       CONFIG_EXAMPLE_LCD_INTERFACE_QSPI_CO5300)
    set(bench_scene ../scenes/bench_square_480.json)
    set(bench_alt_scene ../scenes/bench_alt_square_480.json)
elseif(GSP_BENCH_RGB888)
    set(bench_pixel_format rgb888)
    if(CONFIG_EXAMPLE_LCD_INTERFACE_MIPI_DSI)
        set(bench_scene ../scenes/bench_rgb888_1024.json)
        set(bench_alt_scene ../scenes/bench_alt_1024.json)
    elseif(CONFIG_EXAMPLE_LCD_INTERFACE_RGB24)
        set(bench_scene ../scenes/bench_rgb888_800.json)
        set(bench_alt_scene ../scenes/bench_alt_800.json)
    else()
        message(FATAL_ERROR
            "GSP_BENCH_RGB888 needs MIPI-DPI or 24-bit RGB")
    endif()
elseif(CONFIG_EXAMPLE_LCD_INTERFACE_MIPI_DSI)
    set(bench_scene ../scenes/bench_1024.json)
    set(bench_alt_scene ../scenes/bench_alt_1024.json)
elseif(CONFIG_EXAMPLE_LCD_INTERFACE_RGB OR
       CONFIG_EXAMPLE_LCD_INTERFACE_RGB24)
    if(CONFIG_EXAMPLE_DISPLAY_ROTATION_90 OR
       CONFIG_EXAMPLE_DISPLAY_ROTATION_270)
        set(bench_scene ../scenes/bench_480.json)
        set(bench_alt_scene ../scenes/bench_alt_480.json)
    else()
        set(bench_scene ../scenes/bench_800.json)
        set(bench_alt_scene ../scenes/bench_alt_800.json)
    endif()
elseif(CONFIG_EXAMPLE_LCD_INTERFACE_ST77926)
    set(bench_scene ../scenes/bench_320x480.json)
    set(bench_alt_scene ../scenes/bench_alt_320x480.json)
elseif(CONFIG_EXAMPLE_LCD_INTERFACE_SPI_WITH_PSRAM)
    set(bench_scene ../scenes/bench_320.json)
    set(bench_alt_scene ../scenes/bench_alt_320.json)
elseif(CONFIG_EXAMPLE_LCD_INTERFACE_SPI_WITHOUT_PSRAM)
    set(bench_scene ../scenes/bench_240.json)
    set(bench_alt_scene ../scenes/bench_alt_240.json)
else()
    set(bench_scene ../scenes/bench_360.json)
    set(bench_alt_scene ../scenes/bench_alt_360.json)
endif()

set(GSP_BENCH_SCENE_DIR "" CACHE PATH
    "Optional generated benchmark scene directory for diagnostic workloads")
if(GSP_BENCH_SCENE_DIR)
    get_filename_component(bench_scene_name "${bench_scene}" NAME)
    get_filename_component(bench_alt_name "${bench_alt_scene}" NAME)
    set(bench_scene "${GSP_BENCH_SCENE_DIR}/${bench_scene_name}")
    set(bench_alt_scene "${GSP_BENCH_SCENE_DIR}/${bench_alt_name}")
    if(NOT EXISTS "${bench_scene}" OR NOT EXISTS "${bench_alt_scene}")
        message(FATAL_ERROR "GSP_BENCH_SCENE_DIR does not contain the selected benchmark scenes")
    endif()
endif()

idf_build_get_property(bench_python PYTHON)
include("${CMAKE_CURRENT_LIST_DIR}/../scenes/benchmark.cmake")
bench_prepare_scene("${bench_python}" "${bench_scene}" bench_scene)
target_link_options(${COMPONENT_LIB} INTERFACE
    "-Wl,--wrap=esp_display_presenter_commit_frame_with_receipt"
    "-Wl,--wrap=gsp_transition_cancel")

# Keep C and the bundle embed in lockstep with the project option.
if(GSP_BENCH_RGB888)
    target_compile_definitions(${COMPONENT_LIB} PRIVATE GSP_BENCH_RGB888=1)
endif()

set(bench_bundle_options "")
if(GSP_BENCH_DEPLOYABLE)
    list(APPEND bench_bundle_options DEPLOYABLE)
endif()

gsp_add_bundle(${COMPONENT_LIB}
    SCENES ${bench_scene} ${bench_alt_scene}
    PIXEL_FORMAT ${bench_pixel_format}
    ${bench_bundle_options})
