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

typedef struct esp_gsp_font_file esp_gsp_font_file_t;

/** Read-only footprint and cache diagnostics for an opened font file. */
typedef struct {
    size_t file_bytes;
    size_t resident_bytes;
    size_t io_cache_bytes;
    uint64_t cache_hits;
    uint64_t cache_misses;
    uint64_t bytes_read;
    bool streaming;
    bool is_catalog;
} esp_gsp_font_file_stats_t;

/** Loads a TTF/OTF/TTC or a GSPB font catalog from a mounted filesystem.
 * max_bytes is a required, nonzero limit on the file size. Oversized files
 * fail before allocation. The entire file stays in RAM (PSRAM preferred on
 * ESP-IDF); this is not on-demand glyph IO. Catalogs are CRC-checked; dynamic
 * fonts are checked by FreeType when the UI starts. Their signature is checked
 * here. TTC uses its first face. Supported outlines depend on the FreeType
 * build's drivers; CFF/CFF2 requires the CFF driver. Dynamic fonts require
 * gsp_enable_freetype() in source and prebuilt builds. With dynamic fallback,
 * each static GFB must contain at most 32768 glyphs; UI startup rejects larger
 * packs with NOT_SUPPORTED.
 * Call from an application task: open performs blocking file IO. On failure
 * *out_font is NULL. Glyph caches and FreeType working memory are separate.
 */
esp_gsp_err_t esp_gsp_font_file_open(const char *path, size_t max_bytes,
                                     esp_gsp_font_file_t **out_font);

/** Opens a TTF/OTF/TTC or a GSPB font catalog for on-demand streaming IO
 * instead of loading the full file into RAM.
 * - For TTF/OTF/TTC: FreeType reads outline data through a buffered file stream
 *   sized to io_cache_bytes (0 selects the 8 KiB default).
 * - For GSPB font catalogs: verifies package CRC incrementally, keeps only
 *   compact glyph/cmap tables in RAM, and loads glyph bitmaps on demand into a
 *   bounded LRU cache sized to io_cache_bytes (0 selects the 64 KiB default).
 *   UIs can share a catalog handle. Each render context reserves scratch
 *   equal to its largest glyph bitmap (one byte per pixel).
 * Keep the filesystem mounted and the file unmodified until every UI borrowing
 * this handle has stopped and esp_gsp_font_file_close() has returned.
 */
esp_gsp_err_t esp_gsp_font_file_open_stream(const char *path,
        size_t io_cache_bytes,
        esp_gsp_font_file_t **out_font);

/** Queries file size, handle residency, and streaming cache counters.
 * Streamed catalog counters can be read while UIs are active. The snapshot
 * excludes render-context scratch. Call from an application task.
 */
esp_gsp_err_t esp_gsp_font_file_get_stats(const esp_gsp_font_file_t *font,
        esp_gsp_font_file_stats_t *out_stats);

/** Applies a loaded font to an initialized configuration before UI startup.
 * Sets ttf/ttf_size for a dynamic font, or font_catalog for a linked catalog;
 * the other font source is preserved. No ownership is transferred. Keep the
 * handle alive until every UI using this configuration has stopped successfully.
 * A catalog resolves missing GFB assets by ID, not missing codepoints. Embedded
 * GFBs take priority; dynamic fonts supply glyphs absent from the resolved GFB.
 * Changing this configuration does not replace a font in a running UI.
 */
esp_gsp_err_t esp_gsp_font_file_apply(const esp_gsp_font_file_t *font,
                                      esp_gsp_config_t *config);

/** Frees a loaded font after all borrowing UIs have stopped, or startup failed.
 * NULL is accepted. Configurations that borrowed it must not be reused without
 * applying another font or clearing the corresponding font source fields.
 */
void esp_gsp_font_file_close(esp_gsp_font_file_t *font);

#ifdef __cplusplus
}
#endif
