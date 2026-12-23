/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 *
 * SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT
 */
#include "transport.h"
#include "esp_gsp_debug.h"
#include "esp_gsp_extension.h"
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

bool esp_gsp_heap_stats(esp_gsp_heap_stats_t *out_stats)
{
    if (out_stats) {
        memset(out_stats, 0, sizeof(*out_stats));
    }
    return false;
}

/* The bridge only sees published frames. Match each debug API's documented
 * unavailable result without fabricating renderer or device measurements. */
bool esp_gsp_image_memory_stats(esp_gsp_image_memory_stats_t *out_stats,
                                size_t stats_size)
{
    (void)out_stats;
    (void)stats_size;
    return false;
}

bool esp_gsp_update_error_stats(esp_gsp_handle_t ui,
                                esp_gsp_update_error_stats_t *out_stats,
                                size_t stats_size)
{
    (void)ui;
    (void)out_stats;
    (void)stats_size;
    return false;
}

bool esp_gsp_property_stats(esp_gsp_handle_t ui, esp_gsp_property_stats_t *out_stats,
                            size_t stats_size)
{
    (void)ui;
    if (out_stats && stats_size >= sizeof(uint32_t)) {
        memset(out_stats, 0, stats_size);
        out_stats->struct_size = (uint16_t)(stats_size < sizeof(*out_stats) ?
                                            stats_size : sizeof(*out_stats));
    }
    return false;
}

#define UNAVAILABLE_STATS(name) \
    void esp_gsp_##name##_stats(esp_gsp_handle_t ui, esp_gsp_##name##_stats_t *out_stats) \
    { \
        (void)ui; \
        if (out_stats) { \
            memset(out_stats, 0, sizeof(*out_stats)); \
        } \
    }
UNAVAILABLE_STATS(transition)
UNAVAILABLE_STATS(drag_snapshot)
UNAVAILABLE_STATS(region)
UNAVAILABLE_STATS(media)
#undef UNAVAILABLE_STATS

void esp_gsp_render_phases(esp_gsp_handle_t ui, uint64_t *out_render_us,
                           uint64_t *out_submit_us)
{
    (void)ui;
    if (out_render_us) {
        *out_render_us = 0;
    }
    if (out_submit_us) {
        *out_submit_us = 0;
    }
}

void esp_gsp_service_stats(esp_gsp_handle_t ui, uint32_t *out_iterations,
                           uint64_t *out_service_us, uint32_t *out_commands)
{
    (void)ui;
    if (out_iterations) {
        *out_iterations = 0;
    }
    if (out_service_us) {
        *out_service_us = 0;
    }
    if (out_commands) {
        *out_commands = 0;
    }
}

void esp_gsp_render_stats(esp_gsp_handle_t ui, uint32_t *out_frames,
                          uint64_t *out_busy_us)
{
    if (out_busy_us != NULL) {
        *out_busy_us = 0;
    }
    if (out_frames == NULL) {
        return;
    }
    *out_frames = 0;
    if (ui != NULL) {
        char *reply = bridge_rpc(ui, "frame_info", "{}");
        int64_t seq = reply ? bridge_json_number(reply, "seq", 0) : 0;
        if (seq > 0) {
            *out_frames = (uint32_t)seq;
        }
        free(reply);
    }
}

uint32_t esp_gsp_frame_count(esp_gsp_handle_t ui)
{
    uint32_t frames;
    esp_gsp_render_stats(ui, &frames, NULL);
    return frames;
}

static esp_gsp_err_t pair(esp_gsp_handle_t ui, const char *method,
                          const char *key, uint32_t id, const char *name, int64_t value)
{
    char params[160];
    snprintf(params, sizeof(params), "{\"%s\":%" PRIu32 ",\"%s\":%" PRId64 "}", key, id, name, value);
    return bridge_command(ui, method, params);
}

static esp_gsp_err_t single(esp_gsp_handle_t ui, const char *method,
                            const char *key, uint32_t value)
{
    char params[96];
    snprintf(params, sizeof(params), "{\"%s\":%" PRIu32 "}", key, value);
    return bridge_command(ui, method, params);
}

esp_gsp_err_t esp_gsp_set_value(esp_gsp_handle_t ui, uint16_t bind, int32_t value)
{
    return pair(ui, "set_value", "bind_id", bind, "value", value);
}
esp_gsp_err_t esp_gsp_set_color(esp_gsp_handle_t ui, uint16_t bind, uint32_t value)
{
    return pair(ui, "set_color", "bind_id", bind, "color", value);
}
esp_gsp_err_t esp_gsp_set_visible(esp_gsp_handle_t ui, uint16_t bind, bool value)
{
    char params[96];
    snprintf(params, sizeof(params), "{\"bind_id\":%u,\"visible\":%s}", bind, value ? "true" : "false");
    return bridge_command(ui, "set_visible", params);
}
static esp_gsp_err_t text_command(esp_gsp_handle_t ui, const char *method, const char *key, uint32_t id, const char *text)
{
    if (!text) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    char *quoted = bridge_json_quote(text);
    if (!quoted) {
        return ESP_GSP_ERR_NO_MEM;
    }
    size_t size = strlen(quoted) + 96;
    char *params = malloc(size);
    if (!params) {
        free(quoted);
        return ESP_GSP_ERR_NO_MEM;
    }
    snprintf(params, size, "{\"%s\":%" PRIu32 ",\"text\":%s}", key, id, quoted);
    esp_gsp_err_t rc = bridge_command(ui, method, params);
    free(params); free(quoted); return rc;
}
esp_gsp_err_t esp_gsp_set_text(esp_gsp_handle_t ui, uint16_t bind, const char *text)
{
    return text_command(ui, "set_text", "bind_id", bind, text);
}

esp_gsp_widget_t esp_gsp_widget_create(esp_gsp_handle_t ui, uint16_t template_id,
                                       int16_t x, int16_t y)
{
    if (!ui || !bridge_widget_enabled(ui)) {
        return ESP_GSP_WIDGET_NONE;
    }
    char params[128];
    snprintf(params, sizeof(params), "{\"template_id\":%u,\"x\":%d,\"y\":%d}", template_id, x, y);
    char *reply = bridge_rpc(ui, "widget_create", params);
    int64_t widget = reply ? bridge_json_number(reply, "widget", ESP_GSP_WIDGET_NONE) : ESP_GSP_WIDGET_NONE;
    free(reply);
    return widget >= 0 && widget <= UINT16_MAX ? (esp_gsp_widget_t)widget : ESP_GSP_WIDGET_NONE;
}

