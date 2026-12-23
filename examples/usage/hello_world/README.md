# ESP-GSP Hello World

This example is the minimum application path:

1. initialize an ESP-LCD target with `hw_init`;
2. create the generated bundle configuration with `gsp_bundle_config()`;
3. start GSP with `esp_gsp_esp_lcd_start()`;
4. update one named control through its generated typed API.

The scene contains static text and one progress control. See the
[example index](https://github.com/espressif/esp-gsp/blob/master/examples/README.md) for controls, media, product scenarios and
performance measurements.

## Preview a single resolution in Studio

In a repository checkout, if a scene references `../fonts/DejaVuSans.ttf` and
that file is missing, copy `examples/common/fonts/DejaVuSans.ttf` from the
repository root into this example's `fonts/` directory.

For a fresh Registry example, configure the project once in ESP-IDF to prepare
`fonts/DejaVuSans.ttf` (for C61, run `idf.py set-target esp32c61`). For UI-only
work without ESP-IDF, you can instead change the selected scene's font path
using **Styles → Scene Settings → Default Font → ↗ Reference Font File**.

Open this directory in Studio. Under **Project Settings → Build and Preview**,
choose the Bundle from your firmware build. Before the first build, choose
**Manual Preview** and select one file under **Scenes for Manual Export**.
For ESP32-C61 use `scenes/hello_320x480.json` at 0° or 180° and
`scenes/hello_480x320.json` at 90° or 270°. The variants share the same
`hello` identifier. Press **F5** to check the layout. Run the PC app below
to test the C timer.

## Run the existing C UI logic on a PC

The PC app uses the firmware's C timer and progress setter. It reads the panel
and rotation from `hello_world/sdkconfig` only. The separate `build_*/sdkconfig`
files used below do not change the preview. Check the root configuration
before rerunning the app. With no panel selected, the preview uses 800×480.
It requires Python 3.10+, CMake 3.20+ (3.21+ for Visual Studio or Xcode generators) and a native C11 compiler.
For a freshly extracted Registry example, run these commands from the example
directory in an ESP-IDF terminal. Selecting the target installs the project
dependencies without connecting a board. For the C61 profile, replace
`esp32c3` with `esp32c61`.

```sh
python -m pip install -U esp-gsp-tools
idf.py set-target esp32c3
python managed_components/espressif__esp-gsp/tools/sim_bridge/run.py --project pc
```


The progress bar updates every 250 ms. Its logic is in `main/hello_ui.c`.
After the dependency is installed, only the last command is needed to run it again.
The runner selects the tools for the installed component. See
[sim_bridge](https://github.com/espressif/esp-gsp/blob/master/tools/sim_bridge/README.md) for Windows paths, build-only
usage, protocol version requirements and C API limitations.

## Preview without hardware

`esp-gsp-tools` downloads, verifies and caches the matching tools. From the
example directory, use the GSPC version in the installed component's
`.gspc_version` and the ESP-GSP version in its `idf_component.yml`.
For an extracted Registry example, the PC preview above also prepares the scene font.

```sh
python -m pip install -U esp-gsp-tools
python -m gsp.execute --version 0.14.0 gspc pack scenes/hello_320.json --deployable -o hello.gspb
python -m gsp.execute --version 1.13.0 sim --bundle hello.gspb
```

To download the tools manually on **Windows x64**, use the matching GSPC
and simulator ZIP files in the [compatibility reference](https://docs.espressif.com/projects/esp-gsp/master/reference/compatibility/index.html).
From the example directory, extract the archives into `tools/gspc` and
`tools/sim` respectively. In PowerShell, run:

```powershell
.\tools\gspc\gspc.exe pack scenes/hello_320.json --deployable -o hello.gspb
.\tools\sim\sim.exe --bundle hello.gspb
```

For CI or a remote terminal, add
`--headless --frames 3 --dump hello.ppm`.

## Build for hardware

Export the matching ESP-IDF environment, verify that the selected profile
matches the panel pins and timing, then build for one target:

```sh
idf.py -B build_esp32c3 \
  -D SDKCONFIG=build_esp32c3/sdkconfig \
  -D SDKCONFIG_DEFAULTS=sdkconfig.defaults \
  set-target esp32c3 build
```

Native RGB888 uses the same minimal scene:

```sh
idf.py -B build_esp32p4_rgb888 \
  -D SDKCONFIG=build_esp32p4_rgb888/sdkconfig \
  -D SDKCONFIG_DEFAULTS=sdkconfig.defaults \
  -D GSP_HELLO_RGB888=ON \
  set-target esp32p4 build
```

ESP-IDF automatically loads the matching `sdkconfig.defaults.<target>` after
the base file. See the [Kconfig guide](https://docs.espressif.com/projects/esp-gsp/master/reference/kconfig/index.html) before changing
framework capacities, features, or task memory placement.

## ESP32-S31 with Mosaico

Run `idf.py --preview set-target esp32s31`, then `idf.py --preview menuconfig`.
In **Example HW Init**, select the CO5300 profile. Enable **Use revised
Mosaico LCD and CST9220 touch wiring** for clock/reset on GPIO42/44 and
touch SDA/SCL on GPIO56/3. Leave it off for clock/reset on GPIO44/42 and
CST9217 on GPIO0/1. Check the touch controller in the boot log. The UI can
start even if touch initialization fails.

## ESP32-C61 with ST77926

Use `idf.py set-target esp32c61` with an 8 MB flash / 2 MB PSRAM board.
This wired 320×480 RGB565 profile uses QSPI at 40 MHz (CLK 7, CS 6,
D0–D3 on GPIO 0–3, reset 5, backlight 4). Touch uses SDA 28, SCL 27
and interrupt 22. The display and touch share reset. TE is unused.
The first build fetches both drivers from a pinned esp-iot-solution Git commit.

The ST77926 profile uses one 32-row draw buffer. Portrait RGB565 needs
20 KiB in a single allocation. If that allocation fails, try a smaller
row count in `hw_lcd_st77926.c` and rebuild the application. Keep the SPI
transfer limit large enough for the selected tile and any rotation staging.
