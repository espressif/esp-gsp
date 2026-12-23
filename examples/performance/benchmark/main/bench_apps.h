/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT
 */
#pragma once

#include "esp_gsp.h"

enum {
#define BENCH_CASE(...)
#define RETIRED(...)
#define APP(id, title, rate, lv, ew) CASE_##id,
#include "bench_cases.inc"
#undef BENCH_CASE
    CASE_COUNT
};

#ifdef ESP_PLATFORM
void bench_apps_enter(esp_gsp_handle_t ui, unsigned index, int width, int height, bool measured);
void bench_apps_start(esp_gsp_handle_t ui);
void bench_apps_tick(esp_gsp_handle_t ui, int64_t elapsed_us);
bool bench_apps_finish(esp_gsp_handle_t ui, uint32_t frames, uint64_t wall_us,
                       uint64_t render_us, uint64_t submit_us, bool cpu_valid);
void bench_apps_leave(esp_gsp_handle_t ui);
#else
void bench_apps_preview(esp_gsp_handle_t ui, int width, int height, bool rgb888);
void bench_apps_preview_reset(void);
#endif