static esp_gsp_err_t widget_command(esp_gsp_handle_t ui, const char *method,
                                    esp_gsp_widget_t widget, const char *suffix)
{
    if (!ui || widget == ESP_GSP_WIDGET_NONE) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    if (!bridge_widget_enabled(ui)) {
        return ESP_GSP_ERR_NOT_SUPPORTED;
    }
    size_t size = strlen(suffix) + 64;
    char *params = malloc(size);
    if (!params) {
        return ESP_GSP_ERR_NO_MEM;
    }
    snprintf(params, size, "{\"widget\":%u%s}", widget, suffix);
    esp_gsp_err_t rc = bridge_command(ui, method, params);
    free(params);
    return rc;
}

esp_gsp_err_t esp_gsp_widget_destroy(esp_gsp_handle_t ui, esp_gsp_widget_t widget)
{
    return widget_command(ui, "widget_destroy", widget, "");
}
esp_gsp_err_t esp_gsp_widget_set_value(esp_gsp_handle_t ui, esp_gsp_widget_t widget, uint16_t slot, uint32_t value)
{
    char s[96];
    snprintf(s, sizeof(s), ",\"slot\":%u,\"value\":%" PRIu32, slot, value);
    return widget_command(ui, "widget_set_value", widget, s);
}
esp_gsp_err_t esp_gsp_widget_set_color(esp_gsp_handle_t ui, esp_gsp_widget_t widget, uint16_t slot, uint32_t color)
{
    char s[96];
    snprintf(s, sizeof(s), ",\"slot\":%u,\"color\":%" PRIu32, slot, color);
    return widget_command(ui, "widget_set_color", widget, s);
}
esp_gsp_err_t esp_gsp_widget_set_text(esp_gsp_handle_t ui, esp_gsp_widget_t widget, uint16_t slot, const char *text)
{
    if (!text) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    char *quoted = bridge_json_quote(text); if (!quoted) return ESP_GSP_ERR_NO_MEM;
    size_t n = strlen(quoted) + 96; char *s = malloc(n); if (!s) {
        free(quoted);
        return ESP_GSP_ERR_NO_MEM;
    }
    snprintf(s, n, ",\"slot\":%u,\"text\":%s", slot, quoted);
    esp_gsp_err_t rc = widget_command(ui, "widget_set_text", widget, s); free(s); free(quoted); return rc;
}
esp_gsp_err_t esp_gsp_widget_value(esp_gsp_handle_t ui, esp_gsp_widget_t widget, uint32_t value)
{
    return esp_gsp_widget_set_value(ui, widget, UINT16_MAX, value);
}
esp_gsp_err_t esp_gsp_widget_color(esp_gsp_handle_t ui, esp_gsp_widget_t widget, uint32_t color)
{
    return esp_gsp_widget_set_color(ui, widget, UINT16_MAX, color);
}
esp_gsp_err_t esp_gsp_widget_text(esp_gsp_handle_t ui, esp_gsp_widget_t widget, const char *text)
{
    return esp_gsp_widget_set_text(ui, widget, UINT16_MAX, text);
}
esp_gsp_err_t esp_gsp_widget_set_visible(esp_gsp_handle_t ui, esp_gsp_widget_t widget, bool visible)
{
    return widget_command(ui, "widget_set_visible", widget, visible ? ",\"visible\":true" : ",\"visible\":false");
}
esp_gsp_err_t esp_gsp_widget_set_position(esp_gsp_handle_t ui, esp_gsp_widget_t widget, int16_t x, int16_t y)
{
    char s[96];
    snprintf(s, sizeof(s), ",\"x\":%d,\"y\":%d", x, y);
    return widget_command(ui, "widget_set_position", widget, s);
}
esp_gsp_err_t esp_gsp_widget_animate(esp_gsp_handle_t ui, esp_gsp_widget_t widget, int32_t from,
                                     int32_t to, uint32_t duration_ms, esp_gsp_ease_t ease)
{
    char s[160];
    snprintf(s, sizeof(s), ",\"from\":%" PRId32 ",\"to\":%" PRId32 ",\"duration_ms\":%" PRIu32 ",\"ease\":%u", from, to, duration_ms, (unsigned)ease);
    return widget_command(ui, "widget_animate", widget, s);
}

static esp_gsp_err_t chart_validate(const esp_gsp_chart_series_t *series)
{
    return series && series->point_binds && series->capacity >= 2 &&
           series->capacity <= ESP_GSP_CHART_MAX_POINTS &&
           series->plot_top <= series->plot_bottom &&
           series->value_min < series->value_max ? ESP_GSP_OK : ESP_GSP_ERR_INVALID_ARG;
}

esp_gsp_err_t esp_gsp_chart_set_series(esp_gsp_handle_t ui,
                                       const esp_gsp_chart_series_t *series, const int32_t *values, size_t count)
{
    if (!ui || chart_validate(series) != ESP_GSP_OK || !values || count != series->capacity) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    size_t size = 256U + count * 32U;
    char *params = malloc(size);
    if (!params) {
        return ESP_GSP_ERR_NO_MEM;
    }
    int n = snprintf(params, size,
                     "{\"scene_content_id\":%" PRIu32 ",\"plot_top\":%d,\"plot_bottom\":%d,"
                     "\"value_min\":%" PRId32 ",\"value_max\":%" PRId32 ",\"point_binds\":[",
                     series->scene_content_id, series->plot_top, series->plot_bottom,
                     series->value_min, series->value_max);
    for (size_t i = 0; i < count && n > 0 && (size_t)n < size; ++i) {
        n += snprintf(params + n, size - (size_t)n, "%s%u", i ? "," : "", series->point_binds[i]);
    }
    if (n > 0 && (size_t)n < size) {
        n += snprintf(params + n, size - (size_t)n, "],\"values\":[");
    }
    for (size_t i = 0; i < count && n > 0 && (size_t)n < size; ++i) {
        n += snprintf(params + n, size - (size_t)n, "%s%" PRId32, i ? "," : "", values[i]);
    }
    if (n <= 0 || (size_t)n >= size || snprintf(params + n, size - (size_t)n, "]}") >= (int)(size - (size_t)n)) {
        free(params); return ESP_GSP_ERR_INVALID_SIZE;
    }
    esp_gsp_err_t rc = bridge_command(ui, "chart_set_series", params); free(params); return rc;
}

