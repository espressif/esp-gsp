# Display Presentation

ESP-GSP delegates framebuffer ownership, tearing control, rotation and panel
transfers to the `esp_display_present` dependency. Applications provide
one display target configuration and normally leave the presentation mode on
`ESP_DISPLAY_PRESENT_MODE_AUTO`.

## Upgrading from ESP-GSP 1.12

ESP-GSP 1.12.2 uses Present 1.x. The display configuration layout changed
in Present 2.x. Linking an older prebuilt library against the new headers
can succeed and still read the wrong fields.

1. Save your project, `sdkconfig`, `dependencies.lock` and tool versions.
   Check `components/` and `override_path` for stale local copies. In the existing
   `idf_component.yml`, set `espressif/esp-gsp` to `^1.13.0`. If the project
   or BSP pins `espressif/esp_display_present` to 1.x, use a compatible 2.x
   version. In the Registry 1.12.2 Hello World example, check both
   `main/idf_component.yml` (GSP) and `components/hw_init/idf_component.yml` (Present).
   Rebuild any BSP that embeds the display configuration.
2. Use GSPC 0.14.0. Check project overrides in `.gspc_version` and
   `GSPC_EXECUTABLE`. Configuration ABI 5 requires a clean rebuild of the
   core, project-config bridge and callers. CMake rejects GSPC 0.13.0 (ABI 4).
3. Run `idf.py -B build-gsp-113 reconfigure`. Check `dependencies.lock` for
   ESP-GSP 1.13.x and Present 2.x, then run `idf.py -B build-gsp-113 build`.
   Regenerate externally packed bundles too.
   In Studio, select `build-gsp-113` under **Project Settings → Build and Preview →
   Choose Build Directory…**. In DeepSeek Harness and GSP MCP calls, also pass
   `"build_dir": "build-gsp-113"`. Studio's selection applies only to Studio.
4. Check the app image size and the space left in the target app partition
   in the build output. Flash with `idf.py -B build-gsp-113 -p PORT flash monitor`.
   Verify the first frame, touch coordinates and suspend/resume on the panel.
   To roll back, restore the saved project, configuration, lock and tools.
   Rebuild in a clean directory.

If LVGL shares the presenter, use `esp_lv_present` 0.2.x with LVGL 9.5 or
newer within 9.x. Stop the LVGL binding on its owner task, wait for
`esp_display_presenter_quiesce()` to succeed, then resume GSP with the
original pause token.

## Panel classes

The location of frame memory determines the presentation strategy:

| Panel class | Frame memory | AUTO behavior |
|---|---|---|
| RGB / MIPI-DSI | Host framebuffer continuously scanned by the panel | Partial rendering with two or three framebuffers |
| SPI / QSPI with TE | GRAM inside the panel | Compose a full frame, then start its transfer at TE. A transfer can span several bands of rows. |
| SPI / QSPI without TE | GRAM inside the panel | Free-running dirty-area transfers |

The application should describe the hardware accurately and let the presenter
select the strategy. Do not infer the panel interface from the SoC: one SoC can
be used with several display interfaces.

## Recommended configuration

Initialize the target structure supplied by the BSP or board layer:

```c
esp_display_present_target_config_t display;
ESP_ERROR_CHECK(board_display_init(&display));

esp_gsp_esp_lcd_config_t lcd = ESP_GSP_ESP_LCD_CONFIG_INIT();
lcd.display = display;
lcd.touch = touch; /* optional */
```

With `esp_display_present` 2.x, AUTO selects `DOUBLE_PARTIAL` for two
framebuffers or `TRIPLE_PARTIAL` for three. Provide the driver-owned buffers
and their count in `target.fb`, or leave the count at zero to query the RGB
or MIPI-DSI panel driver. A single scanout buffer is unsupported.

On ESP32-S3 RGB, select **Data cache line size → 64 Bytes**
(`CONFIG_ESP32S3_DATA_CACHE_LINE_64B=y`) so the driver can supply 64-byte-aligned
framebuffers. An unaligned address can cause Presenter creation to fail with
`ESP_ERR_INVALID_ARG`. Enable bounce buffers in the panel driver. If the driver
cannot report framebuffer information, set `target.hw.rgb_bounce_buffer`
to match the driver's `bounce_buffer_size_px > 0`. Setting this flag alone
does not allocate buffers.

