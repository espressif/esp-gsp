/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 *
 * SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT
 */

#ifndef ESP_GSP_FOCUS_H
#define ESP_GSP_FOCUS_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

/* NULL enables all items. Otherwise the predicate must be pure and stable
 * during one move; availability may change between calls. */
typedef bool (*esp_gsp_focus_enabled_fn)(size_t index, void *ctx);

/* Store the result in the caller's current index. Positive steps move forward,
 * negative steps backward. From a disabled item the first enabled item in that
 * direction costs one step. An unset index (current >= count) starts the search
 * at the first or last item, respectively. Without wrap, stop at the last
 * reachable enabled item, including the starting item if enabled.
 *
 * Before confirming, call with steps == 0: keep an enabled current item or
 * search forward, wrapping once even if wrap is false.
 * Return SIZE_MAX for count == 0 or SIZE_MAX, or no reachable enabled item.
 * O(count) time, O(1) space, at most two scans plus the current-item check. */
static inline size_t esp_gsp_focus_move(size_t current, size_t count, int32_t steps,
                                        bool wrap, esp_gsp_focus_enabled_fn enabled, void *ctx)
{
    if (count == 0 || count == SIZE_MAX) {
        return SIZE_MAX;
    }

    size_t last = SIZE_MAX;
    if (current < count && (!enabled || enabled(current, ctx))) {
        if (steps == 0) {
            return current;
        }
        last = current;
    }
    if (steps == 0) {
        steps = 1;
        wrap = true;
    }

    const bool backward = steps < 0;
    const size_t end = backward ? 0 : count - 1;
    size_t pos = current;
    /* Avoid negating INT32_MIN. */
    uintmax_t left = backward ? (uintmax_t)(-(steps + 1)) + 1 : (uintmax_t)steps;
    for (;;) {
        size_t hits = 0;
        for (size_t i = 0; i < count; ++i) {
            if (pos == end && !wrap) {
                return last;
            }
            if (pos >= count || pos == end) {
                pos = backward ? count - 1 : 0;
            } else {
                pos = backward ? pos - 1 : pos + 1;
            }
            if (enabled && !enabled(pos, ctx)) {
                continue;
            }
            last = pos;
            ++hits;
            if (--left == 0) {
                return last;
            }
        }
        if (!wrap || hits == 0) {
            return last;
        }
        /* A full cycle ends at the same position. Skip all remaining cycles. */
        left %= hits;
        if (left == 0) {
            return last;
        }
    }
}

#endif /* ESP_GSP_FOCUS_H */