esp_gsp_err_t esp_gsp_chart_append(esp_gsp_handle_t ui,
                                   const esp_gsp_chart_series_t *series, int32_t value)
{
    if (!ui || chart_validate(series) != ESP_GSP_OK) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    size_t size = 224U + (size_t)series->capacity * 8U; char *params = malloc(size);
    if (!params) {
        return ESP_GSP_ERR_NO_MEM;
    }
    int n = snprintf(params, size, "{\"scene_content_id\":%" PRIu32 ",\"plot_top\":%d,\"plot_bottom\":%d,\"value_min\":%" PRId32 ",\"value_max\":%" PRId32 ",\"value\":%" PRId32 ",\"point_binds\":[", series->scene_content_id, series->plot_top, series->plot_bottom, series->value_min, series->value_max, value);
    for (size_t i = 0; i < series->capacity && n > 0 && (size_t)n < size; ++i) {
        n += snprintf(params + n, size - (size_t)n, "%s%u", i ? "," : "", series->point_binds[i]);
    }
    if (n <= 0 || (size_t)n >= size || snprintf(params + n, size - (size_t)n, "]}") >= (int)(size - (size_t)n)) {
        free(params);
        return ESP_GSP_ERR_INVALID_SIZE;
    }
    esp_gsp_err_t rc = bridge_command(ui, "chart_append", params); free(params); return rc;
}
esp_gsp_err_t esp_gsp_component_set_text(esp_gsp_handle_t ui, gsp_component_key_t key, const char *text)
{
    return text_command(ui, "component_set_text", "component_key", key, text);
}

/* Reject malformed wire text before sending JSON. The SDK validates again in
 * the WASI/device runtime; invalid native bytes must not become RPC timeouts. */
static bool dropdown_valid_utf8(const char *text, size_t size)
{
    const uint8_t *bytes = (const uint8_t *)text;
    for (size_t at = 0; at < size;) {
        uint8_t lead = bytes[at++];
        if (lead < 0x80) {
            continue;
        }
        unsigned tail = lead >= 0xc2 && lead <= 0xdf ? 1 :
                        lead >= 0xe0 && lead <= 0xef ? 2 :
                        lead >= 0xf0 && lead <= 0xf4 ? 3 : 0;
        if (tail == 0 || tail > size - at) {
            return false;
        }
        uint8_t first = bytes[at];
        if ((lead == 0xe0 && first < 0xa0) || (lead == 0xed && first > 0x9f) ||
                (lead == 0xf0 && first < 0x90) || (lead == 0xf4 && first > 0x8f)) {
            return false;
        }
        for (unsigned i = 0; i < tail; ++i) {
            if ((bytes[at++] & 0xc0) != 0x80) {
                return false;
            }
        }
    }
    return true;
}

esp_gsp_err_t esp_gsp_dropdown_set_options_text(esp_gsp_handle_t ui,
        gsp_component_key_t key, const char *const *options, size_t count)
{
    if (ui == NULL) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    if (!bridge_dropdown_text_enabled(ui)) {
        return ESP_GSP_ERR_NOT_SUPPORTED;
    }
    if (options == NULL || count == 0 || count >= UINT16_MAX) {
        return ESP_GSP_ERR_INVALID_SIZE;
    }
    char **quoted = calloc(count, sizeof(*quoted));
    if (quoted == NULL) {
        return ESP_GSP_ERR_NO_MEM;
    }
    esp_gsp_err_t result = ESP_GSP_OK;
    size_t bytes = 96;
    for (size_t i = 0; i < count; ++i) {
        if (options[i] == NULL) {
            result = ESP_GSP_ERR_INVALID_ARG;
            break;
        }
        size_t length = 0;
        while (length <= UINT16_MAX && options[i][length] != '\0') {
            ++length;
        }
        if (length > UINT16_MAX) {
            result = ESP_GSP_ERR_INVALID_SIZE;
            break;
        }
        if (!dropdown_valid_utf8(options[i], length)) {
            result = ESP_GSP_ERR_INVALID_ARG;
            break;
        }
        quoted[i] = bridge_json_quote(options[i]);
        if (quoted[i] == NULL) {
            result = ESP_GSP_ERR_NO_MEM;
            break;
        }
        size_t size = strlen(quoted[i]) + 1U;
        if (size > SIZE_MAX - bytes) {
            result = ESP_GSP_ERR_INVALID_SIZE;
            break;
        }
        bytes += size;
    }
    char *params = result == ESP_GSP_OK ? malloc(bytes) : NULL;
    if (result == ESP_GSP_OK && params == NULL) {
        result = ESP_GSP_ERR_NO_MEM;
    }
    if (result == ESP_GSP_OK) {
        size_t at = (size_t)snprintf(params, bytes, "{\"component_key\":%" PRIu32 ",\"options\":[", key);
        for (size_t i = 0; i < count; ++i) {
            if (i != 0) {
                params[at++] = ',';
            }
            size_t size = strlen(quoted[i]); memcpy(params + at, quoted[i], size); at += size;
        }
        memcpy(params + at, "]}", 3);
    }
    for (size_t i = 0; i < count; ++i) {
        free(quoted[i]);
    }
    free(quoted);
    if (result == ESP_GSP_OK) {
        result = bridge_command(ui, "dropdown_set_options_text", params);
    }
    free(params);
    return result;
}

esp_gsp_err_t esp_gsp_dropdown_get_option_count(esp_gsp_handle_t ui,
        gsp_component_key_t key, size_t *out_count)
{
    if (ui == NULL || out_count == NULL) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    if (!bridge_dropdown_text_enabled(ui)) {
        return ESP_GSP_ERR_NOT_SUPPORTED;
    }
    char params[64]; snprintf(params, sizeof(params), "{\"component_key\":%" PRIu32 "}", key);
    char *reply = bridge_rpc(ui, "dropdown_get_option_count", params);
    if (reply == NULL) {
        return ESP_GSP_FAIL;
    }
    esp_gsp_err_t result = (esp_gsp_err_t)bridge_json_number(reply, "result_code", ESP_GSP_FAIL);
    int64_t count = bridge_json_number(reply, "count", -1); free(reply);
    if (result == ESP_GSP_OK) {
        if (count < 0 || count > UINT16_MAX) {
            return ESP_GSP_FAIL;
        }
        *out_count = (size_t)count;
    }
    return result;
}

