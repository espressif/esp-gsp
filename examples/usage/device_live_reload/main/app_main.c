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

#include "sdkconfig.h"
#if CONFIG_GSP_PREVIEW_UART0
#include "driver/uart.h"
#include "soc/uart_pins.h"
#else
#include "driver/usb_serial_jtag.h"
#endif
#include "esp_gsp_deployable.h"
#include "esp_gsp_esp_lcd.h"
#include "esp_gsp_updates.h"
#include "esp_heap_caps.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "hw_init.h"

#define GSP_BUNDLE_ENABLE_RAW_IDS
#include "bundle_gsp.h"

/* A replacement and its predecessor can both be resident during activation. */
#if CONFIG_IDF_TARGET_ESP32C3
#define MAX_BUNDLE_BYTES (32U * 1024U)
#elif CONFIG_IDF_TARGET_ESP32C61
#define MAX_BUNDLE_BYTES (512U * 1024U)
#else
#define MAX_BUNDLE_BYTES (2U * 1024U * 1024U)
#endif
#define RECEIVE_TIMEOUT_MS 2000
#define FRAME_TIMEOUT_MS 2000

typedef struct {
    esp_gsp_handle_t ui;
    esp_gsp_deployable_bundle_t *bundle;
    uint8_t *storage;
    uint32_t content_id;
    esp_gsp_update_receipt_t *first_frame;
    const char *confirmation;
} preview_t;

static preview_t s_builtin;
static preview_t s_uploaded;
static esp_gsp_esp_lcd_session_t *s_session;
static uint32_t s_action_key;
static atomic_uint s_taps;

static void reply(const char *message)
{
#if CONFIG_GSP_PREVIEW_UART0
    uart_write_bytes(UART_NUM_0, message, strlen(message));
#else
    usb_serial_jtag_write_bytes(message, strlen(message), pdMS_TO_TICKS(200));
#endif
}

static bool read_exact(void *buffer, size_t size, TickType_t timeout)
{
#if CONFIG_GSP_PREVIEW_UART0
    /* UART reads until the request is complete or the next chunk times out. */
    return uart_read_bytes(UART_NUM_0, buffer, size, timeout) == (int)size;
#else
    size_t used = 0;
    while (used < size) {
        int n = usb_serial_jtag_read_bytes((uint8_t *)buffer + used, size - used, timeout);
        if (n <= 0) {
            return false;
        }
        used += (size_t)n;
    }
    return true;
#endif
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

static void await_frame(preview_t *preview)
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
    preview->confirmation = confirmation;
}

static void reply_preview(const char *state, const preview_t *preview)
{
    char line[32];
    snprintf(line, sizeof(line), "%s %08" PRIx32 "\n", state, preview->content_id);
    reply(line);
}

static preview_t *active_preview(void)
{
    return s_session ? &s_uploaded : &s_builtin;
}

