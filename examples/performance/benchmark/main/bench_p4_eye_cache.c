/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 *
 * SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT
 */

#include "esp_attr.h"
#include "hal/cache_hal.h"
#include "hal/cache_ll.h"

extern __typeof__(cache_hal_init) __real_cache_hal_init;
extern __typeof__(cache_hal_init) __wrap_cache_hal_init;

/* See esp-idf#19369. Run after the SDK initializes the cache, before CPU1 starts.
 * External memory is unavailable here. Change only the L1D preload policy. */
void IRAM_ATTR __wrap_cache_hal_init(const cache_hal_config_t *config)
{
    __real_cache_hal_init(config);
    cache_ll_preload_set_strategy(1, CACHE_TYPE_DATA, CACHE_LL_ID_ALL,
                                  CACHE_LL_PRELOAD_UNTIL_FETCH_DONE);
}