esp_gsp_err_t esp_gsp_dropdown_get_option_text(esp_gsp_handle_t ui,
        gsp_component_key_t key, uint16_t index, char *out_text, size_t capacity, size_t *out_size)
{
    if (ui == NULL || (out_text == NULL && (capacity != 0 || out_size == NULL))) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    if (!bridge_dropdown_text_enabled(ui)) {
        return ESP_GSP_ERR_NOT_SUPPORTED;
    }
    char params[128];
    if (out_text == NULL) {
        snprintf(params, sizeof(params), "{\"component_key\":%" PRIu32 ",\"index\":%u}", key, index);
    } else {
        snprintf(params, sizeof(params), "{\"component_key\":%" PRIu32 ",\"index\":%u,\"capacity\":%zu}",
                 key, index, capacity > UINT32_MAX ? (size_t)UINT32_MAX : capacity);
    }
    char *reply = bridge_rpc(ui, "dropdown_get_option_text", params);
    if (reply == NULL) {
        return ESP_GSP_FAIL;
    }
    esp_gsp_err_t result = (esp_gsp_err_t)bridge_json_number(reply, "result_code", ESP_GSP_FAIL);
    int64_t size = bridge_json_number(reply, "size", 0);
    if (result == ESP_GSP_OK || result == ESP_GSP_ERR_INVALID_SIZE) {
        if (size <= 0 || size > 65536) {
            free(reply);
            return ESP_GSP_FAIL;
        }
        if (out_size != NULL) {
            *out_size = (size_t)size;
        }
        if (result == ESP_GSP_OK && out_text != NULL) {
            if ((uint64_t)size > capacity) {
                result = ESP_GSP_ERR_INVALID_SIZE;
            } else {
                char *text = malloc((size_t)size);
                if (text == NULL) {
                    result = ESP_GSP_ERR_NO_MEM;
                } else if (!bridge_json_hex(reply, "utf8_hex", text, (size_t)size) || strlen(text) + 1U != (size_t)size) {
                    result = ESP_GSP_FAIL;
                } else {
                    memcpy(out_text, text, (size_t)size);
                }
                free(text);
            }
        }
    }
    free(reply);
    return result;
}

#define GETTER(name, type, op) \
esp_gsp_err_t name(esp_gsp_handle_t ui, uint16_t key, type *out) { \
    if (!out) return ESP_GSP_ERR_INVALID_ARG; \
    uint32_t args[8] = {key}, values[8]; \
    esp_gsp_err_t rc = bridge_scalar(ui, op, args, values); \
    if (rc == ESP_GSP_OK) *out = (type)values[0]; \
    return rc; \
}
GETTER(esp_gsp_get_value, int32_t, GSP_BRIDGE_GET_VALUE)
GETTER(esp_gsp_get_color, uint32_t, GSP_BRIDGE_GET_COLOR)
GETTER(esp_gsp_get_visible, bool, GSP_BRIDGE_GET_VISIBLE)
GETTER(esp_gsp_get_toggle, bool, GSP_BRIDGE_GET_TOGGLE)

#define COMPONENT_GETTER(name, type, op) \
esp_gsp_err_t name(esp_gsp_handle_t ui, gsp_component_key_t key, type *out) { \
    if (!out) return ESP_GSP_ERR_INVALID_ARG; \
    uint32_t args[8] = {key}, values[8]; \
    esp_gsp_err_t rc = bridge_scalar(ui, op, args, values); \
    if (rc == ESP_GSP_OK) *out = (type)values[0]; \
    return rc; \
}
COMPONENT_GETTER(esp_gsp_component_get_value, int32_t, GSP_BRIDGE_COMPONENT_GET_VALUE)
COMPONENT_GETTER(esp_gsp_component_get_color, uint32_t, GSP_BRIDGE_COMPONENT_GET_COLOR)
COMPONENT_GETTER(esp_gsp_component_get_visible, bool, GSP_BRIDGE_COMPONENT_GET_VISIBLE)
COMPONENT_GETTER(esp_gsp_component_get_checked, bool, GSP_BRIDGE_COMPONENT_GET_CHECKED)
COMPONENT_GETTER(esp_gsp_component_get_enabled, bool, GSP_BRIDGE_COMPONENT_GET_ENABLED)

/* Existing integer-property RPC is sufficient for the generated VALUE setter. */
esp_gsp_err_t esp_gsp_component_set_value(esp_gsp_handle_t ui, gsp_component_key_t key, int32_t value)
{
    char params[160];
    snprintf(params, sizeof(params), "{\"component_key\":%" PRIu32 ",\"property_key\":%" PRIu32 ",\"value\":%" PRId32 "}",
             key, GSP_PROPERTY_KEY_VALUE, value);
    return bridge_command(ui, "set_component_i32", params);
}
#define COMPONENT_SETTER(name, type, op) \
esp_gsp_err_t name(esp_gsp_handle_t ui, gsp_component_key_t key, type value) { \
    uint32_t args[8] = {key, (uint32_t)value}; return bridge_scalar(ui, op, args, NULL); \
}
COMPONENT_SETTER(esp_gsp_component_set_color, uint32_t, GSP_BRIDGE_COMPONENT_SET_COLOR)
COMPONENT_SETTER(esp_gsp_component_set_visible, bool, GSP_BRIDGE_COMPONENT_SET_VISIBLE)
COMPONENT_SETTER(esp_gsp_component_set_checked, bool, GSP_BRIDGE_COMPONENT_SET_CHECKED)
COMPONENT_SETTER(esp_gsp_component_set_enabled, bool, GSP_BRIDGE_COMPONENT_SET_ENABLED)

esp_gsp_err_t esp_gsp_component_set_position(esp_gsp_handle_t ui,
        gsp_component_key_t key, int32_t x, int32_t y)
{
    if (ui == NULL) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    uint32_t args[8] = {key, (uint32_t)x, (uint32_t)y};
    return bridge_scalar(ui, GSP_BRIDGE_COMPONENT_SET_POSITION, args, NULL);
}

esp_gsp_err_t esp_gsp_component_set_color_rgb888(esp_gsp_handle_t ui,
        gsp_component_key_t key, uint32_t rgb888)
{
    uint32_t args[8] = {key, rgb888};
    return bridge_scalar(ui, GSP_BRIDGE_COMPONENT_SET_COLOR_RGB888, args, NULL);
}

esp_gsp_err_t esp_gsp_component_set_property_color_rgb888(esp_gsp_handle_t ui,
        gsp_component_key_t component, gsp_property_key_t property, uint32_t rgb888)
{
    uint32_t args[8] = {component, property, rgb888};
    return bridge_scalar(ui, GSP_BRIDGE_COMPONENT_SET_PROPERTY_COLOR_RGB888, args, NULL);
}

COMPONENT_GETTER(esp_gsp_component_get_color_rgb888, uint32_t,
                 GSP_BRIDGE_COMPONENT_GET_COLOR_RGB888)

