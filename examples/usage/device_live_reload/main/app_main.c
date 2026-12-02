/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 *
 * SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT
 */

#include <inttypes.h>
#include <stdbool.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "driver/usb_serial_jtag.h"
#include "esp_gsp_deployable.h"
#include "esp_gsp_esp_lcd.h"
#include "esp_gsp_updates.h"
#include "esp_heap_caps.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "hw_init.h"

#define GSP_BUNDLE_ENABLE_RAW_IDS
#include "bundle_gsp.h"

#define MAX_BUNDLE_BYTES (2U * 1024U * 1024U)
#define RECEIVE_TIMEOUT_MS 2000
#define FRAME_TIMEOUT_MS 2000

typedef struct {
    esp_gsp_handle_t ui;
    esp_gsp_deployable_bundle_t *bundle;
    uint8_t *storage;
    uint32_t content_id;
    esp_gsp_update_receipt_t *first_frame;
} preview_t;

static preview_t s_builtin;
static preview_t s_uploaded;
static esp_gsp_esp_lcd_session_t *s_session;
static uint32_t s_action_key;
static atomic_uint s_taps;

static void reply(const char *message)
{
    usb_serial_jtag_write_bytes(message, strlen(message), pdMS_TO_TICKS(200));
}

static void on_event(esp_gsp_handle_t ui, const esp_gsp_event_t *event, void *ctx)
{
    (void)ui;
    uint32_t key;
    if (event->type == ESP_GSP_EVENT_CALL &&
            esp_gsp_deployable_bundle_action_key(ctx, event->scene_id, event->action_id, &key) == ESP_GSP_OK &&
            key == s_action_key) {
        atomic_fetch_add(&s_taps, 1);
    }
}

static void prepare_ui(esp_gsp_handle_t ui, void *ctx)
{
    preview_t *preview = ctx;
    if (esp_gsp_on_event(ui, on_event, preview->bundle) != ESP_GSP_OK) {
        return;
    }
    /* Request the strongest hardware confirmation offered by this display. */
    esp_gsp_update_capabilities_t caps;
    if (esp_gsp_update_capabilities(ui, &caps) != ESP_GSP_OK ||
            caps.max_stage < ESP_GSP_UPDATE_TRANSFERRED) {
        return;
    }
    const esp_gsp_update_command_t first_scene = {
        .kind = ESP_GSP_UPDATE_SCENE,
        .scene = { .id = 0 },
    };
    const esp_gsp_update_options_t options = {
        .complete_at = caps.max_stage,
        .timeout_ms = FRAME_TIMEOUT_MS,
    };
    esp_gsp_update_submit(ui, &first_scene, 1, &options, &preview->first_frame);
}

static void report_frame(preview_t *preview)
{
    const char *confirmation = NULL;
    TickType_t start = xTaskGetTickCount();
    while (preview->first_frame && xTaskGetTickCount() - start < pdMS_TO_TICKS(FRAME_TIMEOUT_MS)) {
        esp_gsp_update_status_t status;
        if (esp_gsp_update_query(preview->first_frame, &status) && status.result != ESP_GSP_UPDATE_PENDING) {
            if (status.result == ESP_GSP_UPDATE_COMPLETE && status.frame_id != 0) {
                if (status.stage == ESP_GSP_UPDATE_PRESENTED &&
                        status.confirmation == ESP_GSP_UPDATE_CONFIRM_FRAMEBUFFER) {
                    confirmation = "FRAME";
                } else if (status.stage == ESP_GSP_UPDATE_TRANSFERRED &&
                           status.confirmation == ESP_GSP_UPDATE_CONFIRM_TRANSFER) {
                    confirmation = "TRANSFER";
                }
            }
            break;
        }
        vTaskDelay(1);
    }
    if (preview->first_frame) {
        esp_gsp_update_release(preview->first_frame);
        preview->first_frame = NULL;
    }
    if (confirmation) {
        char line[32];
        snprintf(line, sizeof(line), "%s %08" PRIx32 "\n", confirmation, preview->content_id);
        reply(line);
    } else {
        reply("ERR first-frame\n");
    }
}

static esp_err_t open_preview(preview_t *preview, const uint8_t *bytes, size_t size,
                              esp_gsp_config_t *config)
{
    esp_err_t err = esp_gsp_deployable_bundle_open(bytes, size, true, &preview->bundle);
    if (err != ESP_OK) {
        return err;
    }
    esp_gsp_deployable_info_t info = { .struct_size = sizeof(info) };
    err = esp_gsp_deployable_bundle_get_info(preview->bundle, &info);
    if (err == ESP_OK) {
        preview->content_id = info.content_id;
        err = esp_gsp_deployable_bundle_make_config(preview->bundle, config);
    }
    return err;
}

static void release_preview(preview_t *preview)
{
    if (preview->first_frame) {
        esp_gsp_update_release(preview->first_frame);
    }
    esp_gsp_deployable_bundle_close(preview->bundle);
    free(preview->storage);
    *preview = (preview_t) {
        0
    };
}

