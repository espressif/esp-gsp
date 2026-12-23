# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
#
# SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT
cmake_minimum_required(VERSION 3.20)
project(hello_backend LANGUAGES C)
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
set(ESP_GSP_EXAMPLE_ASSETS_SUBTREE "usage/hello_world")
set(ESP_GSP_EXAMPLE_ASSETS_SENTINEL "fonts/DejaVuSans.ttf")
set(ESP_GSP_EXAMPLE_ASSETS_DESTINATION "${CMAKE_CURRENT_LIST_DIR}/..")
set(ESP_GSP_EXAMPLE_ASSETS_FONTS "DejaVuSans.ttf")
add_subdirectory("${ESP_GSP_COMPONENT_DIR}/tools/sim_bridge" sim_bridge)
# Match the firmware layout when the example has a local sdkconfig. Watch
# creation and removal too, so the same PC build directory can be reused.
esp_gsp_glob_literal(hello_config_path "${CMAKE_CURRENT_LIST_DIR}/../sdkconfig")
file(GLOB hello_config CONFIGURE_DEPENDS LIST_DIRECTORIES FALSE "${hello_config_path}")
set(hello_scene ../scenes/hello_800.json)
if(hello_config)
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${hello_config}")
    file(STRINGS "${hello_config}" hello_flags
         REGEX "^CONFIG_EXAMPLE_(LCD_INTERFACE|DISPLAY_ROTATION)_[A-Z0-9_]+=y$")
    foreach(flag IN LISTS hello_flags)
        string(REGEX REPLACE "=y$" "" name "${flag}")
        set(${name} ON)
    endforeach()
    if(hello_flags MATCHES "CONFIG_EXAMPLE_LCD_INTERFACE_")
        include(../main/hello_scene.cmake)
    endif()
endif()
gsp_add_backend(hello_backend
    SOURCES ../main/hello_ui.c platform_pc.c
    INCLUDE_DIRECTORIES ../main
    SCENES ${hello_scene})