esp_gsp_err_t esp_gsp_set_press_feedback_enabled(esp_gsp_handle_t ui, bool enabled)
{
    uint32_t args[8] = {enabled};
    return bridge_scalar(ui, GSP_BRIDGE_SET_PRESS_FEEDBACK_ENABLED, args, NULL);
}

esp_gsp_err_t esp_gsp_component_get_info(esp_gsp_handle_t ui, gsp_component_key_t key, esp_gsp_component_info_t *out)
{
    if (!out) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    uint32_t args[8] = {key}, values[8];
    esp_gsp_err_t rc = bridge_scalar(ui, GSP_BRIDGE_COMPONENT_INFO, args, values);
    if (rc == ESP_GSP_OK) {
        out->key = key; out->kind = (gsp_component_kind_t)values[0];
        out->capabilities = values[1]; out->property_count = values[2];
    }
    return rc;
}

static uint32_t value_bits(const gsp_value_t *v)
{
    return v->type == GSP_VALUE_BOOL ? (uint32_t)v->data.boolean : v->data.u32;
}

esp_gsp_err_t esp_gsp_component_get_property(esp_gsp_handle_t ui, gsp_component_key_t key,
        gsp_property_key_t prop, gsp_value_t *out)
{
    if (!out) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    uint32_t args[8] = {key, prop}, values[8];
    esp_gsp_err_t rc = bridge_scalar(ui, GSP_BRIDGE_GET_PROPERTY, args, values);
    if (rc == ESP_GSP_OK) {
        out->type = (gsp_value_type_t)values[0];
        if (out->type == GSP_VALUE_BOOL) {
            out->data.boolean = values[1] != 0;
        } else {
            out->data.u32 = values[1];
        }
    }
    return rc;
}
esp_gsp_err_t esp_gsp_component_set_property(esp_gsp_handle_t ui, gsp_component_key_t key,
        gsp_property_key_t prop, const gsp_value_t *value)
{
    if (!value || value->type > GSP_VALUE_COLOR) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    if (value->type == GSP_VALUE_I32) {
        char params[160];
        snprintf(params, sizeof(params), "{\"component_key\":%" PRIu32 ",\"property_key\":%" PRIu32 ",\"value\":%" PRId32 "}",
                 key, prop, value->data.i32);
        return bridge_command(ui, "set_component_i32", params);
    }
    uint32_t args[8] = {key, prop, value->type, value_bits(value)};
    return bridge_scalar(ui, GSP_BRIDGE_SET_PROPERTY, args, NULL);
}

static esp_gsp_err_t component_batch(esp_gsp_handle_t ui, bool semantic, const void *entries, size_t count)
{
    const gsp_component_update_t *typed = semantic ? NULL : entries;
    const gsp_component_property_update_t *open = semantic ? entries : NULL;
    if (!ui || (count && !entries)) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    if (count > GSP_SIM_BRIDGE_BATCH_LIMIT) {
        return ESP_GSP_ERR_INVALID_SIZE;
    }
    if (!bridge_component_batch_enabled(ui)) {
        return ESP_GSP_ERR_NOT_SUPPORTED;
    }
    if (bridge_drawing(ui)) {
        return ESP_GSP_ERR_INVALID_STATE;
    }
    /* Four decimal uint32_t fields plus brackets and commas. */
    const size_t capacity = 64 + count * 48;
    char *params = malloc(capacity);
    if (!params) {
        return ESP_GSP_ERR_NO_MEM;
    }
    size_t pos = snprintf(params, capacity, "{\"semantic\":%s,\"entries\":[", semantic ? "true" : "false");
    for (size_t i = 0; i < count; ++i) {
        uint32_t key = open ? open[i].component : typed[i].key;
        uint32_t selector = open ? open[i].property : (uint32_t)typed[i].prop;
        const gsp_value_t *value = open ? &open[i].value : &typed[i].value;
        if ((!open && selector > GSP_COMPONENT_PROP_SELECTED) || (uint32_t)value->type > GSP_VALUE_COLOR) {
            free(params);
            return ESP_GSP_ERR_INVALID_ARG;
        }
        int n = snprintf(params + pos, capacity - pos,
                         "%s[%" PRIu32 ",%" PRIu32 ",%" PRIu32 ",%" PRIu32 "]",
                         i ? "," : "", key, selector, (uint32_t)value->type, value_bits(value));
        if (n < 0 || (size_t)n + 3 > capacity - pos) {
            free(params);
            return ESP_GSP_ERR_INVALID_SIZE;
        }
        pos += (size_t)n;
    }
    memcpy(params + pos, "]}", 3);
    esp_gsp_err_t rc = bridge_command(ui, "component_batch", params);
    free(params);
    return rc;
}

esp_gsp_err_t esp_gsp_component_set_many(esp_gsp_handle_t ui, const gsp_component_update_t *updates, size_t count)
{
    return component_batch(ui, false, updates, count);
}

esp_gsp_err_t esp_gsp_component_set_properties(esp_gsp_handle_t ui,
        const gsp_component_property_update_t *updates, size_t count)
{
    return component_batch(ui, true, updates, count);
}

static esp_gsp_err_t property_info(esp_gsp_handle_t ui, uint32_t op,
                                   gsp_component_key_t key, uint32_t selector,
                                   gsp_property_info_t *out)
{
    if (ui == NULL || out == NULL) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    uint32_t args[8] = {key, selector}, values[8];
    esp_gsp_err_t rc = bridge_scalar(ui, op, args, values);
    if (rc == ESP_GSP_OK) {
        uint64_t min_bits = (uint64_t)values[4] | ((uint64_t)values[5] << 32);
        uint64_t max_bits = (uint64_t)values[6] | ((uint64_t)values[7] << 32);
        out->key = values[0];
        out->value_type = (gsp_value_type_t)values[1];
        out->storage = (gsp_property_storage_t)values[2];
        out->codec = (gsp_property_codec_t)values[3];
        memcpy(&out->min_value, &min_bits, sizeof(min_bits));
        memcpy(&out->max_value, &max_bits, sizeof(max_bits));
    }
    return rc;
}

esp_gsp_err_t esp_gsp_component_get_property_info(esp_gsp_handle_t ui,
        gsp_component_key_t key, gsp_property_key_t prop, gsp_property_info_t *out)
{
    return property_info(ui, GSP_BRIDGE_PROPERTY_INFO, key, prop, out);
}

esp_gsp_err_t esp_gsp_component_get_property_info_at(esp_gsp_handle_t ui,
        gsp_component_key_t key, size_t index, gsp_property_info_t *out)
{
    if (ui == NULL || out == NULL) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    if (index > UINT32_MAX) {
        return ESP_GSP_ERR_NOT_FOUND;
    }
    return property_info(ui, GSP_BRIDGE_PROPERTY_INFO_AT, key, (uint32_t)index, out);
}

