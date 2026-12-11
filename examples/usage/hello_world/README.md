# ESP-GSP Hello World

This example is the minimum application path:

1. initialize an ESP-LCD target with `hw_init`;
2. create the generated bundle configuration with `gsp_bundle_config()`;
3. start GSP with `esp_gsp_esp_lcd_start()`;
4. update one named control through its generated typed API.

The scene contains static text and one progress control. See the
[example index](https://github.com/espressif/esp-gsp/blob/master/examples/README.md) for controls, media, product scenarios and
performance measurements.

## Run the existing C UI logic on a PC

The browser preview runs the same C timer and generated progress setter as
the device. It requires Python 3.10+, CMake 3.20+ and a native C11 compiler.
For a freshly extracted Registry example, run these commands from the example
directory in an ESP-IDF terminal. Selecting the target installs the project
dependencies without connecting a board.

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
python -m gsp.execute --version "<GSPC version>" gspc pack scenes/hello_320.json --deployable -o hello.gspb
python -m gsp.execute --version "<ESP-GSP version>" sim --bundle hello.gspb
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
