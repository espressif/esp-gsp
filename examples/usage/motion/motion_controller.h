/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT
 */
#pragma once

#include <stddef.h>
#include "motion_actions.h"

typedef enum { MOTION_IDLE, MOTION_LISTENING, MOTION_SPEAKING } motion_state_t;

/* Keep one instance per UI. Call from the application's UI/audio worker. */
typedef struct {
    motion_state_t state;
    unsigned level;
} motion_controller_t;

static inline esp_gsp_err_t motion_set_state(esp_gsp_handle_t ui, motion_controller_t *controller,
        motion_state_t state)
{
    if (!controller || (unsigned)state > MOTION_SPEAKING) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    esp_gsp_err_t ret;
    if (state != MOTION_SPEAKING) {
        ret = gsp_motion_timeline_speech_set_progress(ui, 0);
        if (ret != ESP_GSP_OK) {
            return ret;
        }
        controller->level = 0;
    }
    switch (state) {
    case MOTION_SPEAKING: ret = gsp_motion_timeline_speaking_apply(ui); break;
    case MOTION_LISTENING: ret = gsp_motion_timeline_listening_apply(ui); break;
    default: ret = gsp_motion_timeline_idle_apply(ui); break;
    }
    if (ret == ESP_GSP_OK) {
        controller->state = state;
    }
    return ret;
}

/* One 20 ms block of signed mono PCM from playback. Adjust the gain and
 * release for the voice. Silence decays to exactly zero. */
static inline esp_gsp_err_t motion_feed_pcm(esp_gsp_handle_t ui, motion_controller_t *controller,
        const int16_t *samples, size_t count)
{
    if (!controller || !samples || !count) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    if (controller->state != MOTION_SPEAKING) {
        return ESP_GSP_OK;
    }
    uint64_t total = 0;
    for (size_t i = 0; i < count; ++i) {
        int32_t value = samples[i];
        total += (uint32_t)(value < 0 ? -value : value);
    }
    unsigned level = (unsigned)(total / count) * 100U / 8192U;
    if (level > 100U) {
        level = 100U;
    }
    if (level < controller->level) {
        level = controller->level - (controller->level - level + 2U) / 3U;
    }
    if (level == controller->level) {
        return ESP_GSP_OK;
    }
    esp_gsp_err_t ret = gsp_motion_timeline_speech_set_progress(ui, level);
    if (ret == ESP_GSP_OK) {
        controller->level = level;
    }
    return ret;
}