On ESP32-S31, RGB scanout shares memory bandwidth with rendering and frame
copies. The 800×480 RGB888 example requests an 18 MHz pixel clock, PSRAM XIP
(`CONFIG_SPIRAM_XIP_FROM_PSRAM=y`) and 128-byte LCD DMA bursts. GSP leaves
PPA transfer bursts at the driver default.

If you see `LCD underrun`, check the actual PSRAM clock, bus width and XIP
settings first. Test the highest supported memory bandwidth for your board,
or lower the panel refresh rate within its timing limits. Repeat the busiest
animation, including the first frame and sustained scrolling. Keep the panel
timing fixed when comparing renderers. Presenter's optional
`CONFIG_ESP_DISPLAY_PRESENT_DMA2D_BURST_32` affects DMA2D frame copies in all
presenters in the build. It cannot guarantee uninterrupted scanout.

For a fixed panel, Presenter 2.1 adds an optional **Linked display backends**
choice to reduce flash usage. Select `ESP_DISPLAY_PRESENT_BACKENDS_FB` for
RGB/MIPI-DSI, `ESP_DISPLAY_PRESENT_BACKENDS_REGION` for Panel IO without TE,
or `ESP_DISPLAY_PRESENT_BACKENDS_TE` for TE synchronization. Keep all backends
when the application switches between these modes. AUTO cannot enable an
excluded backend. Presenter 2.0 lacks this build option.

With Presenter 2.1, two Panel IO draw buffers and no TE, you can also try
`CONFIG_ESP_DISPLAY_PRESENT_REGION_INLINE`. It removes the submit task but
makes the caller submit each tile. Compare CPU use at the same update rate,
caller latency and the largest free DMA block. Keep background submission
if frequent small updates or lower-priority tasks miss their deadlines.

For SPI and QSPI targets, provide TE configuration only when the signal is
wired and usable. A zeroed TE configuration means that TE synchronization is
disabled; GPIO 0 remains valid when TE is explicitly enabled.

## Memory-constrained GRAM panels

Partition rendering modes share one draw-buffer pool configured through
`target.drawbuf`. `target.drawbuf.lines` controls the height of each
presenter-owned draw stripe. Zero selects a stripe height derived from a
32 KiB default. Free-running GRAM defaults to two draw buffers. TE-synchronized
and partial framebuffer modes can also select two on multicore targets when
their memory checks allow it, otherwise one; their automatic second buffer is
optional if allocation fails. Set `buffers = 1` to require a single draw buffer. Set
`lines` explicitly when the product needs a different memory bound, and use
`target.drawbuf.in_psram` only when the panel transfer path can consume that
memory. Values greater than the logical height and buffer counts greater
than two are rejected.

For RGB and MIPI-DSI, `DOUBLE_PARTIAL` and `TRIPLE_PARTIAL` use this pool
to render each stripe before copying it to a driver framebuffer. Increasing
stripe height can reduce the number of submissions at the cost of more
working memory. For a partitioned presenter, call
`esp_display_presenter_get_drawbuf()` before rendering starts or from the bound
render task to check the actual `lines`, `count` and `bytes` per buffer.
Calling from another task after rendering starts can return `ESP_ERR_INVALID_STATE`.
To check the tile count from a control task, read `tile_count` with
`esp_display_presenter_get_effective_config()`.

On ESP32-C61 with a 320-pixel-wide ST77926 panel, one 32-row RGB565 buffer
takes 20 KiB. A 40-row buffer needs 25 KiB in one block. When testing a
larger buffer, size the SPI bus for the largest transfer as well. Compare
both the minimum free internal heap and drag latency under your normal
workload. A higher full-repaint rate can hide slower interactions.

## Rotation

The scene remains in logical coordinates. The presenter maps logical damage
and pixels to the physical panel according to the configured rotation.
Applications must compile a scene resolution matching the logical orientation;
90° and 270° therefore use transposed width and height for non-square panels.
The bundle `RGB565` or `RGB888` pixel format must also match the display
target; rotation does not convert between pixel formats.

Present 2.x can rotate Panel IO transfers without TE. Rotation uses staging
memory. Rotated FULL and DIRECT modes need an additional logical canvas.
For a 320×480 ST77926 panel at 90° or 270°, supply a 480×320 scene. A
four-pixel constraint on physical X and width then applies to logical Y and
height. Set `lcd.render_alignment.y_pixels` and `height_pixels` to 4.

