/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 *
 * SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT
 */
#pragma once
#include "esp_gsp.h"

#ifdef __cplusplus
extern "C" {
#endif

/* All calls, callbacks and timers belong to the thread that calls open/poll.
 * No application callback is invoked recursively while awaiting an RPC reply.
 * Queued Canvas releases may run before a synchronous RPC starts; they must
 * not mutate GSP state, poll or close. poll's timeout is an idle wait, not a
 * total budget for uploads/callbacks. Before esp_gsp_flush, poll until local
 * Canvas uploads/draws have completed (otherwise flush returns INVALID_STATE).
 * Only numeric IPv4 loopback TCP endpoints are accepted in version 1. */
esp_gsp_err_t gsp_sim_bridge_open(const char *endpoint, esp_gsp_handle_t *out);
/* Dispatch queued application events and due timers on the owning thread.
 * A custom entry point must call this repeatedly, including while idle or
 * waiting for external input; open() does not start a background dispatcher.
 * Blocking command reads on this thread stop callbacks and timers. Use
 * nonblocking input or have workers enqueue commands for this thread.
 * The supplied executable/shared-library entry points already own this loop;
 * their app_init must return, and callbacks must not call poll recursively.
 * timeout_ms bounds the idle wait, not total work or callback duration. */
esp_gsp_err_t gsp_sim_bridge_poll(esp_gsp_handle_t ui, uint32_t timeout_ms);
void gsp_sim_bridge_close(esp_gsp_handle_t ui);
uint16_t gsp_sim_bridge_current_scene(esp_gsp_handle_t ui);
uint64_t gsp_sim_bridge_time_ms(void);

/* Match the target's effective timer capacity when it differs from the
 * default of 8 (valid range 1–32). Shrinking below the live count fails. */
esp_gsp_err_t gsp_sim_bridge_set_timer_capacity(esp_gsp_handle_t ui, uint32_t capacity);

/* Default executable entry points supplied by the application's PC adapter. */
esp_gsp_err_t gsp_bridge_app_init(esp_gsp_handle_t ui);
void gsp_bridge_app_deinit(esp_gsp_handle_t ui);

#ifdef __cplusplus
}
#endif
