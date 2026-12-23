/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 *
 * SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT
 */

#include <inttypes.h>
#include <stdio.h>

#include "esp_check.h"
#include "esp_gsp_esp_lcd.h"
#include "esp_log.h"
#include "esp_pm.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "hw_init.h"

#include "bundle_gsp.h"

static const char *TAG = "gsp_light_sleep";

static void on_touch_activity(esp_gsp_handle_t ui, int32_t x, int32_t y,
                              bool pressed, void *ctx)
{
    (void)ui;
    (void)x;
    (void)y;
    xTaskNotify((TaskHandle_t)ctx, pressed, eSetValueWithOverwrite);
}

static esp_pm_lock_handle_t configure_power_management(void)
{
    esp_pm_lock_handle_t active_lock = NULL;
    esp_err_t err = esp_pm_lock_create(ESP_PM_NO_LIGHT_SLEEP, 0,
                                       "gsp_demo_active", &active_lock);
    if (err != ESP_OK) {
        ESP_LOGW(TAG, "Power management unavailable (%s)", esp_err_to_name(err));
        return NULL;
    }

    /* Keep touch responsive during active use. The example has a timed
     * wakeup, with no board-specific Light-sleep wake GPIO. */
    ESP_ERROR_CHECK(esp_pm_lock_acquire(active_lock));
    const esp_pm_config_t pm = {
        .max_freq_mhz = CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ,
        .min_freq_mhz = CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ,
        .light_sleep_enable = true,
    };
    err = esp_pm_configure(&pm);
    if (err != ESP_OK) {
        ESP_LOGW(TAG, "Automatic Light-sleep unavailable (%s)", esp_err_to_name(err));
        ESP_ERROR_CHECK(esp_pm_lock_release(active_lock));
        ESP_ERROR_CHECK(esp_pm_lock_delete(active_lock));
        return NULL;
    }
    return active_lock;
}

static esp_err_t resume_ui(esp_gsp_esp_lcd_pause_t *pause, esp_gsp_handle_t *out_ui)
{
    esp_err_t err = esp_gsp_esp_lcd_resume_paused(pause, out_ui);
    if (err != ESP_OK) {
        ESP_LOGW(TAG, "Resume failed (%s), retrying once", esp_err_to_name(err));
        vTaskDelay(pdMS_TO_TICKS(100));
        err = esp_gsp_esp_lcd_resume_paused(pause, out_ui);
    }
    return err;
}

static esp_err_t wait_in_standby(esp_gsp_esp_lcd_pause_t *pause,
                                 esp_gsp_esp_lcd_config_t *lcd,
                                 esp_pm_lock_handle_t active_lock,
                                 TickType_t wait_ticks, int64_t *out_wait_ms)
{
#if CONFIG_EXAMPLE_LCD_INTERFACE_MIPI_DSI
    ESP_RETURN_ON_ERROR(esp_gsp_esp_lcd_detach_paused(pause, 1000), TAG, "Detach display");
    ESP_RETURN_ON_ERROR(hw_lcd_deinit_mipi(), TAG, "Release DSI");
#else
    (void)pause;
    (void)lcd;
#endif
    const int64_t start_us = esp_timer_get_time();
    ESP_ERROR_CHECK(esp_pm_lock_release(active_lock));
    vTaskDelay(wait_ticks);
    ESP_ERROR_CHECK(esp_pm_lock_acquire(active_lock));
    *out_wait_ms = (esp_timer_get_time() - start_us) / 1000;
#if CONFIG_EXAMPLE_LCD_INTERFACE_MIPI_DSI
    ESP_RETURN_ON_ERROR(hw_lcd_init(&lcd->display), TAG, "Initialize display");
    ESP_RETURN_ON_ERROR(esp_gsp_esp_lcd_rebind_paused(pause, lcd), TAG, "Rebind display");
#endif
    return ESP_OK;
}