For SPI and QSPI, size `spi_bus_config_t.max_transfer_sz` for the largest
color transfer sent to the panel. With ESP-IDF 6.2, do not assume the LCD
driver will split an oversized transfer. A rotated band can exceed the
original draw buffer. The ST77926 example reserves the larger of the tile
size and `CONFIG_ESP_DISPLAY_PRESENT_IO_STAGING_SLOT_BYTES`. Check this
limit first if the log shows `txdata transfer > host maximum`.

Calibrate `lcd.touch` in the physical panel coordinate system. GSP calls
`esp_display_presenter_map_point()` for each contact. Apply the presenter
rotation only once. If the BSP already rotates the panel and touch together,
leave the presenter rotation at zero.

For ESP32-P4 PPA rotation at 90°/270°, use an ESP-IDF SDK containing
the [PPA SRM rotation fix](https://github.com/espressif/esp-idf/commit/469aa16c3502c6860dbc70511dcb2f922bc6c57d)
or its release-branch backport. Earlier drivers can wait indefinitely for
certain strip geometries during MIPI-DPI scanout. The fix belongs to the SDK
driver; existing GSP display settings can remain unchanged.

## Transitions

Scene transitions normally use retained snapshots. When memory is constrained,
set `ESP_GSP_FIELD_ENABLE_TRANSITION_SNAPSHOTS` to zero with
`esp_gsp_config_set()` to request the lower-memory path. Supported slide and
fade-through-black transitions then render visible partitions directly when
the display contract permits it. A requested cross-fade cannot run without
both scene snapshots and uses the zero-snapshot fade-through-black fallback
instead.

## Rendering and SDK integration

Rendering optimizations apply automatically, including native RGB888 image
opacity. Evaluate frame production and display submission separately when
comparing performance; no additional application API is required.

When the presenter leases a DIRECT framebuffer in PSRAM, ESP32-P4 and
ESP32-S31 draw eligible layered RGB565 and RGB888 regions in horizontal bands.
P4 sizes the bands for its L2 cache. S31 uses up to 24 KiB of the existing
framebuffer per band and needs no scratch allocation. Simple backgrounds
and scenes with custom drawing, masks or warps use the ordinary DIRECT path.
Panel-IO displays with onboard GRAM use the PARTITION contract and its draw
buffers, including on chips with PSRAM.

For an ESP32-S3 product that draws layered RGB565 images into a PSRAM DIRECT
framebuffer, enable `CONFIG_ESP_GSP_S3_DIRECT_SCRATCH` to stage complex regions
in internal RAM. Each frame borrows up to 16 KiB when needed and releases it
after rendering. If internal RAM is scarce, the renderer draws directly into
the framebuffer. Partitioned displays continue to use their draw buffers. If a
product uses both modes, compare frame times in both modes on the final firmware
with the option on and off.

When ESP32-S31 executes instructions from PSRAM, the acceleration fence is
placed in internal instruction memory to reduce cache contention. Its small
internal-memory cost depends on link alignment; selection and synchronization
of hardware acceleration are unchanged.
For source builds with compile-time LTO enabled, this placement is skipped to
avoid disabling the component's LTO. Prebuilt consumers can still use it.

For P4 prebuilt builds, configure the ESP-IDF silicon revision to match the
board. `CONFIG_ESP32P4_SELECTS_REV_LESS_V3` selects the pre-v3 library;
other P4 builds select the v3-or-later library. Reconfigure and rebuild after
changing the revision. The DMA2D adapter is compiled with the consuming ESP-IDF
SDK so its driver configuration uses that SDK's structure layout.

### ESP32-P4 resets before the application starts

If the log stops before `app_main`, save it with the ELF and the exact SDK
revision. Decode the return address with that ELF. For intermittent store
faults during task creation on dual-core ESP32-P4, check
[esp-idf#19369](https://github.com/espressif/esp-idf/issues/19369) and use the
SDK fix when available. The display buffers have not been initialized yet.

To test the P4-EYE benchmark workaround in your own application on ESP-IDF
6.1.1, copy `examples/performance/benchmark/main/bench_p4_eye_cache.c` into
your `main` directory. Add the following after `idf_component_register()` in
`main/CMakeLists.txt`. Skip this step if the project already wraps
`cache_hal_init`.

```cmake
option(APP_P4_L1D_PRELOAD "Test conservative P4 L1D preloading" OFF)
if(APP_P4_L1D_PRELOAD AND CONFIG_IDF_TARGET_ESP32P4
   AND CONFIG_ESP32P4_REV_MIN_FULL GREATER_EQUAL 300 AND CONFIG_SPIRAM_XIP_FROM_PSRAM
   AND NOT CONFIG_FREERTOS_UNICORE AND NOT CONFIG_APP_BUILD_TYPE_PURE_RAM_APP
   AND NOT CONFIG_CACHE_ARBITER_LIVELOCK_FIX AND IDF_VERSION_MAJOR EQUAL 6
   AND IDF_VERSION_MINOR EQUAL 1 AND IDF_VERSION_PATCH EQUAL 1)
    target_sources(${COMPONENT_LIB} PRIVATE "bench_p4_eye_cache.c")
    target_link_options(${COMPONENT_LIB} INTERFACE "-Wl,--wrap=cache_hal_init")
endif()
```

Build with `idf.py -DAPP_P4_L1D_PRELOAD=ON build`. Check the link map for
`__wrap_cache_hal_init`. Compare with `OFF` using the same board and workload.
Test repeated resets, power cycles and frame timing. This changes the CPU's
L1D preload policy for the entire application. ESP-GSP leaves it unchanged.
Remove the workaround and retest when upgrading the SDK.

## Panel commands during refresh

If a brightness command uses the same SPI or QSPI panel as the UI, send the last
slider value to the application task that owns the display. Keep panel I/O out of
render and event callbacks. Stop other producers, then follow the
[lifecycle rules](lifecycle.md).

1. Call `esp_gsp_esp_lcd_pause(ui, timeout_ms, &token)`. Only `ESP_OK` permits panel I/O.
   On `ESP_ERR_TIMEOUT` the UI is still active. On `ESP_ERR_NOT_FINISHED`, use the returned
   token only to recover the UI.
2. Finish the command before resuming. Even if the command fails, call
   `esp_gsp_esp_lcd_resume_paused(token, &ui)`. Keep the token and borrowed resources
   until resume succeeds.

Pause releases decoded images and resume forces a full redraw. For continuous dimming,
prefer independent backlight control where the board supports it.

## Diagnosing memory pressure

- For `Render stack low`, record `allocated` and `minimum_free` in bytes. Move large
  callback buffers off the render stack. If needed, increase
  `esp_gsp_esp_lcd_config_t.task_stack_size` and repeat the same interaction.
- For image or display allocation failures, compare `heap_caps_get_largest_free_block()`
  with the requested allocation using the same capability flags. Check before and
  after starting other services. Use [image buffer statistics](media-and-data.md)
  to separate cache, input and decoder costs from the rest of the heap.

### SPI or QSPI stalls after other services start

On an ESP32-S31 Mosaico with a 480×480 RGB565 CO5300, budget draw buffers
and temporary copies for queued transfers separately. Ten simultaneous
8 KiB bounce buffers would cost 80 KiB. The actual cost depends on the driver
and queue. At the first frame and again under peak Wi-Fi and audio load,
compare free bytes, the low-water mark and the largest contiguous block.
Call `heap_caps_get_free_size()`, `heap_caps_get_minimum_free_size()` and
`heap_caps_get_largest_free_block()` with `MALLOC_CAP_INTERNAL | MALLOC_CAP_DMA`.

- Only if the chip, IDF, driver and buffers support direct DMA from PSRAM,
  set `io_config.flags.psram_dma_direct = true` before creating the IO.
  Match `target.hw.spi_psram_dma_direct` to this flag. The latter alone
  cannot enable the driver feature.
- Compare memory headroom and throughput with `target.drawbuf.buffers = 1`
  and automatic selection. The UI command queue and SPI transfer queue are independent.
- If the BSP requires a four-pixel physical X origin and width alignment,
  set `lcd.render_alignment.x_pixels` and `lcd.render_alignment.width_pixels`
  to 4 for unrotated partial transfers. The full-width TE transfer in this
  example starts at 0 and spans 480 pixels, already aligned. Check the driver
  requirements for other panels.

## Ownership boundary

The application and BSP own hardware description and product policy. ESP-GSP
owns logical scene damage, command replay, transitions, and frame planning.
The presenter owns:

- target classification and AUTO selection;
- framebuffer discovery and coherence;
- physical transforms and cache synchronization;
- TE, DMA/PPA transfers and completion fences;
- callback-safe stop and deletion.

Application and framework code should not register panel callbacks or repair
framebuffers independently of the presenter. Custom board integration should
provide one accurate display target instead of depending on internal renderer,
backend, or platform source layout.