static void reply_activation_error(const char *phase)
{
    const preview_t *current = active_preview();
    char line[56];
    if (current->ui) {
        snprintf(line, sizeof(line), "ERR %s %s %08" PRIx32 "\n", phase,
                 s_session ? "retained" : "builtin", current->content_id);
    } else {
        snprintf(line, sizeof(line), "ERR %s no-ui\n", phase);
    }
    reply(line);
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

static void recover_preview(const esp_gsp_esp_lcd_session_result_t *result)
{
    if (result->outcome == ESP_GSP_ESP_LCD_SESSION_HUB_RESUMED) {
        s_builtin.ui = result->hub;
        s_builtin.confirmation = NULL; /* The resumed hub schedules a redraw. */
    }
    if (result->outcome == ESP_GSP_ESP_LCD_SESSION_HUB_RESUMED ||
            result->outcome == ESP_GSP_ESP_LCD_SESSION_EMPTY) {
        release_preview(&s_uploaded);
    }
}

static void install_preview(preview_t *candidate, const esp_gsp_config_t *config)
{
    if (!esp_gsp_deployable_bundle_same_display(candidate->bundle, s_builtin.bundle)) {
        reply_activation_error("display");
        return;
    }
    if (!s_session && esp_gsp_esp_lcd_suspend(s_builtin.ui, &s_session) != ESP_OK) {
        reply_activation_error("suspend");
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
    if (result.outcome != ESP_GSP_ESP_LCD_SESSION_APP_STARTED) {
        recover_preview(&result);
        reply_activation_error("activate");
        return;
    }

    release_preview(&s_uploaded);
    s_uploaded = *candidate;
    *candidate = (preview_t) {
        0
    };
    reply_preview("ACTIVE", &s_uploaded);
    await_frame(&s_uploaded);
    if (s_uploaded.confirmation) {
        reply_preview(s_uploaded.confirmation, &s_uploaded);
        return;
    }

    /* The new app owns the bundle until resume confirms that it was destroyed. */
    esp_gsp_handle_t hub = NULL;
    esp_gsp_esp_lcd_resume_ex(&s_session, s_uploaded.ui, &hub, &result);
    recover_preview(&result);
    reply_activation_error("first-frame");
}

static void receive_bundle(size_t size)
{
#if CONFIG_IDF_TARGET_ESP32C3
    const uint32_t caps = MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT;
#else
    const uint32_t caps = MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT;
#endif
    preview_t candidate = {
        .storage = heap_caps_aligned_alloc(64, size, caps),
    };
    if (!candidate.storage) {
        reply("ERR memory\n");
        return;
    }
    reply("READY\n");
    if (!read_exact(candidate.storage, size, pdMS_TO_TICKS(RECEIVE_TIMEOUT_MS))) {
        free(candidate.storage);
        reply("ERR timeout\n");
        return;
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
        const preview_t *current = active_preview();
        char info[48];
        if (!current->ui) {
            reply("ERR no-ui\n");
            return;
        }
        snprintf(info, sizeof(info), "INFO %08" PRIx32 " %u\n", current->content_id,
                 atomic_load(&s_taps));
        reply(info);
    } else if (strcmp(line, "STATUS") == 0) {
        const preview_t *current = active_preview();
        char status[48];
        if (!current->ui) {
            reply("STATUS no-ui\n");
            return;
        }
        snprintf(status, sizeof(status), "STATUS %08" PRIx32 " %s\n",
                 current->content_id,
                 current->confirmation ? current->confirmation : "unconfirmed");
        reply(status);
    } else if (strcmp(line, "CAPS") == 0) {
        char caps[32];
        snprintf(caps, sizeof(caps), "CAPS %u\n", (unsigned)MAX_BUNDLE_BYTES);
        reply(caps);
#if CONFIG_IDF_TARGET_ESP32C3
    } else if (strcmp(line, "HEAP") == 0) {
        const uint32_t caps = MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT;
        char info[80];
        snprintf(info, sizeof(info), "HEAP %zu %zu %zu\n",
                 heap_caps_get_free_size(caps), heap_caps_get_minimum_free_size(caps),
                 heap_caps_get_largest_free_block(caps));
        reply(info);
#endif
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
#if CONFIG_GSP_PREVIEW_UART0
    const uart_config_t serial = {
        .baud_rate = 460800,
        .data_bits = UART_DATA_8_BITS,
        .parity = UART_PARITY_DISABLE,
        .stop_bits = UART_STOP_BITS_1,
        .flow_ctrl = UART_HW_FLOWCTRL_DISABLE,
        .source_clk = UART_SCLK_DEFAULT,
    };
    ESP_ERROR_CHECK(uart_driver_install(UART_NUM_0, 4096, 0, 0, NULL, 0));
    ESP_ERROR_CHECK(uart_param_config(UART_NUM_0, &serial));
    ESP_ERROR_CHECK(uart_set_pin(UART_NUM_0, U0TXD_GPIO_NUM, U0RXD_GPIO_NUM,
                                 UART_PIN_NO_CHANGE, UART_PIN_NO_CHANGE));
    ESP_ERROR_CHECK(uart_set_rx_full_threshold(UART_NUM_0, 64));
#else
    usb_serial_jtag_driver_config_t serial = USB_SERIAL_JTAG_DRIVER_CONFIG_DEFAULT();
    serial.rx_buffer_size = 4096;
    ESP_ERROR_CHECK(usb_serial_jtag_driver_install(&serial));
#endif

    esp_gsp_esp_lcd_config_t lcd = ESP_GSP_ESP_LCD_CONFIG_INIT();
    ESP_ERROR_CHECK(hw_lcd_init(&lcd.display));
#if CONFIG_EXAMPLE_LCD_INTERFACE_ST77926
    /* Only portrait orientations (0 or 180 degrees) are built here. */
    lcd.render_alignment.x_pixels = 4;
    lcd.render_alignment.width_pixels = 4;
#endif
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
    await_frame(&s_builtin);
    if (s_builtin.confirmation) {
        reply_preview(s_builtin.confirmation, &s_builtin);
    } else {
        reply("ERR first-frame\n");
    }

    char line[48];
    size_t length = 0;
    for (;;) {
        char byte;
        if (!read_exact(&byte, 1, portMAX_DELAY)) {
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
