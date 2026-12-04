# SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT
set(gsp_component esp-gsp)
get_filename_component(gsp_source_root "${CMAKE_CURRENT_LIST_DIR}/../../../.." ABSOLUTE)
if(EXISTS "${gsp_source_root}/tools/gspc/Cargo.toml")
    get_filename_component(gsp_component "${gsp_source_root}" NAME)
endif()

idf_component_register(SRCS "app_main.c"
    PRIV_REQUIRES ${gsp_component} hw_init esp_pm esp_timer)

if(CONFIG_EXAMPLE_LCD_INTERFACE_MIPI_DSI)
    set(sleep_scene sleep_1024.json)
elseif(CONFIG_EXAMPLE_LCD_INTERFACE_QSPI)
    set(sleep_scene sleep.json)
else()
    message(FATAL_ERROR "Select the ST77916 QSPI or EK79007 MIPI-DSI display profile")
endif()
gsp_add_bundle(${COMPONENT_LIB} SCENES ../scenes/${sleep_scene} PIXEL_FORMAT rgb565)
