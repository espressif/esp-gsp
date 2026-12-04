/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 *
 * SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT
 */

#include "hw_init.h"

#if CONFIG_EXAMPLE_LCD_INTERFACE_MIPI_DSI

#include "hw_lcd_frame_buffers.h"
#include "esp_check.h"
#include "esp_lcd_ek79007.h"
#include "esp_lcd_mipi_dsi.h"
#include "esp_ldo_regulator.h"
#include "esp_log.h"

static const char *TAG = "hw_lcd";

#define LDO_MIPI_CHAN 3
#define LDO_MIPI_VOLTAGE_MV 2500
#define PIN_NUM_LCD_RST 27

static struct {
    esp_ldo_channel_handle_t phy;
    esp_lcd_dsi_bus_handle_t bus;
    esp_lcd_panel_io_handle_t io;
    esp_lcd_panel_handle_t panel;
} s_display;

esp_err_t hw_lcd_deinit_mipi(void)
{
    if (s_display.panel != NULL) {
        ESP_RETURN_ON_ERROR(esp_lcd_panel_del(s_display.panel), TAG, "delete panel");
        s_display.panel = NULL;
    }
    if (s_display.io != NULL) {
        ESP_RETURN_ON_ERROR(esp_lcd_panel_io_del(s_display.io), TAG, "delete DBI IO");
        s_display.io = NULL;
    }
    if (s_display.bus != NULL) {
        ESP_RETURN_ON_ERROR(esp_lcd_del_dsi_bus(s_display.bus), TAG, "delete DSI bus");
        s_display.bus = NULL;
    }
    if (s_display.phy != NULL) {
        ESP_RETURN_ON_ERROR(esp_ldo_release_channel(s_display.phy), TAG, "release MIPI LDO");
        s_display.phy = NULL;
    }
    return ESP_OK;
}

esp_err_t hw_lcd_init_mipi(
    esp_display_present_target_config_t *out_target_config,
    uint8_t bits_per_pixel)
{
    ESP_RETURN_ON_FALSE(out_target_config != NULL &&
                        (bits_per_pixel == 16 || bits_per_pixel == 24),
                        ESP_ERR_INVALID_ARG, TAG,
                        "MIPI target and 16 or 24 bpp input depth required");
    ESP_RETURN_ON_FALSE(s_display.phy == NULL, ESP_ERR_INVALID_STATE, TAG,
                        "Release the previous MIPI display before initializing another");
    ESP_LOGI(TAG, "Initialize MIPI-DSI panel (%dx%d, %u bpp, %u fbs)",
             HW_LCD_H_RES, HW_LCD_V_RES, (unsigned)bits_per_pixel,
             (unsigned)HW_LCD_FRAME_BUFFERS);
    esp_err_t ret;
    esp_ldo_channel_config_t ldo_config = {
        .chan_id = LDO_MIPI_CHAN,
        .voltage_mv = LDO_MIPI_VOLTAGE_MV,
    };
    ESP_GOTO_ON_ERROR(esp_ldo_acquire_channel(&ldo_config, &s_display.phy),
                      fail, TAG, "MIPI LDO");

    esp_lcd_dsi_bus_config_t bus_config =
        EK79007_PANEL_BUS_DSI_2CH_CONFIG();
    ESP_GOTO_ON_ERROR(esp_lcd_new_dsi_bus(&bus_config, &s_display.bus),
                      fail, TAG, "DSI bus");

    esp_lcd_dbi_io_config_t dbi_config = EK79007_PANEL_IO_DBI_CONFIG();
    ESP_GOTO_ON_ERROR(esp_lcd_new_panel_io_dbi(s_display.bus, &dbi_config, &s_display.io),
                      fail, TAG, "DBI IO");

    /* EK79007 1024x600 @60Hz timing (spelled out for IDF 6.x). */
    esp_lcd_dpi_panel_config_t dpi_config = {
        .virtual_channel = 0,
        .dpi_clk_src = MIPI_DSI_DPI_CLK_SRC_DEFAULT,
        .dpi_clock_freq_mhz = 52,
        .in_color_format = bits_per_pixel == 24 ?
        LCD_COLOR_FMT_RGB888 : LCD_COLOR_FMT_RGB565,
        .num_fbs = HW_LCD_FRAME_BUFFERS,
        .video_timing = {
            .h_size = HW_LCD_H_RES,
            .v_size = HW_LCD_V_RES,
            .hsync_pulse_width = 10,
            .hsync_back_porch = 160,
            .hsync_front_porch = 160,
            .vsync_pulse_width = 1,
            .vsync_back_porch = 23,
            .vsync_front_porch = 12,
        },
    };
    ek79007_vendor_config_t vendor_config = {
        .mipi_config = {
            .dsi_bus = s_display.bus,
            .dpi_config = &dpi_config,
        },
    };
    esp_lcd_panel_dev_config_t panel_config = {
        .reset_gpio_num = PIN_NUM_LCD_RST,
        .rgb_ele_order = LCD_RGB_ELEMENT_ORDER_RGB,
        .bits_per_pixel = bits_per_pixel,
        .vendor_config = &vendor_config,
    };
    ESP_GOTO_ON_ERROR(esp_lcd_new_panel_ek79007(s_display.io, &panel_config,
                      &s_display.panel), fail, TAG, "panel");
    ESP_GOTO_ON_ERROR(esp_lcd_panel_reset(s_display.panel), fail, TAG, "reset");
    ESP_GOTO_ON_ERROR(esp_lcd_panel_init(s_display.panel), fail, TAG, "init");
    *out_target_config = (esp_display_present_target_config_t) {
        .hw = {
            .panel = s_display.panel,
            .panel_type = ESP_DISPLAY_PRESENT_PANEL_MIPI_DSI,
            .input_pixel_format = bits_per_pixel == 24
            ? ESP_DISPLAY_PRESENT_PIXEL_FORMAT_RGB888
            : ESP_DISPLAY_PRESENT_PIXEL_FORMAT_RGB565,
            .rotation = HW_DISPLAY_ROTATION,
        },
        .fb = {
            .mode = HW_LCD_FRAME_BUFFER_MODE,
        },
    };
    return ESP_OK;

fail:
    if (hw_lcd_deinit_mipi() != ESP_OK) {
        return ESP_ERR_NOT_FINISHED;
    }
    return ret;
}

esp_err_t hw_lcd_init(
    esp_display_present_target_config_t *out_target_config)
{
    return hw_lcd_init_mipi(out_target_config, 16);
}

#endif /* CONFIG_EXAMPLE_LCD_INTERFACE_MIPI_DSI */