esp_gsp_err_t esp_gsp_image_get_scale(esp_gsp_handle_t ui,
                                      gsp_component_key_t image, uint32_t *out)
{
    if (ui == NULL || out == NULL) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    gsp_value_t value;
    esp_gsp_err_t rc = esp_gsp_component_get_property(ui, image, GSP_PROPERTY_KEY_SCALE, &value);
    if (rc == ESP_GSP_OK) {
        if (value.type != GSP_VALUE_U32) {
            return ESP_GSP_ERR_INVALID_STATE;
        }
        *out = value.data.u32;
    }
    return rc;
}

esp_gsp_err_t esp_gsp_image_set_scale(esp_gsp_handle_t ui,
                                      gsp_component_key_t image, uint32_t scale_q16)
{
    if (ui == NULL) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    const gsp_value_t value = {.type = GSP_VALUE_U32, .data.u32 = scale_q16};
    return esp_gsp_component_set_property(ui, image, GSP_PROPERTY_KEY_SCALE, &value);
}

#define ANIMATE(name, key_type, value_type, op) \
esp_gsp_err_t name(esp_gsp_handle_t ui, key_type key, value_type from, value_type to, uint32_t ms, esp_gsp_ease_t ease) { \
    uint32_t args[8] = {key, (uint32_t)from, (uint32_t)to, ms, (uint32_t)ease}; \
    return bridge_scalar(ui, op, args, NULL); \
}
ANIMATE(esp_gsp_animate, uint16_t, int32_t, GSP_BRIDGE_ANIMATE)
ANIMATE(esp_gsp_animate_color, uint16_t, uint32_t, GSP_BRIDGE_ANIMATE_COLOR)
ANIMATE(esp_gsp_component_animate_value, gsp_component_key_t, int32_t, GSP_BRIDGE_COMPONENT_ANIMATE_VALUE)
ANIMATE(esp_gsp_component_animate_color, gsp_component_key_t, uint32_t, GSP_BRIDGE_COMPONENT_ANIMATE_COLOR)
#define ANIMATE_TO(name, value_type, op) \
esp_gsp_err_t name(esp_gsp_handle_t ui, gsp_component_key_t key, value_type to, uint32_t ms, esp_gsp_ease_t ease) { \
    uint32_t args[8] = {key, (uint32_t)to, ms, (uint32_t)ease}; \
    return bridge_scalar(ui, op, args, NULL); \
}
ANIMATE_TO(esp_gsp_component_animate_value_to, int32_t, GSP_BRIDGE_COMPONENT_ANIMATE_VALUE_TO)
ANIMATE_TO(esp_gsp_component_animate_color_to, uint32_t, GSP_BRIDGE_COMPONENT_ANIMATE_COLOR_TO)
esp_gsp_err_t esp_gsp_component_animate_property(esp_gsp_handle_t ui, gsp_component_key_t key,
        gsp_property_key_t prop, const gsp_value_t *from, const gsp_value_t *to, uint32_t ms, esp_gsp_ease_t ease)
{
    if (!from || !to || from->type != to->type || to->type > GSP_VALUE_COLOR) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    uint32_t args[8] = {key, prop, to->type, value_bits(from), value_bits(to), ms, (uint32_t)ease};
    return bridge_scalar(ui, GSP_BRIDGE_ANIMATE_PROPERTY, args, NULL);
}
esp_gsp_err_t esp_gsp_component_animate_property_to(esp_gsp_handle_t ui, gsp_component_key_t key,
        gsp_property_key_t prop, const gsp_value_t *to, uint32_t ms, esp_gsp_ease_t ease)
{
    if (!to || to->type > GSP_VALUE_COLOR) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    uint32_t args[8] = {key, prop, to->type, 0, value_bits(to), ms, (uint32_t)ease};
    return bridge_scalar(ui, GSP_BRIDGE_ANIMATE_PROPERTY_TO, args, NULL);
}

esp_gsp_err_t esp_gsp_component_play_animation(esp_gsp_handle_t ui,
        gsp_component_key_t component, gsp_property_key_t property,
        const gsp_value_t *from, const gsp_value_t *to,
        const esp_gsp_animation_config_t *config)
{
    if (!from || !to || !config || from->type != to->type ||
            to->type > GSP_VALUE_COLOR || config->ease > ESP_GSP_EASE_IN_OUT) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    uint32_t packed = config->iterations |
                      (config->alternate ? UINT32_C(1) << 16 : 0) |
                      ((uint32_t)config->ease << 17);
    uint32_t args[8] = {component, property, from->type, value_bits(from), value_bits(to),
                        config->duration_ms, config->delay_ms, packed
                       };
    return bridge_scalar(ui, GSP_BRIDGE_COMPONENT_PLAY_ANIMATION, args, NULL);
}

esp_gsp_err_t esp_gsp_component_stop_animation(esp_gsp_handle_t ui,
        gsp_component_key_t component, gsp_property_key_t property)
{
    uint32_t args[8] = {component, property};
    return bridge_scalar(ui, GSP_BRIDGE_COMPONENT_STOP_ANIMATION, args, NULL);
}

