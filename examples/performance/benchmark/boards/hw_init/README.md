# Additional benchmark board adapters

With `GSP_BENCH_BOARD_PROFILE` empty, the benchmark uses `examples/common/hw_init`
in a checkout or `common/hw_init` in the packaged example. The profiles below
select `boards/hw_init` in the benchmark directory. They do not start
LVGL, camera, audio, storage, physical input, or the original product services.

| CMake profile | Target | Additional defaults | Scene |
| --- | --- | --- | --- |
| `C5_CO5300` | `esp32c5` | `sdkconfig.defaults.c5_co5300` | `bench_square_466.json` |
| `C5_BADGE` | `esp32c5` | `sdkconfig.defaults.c5_co5300` | `bench_square_480.json` |
| `P4_EYE_SPI` | `esp32p4` | `sdkconfig.defaults.p4_eye_spi` | existing `bench_240.json` |
| `S31_GC9503` | `esp32s31` | `sdkconfig.defaults.s31_gc9503` | `bench_square_480.json` |
| `S31_MOSAICO` | `esp32s31` | `sdkconfig.defaults.s31_mosaico` | `bench_square_480.json` |

From the benchmark directory, use a fresh build and sdkconfig for each profile.
The square C5 Badge uses both defaults files in this command.

```sh
idf.py -B build_badge -D SDKCONFIG=build_badge/sdkconfig \
  -D 'SDKCONFIG_DEFAULTS=sdkconfig.defaults;sdkconfig.defaults.c5_co5300' \
  -D GSP_BENCH_BOARD_PROFILE=C5_BADGE set-target esp32c5 build
```

For another board, change the profile, target and defaults file together.
Keep the same `-B` directory when flashing. On S31 use `idf.py --preview`
throughout. All five profiles use RGB565 at 0°.

Both S31 CO5300 paths use TE on GPIO43. `S31_MOSAICO` selects CLK/RST from
the board revision (v1.0, v1.1 or v1.2) and rejects unknown revisions.
With `sdkconfig.defaults.s31_co5300` and an empty board profile, select
CLK/RST manually in **Example HW Init** (GPIO44/42 by default, GPIO42/44
with revised wiring enabled).

## Configuration and licenses

- Both C5 profiles use CO5300 over QSPI at 40 MHz, TE off and indirect PSRAM DMA.
  Select `C5_CO5300` for the 466×466 round module (4 MiB PSRAM, X offset 6)
  or `C5_BADGE` for the 480×480 square HR8 Badge (8 MiB PSRAM, X offset 0).
  Verify the active-low power enable on GPIO2, reset on GPIO3, CS on GPIO7,
  clock on GPIO1 and D0–D3 on GPIO0/8/6/9 before use. The C5 adapter is
  CC0-1.0. The 480×480 sequence shared with Mosaico is Apache-2.0.
- P4-EYE LCD code, vendor commands, and backlight PWM are adapted from
  `esp-dev-kits/examples/esp32-p4-eye/examples/common_components/esp32_p4_eye`
  (Apache-2.0). The source BSP requests SPI80MHz/mode3 and inverted PWM on
  GPIO20. Validate the actual SPI clock and display with the selected IDF.
- S31 RGB480 initialization uses Apache-2.0 code and selects 16 MHz,
  no bounce buffer, two framebuffers, a 16-bit RGB565 bus, and 18-bit
  panel color depth. The GC9503 3.0.1 driver and its license are included
  unchanged. The local
  manifest admits S31 because the corresponding Registry metadata only
  admits S3. Panel-IO additions uses the `^1.0.1` requirement.
- Mosaico LCD and power code are adapted from `esp-mosaico-bsp` (Apache-2.0).
  The board adapter selects the supported eFuse hardware mapping; the benchmark
  initializes the power rail before starting the LCD.

The parent benchmark validates the 68-case workload and supplies CPU
instrumentation. These adapters do not establish hardware acceptance on their
own. Preserve the original firmware and media before flashing. Restoring Flash
does not restore external power-control signals or verify the original application.