void app_main(void)
{
    esp_gsp_esp_lcd_config_t lcd = ESP_GSP_ESP_LCD_CONFIG_INIT();
    ESP_ERROR_CHECK(hw_lcd_init(&lcd.display));
#if CONFIG_EXAMPLE_LCD_INTERFACE_ST77926
    /* ST77926 transfers groups of four physical pixels in X. */
    lcd.render_alignment.x_pixels = 4;
    lcd.render_alignment.width_pixels = 4;
#endif
    if (hw_touch_init(&lcd.touch) != ESP_OK) {
        lcd.touch = NULL;
        ESP_LOGW(TAG, "Touch unavailable, using the standby timer");
    }

    esp_pm_lock_handle_t active_lock = configure_power_management();
    esp_gsp_config_t config = gsp_bundle_config();
    esp_gsp_handle_t ui = NULL;
    ESP_ERROR_CHECK(esp_gsp_esp_lcd_start(&config, &lcd, &ui));
    ESP_ERROR_CHECK(esp_gsp_esp_lcd_set_event_driven_idle(ui, true));
    if (active_lock == NULL) {
        return;
    }
    if (lcd.touch != NULL) {
        ESP_ERROR_CHECK(esp_gsp_set_pointer_observer(ui, on_touch_activity,
                        xTaskGetCurrentTaskHandle()));
    }

    const TickType_t idle_ticks = pdMS_TO_TICKS(CONFIG_GSP_SLEEP_EXAMPLE_IDLE_MS);
    const TickType_t standby_ticks = pdMS_TO_TICKS(CONFIG_GSP_SLEEP_EXAMPLE_STANDBY_MS);
    uint32_t resumes = 0;
    uint32_t touch_down = 0;
    esp_gsp_esp_lcd_pause_t *pause = NULL;
    for (;;) {
        if (xTaskNotifyWait(0, 0, &touch_down, touch_down ? portMAX_DELAY : idle_ticks) == pdTRUE) {
            continue;
        }

        esp_err_t err = esp_gsp_esp_lcd_prepare_sleep(ui, 1000, &pause);
        if (err != ESP_OK) {
            ESP_LOGW(TAG, "Pause failed (%s)", esp_err_to_name(err));
            if (pause == NULL) {
                continue;
            }
        }
        const bool standby = err == ESP_OK &&
                             xTaskNotifyWait(0, 0, &touch_down, 0) == pdFALSE;
        int64_t wait_ms = 0;
        if (standby) {
            err = wait_in_standby(pause, &lcd, active_lock, standby_ticks, &wait_ms);
            if (err != ESP_OK) {
                ESP_LOGE(TAG, "Standby transition failed (%s)", esp_err_to_name(err));
                break;
            }
        }
        err = resume_ui(pause, &ui);
        if (err != ESP_OK) {
            ESP_LOGE(TAG, "Could not resume the UI (%s)", esp_err_to_name(err));
            break;
        }
        pause = NULL;
        /* A release can occur while GSP is paused and input is disconnected. */
        touch_down = 0;
        if (!standby) {
            continue;
        }
        char label[32];
        snprintf(label, sizeof(label), "UI resumes: %" PRIu32, ++resumes);
        esp_gsp_err_t status = gsp_sleep_resumes_set_text(ui, label);
        if (status != ESP_GSP_OK) {
            ESP_LOGW(TAG, "Could not update the resume count (%d)", (int)status);
        }
        ESP_LOGI(TAG, "UI resumed after a %" PRId64 " ms standby wait", wait_ms);
#if CONFIG_PM_PROFILING
        if (resumes == 1U) {
            (void)esp_pm_dump_locks(stdout);
        }
#endif
    }

    /* A failed transition still owns the token. Stop GSP before touching
     * the board handles. Keep the owner task and lock if cleanup fails. */
    esp_err_t err = esp_gsp_esp_lcd_stop_paused(pause);
#if CONFIG_EXAMPLE_LCD_INTERFACE_MIPI_DSI
    if (err == ESP_OK) {
        err = hw_lcd_deinit_mipi();
    }
#endif
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "Reset needed to clear the display failure (%s)", esp_err_to_name(err));
        vTaskSuspend(NULL);
        return;
    }
    ESP_LOGE(TAG, "Standby example stopped");
    ESP_ERROR_CHECK(esp_pm_lock_release(active_lock));
    ESP_ERROR_CHECK(esp_pm_lock_delete(active_lock));
}
