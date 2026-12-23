/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT
 */
#include <inttypes.h>
#include <math.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "bench_apps.h"
#define GSP_BUNDLE_ENABLE_LEGACY_NAMES 1
#include "bundle_gsp.h"
#include "esp_gsp_debug.h"
#ifdef ESP_PLATFORM
#include "esp_display_present.h"
#include "esp_heap_caps.h"
#include "esp_timer.h"
#ifndef GSP_BENCH_RGB888
#define GSP_BENCH_RGB888 0
#endif
#else
static bool preview_rgb888;
#define GSP_BENCH_RGB888 preview_rgb888
#endif

static const struct {
    const char *id;
    unsigned hz;
} cases[] = {
#define APP(id, title, rate, lv, ew) { #id, rate },
#define BENCH_CASE(...)
#define RETIRED(...)
#include "bench_cases.inc"
#undef BENCH_CASE
};

enum { SAMPLE_SECONDS = 3, MAX_HZ = 60 };
#define APP(id, title, rate, lv, ew) _Static_assert(rate > 0 && rate <= MAX_HZ, "unsupported application rate");
#define BENCH_CASE(...)
#define RETIRED(...)
#include "bench_cases.inc"
#undef BENCH_CASE
#define SURFACE_W (lab.w >= 800 ? 160 : 40)
#define SURFACE_H (lab.w >= 800 ? 120 : 30)
#define PIXEL_BYTES (GSP_BENCH_RGB888 ? 3 : 2)
typedef struct {
    atomic_bool busy;
    uint8_t *pixels;
} surface_slot_t;
static surface_slot_t surfaces[4];
static const uint16_t surface_binds[][2] = {
    { GSP_BENCH_BIND_CACHED_SURFACE0, GSP_BENCH_BIND_CACHED_SURFACE1 },
    { GSP_BENCH_BIND_LIVE_SURFACE0, GSP_BENCH_BIND_LIVE_SURFACE1 },
};
static struct {
    int w, h;
    unsigned index, updates, errors, next_slot;
    int16_t previous[6][2];
    bool moved;
    unsigned unchanged;
    uint32_t applied, rejected, coalesced, expected;
#ifdef ESP_PLATFORM
    uint32_t failures, commits, late_gaps, max_skip_run;
    uint32_t gaps[SAMPLE_SECONDS * MAX_HZ];
    int64_t last_commit;
#endif
    enum { OFF, WARM, SAMPLE } phase;
} lab;

#define UPDATE(call) do { if ((call) != ESP_GSP_OK) { ++lab.errors; } } while (0)
#define SIX(p) p##0, p##1, p##2, p##3, p##4, p##5
#define EIGHT(p) p##0, p##1, p##2, p##3, p##4, p##5, p##6, p##7

static void set_int(esp_gsp_handle_t ui, gsp_component_key_t key, gsp_property_key_t prop, int value)
{
    const gsp_value_t v = { .type = GSP_VALUE_I32, .data.i32 = value };
    UPDATE(esp_gsp_component_set_property(ui, key, prop, &v));
}

static uint32_t tint(unsigned slot)
{
    const float angle = slot * .047f;
    const uint32_t r = 114 + 86 * sinf(angle);
    /* One native green step per slot: identical quantized fills would not
     * invalidate anything, falsely counting a dropped frame on RGB565. */
    unsigned phase = slot % 84U;
    const uint32_t g = 64U + 4U * (phase <= 42U ? phase : 84U - phase);
    const uint32_t b = 183 + 68 * sinf(angle + 4);
    return GSP_BENCH_RGB888 ? (r << 16) | (g << 8) | b :
           ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3);
}

static void release_surface(void *ctx)
{
    surface_slot_t *slot = ctx;
    atomic_store(&slot->busy, false);
}

/* Queue acceptance is not proof of publication. Check both the warm cache
 * and the live stream outside the timed interval. */