esp_gsp_err_t esp_gsp_query_visibility(esp_gsp_handle_t ui,
                                       const esp_gsp_visibility_target_t *target, bool *out_visible)
{
    if (!ui || !target || !out_visible ||
            (target->visible_slot_count != 0 && target->visible_slots == NULL) ||
            target->visible_slot_count > (1024U * 1024U - 256U) / 6U) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    if (!bridge_api_extensions_v2(ui)) {
        return ESP_GSP_ERR_NOT_SUPPORTED;
    }
    size_t capacity = 256U + target->visible_slot_count * 6U;
    char *params = malloc(capacity);
    if (!params) {
        return ESP_GSP_ERR_NO_MEM;
    }
    int written = snprintf(params, capacity,
                           "{\"scene_content_id\":%" PRIu32 ",\"x1\":%" PRId32
                           ",\"y1\":%" PRId32 ",\"x2\":%" PRId32 ",\"y2\":%" PRId32
                           ",\"group_ref\":%u,\"visible_slots\":[",
                           target->scene_content_id, target->bounds.x1, target->bounds.y1,
                           target->bounds.x2, target->bounds.y2, target->group_ref);
    if (written < 0 || (size_t)written >= capacity) {
        free(params);
        return ESP_GSP_FAIL;
    }
    size_t used = (size_t)written;
    for (size_t i = 0; i < target->visible_slot_count; ++i) {
        written = snprintf(params + used, capacity - used, "%s%u",
                           i == 0 ? "" : ",", target->visible_slots[i]);
        if (written < 0 || (size_t)written >= capacity - used) {
            free(params);
            return ESP_GSP_FAIL;
        }
        used += (size_t)written;
    }
    written = snprintf(params + used, capacity - used,
                       "],\"width_slot_ref\":%u,\"height_slot_ref\":%u,\"width_min\":%" PRId32
                       ",\"width_max\":%" PRId32 ",\"height_min\":%" PRId32
                       ",\"height_max\":%" PRId32 "}",
                       target->width_slot_ref, target->height_slot_ref, target->width_min,
                       target->width_max, target->height_min, target->height_max);
    if (written < 0 || (size_t)written >= capacity - used) {
        free(params);
        return ESP_GSP_FAIL;
    }
    char *reply = bridge_rpc(ui, "query_visibility", params);
    free(params);
    if (!reply) {
        return ESP_GSP_FAIL;
    }
    int64_t rc = bridge_json_number(reply, "result_code", ESP_GSP_FAIL);
    int64_t visible = bridge_json_number(reply, "visible", -1);
    free(reply);
    if (rc != ESP_GSP_OK) {
        return (esp_gsp_err_t)rc;
    }
    if (visible < 0) {
        return ESP_GSP_FAIL;
    }
    *out_visible = visible != 0;
    return ESP_GSP_OK;
}

esp_gsp_err_t esp_gsp_goto_scene(esp_gsp_handle_t ui, uint16_t scene, esp_gsp_transition_t transition)
{
    return pair(ui, "goto_scene", "scene", scene, "transition", transition);
}
esp_gsp_err_t esp_gsp_keyboard_attach(esp_gsp_handle_t ui, uint16_t action_id, uint16_t text_bind)
{
    return pair(ui, "keyboard_attach", "action_id", action_id, "text_bind", text_bind);
}

esp_gsp_err_t esp_gsp_keyboard_attach_ex(esp_gsp_handle_t ui, uint16_t action_id, uint16_t text_bind, size_t max_bytes)
{
    if (ui == NULL) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    if (action_id == ESP_GSP_KEYBOARD_NONE) {
        return esp_gsp_keyboard_attach(ui, action_id, text_bind);
    }
    if (max_bytes > UINT32_MAX) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    if (!bridge_keyboard_text_enabled(ui)) {
        return ESP_GSP_ERR_NOT_SUPPORTED;
    }
    char params[128];
    snprintf(params, sizeof(params), "{\"action_id\":%u,\"text_bind\":%u,\"max_bytes\":%zu}", action_id, text_bind, max_bytes);
    return bridge_command(ui, "keyboard_attach_ex", params);
}

esp_gsp_err_t esp_gsp_keyboard_text_size(esp_gsp_handle_t ui, size_t *out_size)
{
    if (ui == NULL || out_size == NULL) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    if (!bridge_keyboard_text_enabled(ui)) {
        return ESP_GSP_ERR_NOT_SUPPORTED;
    }
    char *reply = bridge_rpc(ui, "keyboard_text_size", "{}");
    if (reply == NULL) {
        return ESP_GSP_FAIL;
    }
    esp_gsp_err_t rc = (esp_gsp_err_t)bridge_json_number(reply, "result_code", ESP_GSP_FAIL);
    int64_t size = bridge_json_number(reply, "size", 0);
    free(reply);
    if (rc == ESP_GSP_OK) {
        if (size <= 0 || (uint64_t)size > SIZE_MAX) {
            return ESP_GSP_FAIL;
        }
        *out_size = (size_t)size;
    }
    return rc;
}

esp_gsp_err_t esp_gsp_keyboard_text(esp_gsp_handle_t ui, char *out_text, size_t capacity)
{
    if (ui == NULL || out_text == NULL || capacity == 0) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    out_text[0] = '\0';
    if (!bridge_keyboard_text_enabled(ui)) {
        return ESP_GSP_ERR_NOT_SUPPORTED;
    }
    char params[64];
    snprintf(params, sizeof(params), "{\"capacity\":%zu}", capacity > UINT32_MAX ? (size_t)UINT32_MAX : capacity);
    char *reply = bridge_rpc(ui, "keyboard_text", params);
    if (reply == NULL) {
        return ESP_GSP_FAIL;
    }
    esp_gsp_err_t rc = (esp_gsp_err_t)bridge_json_number(reply, "result_code", ESP_GSP_FAIL);
    if ((rc == ESP_GSP_OK || rc == ESP_GSP_ERR_INVALID_SIZE) &&
            !bridge_json_hex(reply, "utf8_hex", out_text, capacity)) {
        rc = ESP_GSP_FAIL;
    }
    free(reply);
    return rc;
}
esp_gsp_err_t esp_gsp_set_cursor(esp_gsp_handle_t ui, uint16_t bind)
{
    return single(ui, "set_cursor", "bind_id", bind);
}
esp_gsp_err_t esp_gsp_set_swipe_enabled(esp_gsp_handle_t ui, bool enabled)
{
    return bridge_command(ui, "set_swipe_enabled", enabled ? "{\"enabled\":true}" : "{\"enabled\":false}");
}
esp_gsp_err_t esp_gsp_set_swipe_transition(esp_gsp_handle_t ui, esp_gsp_swipe_transition_t transition)
{
    return single(ui, "set_swipe_transition", "transition", transition);
}
esp_gsp_err_t esp_gsp_set_swipe_fade_black_point(esp_gsp_handle_t ui, uint8_t percent)
{
    return single(ui, "set_swipe_fade_black_point", "drag_percent", percent);
}

static esp_gsp_err_t drawer(esp_gsp_handle_t ui, const char *method, gsp_component_key_t key, bool animated)
{
    char params[128];
    snprintf(params, sizeof(params), "{\"component_key\":%" PRIu32 ",\"animated\":%s}", key, animated ? "true" : "false");
    return bridge_command(ui, method, params);
}
esp_gsp_err_t esp_gsp_drawer_open(esp_gsp_handle_t ui, gsp_component_key_t key, bool animated)
{
    return drawer(ui, "drawer_open", key, animated);
}
esp_gsp_err_t esp_gsp_drawer_close(esp_gsp_handle_t ui, gsp_component_key_t key, bool animated)
{
    return drawer(ui, "drawer_close", key, animated);
}
esp_gsp_err_t esp_gsp_drawer_is_open(esp_gsp_handle_t ui, gsp_component_key_t key, bool *out)
{
    if (!out) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    char params[80];
    snprintf(params, sizeof(params), "{\"component_key\":%" PRIu32 "}", key);
    char *reply = bridge_rpc(ui, "drawer_is_open", params);
    if (!reply) {
        return ESP_GSP_FAIL;
    }
    int64_t value = bridge_json_number(reply, "open", -1);
    free(reply);
    if (value < 0) {
        return ESP_GSP_FAIL;
    }
    *out = value != 0; return ESP_GSP_OK;
}

