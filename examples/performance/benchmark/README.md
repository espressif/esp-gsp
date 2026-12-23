# ESP-GSP Hardware Benchmark

Run **one 68-case loop** on the target display. A warm-up lap is followed
by a measured lap, a results carousel and a new measured lap starting at
Orbit. No touch or extra application artwork pack is required.

## Quick start

1. From `examples/performance/benchmark` or the extracted `benchmark`
   directory, choose the [build command](#build) for your board and wiring.
2. Flash and monitor the same build directory, for example
   `idf.py -B build_esp32p4 -p PORT flash monitor`. Replace `PORT` with the
   confirmed device port. Use `idf.py --preview` on S31.
3. Check `bench: run mode=full cases=68` and `protocol=32`. Save the log
   from boot through `bench: warm-up lap done, measuring` and the first
   `bench: measurement end`. Allow about 12–14 minutes; slow panels and
   in-flight gestures can take longer. [Automated capture](#capture-a-board-matrix)
   resets the selected boards; close other monitors first.
4. Export the validated log with Python 3.10+:

```sh
python3 tools/app_report.py boot.log > cases.csv
```

For a single workload use [soak mode](#saturation-soak). Without a board,
preview Orbit with the [native PC backend](#native-c-ui-backend).

## Reading the results

Compare the **same case**, not a mixed-rate lap average. A slow case can
be valid. A missing or inconsistent workload record is not a valid result.

- The 23 paced cases target 20, 30 or 60 updates/s over 3 s with native
  damage. Check `updates` and `skipped` first: a missed driver slot is not
  a dropped display frame. Then compare actual FPS and commit intervals.
  Lower CPU at a lower achieved rate does not prove matched-rate efficiency.
- For `CACHED`, `SCROLL`, `READER`, `CARDS` and `OPACITY`, `unchanged`
  counts updates where all integer positions stayed the same. For example,
  180 updates with 27 unchanged positions and 153 commits means the driver
  met its 60 Hz schedule. The actual submission rate is still about 51 FPS.
  `LIVE` regenerates its pixels even when its position stays fixed.
- The 35 stress pages and 10 transitions or gestures report `work_units`
  independently of background repaint traffic. Units are case-specific:
  GIF patches, QOI publications, Canvas callbacks or completed operations.
- Result cards show per-case FPS, CPU and render/submit milliseconds. The
  header shows CPU and page number, not a combined score. On-screen values
  are rounded. Use [raw metrics](#metrics) and [compare logs](#compare-logs)
  for optimization work.

## Visual showcase

`idf.py -DGSP_BENCH_SHOWCASE=ON build` loops six selected pages for eight
seconds each without scoring. Disable soak and Presenter metrics first.
Restore `-DGSP_BENCH_SHOWCASE=OFF` for measurements.

## Coverage and pressure modes

| Family | Workloads |
| --- | --- |
| Primitives and blending | Rectangles, rounded containers, shapes, gradients, six arcs, translucent fills/layers and overlays |
| Text and scrolling | Labels, full-screen text, scrolling rows, grid album, variable-height message bubbles, three momentum wheels |
| Media | Eight moving RGB/alpha images, nine-image QOI grid, runtime scaling, arbitrary/cardinal rotation, wallpaper, four GIF players and sparse animation patches |
| Controls and navigation | Clock needles, widgets, page flow, stack view, tab/table/keyboard/modal composites, repeated drawer open/close |
| Motion and composition | Static and template-instance movement, Canvas/GRAM-TE workload, mixed industrial render storm |
| Capacity ladder | 1 / 8 / 32 / 64 overlapping translucent rectangles, fixed size and alpha, deterministic placement |
| Verified selection | Dedicated dropdown open, select, read-back and repeat loop |
| Transitions and gestures | Four slide directions, cross-fade, fade-through-black, drag commit/cancel/flick/fade |

All 34 authored widget types in GSPC's registry are present at every supported
resolution. The [coverage matrix](COVERAGE.md) lists the drivers and checks
for each case. The stable case table is [`main/bench_cases.inc`](main/bench_cases.inc).

`GSP_BENCH_FULL_REPAINT=ON` (default) requests a background color change
every 1 ms on the 35 stress pages only. The render task may delay or
coalesce updates. `-D GSP_BENCH_FULL_REPAINT=OFF` keeps the same drivers
but removes forced repaint to expose dirty-region behavior. This is not
an idle-power test. Paced cases and transitions keep their own update
policies in both modes. Keep native and full runs separate.

## Data collection and publication

Record the board identity, SDK revision, configuration, firmware and logs.
For optimization decisions alternate at least three independent boots per
build on the same board; see [repeat comparisons](tools/README.md#screen-repeated-builds-before-publication).
The [hardware results](https://docs.espressif.com/projects/esp-gsp/master/guide/hardware-benchmark/index.html)
separate the protocol 32 single-lap snapshot (12 boards, one mode each)
from the historical protocol 30 matrix (13 boards, both modes). Protocol 32
retains the 68 cases of 31 but adds cadence records and changes the drag-cancel
endpoint. Rebuild both sides of an A/B comparison with the same benchmark
and protocol.

## Native C UI backend

`pc/` directly compiles `main/bench_apps.c` with
[sim_bridge](https://github.com/espressif/esp-gsp/blob/master/tools/sim_bridge/README.md). From the application root,
copy the example once so CMake prepares its fonts and assets outside
`managed_components`. The first build downloads the example assets unless the
archive is already cached. Repeat only the last command for later previews.

```sh
python -m pip install -U esp-gsp-tools
python -c "import shutil; shutil.copytree('managed_components/espressif__esp-gsp/examples/performance/benchmark', 'benchmark')"
python managed_components/espressif__esp-gsp/tools/sim_bridge/run.py --project benchmark/pc
```

To preview edits in an extracted Benchmark project, run from its root after
configuring the target and use `--project pc` to select your local copy.
The runner automatically selects the component's GSPC and simulator versions.
Use `GSPC_EXECUTABLE` / `GSP_SIM_EXECUTABLE` for executable overrides.
The PC adapter opens the same RGB565 primary scene and drives Orbit.
This is a UI logic reuse example, not the full benchmark harness: board
setup, automatic page cycling, Canvas/media producers, dynamic list
fixtures and performance measurements are not ported. Backend mode disables
sim_host's automatic deployable list binders. Use the hardware workflow
below for benchmark results.

## Metrics

The CPU and FPS windows use the same ESP_TIMER endpoints after page setup
and before logging. A case finishes its in-flight gesture or transition;
use actual `elapsed_us`, not nominal dwell. Warm-up, result pages and
between-case logging are excluded. Asynchronous setup may still overlap
sampling. Aggregate counters sum case windows, not rounded rates.

- **Wall FPS** = `frames × 1000000 / elapsed_us`. These are submitted
  engine frames, not optical refresh. An unchanged update may submit none.
- **Active FPS** divides by render-path `busy_us` instead. This includes
  `render_us` (raster) and `submit_us` (buffer acquisition, synchronization,
  transfer and waits). Do not add these fields to `busy_us`. Viewport
  snapshots can contribute frames outside this path.
- **Paced P50/P95** use nearest rank over all N−1 gaps between successful
  Presenter commits. `late` counts gaps exceeding 1.5 target periods.
  `max_late_run` counts consecutive late gaps; `max_skip_run` counts
  consecutive missed driver slots, including leading and trailing slots.
  Stationary coordinates may lengthen raw gaps. The commit timestamp is
  taken on return, not at VSYNC.
- **Transition latency** uses the latest 16 or fewer completions for P50
  and P95, and all completions for mean/max. Check `no_visual` and
  `path_failures`. `DRAG_CANCEL` measures from release injection through
  the LCD transition's return to origin, not just the release call as in
  protocol 31. No return frame, a backend error or a missing completion
  invalidates the sample. This does not measure optical completion.
- **CPU busy** estimates all-core scheduled non-idle time:
  `100 × (1 − (idle_us − idle_adjust_us) / (cores × total_us))`.
  One busy core on a dual-core board contributes 50%. CPU time per frame
  includes all tasks and can exceed wall time per frame.

The example enables FreeRTOS runtime statistics with 64-bit ESP_TIMER
counters. Each boundary samples at most 64 tasks into static storage.
The two snapshots cost `snapshot_us` combined; the portion inside the
window is not subtracted. Idle counters advance at task switches and
interrupt time is attributed to the interrupted task. This is not an ISR trace.

Each core must have one identifiable idle task. Protocols 30 and later retain
raw idle deltas and subtract only `max(raw_idle_us − total_us, 0)` per core
per window, limited to one tick (`ceil(1000000 / FREERTOS_HZ)` µs).
The adjustment changes reported busy by
`100 × idle_adjust_us / (cores × total_us)` percentage points; it is not
a bound on overall measurement error. The lap sums these adjustments
without clipping again. Missing snapshots, backwards counters or larger
excess invalidate the sample (`valid=0 busy_bp=-1`), not zero CPU.

### Diagnostics

- `pressure` records ticks, requested/accepted/rejected updates and errors.
  The callbacks normally dispatch inline. `qcmd/s` counts only drained
  queue commands and `svc us` covers command/input service per iteration.
  Neither includes inline application updates.
- `regions` reports planned pixels, not bus traffic. `viewport` reports
  snapshot attempts, starts, reuse, skips and fallback. UI `step_us`
  includes timers, physics and snapshot work; `aggregate ui` sums it.
  With `service_profile=off ui_timing=off`, zero service/UI counters mean
  unavailable, not free. `GSP_BENCH_DIAGNOSTICS=ON` requires a source build.
- `-DGSP_BENCH_PRESENT_METRICS=ON` adds per-case commit samples, buffer
  waits, wait time and timeouts. When `scanout=1`, `supply_misses` counts
  intervals with a backlog at the preceding VSYNC but no confirmed switch.
  This cannot prove optical frame loss. Keep instrumentation identical for A/B.
- `P_QOI` permits one replacement in flight to avoid cancelling pending
  decodes. The last publication can extend the window by up to one second
  plus scheduler delay. Accepted and published counts must match.
  `P_SCALE` uses a dynamic QOI only with the image cache enabled; otherwise
  it scales compiled RAW inputs. Check `image_cache` and `scale_source`.
- Media and Canvas deltas reset each measured lap. Lifetime peaks do not.
  Sampled heap deltas are not allocation high-water marks. For workload
  details, command counts and success criteria see [coverage](COVERAGE.md).

## Build

Export the matching ESP-IDF environment and build with the appropriate
configuration fragment. Separate build directories prevent retained target
settings from affecting another board.
Run target builds sequentially: ESP-IDF's component manager shares the
example's `managed_components` directory even with separate build directories.

```sh
# ESP32-P4, MIPI-DSI, RGB565
idf.py -B build_esp32p4 \
  -D SDKCONFIG=build_esp32p4/sdkconfig \
  -D SDKCONFIG_DEFAULTS=sdkconfig.defaults \
  set-target esp32p4 build

# ESP32-P4, MIPI-DSI, RGB888
idf.py -B build_esp32p4_rgb888 \
  -D SDKCONFIG=build_esp32p4_rgb888/sdkconfig \
  -D SDKCONFIG_DEFAULTS=sdkconfig.defaults \
  -D GSP_BENCH_RGB888=ON \
  set-target esp32p4 build

# ESP32-C3, SPI
idf.py -B build_esp32c3 \
  -D SDKCONFIG=build_esp32c3/sdkconfig \
  -D SDKCONFIG_DEFAULTS=sdkconfig.defaults \
  set-target esp32c3 build

# ESP32-S3, QSPI
idf.py -B build_esp32s3 \
  -D SDKCONFIG=build_esp32s3/sdkconfig \
  -D SDKCONFIG_DEFAULTS=sdkconfig.defaults \
  set-target esp32s3 build

# ESP32-S3, SPI
idf.py -B build_esp32s3_spi \
  -D SDKCONFIG=build_esp32s3_spi/sdkconfig \
  -D 'SDKCONFIG_DEFAULTS=sdkconfig.defaults;sdkconfig.defaults.esp32s3_spi' \
  set-target esp32s3 build

# ESP32-S3 LCD-EV-Board SUB3, 16-bit RGB 800x480
idf.py -B build_esp32s3_rgb \
  -D SDKCONFIG=build_esp32s3_rgb/sdkconfig \
  -D 'SDKCONFIG_DEFAULTS=sdkconfig.defaults;sdkconfig.defaults.esp32s3_rgb' \
  set-target esp32s3 build

# ESP32-S31, RGB565
idf.py --preview -B build_esp32s31 \
  -D SDKCONFIG=build_esp32s31/sdkconfig \
  -D SDKCONFIG_DEFAULTS=sdkconfig.defaults \
  set-target esp32s31 build

# ESP32-S31, RGB888
idf.py --preview -B build_esp32s31_rgb888 \
  -D SDKCONFIG=build_esp32s31_rgb888/sdkconfig \
  -D 'SDKCONFIG_DEFAULTS=sdkconfig.defaults;sdkconfig.defaults.esp32s31_rgb888' \
  -D GSP_BENCH_RGB888=ON \
  set-target esp32s31 build
```

The ESP32-S31 ST7262 RGB888 example requests an 18 MHz pixel clock in
1.13.0, down from 20 MHz in 1.12.2. This leaves more bandwidth for concurrent
LCD scanout and rendering. When comparing rendering performance, match the
pixel clock, PSRAM speed and XIP settings on both builds. See the
[display guide](https://docs.espressif.com/projects/esp-gsp/master/guide/display/index.html) for details.

Additional C5, P4-EYE, S31 RGB480 and Mosaico configurations are listed in the
[benchmark board adapters](boards/hw_init/README.md).

ESP-IDF automatically applies `sdkconfig.defaults.<target>` after the base
file. The SPI and RGB888 commands add another profile fragment on top. See the
[Kconfig guide](https://docs.espressif.com/projects/esp-gsp/master/reference/kconfig/index.html) for the loading and precedence rules.

The checked-in profiles are examples for specific boards, not a complete list
of supported panel combinations. Verify panel timing, buffering, rotation,
byte order, and anti-tearing behavior on the product hardware.

For 90° or 270°, use a square display or the 480×800 RGB565 scene on an
800×480 RGB panel. For the other profiles, choose 0° or 180° in the
benchmark. [Hello World](https://github.com/espressif/esp-gsp/blob/master/examples/usage/hello_world/README.md) also includes
rotated scenes for ST77926, ILI9341 and EK79007.

Add `-D GSP_BENCH_DEPLOYABLE=ON` to any build above to embed GMD metadata and
start the same benchmark through `esp_gsp_deployable_bundle_open()`. The
default remains the generated component-directory path. The startup log prints
`bench: bundle directory=deployable` or `generated` so captures identify the
path under test.

### Draw-buffer tuning

Add `-D GSP_BENCH_DRAWBUF_LINES=24` to an IDF build to request 24 rows
per draw buffer. Use `-D GSP_BENCH_DRAWBUF_COUNT=1` or `2` to control the
number of buffers independently. Reset both cached options to `0` for the board preset.
The build rejects values above the logical height. On C3, C5 and C61,
the board adapter also sizes the SPI host for the requested RGB565 tile.
On the C3 knob board, a request larger than the default tile budget uses
one buffer to leave internal RAM for the render task. The build rejects an explicit request
for two such buffers. If the board reports that a single tile exceeds
the largest available DMA block, reduce the row count.
When porting to another board, budget for a complete color transfer in
`max_transfer_sz`. For TE panels with indirect DMA, use the staging slot
size. Check the actual `drawbuf` value in the Present startup log.
An allocation fallback can also change the buffer count. Use the
[draw-buffer study](tools/README.md#screen-repeated-builds-before-publication)
to compare rows separately from the default benchmark.

With Present 2.1, RGB565 framebuffer presets try 48 KiB per internal draw
buffer on P4 and 40 KiB on S31 when rows are automatic and DMA memory permits.
At 1024 pixels wide, two 24-row buffers cost 32 KiB more than two 16-row buffers. Check
`internal_dma: largest` after startup before adding peripherals.
Set `CONFIG_ESP_DISPLAY_PRESENT_FB_TILE_PREFERRED_BYTES=0` to keep the
32 KiB target. RGB888 and SPI/QSPI retain their existing settings.
Present 2.0 may report the preferred setting as unknown and ignore it.

### Saturation soak

The default `full` run remains the reproducible all-case benchmark. To keep one
case under sustained load, add its stable ID and a per-cycle measurement
window to the normal build command:

```sh
-D GSP_BENCH_SOAK_CASE=P_STORM \
-D GSP_BENCH_SOAK_DWELL_MS=60000
```

The first 60-second cycle warms caches. Every following cycle prints a fresh
measured summary, displays its result, and continues. Other useful IDs include
`P_ROTATE`, `P_QOI`, `P_COMPOSITES`, `P_GRID`, and
`P_DRAWER`. The canonical ID, category, display name, and default dwell table
is [`main/bench_cases.inc`](main/bench_cases.inc); only `BENCH_CASE` rows support soak. A paced or unknown ID fails at
startup instead of silently running the wrong workload.
Set `GSP_BENCH_SOAK_CASE` back to an empty string to restore all-case playback.
Use at least 60000 ms on C61, 45000 ms on C3, or 36000 ms on other targets, for `P_COMPOSITES`
to exercise all three tabs; the default
60000 ms soak window covers them and repeats the cycle. Drawer and transition
windows finish their in-flight operation before reporting.

### Snapshot repair diagnostic

The ordinary generated scenes stay unchanged. To inspect command-heavy
PageFlow snapshots, generate a separate fixture using the same generator:

```sh
python3 scenes/gen_scenes.py --output-dir /absolute/work/repair16 \
  --snapshot-repair-regions 16 --snapshot-repair-commands 64
```

`--snapshot-repair-regions` accepts `0`, `1`, `4`, or `16`. It adds that many
fixed foreground rectangles to `P_FLOW`; their total area is about one eighth
of the viewport. `--snapshot-repair-commands` adds 1–256 moving rectangles to
each of its three pages (default 128). Assets resolve to the original source
files. The option requires a separate output directory and cannot overwrite
the standard scenes.

Use the selected board's existing build configuration with:

```sh
-D GSP_BENCH_SCENE_DIR=/absolute/work/repair16 \
-D GSP_BENCH_SOAK_CASE=P_FLOW -D GSP_BENCH_SOAK_DWELL_MS=60000 \
-D GSP_BENCH_FULL_REPAINT=OFF
```

Compare snapshot and live rendering on the same frozen bundle and board.
`GSP_BENCH_DISABLE_TRANSITION_SNAPSHOTS` alone does not disable the PageFlow
viewport path. A controlled live replay needs a diagnostic source guard that
rejects `GSP_VISUAL_SOURCE_VIEWPORT_GROUP` before snapshot allocation. Require
zero snapshot calls in that live run; keep this guard out of the product build.
Start with 64 commands and 16 fixed regions; expand to 1 and 4 only when the
first comparison warrants it. Record the actual repair count, which may shrink
when bounding rectangles can be coalesced within the pixel budget. Check that
the enabled run starts snapshots and both runs reach the same pages/offsets.
A fixed-time/input replay and pixel comparison are stronger controls than two
wall-time soaks. Include UI `step_us`, ordinary busy time, presented frames,
and damage counts. The renderer may use a tile index, so command count alone
does not establish the number of interpreted commands or a performance loss.
This fixture changes benchmark workload only; it is disabled by default.

### Manual input diagnostics

`GSP_BENCH_TOUCH_INPUT=OFF` isolates automatic navigation from real fingers.
Use `-D GSP_BENCH_TOUCH_INPUT=ON` only for diagnostics; the first physical
pointer event invalidates the capture. Synthetic dropdown, drawer, keyboard
and gesture workloads still run with physical input disabled. This option
does not change the framework's swipe thresholds. Use an interactive example
to assess manual drag feel without the benchmark scheduler changing scenes.

## Compare logs

Use the same target, panel configuration, scene bundle, and ESP-IDF revision
for both runs:

```sh
python3 tools/compare_logs.py \
  --pair P4-MIPI baseline-p4.log current-p4.log \
  --pair S3-QSPI baseline-s3.log current-s3.log \
  --details
```

For a long run, save one boot through the last complete measurement and run
`python3 -B tools/compare_repeats.py --continuous long-run.log --json laps.json`.
This checks every measured lap. Use the [repeated-build comparison](tools/README.md#screen-repeated-builds-before-publication)
for independent boots.

Protocols 31 and 32 compare per-case rates from raw counters and CPU changes in
percentage points. `--details` adds active FPS, service, UI and transition
data when available. A pair is descriptive, not a repeatability test.
The tools check the recorded environment and workload; independently
confirm physical board identity, clocks and acceleration paths.

## Assets

### Vector Cases

The device and simulator share the [eight vector drivers](COVERAGE.md#vector-feature-matrix).
Device logs require positive updates, the expected command count and zero
errors. The eye case also requires both open and closed states.

Use the matching GSPC, ESP-GSP and simulator versions in the
[compatibility guide](https://docs.espressif.com/projects/esp-gsp/master/reference/compatibility/index.html).


After an isolated run, clear the cached selection with
`idf.py -B <board-build-dir> -D GSP_BENCH_SOAK_CASE= build flash`, keeping
the same target, port and profile options. Confirm `bench: run mode=full cases=68`.
Host frame checks do not measure hardware throughput.


### Generated Media

`scenes/gen_scenes.py --check` verifies the benchmark scenes and media assets.
Missing industrial saturation artwork is restored from the pinned example
archive at build time; see [asset retrieval](https://github.com/espressif/esp-gsp/blob/master/examples/README.md#example-asset-retrieval).
It has no runtime network dependency. The check validates exact dimensions
and alpha coverage.
See [asset provenance and generation prompts](scenes/ASSETS.md). Replacing
artwork changes the workload and invalidates comparisons to the old bundle.


## Additional board profiles

Use `idf.py set-target esp32c61` for the 320×480 ST77926 QSPI profile
(8 MB flash, 2 MB PSRAM). See [Hello World](https://github.com/espressif/esp-gsp/blob/master/examples/usage/hello_world/README.md)
for wiring and landscape scenes. The C61 benchmark uses 0° or 180° and one
32-row buffer. To test the same 20 KiB of RGB565 pixels split across two
buffers, set `-DGSP_BENCH_DRAWBUF_LINES=16 -DGSP_BENCH_DRAWBUF_COUNT=2`.
Compare repeated boots with `--drawbuf-split` and check the internal heap
separately. A single buffer needs a larger contiguous allocation.
Grid scrolling repaints the exposed area to respect the four-pixel
horizontal alignment. Compare runs with the same scene and repaint mode.

Increasing the row count trades internal DMA memory for throughput.
Check gesture latency as well as frame rate and free memory before
changing the board preset.

`GSP_BENCH_BOARD_PROFILE` selects benchmark-local LCD wiring and power setup:

| Profile | Target | Display | Defaults fragment |
| --- | --- | --- | --- |
| `C5_CO5300` | `esp32c5` | QSPI, 466×466 RGB565 | `sdkconfig.defaults.c5_co5300` |
| `C5_BADGE` | `esp32c5` | QSPI, 480×480 RGB565 | `sdkconfig.defaults.c5_co5300` |
| `P4_EYE_SPI` | `esp32p4` | SPI, 240×240 RGB565 | `sdkconfig.defaults.p4_eye_spi` |
| `S31_GC9503` | `esp32s31` | RGB, 480×480 RGB565 | `sdkconfig.defaults.s31_gc9503` |
| `S31_MOSAICO` | `esp32s31` | QSPI, 480×480 RGB565 | `sdkconfig.defaults.s31_mosaico` |

On dual-core P4-EYE with XIP and a minimum chip revision of 3.0 or later,
the 6.1.1 and 6.2.0 SDK version checks enable a workaround for intermittent
faults before `app_main` (see [esp-idf#19369](https://github.com/espressif/esp-idf/issues/19369)).
It selects conservative L1 data-cache preload arbitration for this application
and logs `l1d_preload=until_fetch_done`. Compare results with the same setting.
Use `-D GSP_BENCH_P4_EYE_L1D_WORKAROUND=OFF` to test the SDK policy after an
update. The workaround is skipped when the SDK livelock fix is enabled.

Mosaico selects CLK/RST from its board-version eFuse, releases the power-switch
GPIO and soft-starts the peripheral supply. Its PSRAM-backed presenter uses
PSRAM DMA, with TE on GPIO43. Both C5 profiles disable PSRAM XIP to leave room
for snapshots. Choose `C5_CO5300` for the round 466×466 panel (X offset 6)
or `C5_BADGE` for the square 480×480 panel (X offset 0). The two panels use
different initialization sequences. See the [wiring](boards/hw_init/README.md).

On S31 RGB boards, including GC9503, GPIO33/34 carry LCD data.
Use a separate console for log capture, such as a USB-to-UART bridge.

The C3 fixture uses a buffered USB Serial/JTAG console with a 2 KiB TX ring.
Its driver and buffer are included in the firmware's measured resource cost.

## Capture a board matrix

`tools/capture_matrix.py` resets multiple boards together and captures their
serial output concurrently. Install `pyserial` in the active Python
environment, then provide one `--device LABEL PORT LOG` option per board:

```sh
python3 tools/capture_matrix.py \
  --seconds 810 \
  --device board-a PORT_A board-a.log \
  --device board-b PORT_B board-b.log
```

Replace `PORT_A` and `PORT_B` with confirmed serial devices in your environment;
labels are user-defined and any number of devices can be supplied. The example
does not associate serial port numbers with chips, display interfaces or build
profiles. Keep local device mappings outside project configuration.
Confirm ports before flashing or resetting and close other monitors first.
Keep the complete boot/configuration prefix and measured summary.
Capture refuses to overwrite an existing log and validates each result before
returning success. A timeout or incomplete summary is not a passing run; extend
the duration and capture to new paths. Preserve ESP-IDF revision, source commit,
build configuration and logs alongside any published result.

## Mixed effects regression

Use `GSP_BENCH_SOAK_CASE=P_EFFECTS` for [mixed effects checks](COVERAGE.md#mixed-effects-regression).