static void check_surfaces(esp_gsp_handle_t ui, bool begin)
{
#ifdef BENCH_PC_BRIDGE
    /* The public PC bridge previews Orbit and has no media debug counters. */
    (void)ui;
    (void)begin;
#else
    if (lab.index != CASE_CACHED && lab.index != CASE_LIVE) {
        return;
    }
    esp_gsp_media_stats_t media;
    esp_gsp_media_stats(ui, &media);
    if (!begin && (media.canvas_frames_applied - lab.applied != lab.expected ||
                   media.canvas_frames_rejected != lab.rejected ||
                   media.canvas_frames_coalesced != lab.coalesced)) {
        ++lab.errors;
    }
    lab.applied = media.canvas_frames_applied;
    lab.rejected = media.canvas_frames_rejected;
    lab.coalesced = media.canvas_frames_coalesced;
    lab.expected = 0;
#endif
}

static void stop_surfaces(esp_gsp_handle_t ui)
{
    if (lab.index == CASE_CACHED || lab.index == CASE_LIVE) {
        for (int i = 0; i < 2; ++i) {
            UPDATE(esp_gsp_canvas_stop(ui, surface_binds[lab.index == CASE_LIVE][i]));
        }
    }
}

/* Track only position-only workloads. Slot zero seeds the previous
 * coordinates; skipped slots never change them. No framebuffer readback. */
static void move_tracked(esp_gsp_handle_t ui, gsp_component_key_t key, unsigned i, int x, int y)
{
    UPDATE(esp_gsp_component_set_position(ui, key, x, y));
    lab.moved |= lab.previous[i][0] != x || lab.previous[i][1] != y;
    lab.previous[i][0] = x;
    lab.previous[i][1] = y;
}

/* Same overlay and translation in both cases. Only LIVE recomposes its
 * waveform every update. Never overwrite a frame borrowed by the renderer. */
static void draw_surface(esp_gsp_handle_t ui, int channel, unsigned slot, float t)
{
    static const gsp_component_key_t groups[][2] = {
        { GSP_BENCH_OBJ_KEY_CACHED_GROUP0, GSP_BENCH_OBJ_KEY_CACHED_GROUP1 },
        { GSP_BENCH_OBJ_KEY_LIVE_GROUP0, GSP_BENCH_OBJ_KEY_LIVE_GROUP1 },
    };
    bool live = lab.index == CASE_LIVE;
    t += channel;
    int center = (1 + 2 * channel) * lab.w / 4;
    int x = center - SURFACE_W / 2 + (int)((lab.w / 5 - SURFACE_W / 2 - 10) * sinf(3 * t));
    int y = lab.h / 2 - SURFACE_H / 2 + (int)(SURFACE_H / 6 * cosf(5 * t));
    move_tracked(ui, groups[live][channel], channel, x, y);
    if (!live && (lab.phase != WARM || slot != 0)) {
        return;
    }
    surface_slot_t *s = &surfaces[channel * 2];
    if (atomic_load(&s->busy)) {
        ++s;
    }
    if (!s->pixels || atomic_exchange(&s->busy, true)) {
        ++lab.errors;
        return;
    }
    uint8_t *p = s->pixels;
    uint8_t top[160 / 5];
    for (int x = 0; x < SURFACE_W; x += 5) {
        top[x / 5] = (57 + (int)(26 * sinf(x * .074f + 5 * t) + 19 * cosf(x * .182f - 3 * t))) * SURFACE_H / 120;
    }
    /* Fill each cache line once, not one vertical stripe per PSRAM pass. */
    for (int y = 0; y < SURFACE_H; ++y) {
        uint8_t *row = p + y * SURFACE_W * PIXEL_BYTES;
        for (int x = 0; x < SURFACE_W; x += 5) {
            for (int i = 0; i < 5; ++i) {
                bool bar = i < 3 && y >= top[x / 5] && y < SURFACE_H * 11 / 12;
                if (GSP_BENCH_RGB888) {
                    *row++ = bar ? (channel ? 117 : 202) : 70;
                    *row++ = bar ? (channel ? 182 : 239) : 42;
                    *row++ = bar ? (channel ? 255 : 85) : 20;
                } else {
                    uint16_t color = bar ? (channel ? 0xFDAE : 0x5779) : 0x1148;
                    memcpy(row, &color, sizeof(color));
                    row += 2;
                }
            }
        }
    }
    esp_gsp_canvas_frame_t frame = ESP_GSP_CANVAS_FRAME_INIT();
    frame.pixels = p;
    frame.stride_bytes = SURFACE_W * PIXEL_BYTES;
    frame.size_bytes = SURFACE_H * frame.stride_bytes;
    frame.on_release = release_surface;
    frame.release_ctx = s;
    uint16_t bind = surface_binds[live][channel];
    if (esp_gsp_canvas_try_submit_frame(ui, bind, &frame) != ESP_GSP_OK) {
        release_surface(s);
        ++lab.errors;
    } else {
        ++lab.expected;
    }
}