esp_gsp_err_t esp_gsp_component_get_motion(esp_gsp_handle_t ui,
        gsp_component_key_t key, esp_gsp_component_motion_t *out)
{
    if (ui == NULL || out == NULL) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    if (bridge_drawing(ui)) {
        return ESP_GSP_ERR_INVALID_STATE;
    }
    if (!bridge_component_motion_enabled(ui)) {
        return ESP_GSP_ERR_NOT_SUPPORTED;
    }
    char params[80];
    snprintf(params, sizeof(params), "{\"component_key\":%" PRIu32 "}", key);
    char *reply = bridge_rpc(ui, "component_get_motion", params);
    if (reply == NULL) {
        return ESP_GSP_FAIL;
    }
    esp_gsp_err_t result = (esp_gsp_err_t)bridge_json_number(reply, "result_code", ESP_GSP_FAIL);
    if (result == ESP_GSP_OK && !bridge_json_motion(reply, out)) {
        result = ESP_GSP_FAIL;
    }
    free(reply);
    return result;
}
esp_gsp_err_t esp_gsp_page_flow_set_page(esp_gsp_handle_t ui, gsp_component_key_t key, uint16_t page, bool animated)
{
    char params[160];
    snprintf(params, sizeof(params), "{\"component_key\":%" PRIu32 ",\"page\":%u,\"animated\":%s}", key, page, animated ? "true" : "false");
    return bridge_command(ui, "page_flow_set_page", params);
}
esp_gsp_err_t esp_gsp_page_flow_get_page(esp_gsp_handle_t ui, gsp_component_key_t key,
        uint16_t *out_page)
{
    if (!out_page) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    uint32_t args[8] = {key}, values[8];
    esp_gsp_err_t rc = bridge_scalar(ui, GSP_BRIDGE_PAGE_FLOW_GET_PAGE, args, values);
    if (rc == ESP_GSP_OK) {
        *out_page = (uint16_t)values[0];
    }
    return rc;
}
esp_gsp_err_t esp_gsp_page_flow_get_offset(esp_gsp_handle_t ui, gsp_component_key_t key,
        int32_t *out_offset_px)
{
    if (!out_offset_px) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    uint32_t args[8] = {key}, values[8];
    esp_gsp_err_t rc = bridge_scalar(ui, GSP_BRIDGE_PAGE_FLOW_GET_OFFSET, args, values);
    if (rc == ESP_GSP_OK) {
        *out_offset_px = (int32_t)values[0];
    }
    return rc;
}
esp_gsp_err_t esp_gsp_page_flow_is_dragging(esp_gsp_handle_t ui, gsp_component_key_t key,
        bool *out_dragging)
{
    if (!out_dragging) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    uint32_t args[8] = {key}, values[8];
    esp_gsp_err_t rc = bridge_scalar(ui, GSP_BRIDGE_PAGE_FLOW_IS_DRAGGING, args, values);
    if (rc == ESP_GSP_OK) {
        *out_dragging = values[0] != 0;
    }
    return rc;
}

/* Core hooks execute in the WASI runtime. The native bridge cannot
 * substitute its client callbacks for those symbols or certify core-side
 * registration, so reject these APIs rather than report false success. */
esp_gsp_err_t esp_gsp_on_extension_event(esp_gsp_handle_t ui,
        esp_gsp_extension_cb_t callback, void *user_ctx)
{
    (void)callback;
    (void)user_ctx;
    return ui != NULL ? ESP_GSP_ERR_NOT_SUPPORTED : ESP_GSP_ERR_INVALID_ARG;
}

esp_gsp_err_t esp_gsp_on_extension_event_ex(esp_gsp_handle_t ui,
        esp_gsp_extension_cb_t callback, void *user_ctx,
        uint32_t event_mask, uint32_t canvas_operation_mask)
{
    (void)callback;
    (void)user_ctx;
    if (ui == NULL || (event_mask & ~ESP_GSP_EXTENSION_MASK_ALL) != 0 ||
            (canvas_operation_mask & ~ESP_GSP_CANVAS_MASK_ALL) != 0) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    return ESP_GSP_ERR_NOT_SUPPORTED;
}

esp_gsp_err_t esp_gsp_canvas_check(esp_gsp_handle_t ui, uint16_t bind,
                                   uint32_t request_id)
{
    (void)bind;
    (void)request_id;
    return ui != NULL ? ESP_GSP_ERR_NOT_SUPPORTED : ESP_GSP_ERR_INVALID_ARG;
}

esp_gsp_err_t esp_gsp_canvas_set_draw_cb_ex(esp_gsp_handle_t ui, uint16_t bind,
        esp_gsp_canvas_draw_cb_t draw_cb, void *user_ctx, uint32_t request_id)
{
    (void)bind;
    (void)user_ctx;
    (void)request_id;
    return ui != NULL && draw_cb != NULL ? ESP_GSP_ERR_NOT_SUPPORTED : ESP_GSP_ERR_INVALID_ARG;
}

esp_gsp_err_t esp_gsp_set_pointer_observer(esp_gsp_handle_t ui,
        esp_gsp_pointer_observer_cb_t cb, void *user_ctx)
{
    if (!ui) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    if (cb && !bridge_pointer_enabled(ui)) {
        return ESP_GSP_ERR_NOT_SUPPORTED;
    }
    /* Delivery is serialized by gsp_sim_bridge_poll(), never during an RPC. */
    bridge_set_pointer_observer(ui, cb, user_ctx);
    return ESP_GSP_OK;
}

esp_gsp_err_t esp_gsp_set_input_interceptor(esp_gsp_handle_t ui,
        esp_gsp_input_interceptor_cb_t cb, void *user_ctx)
{
    (void)user_ctx;
    if (ui == NULL) {
        return ESP_GSP_ERR_INVALID_ARG;
    }
    /* Backend notifications arrive after WASM input routing. They cannot
     * implement a synchronous render-task interception decision. */
    return cb != NULL ? ESP_GSP_ERR_NOT_SUPPORTED : ESP_GSP_OK;
}
