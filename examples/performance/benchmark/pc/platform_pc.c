/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 *
 * SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT
 */
#include "gsp_sim_bridge.h"
#include "bench_apps.h"

static void *timer;

static void preview(esp_gsp_handle_t ui, void *ctx)
{
    (void)ctx;
    bench_apps_preview(ui, 800, 480, false);
}

esp_gsp_err_t gsp_bridge_app_init(esp_gsp_handle_t ui)
{
    timer = esp_gsp_timer_create(ui, 16, preview, NULL);
    return timer ? ESP_GSP_OK : ESP_GSP_ERR_NO_MEM;
}

void gsp_bridge_app_deinit(esp_gsp_handle_t ui)
{
    if (timer) {
        (void)esp_gsp_timer_delete(ui, timer);
    }
    timer = NULL;
    bench_apps_preview_reset();
}