static void drive(esp_gsp_handle_t ui, unsigned slot)
{
    const int w = lab.w, h = lab.h;
    int half = w / 12 < h / 10 ? w / 12 : h / 10;
    half = half < 48 ? half : 48;
    const float t = (float)slot / cases[lab.index].hz;
    char text[24];
    lab.moved = false;
    switch (lab.index) {
    case CASE_ORBIT: {
        static const gsp_component_key_t moons[] = { EIGHT(GSP_BENCH_OBJ_KEY_MOON) };
        UPDATE(gsp_bench_hub_set_rotation(ui, (int)(t * 90) % 360));
        for (int i = 0; i < 8; ++i) {
            int d = i < 4 ? 4 : 6;
            float a = i * 1.5707963f + (i < 4 ? .45f + t : 1.14f - 1.45f * t);
            float depth = sinf(a);
            float slope = i < 4 ? -.42f : .42f;
            float dx = ((w < h * 2 ? w : h * 2) / d) * cosf(a);
            float dy = ((h < w ? h : w) / d) * .83f * depth;
            UPDATE(esp_gsp_component_set_position(ui, moons[i],
                                                  (w >= 800 ? w * 2 / 3 : w / 2) - half + (int)(.907f * dx - slope * dy),
                                                  h / 2 - half + (int)(slope * dx + .907f * dy)));
            UPDATE(esp_gsp_image_set_scale(ui, moons[i], (uint32_t)((.75f + .22f * depth) * 65536)));
        }
        break;
    }
    case CASE_MIXER: {
        static const gsp_component_key_t bars[] = {
            EIGHT(GSP_BENCH_OBJ_KEY_BAND), GSP_BENCH_OBJ_KEY_BAND8, GSP_BENCH_OBJ_KEY_BAND9,
            EIGHT(GSP_BENCH_OBJ_KEY_BAND1), GSP_BENCH_OBJ_KEY_BAND18, GSP_BENCH_OBJ_KEY_BAND19,
            GSP_BENCH_OBJ_KEY_BAND20, GSP_BENCH_OBJ_KEY_BAND21, GSP_BENCH_OBJ_KEY_BAND22, GSP_BENCH_OBJ_KEY_BAND23,
        };
        for (int i = 0; i < 24; ++i) {
            int level = (int)(h * (.26f + .14f * sinf(i * .63f + 5 * t) + .08f * sinf(i * .26f - 9 * t)));
            set_int(ui, bars[i], GSP_BENCH_PROP_KEY_H, level);
            set_int(ui, bars[i], GSP_BENCH_PROP_KEY_Y, h * 3 / 4 - level);
        }
        break;
    }
    case CASE_ENERGY: {
        int solar = 55 + (int)(32 * sinf(t * 2.4f) + 9 * sinf(t * 14));
        int load = 42 + (int)(23 * cosf(t * 2) + 12 * sinf(t * 6));
        int soc = 68 + (int)(16 * sinf(t * 1.4f));
        UPDATE(gsp_bench_power_solar_append(ui, solar));
        UPDATE(gsp_bench_power_load_append(ui, load));
        UPDATE(esp_gsp_set_value(ui, GSP_BENCH_BIND_SOC, soc));
        snprintf(text, sizeof(text), "%d%%", soc);
        UPDATE(esp_gsp_set_text(ui, GSP_BENCH_BIND_CHARGE, text));
        snprintf(text, sizeof(text), "%d.%d kW", solar / 10, solar % 10);
        UPDATE(esp_gsp_set_text(ui, GSP_BENCH_BIND_KW0, text));
        snprintf(text, sizeof(text), "%d.%d kW", load / 10, load % 10);
        UPDATE(esp_gsp_set_text(ui, GSP_BENCH_BIND_KW1, text));
        break;
    }
    case CASE_SCROLL:
    case CASE_READER: {
        int travel = h * 3 / 4 * (lab.index == CASE_SCROLL ? 3 : 2);
        int y = -(int)(travel * (.5f - .5f * cosf(2.0943951f * t)));
        move_tracked(ui, lab.index == CASE_SCROLL ? GSP_BENCH_OBJ_KEY_SCROLL_FEED :
                     GSP_BENCH_OBJ_KEY_READER_FEED, 0, 0, y);
        lab.unchanged += !lab.moved;
        break;
    }
    case CASE_LIVE:
    case CASE_CACHED:
        draw_surface(ui, 0, slot, t);
        draw_surface(ui, 1, slot, t);
        lab.unchanged += lab.index == CASE_CACHED && !lab.moved;
        break;
    case CASE_CLEAR:
        UPDATE(esp_gsp_set_color(ui, GSP_BENCH_BIND_WASH, tint(slot)));
        break;
    case CASE_PAN:
        UPDATE(gsp_bench_pan_wall_set_position(ui, -(int)(slot * 2 % 160), -(int)(slot % 120)));
        break;
    case CASE_SINGLE:
        UPDATE(esp_gsp_set_color(ui, GSP_BENCH_BIND_SINGLE0, tint(slot)));
        break;
    case CASE_TILES:
    case CASE_BLEND: {
        static const uint16_t tiles[][9] = {
            { EIGHT(GSP_BENCH_BIND_TILES), GSP_BENCH_BIND_TILES8 },
            { EIGHT(GSP_BENCH_BIND_BLEND), GSP_BENCH_BIND_BLEND8 },
        };
        for (int i = 0; i < 9; ++i) {
            UPDATE(esp_gsp_set_color(ui, tiles[lab.index == CASE_BLEND][i], tint(slot + i * 12)));
        }
        break;
    }
    case CASE_LABELS: {
        static const uint16_t times[] = { EIGHT(GSP_BENCH_BIND_TIME) };
        static const uint16_t states[] = { EIGHT(GSP_BENCH_BIND_STATE) };
        static const char *const status[] = { "ON TIME", "BOARDING", "LAST CALL", "DEPARTED" };
        for (unsigned i = 0; i < 8; ++i) {
            unsigned cs = slot * 100 / cases[lab.index].hz + i * 891;
            snprintf(text, sizeof(text), "%02u:%02u.%02u", cs / 6000, cs / 100 % 60, cs % 100);
            UPDATE(esp_gsp_set_text(ui, times[i], text));
            UPDATE(esp_gsp_set_text(ui, states[i], status[cs / 100 % 4]));
        }
        break;
    }
    case CASE_DIALS: {
        static const uint16_t dials[] = { SIX(GSP_BENCH_BIND_DIAL) };
        for (int i = 0; i < 6; ++i) {
            UPDATE(esp_gsp_set_value(ui, dials[i], 50 + (int)(47 * sinf(3 * t + i))));
        }
        break;
    }
    case CASE_CARDS:
    case CASE_OVERLAY:
    case CASE_OPACITY: {
        static const gsp_component_key_t cards[][6] = {
            { SIX(GSP_BENCH_OBJ_KEY_CARDS) }, { SIX(GSP_BENCH_OBJ_KEY_OVERLAY) }, { SIX(GSP_BENCH_OBJ_KEY_OPACITY) },
        };
        int pad = w / 24;
        for (int i = 0; i < 6; ++i) {
            move_tracked(ui, cards[lab.index - CASE_CARDS][i], i,
                         pad + i % 3 * ((w - 2 * pad) / 3),
                         h / 8 + i / 3 * (h * 3 / 8) + (int)(h * .033f * (1 + sinf(4 * t + i))));
        }
        if (lab.index == CASE_OVERLAY) {
            UPDATE(esp_gsp_set_color(ui, GSP_BENCH_BIND_VEIL, tint(slot)));
        } else {
            lab.unchanged += !lab.moved;
        }
        break;
    }
    default: {
        static const gsp_component_key_t images[CASE_COUNT][8] = {
            [CASE_RGB] = { EIGHT(GSP_BENCH_OBJ_KEY_RGB) },
            [CASE_ARGB] = { EIGHT(GSP_BENCH_OBJ_KEY_ARGB) },
            [CASE_TILT] = { EIGHT(GSP_BENCH_OBJ_KEY_TILT) },
            [CASE_MASK] = { EIGHT(GSP_BENCH_OBJ_KEY_MASK) },
            [CASE_RGB_OPA] = { EIGHT(GSP_BENCH_OBJ_KEY_RGB_OPA) },
            [CASE_ARGB_OPA] = { EIGHT(GSP_BENCH_OBJ_KEY_ARGB_OPA) },
        };
        for (int i = 0; i < 8; ++i) {
            float a = t * 3 + i * .81f;
            UPDATE(esp_gsp_component_set_position(ui, images[lab.index][i],
                                                  (2 * (i % 4) + 1) * w / 8 - half + (int)(half * .55f * cosf(a)),
                                                  (3 + 2 * (i / 4)) * h / 8 - half + (int)(h / 12 * sinf(a))));
        }
        break;
    }
    }
}