static void install_preview(preview_t *candidate, const esp_gsp_config_t *config)
{
    if (!s_session && esp_gsp_esp_lcd_suspend(s_builtin.ui, &s_session) != ESP_OK) {
        reply("ERR suspend\n");
        return;
    }
    esp_gsp_esp_lcd_session_result_t result = ESP_GSP_ESP_LCD_SESSION_RESULT_INIT();
    if (s_uploaded.ui) {
        esp_gsp_esp_lcd_replace_on_session_prepared_ex(&s_session, s_uploaded.ui, config,
                prepare_ui, candidate, &candidate->ui, &result);
    } else {
        esp_gsp_esp_lcd_start_on_session_prepared_ex(&s_session, config,
                prepare_ui, candidate, &candidate->ui, &result);
    }
    switch (result.outcome) {
    case ESP_GSP_ESP_LCD_SESSION_APP_STARTED:
        release_preview(&s_uploaded);
        s_uploaded = *candidate;
        *candidate = (preview_t) {
            0
        };
        report_frame(&s_uploaded);
        return;
    case ESP_GSP_ESP_LCD_SESSION_HUB_RESUMED:
    case ESP_GSP_ESP_LCD_SESSION_EMPTY:
        release_preview(&s_uploaded);
        break;
    default:
        /* UNCHANGED or APP_RETAINED: the previous UI still owns its bytes. */
        break;
    }
    reply("ERR activate\n");
}

static void receive_bundle(size_t size)
{
    preview_t candidate = {
        .storage = heap_caps_aligned_alloc(64, size, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT),
    };
    if (!candidate.storage) {
        reply("ERR memory\n");
        return;
    }
    reply("READY\n");
    size_t used = 0;
    while (used < size) {
        int n = usb_serial_jtag_read_bytes(candidate.storage + used, size - used,
                                           pdMS_TO_TICKS(RECEIVE_TIMEOUT_MS));
        if (n <= 0) {
            free(candidate.storage);
            reply("ERR timeout\n");
            return;
        }
        used += (size_t)n;
    }

    esp_gsp_config_t config;
    if (open_preview(&candidate, candidate.storage, size, &config) == ESP_OK) {
        install_preview(&candidate, &config);
    } else {
        reply("ERR bundle\n");
    }
    release_preview(&candidate);
}

static void command(const char *line)
{
    if (strcmp(line, "INFO") == 0) {
        preview_t *current = s_session ? &s_uploaded : &s_builtin;
        char info[48];
        if (!current->ui) {
            reply("ERR no-ui\n");
            return;
        }
        snprintf(info, sizeof(info), "INFO %08" PRIx32 " %u\n", current->content_id,
                 atomic_load(&s_taps));
        reply(info);
    } else if (strncmp(line, "PUSH ", 5) == 0 && line[5] >= '0' && line[5] <= '9') {
        char *end;
        unsigned long size = strtoul(line + 5, &end, 10);
        if (*end == '\0' && size > 0 && size <= MAX_BUNDLE_BYTES) {
            receive_bundle(size);
        } else {
            reply("ERR size\n");
        }
    } else {
        reply("ERR command\n");
    }
}

void app_main(void)
{
    usb_serial_jtag_driver_config_t serial = USB_SERIAL_JTAG_DRIVER_CONFIG_DEFAULT();
    serial.rx_buffer_size = 4096;
    ESP_ERROR_CHECK(usb_serial_jtag_driver_install(&serial));

    esp_gsp_esp_lcd_config_t lcd = ESP_GSP_ESP_LCD_CONFIG_INIT();
    ESP_ERROR_CHECK(hw_lcd_init(&lcd.display));
    esp_err_t touch = hw_touch_init(&lcd.touch);
    if (touch == ESP_ERR_NOT_SUPPORTED || touch == ESP_ERR_NOT_FOUND) {
        lcd.touch = NULL;
    } else {
        ESP_ERROR_CHECK(touch);
    }
    esp_gsp_config_t config;
    ESP_ERROR_CHECK(open_preview(&s_builtin, bundle_start, bundle_end - bundle_start, &config));
    ESP_ERROR_CHECK(esp_gsp_deployable_bundle_action_key(s_builtin.bundle, GSP_BUNDLE_SCENE_PREVIEW,
                    GSP_PREVIEW_ACT_ID_COUNT_TAP, &s_action_key));
    ESP_ERROR_CHECK(esp_gsp_esp_lcd_start_prepared(&config, &lcd, prepare_ui, &s_builtin, &s_builtin.ui));
    report_frame(&s_builtin);

    char line[48];
    size_t length = 0;
    for (;;) {
        char byte;
        if (usb_serial_jtag_read_bytes(&byte, 1, portMAX_DELAY) != 1) {
            continue;
        }
        if (byte == '\n') {
            if (length > 0 && length < sizeof(line)) {
                line[length] = '\0';
                command(line);
            } else if (length > 0) {
                reply("ERR command\n");
            }
            length = 0;
        } else if (byte != '\r' && length < sizeof(line)) {
            line[length++] = byte;
        }
    }
}
