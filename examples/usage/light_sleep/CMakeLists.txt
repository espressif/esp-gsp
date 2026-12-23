# SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT
cmake_minimum_required(VERSION 3.16)
set(EXTRA_COMPONENT_DIRS "components")
set(SUPPORTED_TARGETS esp32s3 esp32p4 esp32c61)
set(ESP_GSP_EXAMPLE_ASSETS_FONTS "DejaVuSans.ttf")

include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(gsp_light_sleep)