static void prepare(esp_gsp_handle_t ui, unsigned index, int width, int height)
{
    lab.w = width;
    lab.h = height;
    lab.phase = WARM;
    lab.index = index;
    lab.updates = 0;
    check_surfaces(ui, true);
    if (index == CASE_ENERGY) {
        /* Reset both rolling histories before every lap. */
        int32_t points[60];
        unsigned count = width == 240 ? 48 : 60;
        for (unsigned j = 0; j < 2; ++j) {
            for (unsigned i = 0; i < count; ++i) {
                points[i] = lroundf(50 + 25 * sinf(i * .19f + j * 2) + 12 * cosf(i * .57f));
            }
            UPDATE(j ? gsp_bench_power_load_set_series(ui, points, count) :
                   gsp_bench_power_solar_set_series(ui, points, count));
        }
    }
    drive(ui, 0);
}

#ifdef ESP_PLATFORM
/* The benchmark has one presenter. Commits and application ticks execute on the
 * same render task. This timestamps successful admission, not panel scanout. */
esp_err_t __real_esp_display_presenter_commit_frame_with_receipt(
    esp_display_presenter_t *presenter, const esp_display_presenter_submit_t *submit,
    bool track, esp_display_presenter_frame_receipt_t *receipt);

esp_err_t __wrap_esp_display_presenter_commit_frame_with_receipt(
    esp_display_presenter_t *presenter, const esp_display_presenter_submit_t *submit,
    bool track, esp_display_presenter_frame_receipt_t *receipt)
{
    esp_err_t ret = __real_esp_display_presenter_commit_frame_with_receipt(presenter, submit, track, receipt);
    if (lab.phase != SAMPLE) {
        return ret;
    }
    if (ret != ESP_OK || !receipt || !receipt->frame_id) {
        ++lab.errors;
        return ret;
    }
    int64_t now = esp_timer_get_time();
    if (lab.commits) {
        int64_t gap = now - lab.last_commit;
        if (lab.commits > SAMPLE_SECONDS * MAX_HZ || gap <= 0 || gap > UINT32_MAX) {
            ++lab.errors;
        } else {
            lab.gaps[lab.commits - 1] = (uint32_t)gap;
            lab.late_gaps += gap * cases[lab.index].hz > 1500000;
        }
    }
    lab.last_commit = now;
    ++lab.commits;
    return ret;
}

