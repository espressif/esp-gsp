# Getting Started

[Run the example on your computer](#run-the-example-on-your-computer) to see a
progress bar updated by C code, or [add ESP-GSP to an existing ESP-IDF
project](#prerequisites) to display your own scene.

## Run the example on your computer

Use an ESP-IDF 6.0 or later shell with ESP32-C3 support, Python 3.10+, CMake
3.20+ (3.21+ for Visual Studio or Xcode generators), and a native C11 compiler.
Avoid square brackets in project paths. ESP-IDF can interpret `app[1]` as `app1`
and miss local components.

Create the example from the Component Registry:

<!-- gsp-version:registry-example -->
```sh
idf.py create-project-from-example "espressif/esp-gsp=1.13.0:usage/hello_world"
cd hello_world
python -m pip install -U esp-gsp-tools
```
<!-- /gsp-version:registry-example -->

From the example directory, select a supported target to install the project
dependencies, then start the native simulator. No board connection is needed.

```sh
idf.py set-target esp32c3
python managed_components/espressif__esp-gsp/tools/sim_bridge/run.py --project pc
```

If you already have the unpacked component and the tool manager, run
`python tools/sim_bridge/run.py --project examples/usage/hello_world/pc` from
the component root. This native build uses CMake and a C compiler directly.

The browser shows the progress bar changing every 250 ms. The simulator runs
the same C timer and generated setter as the firmware. For scene-only previews
or headless captures, see the [simulator reference](reference/simulator.md).

## Prerequisites

To integrate ESP-GSP into an existing project, export ESP-IDF 6.0 or later
(6.1 or later for ESP32-S31). Choose the scene size and pixel format for your
display. The BSP supplies an `esp_display_present_target_config_t` and, for
touch input, an `esp_lcd_touch_handle_t` calibrated to the physical panel.
GSP maps the reported points to the scene using the presenter rotation.

## 1. Add the component

For an existing 1.12.x project, follow the
[upgrade and rollback steps](guide/display.md#upgrading-from-esp-gsp-112)
to check the Present version required by your BSP, verify your GSPC
version and build in a separate directory.
ESP-GSP requires `espressif/esp_display_present` `^2.0.0`. Projects that use
Present only through ESP-GSP need no extra dependency.

For a new project, run this command from the ESP-IDF project root.

<!-- gsp-version:dependency-command -->
```sh
idf.py add-dependency "espressif/esp-gsp^1.13.0"
```
<!-- /gsp-version:dependency-command -->

The equivalent entry in `main/idf_component.yml` is:

<!-- gsp-version:dependency-manifest -->
```yaml
dependencies:
  espressif/esp-gsp: "^1.13.0"
```
<!-- /gsp-version:dependency-manifest -->

For a local checkout, use Component Manager `override_path` or
`EXTRA_COMPONENT_DIRS` to select a single copy of ESP-GSP.

Starting with 1.13.0, ESP32-S31 builds with `CONFIG_FREERTOS_UNICORE` select the
scalar library automatically. Dual-core builds retain PIE acceleration. Rebuild after
changing the setting. Earlier prebuilt packages require dual-core FreeRTOS.
If a previous source build cached `ESP_GSP_BUILD_PREBUILT=ON`, pass
`-D ESP_GSP_BUILD_PREBUILT=OFF` once or use a fresh build directory.

## 2. Install the compiler tool manager

```sh
python -m pip install -U esp-gsp-tools
```

CMake uses this tool manager to download and cache the compiler named in the
component's `.gspc_version`. For an offline build or a project-specific pin,
see [compiler selection](guide/workflow.md#compiler-selection).

## 3. Add a scene

Create `scenes/main.json` in the project root. This scene has a progress bar
and a toggle and needs no external assets.

```json
{
  "screen": "main",
  "w": 320,
  "h": 240,
  "screen_bg": "#101820",
  "objects": [
    {
      "type": "progress",
      "parent": -1,
      "name": "load",
      "x": 40,
      "y": 96,
      "w": 240,
      "h": 24,
      "value": 30,
      "fg_color": "#4CC9F0"
    },
    {
      "type": "toggle",
      "parent": -1,
      "name": "power",
      "x": 128,
      "y": 164,
      "w": 64,
      "h": 32,
      "fg_color": "#4361EE",
      "callback": "power_changed"
    }
  ]
}
```

`name` lets the application address a control. `callback` declares an event
for application logic. When adding fonts or images, use paths relative to the
scene file. See the [widget library](components/index.md) for complete examples.

## 4. Register the bundle

In `main/CMakeLists.txt`:

```cmake
idf_component_register(SRCS "app_main.c"
                       PRIV_REQUIRES esp-gsp)

gsp_add_bundle(${COMPONENT_LIB})
```

The default call compiles the sorted `scenes/*.json` files and their assets
into an embedded RGB565 bundle. It also generates `bundle_gsp.h` and the scene
headers. For a different pixel format, scene directory or bundle name, see
[build-time options](reference/configuration.md#build-time-bundle-options).

## Before first startup: stack and integrity checks

The task that starts ESP-GSP also validates the bundle. The example sets
`CONFIG_ESP_MAIN_TASK_STACK_SIZE=20480`. If another task starts the UI, give
that task equivalent headroom, then measure `uxTaskGetStackHighWaterMark()`
with your fonts, decoders and logging before reducing its stack.

Keep bundle CRC verification enabled. Set `disable_bundle_crc` only when
another trusted mechanism has already verified the assets.

Hello World sets `CONFIG_ESP_TASK_WDT_INIT=n`. When adapting the example,
check how your application starts the task watchdog. Keep it active while
investigating startup stalls.

## 5. Start the UI

Supply your BSP's display target and optional touch handle, then start the
bundle and connect application state and events:

```c
#include "esp_gsp_esp_lcd.h"
#include "bundle_gsp.h"

static void on_ui_event(esp_gsp_handle_t ui,
                        const esp_gsp_event_t *event,
                        void *user_ctx)
{
    (void)ui;
    (void)user_ctx;
    if (gsp_main_event_is_power_changed(event)) {
        /* Notify an application task; do not block this callback. */
    }
}

void app_main(void)
{
    esp_display_present_target_config_t display;
    ESP_ERROR_CHECK(board_display_init(&display));

    esp_lcd_touch_handle_t touch = NULL;
    (void)board_touch_init(&touch); /* Optional. */

    esp_gsp_config_t app = gsp_bundle_config();
    esp_gsp_esp_lcd_config_t lcd = ESP_GSP_ESP_LCD_CONFIG_INIT();
    lcd.display = display;
    lcd.touch = touch;

    esp_gsp_handle_t ui;
    ESP_ERROR_CHECK(esp_gsp_esp_lcd_start(&app, &lcd, &ui));
    ESP_ERROR_CHECK(esp_gsp_on_event(ui, on_ui_event, NULL));
    ESP_ERROR_CHECK(gsp_main_load_set_value(ui, 60));
}
```

Replace `board_display_init()` and `board_touch_init()` with your BSP's
initialization functions. See the [example hardware setup](../../examples/common/hw_init)
for panel configuration, framebuffers, rotation, byte order and touch mapping.
On S31 RGB boards, including GC9503, GPIO33/34 carry LCD data. Use a separate
console for logs, such as a USB-to-UART bridge.

## 6. Build and inspect the generated API

For an ESP32-P4 project:

```sh
idf.py set-target esp32p4
idf.py build
```

Check the display before flashing. In an extracted [Hello World](../../examples/usage/hello_world/README.md)
project, pin assignments are in `components/hw_init`.

- **ESP32-C3 / ESP32-S3** — The defaults are GC9A01 SPI 240×240 without
  touch and ST77916 QSPI 360×360 with Octal PSRAM, respectively.
- **ESP32-C61** — Run
  `idf.py set-target esp32c61`, then `idf.py build`. This profile uses a 320×480
  ST77926 QSPI panel, 8 MB flash and 2 MB PSRAM. Initial setup fetches the
  display and touch drivers via Git. If parallel builds report a Git
  `index.lock` conflict, configure the projects one at a time or set
  `IDF_COMPONENT_CACHE_PATH` to a separate absolute directory for each job.
- **ESP32-P4** — The default is EK79007 MIPI-DSI 1024×600.
- **ESP32-S31** — The default is 800×480 RGB. For Mosaico, run
  `idf.py --preview set-target esp32s31`, then `idf.py --preview menuconfig`.
  Under **Example HW Init**, select CO5300 and the wiring for your board revision.

For the [Benchmark board profiles](../../examples/performance/benchmark/boards/hw_init/README.md),
replace `usage/hello_world` with `performance/benchmark` in the Registry command.
Run `cd benchmark` and use a fresh build directory for each profile.
For the P4-EYE's ST7789 SPI 240×240, set `GSP_BENCH_BOARD_PROFILE=P4_EYE_SPI`
and load `sdkconfig.defaults.p4_eye_spi` after `sdkconfig.defaults`.
Use the matching table entry for the square `C5_BADGE`, `S31_MOSAICO` (QSPI)
or `S31_GC9503` (RGB). All three have 480×480 panels.

Verify panel pins and timing, then run `idf.py -p PORT flash monitor` with your
board's port and the same `-B` directory used for the build, if any. Use
`idf.py --preview` throughout on ESP32-S31 and on custom ESP32-H4 projects.

After a build, open `bundle_gsp.h` for the setters and event predicates for
your scene. In this example, `gsp_main_load_set_value()` updates the progress
bar and `gsp_main_event_is_power_changed()` identifies the toggle event.

## Optional project settings

To pin the compiler for this project, create a project-root `.gspc_version`:

<!-- gsp-version:compiler-pin -->
```sh
python -c "from pathlib import Path; Path('.gspc_version').write_text('0.14.0\n', encoding='utf-8')"
idf.py build
```
<!-- /gsp-version:compiler-pin -->

The project marker overrides the component marker. An explicit
`GSPC_EXECUTABLE` takes precedence over both. When upgrading the component,
check the project pin, `GSP_TOOLS_DIR` and both executable overrides
(`GSPC_EXECUTABLE`, `GSP_SIM_EXECUTABLE`). Confirm the
[tool versions](reference/compatibility.md#tool-commands) before building.

If the compiler reports a capacity shortage, open `idf.py menuconfig` and
select `Component config -> ESP-GSP`. See the [Kconfig guide](reference/kconfig.md)
for capacity and memory settings, or the [development workflow](guide/workflow.md)
for connecting application state, events and resources.
