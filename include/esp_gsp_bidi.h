/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 *
 * SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT
 */

#pragma once

#include <stdbool.h>
#include <stddef.h>

#include "esp_gsp.h"

#ifdef __cplusplus
extern "C" {
#endif

/** Base paragraph direction for lightweight BiDi visual reordering. */
typedef enum {
    ESP_GSP_BIDI_DIR_AUTO = 0, /*!< Detect from first strong directional character (UAX #9 P2/P3) */
    ESP_GSP_BIDI_DIR_LTR  = 1, /*!< Force left-to-right base direction */
    ESP_GSP_BIDI_DIR_RTL  = 2, /*!< Force right-to-left base direction */
} esp_gsp_bidi_dir_t;

/** Fast UTF-8 scan reporting whether @p utf8 contains any RTL character
 * (Hebrew, Arabic, Syriac, Thaana, or Arabic Presentation Forms).
 * Pure ASCII and LTR strings return false without allocation.
 */
bool esp_gsp_bidi_contains_rtl(const char *utf8);

/** Detects the paragraph base direction of @p utf8 using the first strong
 * directional codepoint (UAX #9 P2/P3). Returns ESP_GSP_BIDI_DIR_LTR when
 * @p utf8 is NULL or has no strong RTL character before a strong LTR one.
 */
esp_gsp_bidi_dir_t esp_gsp_bidi_detect_dir(const char *utf8);

/** Converts logical-order UTF-8 text into visual-order UTF-8 ready for
 * direct rendering with esp_gsp_set_text() or gsp_text_shape().
 * Performs zero-allocation Arabic contextual joining (isolated/initial/medial/
 * final, mandatory Lam-Alef ligatures, Persian/Urdu extensions, transparent
 * combining marks), lightweight UAX #9 bidirectional run reordering so embedded
 * numbers and Latin runs stay left-to-right inside RTL paragraphs, and paired
 * bracket mirroring on RTL runs. Each newline-delimited line is reordered
 * independently using the paragraph base direction.
 * Returns ESP_GSP_ERR_INVALID_SIZE if @p out_capacity cannot hold the full
 * NUL-terminated result (the output remains valid NUL-terminated UTF-8).
 */
esp_gsp_err_t esp_gsp_bidi_visual_utf8(const char *utf8,
                                       esp_gsp_bidi_dir_t base_dir,
                                       char *out_utf8, size_t out_capacity,
                                       size_t *out_len);

/** Enables or disables automatic BiDi/Arabic visual reordering inside the
 * runtime dynamic text shaper. Applications that never call any
 * esp_gsp_bidi_* function do not pull the BiDi module into the final link
 * (0 bytes Flash/RAM overhead). When enabled, pure ASCII/LTR strings still
 * bypass reordering on a zero-copy fast path.
 */
void esp_gsp_bidi_set_text_auto(bool enable);

#ifdef __cplusplus
}
#endif