static int compare_gap(const void *a, const void *b)
{
    uint32_t left = *(const uint32_t *)a, right = *(const uint32_t *)b;
    return (left > right) - (left < right);
}

void bench_apps_enter(esp_gsp_handle_t ui, unsigned index, int width, int height, bool measured)
{
    lab.errors = 0;
    if (index == CASE_CACHED || index == CASE_LIVE) {
        lab.w = width;
        /* Allocate only while testing canvas. A compact pair of double
         * buffers uses 9600 bytes on a small RGB565 board without PSRAM. */
        for (unsigned i = 0; i < 4; ++i) {
            if (!surfaces[i].pixels) {
                size_t bytes = SURFACE_W * SURFACE_H * PIXEL_BYTES;
                surfaces[i].pixels = heap_caps_aligned_alloc(64, bytes, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
                if (!surfaces[i].pixels && width < 800) {
                    surfaces[i].pixels = heap_caps_aligned_alloc(64, bytes, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
                }
            }
        }
    }
    char text[32];
    snprintf(text, sizeof(text), "%s / %u Hz", measured ? "RUN" : "WARM UP", cases[index].hz);
    UPDATE(esp_gsp_set_text(ui, GSP_BENCH_BIND_APP_STATS, text));
    prepare(ui, index, width, height);
}

void bench_apps_start(esp_gsp_handle_t ui)
{
    check_surfaces(ui, false);
    lab.next_slot = lab.commits = lab.late_gaps = 0;
    lab.unchanged = lab.max_skip_run = 0;
    lab.last_commit = 0;
    esp_gsp_render_error_stats(ui, &lab.failures, NULL);
    lab.phase = SAMPLE;
}

void bench_apps_tick(esp_gsp_handle_t ui, int64_t elapsed_us)
{
    /* Never replay missed slots or round a 60 Hz period to 16 ms. */
    if (elapsed_us < 0 || elapsed_us >= SAMPLE_SECONDS * 1000000) {
        return;
    }
    unsigned slot = (unsigned)(elapsed_us * cases[lab.index].hz / 1000000);
    if (slot >= lab.next_slot) {
        unsigned skipped = slot - lab.next_slot;
        if (skipped > lab.max_skip_run) {
            lab.max_skip_run = skipped;
        }
        lab.next_slot = slot + 1;
        ++lab.updates;
        drive(ui, slot + 1);
    }
}

bool bench_apps_finish(esp_gsp_handle_t ui, uint32_t frames, uint64_t wall_us,
                       uint64_t render_us, uint64_t submit_us, bool cpu_valid)
{
    lab.phase = OFF;
    unsigned hz = cases[lab.index].hz;
    uint32_t failures = 0;
    esp_gsp_render_error_stats(ui, &failures, NULL);
    check_surfaces(ui, false);
    unsigned missed = SAMPLE_SECONDS * hz - lab.updates;
    unsigned tail = SAMPLE_SECONDS * hz - lab.next_slot;
    unsigned max_skip_run = tail > lab.max_skip_run ? tail : lab.max_skip_run;
    /* No synthetic first interval. Never report a truncated percentile.
     * Sorting, UART and the results update are outside the sample. */
    unsigned gaps = lab.commits && lab.commits <= SAMPLE_SECONDS * MAX_HZ + 1 ? lab.commits - 1 : 0;
    unsigned late_run = 0, max_late_run = 0;
    for (unsigned i = 0; i < gaps; ++i) {
        late_run = lab.gaps[i] > 1500000U / hz ? late_run + 1 : 0;
        if (late_run > max_late_run) {
            max_late_run = late_run;
        }
    }
    qsort(lab.gaps, gaps, sizeof(lab.gaps[0]), compare_gap);
    uint32_t p50 = gaps ? lab.gaps[(gaps - 1) / 2] : 0;
    uint32_t p95 = gaps ? lab.gaps[(95 * gaps - 1) / 100] : 0;
    bool valid = cpu_valid && frames == lab.commits && gaps && frames <= lab.updates &&
                 lab.unchanged < lab.updates && !lab.errors && failures == lab.failures &&
                 render_us <= wall_us && submit_us <= wall_us - render_us;
    printf("bench: paced case=%s target_hz=%u frames=%"PRIu32" wall_us=%"PRIu64
           " render_us=%"PRIu64" submit_us=%"PRIu64" updates=%u skipped=%u"
           " commits=%"PRIu32" late=%"PRIu32" p95_gap_us=%"PRIu32" max_gap_us=%"PRIu32
           " errors=%u render_errors=%"PRIu32" valid=%d\n",
           cases[lab.index].id, hz, frames, wall_us, render_us, submit_us, lab.updates, missed,
           lab.commits, lab.late_gaps, p95, gaps ? lab.gaps[gaps - 1] : 0,
           lab.errors, failures - lab.failures, valid);
    printf("bench: cadence case=%s unchanged=%u p50_gap_us=%"PRIu32" max_late_run=%u max_skip_run=%u\n",
           cases[lab.index].id, lab.unchanged, p50, max_late_run, max_skip_run);
    return valid;
}

void bench_apps_leave(esp_gsp_handle_t ui)
{
    stop_surfaces(ui);
    for (unsigned i = 0; i < 4; ++i) {
        if (!atomic_load(&surfaces[i].busy)) {
            heap_caps_free(surfaces[i].pixels);
            surfaces[i].pixels = NULL;
        }
    }
}
#else
/* Use the same setters and raster inputs, never host scores. */
static uint8_t preview_pixels[4][160 * 120 * 3];
static uint16_t preview_bind;

void bench_apps_preview(esp_gsp_handle_t ui, int width, int height, bool rgb888)
{
    static const struct {
        uint16_t bind;
        unsigned paced;
        const char *title;
    } pages[] = {
#define BENCH_PAGE_TRANSITION_LEFT 0
#define BENCH_PAGE_TRANSITION_RIGHT 0
#define BENCH_PAGE_TRANSITION_UP 0
#define BENCH_PAGE_TRANSITION_DOWN 0
#define BENCH_PAGE_TRANSITION_FADE 0
#define BENCH_PAGE_TRANSITION_FADE_THROUGH_BLACK 0
#define BENCH_PAGE_DRAG_COMMIT 0
#define BENCH_PAGE_DRAG_CANCEL 0
#define BENCH_PAGE_DRAG_FLICK 0
#define BENCH_PAGE_DRAG_FADE 0
#define BENCH_ENABLE_DRAWER 1
#define APP(id, title, rate, lv, ew) { GSP_BENCH_BIND_LAB_##id, CASE_##id + 1, title },
#define RETIRED(...)
#define BENCH_CASE(id, bind, title, category, dwell) { bind, 0, title },
#include "bench_cases.inc"
#undef BENCH_CASE
    };
    const unsigned count = sizeof(pages) / sizeof(pages[0]);
    preview_rgb888 = rgb888;
    for (unsigned i = 0; i < count; ++i) {
        bool visible = false;
        if (!pages[i].bind || esp_gsp_get_visible(ui, pages[i].bind, &visible) != ESP_GSP_OK || !visible) {
            continue;
        }
        if (preview_bind == pages[i].bind) {
            if (pages[i].paced) {
                drive(ui, ++lab.updates);
            }
            return;
        }
        preview_bind = pages[i].bind;
        if (lab.w && lab.index < CASE_COUNT) {
            check_surfaces(ui, false);
            stop_surfaces(ui);
            lab.index = CASE_COUNT;
        }
        char text[24];
        snprintf(text, sizeof(text), "%02u/%u", i + 1, count);
        UPDATE(esp_gsp_set_text(ui, GSP_BENCH_BIND_APP_INDEX, text));
        UPDATE(esp_gsp_set_text(ui, GSP_BENCH_BIND_APP_TITLE, pages[i].title));
        UPDATE(esp_gsp_set_value(ui, GSP_BENCH_BIND_APP_STEP, i + 1));
        UPDATE(esp_gsp_set_visible(ui, GSP_BENCH_BIND_APP_HUD,
                                   pages[i].bind != GSP_BENCH_BIND_P_MESSAGES && pages[i].bind != GSP_BENCH_BIND_P_STORM));
        UPDATE(esp_gsp_set_visible(ui, GSP_BENCH_BIND_APP_FOOTER, pages[i].paced != 0));
        if (pages[i].paced) {
            for (unsigned j = 0; j < 4; ++j) {
                surfaces[j].pixels = preview_pixels[j];
            }
            prepare(ui, pages[i].paced - 1, width, height);
            UPDATE(esp_gsp_set_text(ui, GSP_BENCH_BIND_APP_STATS, "PREVIEW"));
            fprintf(stderr, "bench: preview=%s\n", cases[lab.index].id);
        }
        return;
    }
    preview_bind = UINT16_MAX; /* Results overlay, no workload layer. */
    UPDATE(esp_gsp_set_visible(ui, GSP_BENCH_BIND_APP_HUD, false));
    UPDATE(esp_gsp_set_visible(ui, GSP_BENCH_BIND_APP_FOOTER, false));
}

void bench_apps_preview_reset(void)
{
    if (lab.w || lab.errors || preview_bind) {
        fprintf(stderr, "bench: preview errors=%u\n", lab.errors);
    }
    preview_bind = 0;
    memset(&lab, 0, sizeof(lab));
}
#endif
