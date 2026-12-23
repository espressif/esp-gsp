# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
#
# SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT

# Both the device and PC backend build exactly one variant of the hello scene.
# Rectangular displays use the second size for 90 and 270 degrees.
if(CONFIG_EXAMPLE_LCD_INTERFACE_MIPI_DSI)
    set(hello_sizes 1024 600x1024)
elseif(CONFIG_EXAMPLE_LCD_INTERFACE_RGB OR CONFIG_EXAMPLE_LCD_INTERFACE_RGB24)
    set(hello_sizes 800 480)
elseif(CONFIG_EXAMPLE_LCD_INTERFACE_ST77926)
    set(hello_sizes 320x480 480x320)
elseif(CONFIG_EXAMPLE_LCD_INTERFACE_SPI_WITH_PSRAM)
    set(hello_sizes 320 240x320)
elseif(CONFIG_EXAMPLE_LCD_INTERFACE_SPI_WITHOUT_PSRAM)
    set(hello_sizes 240)
elseif(CONFIG_EXAMPLE_LCD_INTERFACE_QSPI_CO5300)
    set(hello_sizes 480x480)
else()
    set(hello_sizes 360)
endif()

if(CONFIG_EXAMPLE_DISPLAY_ROTATION_90 OR CONFIG_EXAMPLE_DISPLAY_ROTATION_270)
    list(GET hello_sizes -1 hello_size)
else()
    list(GET hello_sizes 0 hello_size)
endif()
set(hello_scene ../scenes/hello_${hello_size}.json)
