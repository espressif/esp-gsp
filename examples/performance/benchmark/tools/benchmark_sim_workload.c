/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 *
 * SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT
 */

#include "bench_workload.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define GSP_BUNDLE_ENABLE_LEGACY_NAMES 1
#ifndef BENCH_BUNDLE_HEADER
#define BENCH_BUNDLE_HEADER "bundle_gsp.h"
#endif
#include BENCH_BUNDLE_HEADER

#include "gsp/format/gsp_common_format.h"
#include "gsp/gsp_app.h"
#include "gsp/gsp_context.h"
#include "gsp_app_port.h"

static gsp_app_t *s_app;
static bench_workload_t s_workload;
static bool s_drawer_ready;
static bool s_tab_ready;

/* The deployable simulator binds Grid and MessageList fixtures. */
static void preview_components(esp_gsp_handle_t ui, void *user_ctx)
{
    (void)user_ctx;
    bool visible = false;
    if (!s_drawer_ready && esp_gsp_get_visible(ui, GSP_BIND_P_DRAWER, &visible) == ESP_GSP_OK && visible) {
        s_drawer_ready = esp_gsp_drawer_open(ui, GSP_OBJ_KEY_QUICK_DRAWER, false) == ESP_GSP_OK;
    }
    const char *state = getenv("GSP_BENCH_PREVIEW_STATE");
    if (!s_tab_ready && state != NULL && strcmp(state, "default") != 0 &&
            esp_gsp_get_visible(ui, GSP_BIND_P_COMPOSITES, &visible) == ESP_GSP_OK && visible) {
        bool keyboard = strcmp(state, "keyboard") == 0;
        s_tab_ready = esp_gsp_page_flow_set_page(ui, GSP_OBJ_KEY_BENCH_TABS, keyboard ? 1 : 2, false) == ESP_GSP_OK;
        (void)esp_gsp_set_text(ui, GSP_BIND_KT0, "GSP / keyboard input preview");
        (void)gsp_bench_bench_modal_set_visible(ui, !keyboard);
    }
}

void gsp_sim_application_reset(void)
{
    if (s_workload.vectors[7].updates) {
        printf("gsp_sim: eyes open=%lu closed=%lu errors=%lu\n", (unsigned long)s_workload.eyes_open,
               (unsigned long)s_workload.eyes_closed, (unsigned long)s_workload.vectors[7].errors);
    }
    static const char *const names[] = {"P_VECTOR_SIZE", "P_VECTOR_ROTATE", "P_VECTOR_TINT", "P_VECTOR_MORPH",
                                        "P_VECTOR_MOVE", "P_VECTOR_FIT", "P_VECTOR_STYLE", "P_VECTOR_EYES"
                                       };
    for (unsigned index = 0; index < 8; ++index) {
        const bench_vector_stats_t *stats = &s_workload.vectors[index];
        if (stats->updates != 0) {
            printf("gsp_sim: vector[%s] updates=%lu commands=%lu errors=%lu\n",
                   names[index], (unsigned long)stats->updates,
                   (unsigned long)stats->commands, (unsigned long)stats->errors);
        }
    }
    memset(s_workload.vectors, 0, sizeof(s_workload.vectors));
    s_app = NULL;
    s_drawer_ready = false;
    s_tab_ready = false;
}

void gsp_sim_application_setup(gsp_app_t *app)
{
    if (app == NULL || app == s_app) {
        return;
    }
    gsp_context_t *context = gsp_app_current_context(app);
    if (context == NULL) {
        return;
    }
    s_app = app;
    const char *preview = getenv("GSP_BENCH_RESULTS_PREVIEW");
    if (preview != NULL && preview[0] == '1') {
        static const uint16_t names[] = {
            GSP_BIND_RESULT_NAME0, GSP_BIND_RESULT_NAME1, GSP_BIND_RESULT_NAME2,
            GSP_BIND_RESULT_NAME3, GSP_BIND_RESULT_NAME4, GSP_BIND_RESULT_NAME5,
        };
        static const uint16_t values[] = {
            GSP_BIND_RESULT_VALUE0, GSP_BIND_RESULT_VALUE1, GSP_BIND_RESULT_VALUE2,
            GSP_BIND_RESULT_VALUE3, GSP_BIND_RESULT_VALUE4, GSP_BIND_RESULT_VALUE5,
        };
        static const uint16_t fps[] = {
            GSP_BIND_RESULT_FPS0, GSP_BIND_RESULT_FPS1, GSP_BIND_RESULT_FPS2,
            GSP_BIND_RESULT_FPS3, GSP_BIND_RESULT_FPS4, GSP_BIND_RESULT_FPS5,
        };
        static const char *labels[] = {
            "fade through black", "image rotation", "dropdown select",
            "blend load x64", "clock needles", "render storm",
        };
        esp_gsp_handle_t ui = gsp_app_handle(app);
        (void)esp_gsp_set_text(ui, GSP_BIND_RESULT_TITLE, "PREVIEW / NOT A SCORE");
        for (size_t row = 0; row < 6; ++row) {
            (void)esp_gsp_set_text(ui, names[row], labels[row]);
            (void)esp_gsp_set_text(ui, fps[row], "123.4");
            (void)esp_gsp_set_text(ui, values[row], "R 123.4 ms\nS 123.4 ms");
        }
    }
    bench_workload_init(
        &s_workload,
        context->scene.color_profile ==
        GSP_FORMAT_COMMON_PIXEL_FORMAT_RGB888);
    const char *visual = getenv("GSP_BENCH_VISUAL_PREVIEW");
    const bool visual_enabled = visual != NULL && visual[0] == '1';
    const struct {
        uint32_t period_ms;
        esp_gsp_timer_cb_t callback;
        void *ctx;
    } timer_setup[] = {
        {1000, bench_workload_drive_tweens, &s_workload},
        {16, bench_workload_drive_vectors, &s_workload},
        {100, bench_workload_drive_eyes, &s_workload},
        {16, preview_components, NULL}, /* Only for visual previews. */
    };
    void *timers[sizeof(timer_setup) / sizeof(timer_setup[0])];
    const size_t timer_count = sizeof(timers) / sizeof(timers[0]) - (visual_enabled ? 0 : 1);
    esp_gsp_handle_t ui = gsp_app_handle(app);
    for (size_t index = 0; index < timer_count; ++index) {
        timers[index] = esp_gsp_timer_create(ui, timer_setup[index].period_ms,
                                             timer_setup[index].callback, timer_setup[index].ctx);
        if (timers[index] == NULL) {
            for (size_t previous = 0; previous < index; ++previous) {
                esp_gsp_timer_delete(ui, timers[previous]);
            }
            fprintf(stderr, "gsp_sim: benchmark requires %zu available timer slots\n", timer_count);
            return;
        }
    }
    if (visual_enabled) {
        printf("gsp_sim: benchmark visual fixtures enabled (not hardware workload)\n");
    }
    printf("gsp_sim: benchmark tween workload enabled (%s)\n",
           s_workload.rgb888 ? "RGB888" : "RGB565");
}
