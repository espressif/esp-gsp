/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT
 */

#include "hw_init.h"

#if CONFIG_EXAMPLE_LCD_INTERFACE_ST77926
#include <sys/param.h>
#include "driver/gpio.h"
#include "driver/spi_master.h"
#include "esp_idf_version.h"
#include "esp_lcd_io_spi.h"
#include "esp_lcd_panel_ops.h"
#include "esp_lcd_st77926.h"

#ifndef HW_LCD_DRAWBUF_LINES
/* One 32-row buffer uses 20 KiB in portrait and halves the number of
 * submissions compared with two 16-row buffers on this single-core board. */
#define HW_LCD_DRAWBUF_LINES 32
#endif

esp_err_t hw_lcd_init(esp_display_present_target_config_t *out)
{
    enum { CLK = 7, CS = 6, RST = 5, BL = 4, D0 = 0, D1 = 1, D2 = 2, D3 = 3 };
    const gpio_config_t backlight = {
        .pin_bit_mask = 1ULL << BL, .mode = GPIO_MODE_OUTPUT,
    };
    ESP_ERROR_CHECK(gpio_config(&backlight));
    ESP_ERROR_CHECK(gpio_set_level(BL, 0));
    size_t max_transfer = HW_LCD_H_RES * HW_LCD_DRAWBUF_LINES * sizeof(uint16_t);
#if ESP_IDF_VERSION >= ESP_IDF_VERSION_VAL(6, 2, 0)
    /* A rotated band can span more bytes than a portrait tile. */
    max_transfer = MAX(max_transfer, CONFIG_ESP_DISPLAY_PRESENT_IO_STAGING_SLOT_BYTES);
#endif
    spi_bus_config_t bus = ST77926_PANEL_BUS_QSPI_CONFIG(
                               CLK, D0, D1, D2, D3, max_transfer);
    ESP_ERROR_CHECK(spi_bus_initialize(SPI2_HOST, &bus, SPI_DMA_CH_AUTO));
    esp_lcd_panel_io_spi_config_t cfg = ST77926_PANEL_IO_QSPI_CONFIG(CS, NULL, NULL);
    /* One extra CS clock on each side covers the 15 ns setup and hold times. */
    cfg.cs_ena_pretrans = 1;
    cfg.cs_ena_posttrans = 1;
    cfg.trans_queue_depth = 3;
    esp_lcd_panel_io_handle_t io;
    ESP_ERROR_CHECK(esp_lcd_new_panel_io_spi((esp_lcd_spi_bus_handle_t)SPI2_HOST, &cfg, &io));
    const esp_lcd_panel_dev_config_t dev = {
        .reset_gpio_num = RST,
        .rgb_ele_order = LCD_RGB_ELEMENT_ORDER_RGB,
        .bits_per_pixel = 16,
    };
    esp_lcd_panel_handle_t panel;
    ESP_ERROR_CHECK(esp_lcd_new_panel_st77926(io, &dev, &panel));
    ESP_ERROR_CHECK(esp_lcd_panel_reset(panel));
    ESP_ERROR_CHECK(esp_lcd_panel_init(panel));
    ESP_ERROR_CHECK(esp_lcd_panel_disp_on_off(panel, true));

    *out = (esp_display_present_target_config_t) {
        .hw = {
            .panel = panel, .io = io,
            .panel_type = ESP_DISPLAY_PRESENT_PANEL_IO,
            .input_pixel_format = ESP_DISPLAY_PRESENT_PIXEL_FORMAT_RGB565,
            .rotation = HW_DISPLAY_ROTATION,
            .swap_bytes = true,
        },
        .fb.mode = ESP_DISPLAY_PRESENT_MODE_AUTO,
        .drawbuf = {.lines = HW_LCD_DRAWBUF_LINES, .buffers = 1},
    };
    return gpio_set_level(BL, 1);
}
#endif
