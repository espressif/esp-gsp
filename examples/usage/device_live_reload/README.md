# Reload a UI over USB

[简体中文](README_zh.md)

Flash the firmware once, edit a scene and push the new `.gspb` over USB.
The layout changes while the button keeps its C callback. Reset the board
to restore the embedded layout.

## Flash the example once

Use ESP-IDF 6.x with support for your target. Connect the **CP2102N USB-to-UART**
port on C61. Other boards default to **native USB Serial/JTAG**. Choose the row
that matches your RGB565 display.

| IDF target | Display and touch | Scene to edit | Move button `x` |
|---|---|---|---|
| `esp32c3` | GC9A01 SPI 240×240 knob board, 4 MB Flash, no PSRAM | [preview_240.json](scenes/preview_240.json) | Local `x` 14 → 44, `w` 140 → 110 |
| `esp32c61` | ST77926 QSPI 320×480, integrated touch, 8 MB flash / 2 MB PSRAM | [preview_320x480.json](scenes/preview_320x480.json) | 16 → 160 |
| `esp32p4` | P4 rev. v3.1, EK79007 DSI 1024×600, GT911 | [preview.json](scenes/preview.json) | 160 → 600 |
| `esp32s3` | ST77916 QSPI 360×360, CST816S (default) | [preview_360.json](scenes/preview_360.json) | 40 → 176 |
| `esp32s3` | LCD-EV SUB3 RGB 800×480, GT1151 | [preview_800.json](scenes/preview_800.json) | 100 → 460 |
| `esp32s31` | CO5300 QSPI 480×480, CST9217 or CST9220 | [preview_480.json](scenes/preview_480.json) | 50 → 256 |

For a revised Mosaico with QSPI clock on GPIO42 and reset on GPIO44,
run `idf.py --preview menuconfig` after setting the target. Under **Example
HW Init**, enable **Use revised Mosaico LCD and CST9220 touch wiring**.
This selects SDA/SCL on GPIO56/3. The default uses clock/reset on GPIO44/42
and CST9217 on GPIO0/1.

For the S3 LCD-EV SUB3 or S31 Mosaico, match the preview channel to the
connector you use. Native USB is the default. To use a USB-to-UART bridge,
select the display first, set **Channel for console output** to **None** and
enable **GSP device live reload → Send previews over UART0**. Add `--uart`
to each upload. UART0 runs at 460800 baud on GPIO43/44 (TX/RX) for S3 RGB
and GPIO58/59 for S31. S3 QSPI uses GPIO44 for the backlight, so use native
USB on that profile.

C61 supports 0° and 180° rotation. UART0 (TX 11, RX 10) is
reserved for uploads at 460800 baud, 8N1, no flow control. Leave the console
set to **None**. Wait for **Count taps** before opening the port. The uploader’s
`--uart` option releases RTS before DTR so opening the port keeps the current preview running on CP2102N boards.

On another board, check the LCD and touch pin mapping in `hw_init`, the PSRAM
settings in `sdkconfig.defaults.<target>`, and the connector wiring.
The S31 parallel RGB profile uses the native USB pins (GPIO33/34) for LCD data.

Run the commands from the example directory in an ESP-IDF terminal.
For an extracted example, install the compiler manager with
`python -m pip install esp-gsp-tools` if you have not supplied a matching GSPC.

1. Run `python -m serial.tools.list_ports -v` to find the board's port. On
   Linux look for CP2102N (often `/dev/ttyUSB0`) for UART0 or **USB JTAG/serial debug unit** for native USB. If several
   boards are connected, match the USB serial number.
2. Set `PORT` to the port you found. Examples are `PORT=/dev/ttyACM0` on
   Linux, `PORT=/dev/cu.usbmodem101` on macOS and `$PORT = 'COM5'` in
   Windows PowerShell. Close any serial monitor before flashing or pushing.

```sh
idf.py set-target esp32p4
```

For C3, C61 and S3, replace `esp32p4` with `esp32c3`, `esp32c61` or `esp32s3`. For ESP32-S31, use ESP-IDF 6.1 or later, run
`idf.py --preview set-target esp32s31` and include `--preview` in later
`idf.py` commands, including flashing. For the S3 LCD-EV SUB3, run
`idf.py menuconfig` and select **Example HW Init → Example board/display profile →
16-bit RGB 800x480**. In the same menuconfig session, press `/` to find
`ESP32S3_DATA_CACHE_LINE_64B` and select **Data cache line size → 64 Bytes**.
The RGB framebuffers must be 64-byte aligned. The default QSPI profile does
not require this change.

```sh
idf.py -p "$PORT" flash
```

The C3 settings card shows an **Apply** button. The other profiles show
**Count taps** on the left.

## Move the button and push

Open the scene from your row and change the button as shown.
Keep `callback` set to `count_tap`. The package must match the display
dimensions and pixel format. C3 accepts up to 32 KiB per upload and stores the
uploaded Bundle in internal RAM. C61 accepts up to 512 KiB, the other PSRAM
profiles up to 2 MiB. Leave enough memory for the current Bundle and its replacement.

**First push (all three systems).** These commands reuse the compiler and
settings from the firmware build.

```sh
cmake --build build --target __idf_main_gsp_bundle
```

**UART0 (C61, S3 RGB or S31 with UART0 enabled)**

```sh
python push.py --uart --port "$PORT" build/esp-idf/main/gsp_gen_bundle/bundle.gspb
```

**Native USB Serial/JTAG boards**

```sh
python push.py --port "$PORT" build/esp-idf/main/gsp_gen_bundle/bundle.gspb
```

The button should move to the right. The receiver emits `ACTIVE <package-id>`
when it starts the new UI. Upload succeeds once the same ID is confirmed by
`FRAME` (framebuffer presented) or `TRANSFER` (panel transfer complete), according
to the display backend. Check the visible result on the display.

**Faster layout edits (default RGB565 settings).** Build the firmware once
to prepare the fonts. Then call the same GSPC directly. Use `gspc` if it is on PATH. If you set `GSPC_EXECUTABLE`,
use `"$GSPC_EXECUTABLE"` in Bash/zsh or `& $env:GSPC_EXECUTABLE` in PowerShell.
If the firmware build uses `esp-gsp-tools`, replace `gspc` below with
`python -m gsp.execute --version 0.14.0 gspc`.


```sh
gspc pack scenes/preview.json --platform-soc esp32p4 --psram --deployable -o build/preview.gspb
python push.py --port "$PORT" build/preview.gspb
```

The direct command above is for P4. For S3 or S31, substitute the scene
and IDF target from your row. Add `--uart` when using UART0.
Use these commands on C61.

```sh
gspc pack scenes/preview_320x480.json --platform-soc esp32c61 --psram --deployable -o build/preview.gspb
python push.py --uart --port "$PORT" build/preview.gspb
```

For C3, compile the settings scene without `--psram` and use the per-scene
ledger to check the example's upload budget. This budget applies to the
Bundle. Check app partition space and internal heap on the device separately.

```sh
gspc pack scenes/preview_240.json --platform-soc esp32c3 --deployable --api-header build/preview.h -o build/preview.gspb
gspc verify --context build/preview.context.json --budget-flash 32768
```

The ESP32-C3 GC9A01 example uses the large single-app partition on 4 MB Flash with no PSRAM.
The validated build used 1,028,800 of 1,536,000 app bytes and left 507,200 bytes free.
The 32 KiB USB budget applies to each Bundle. On the verified board, a sequence of two 4,880-byte
Bundles left a 152,456-byte internal heap low watermark and a 114,688-byte largest free block.
For your build, check the partition report from `idf.py build` and send `HEAP` over the C3 USB
protocol to read current free bytes, the low watermark, and the largest free block.

To deploy the Bundle checked in WASM, save the structured result from
`gsp_verify_interaction` as `verified-interaction.json`. For an ESP-IDF build,
use the report's `artifacts.bundle` path in place of `build/preview.gspb`.
For UART0, add `--uart` after `verified`.

```sh
python push.py verified --port "$PORT" --verify-report verified-interaction.json build/preview.gspb
```

Use the `verified` command in agent workflows. It requires the report and
checks the interaction and Bundle SHA256 before opening the port.

For the C3 sample, add `--c3-preview-reference approved.png` to the verified
command. Generate the report for `counter` / `count_tap` with
`reference_png` set to the approved 240×240 PNG and
`budget_flash_bytes` set to `32768`. This check requires the full initial
frame to match the approved PNG and the same Bundle to pass the budget.

For a remote or container build, copy the resulting `.gspb` and `push.py` to the
USB-connected computer and run the uploader there with Python 3.8+ and
pySerial (`python -m pip install pyserial`).

### If the push fails

- The uploader reads `CAPS <max-bytes>` before sending the bundle. It checks
  the device receive limit, while free heap and the largest available block
  still determine whether the device can allocate the buffer.
- Missing `CAPS` or `READY` reply? Close the serial monitor. For UART0, check
  the bridge port and `--uart`. Otherwise select native USB Serial/JTAG.
- `ERR timeout` — the transfer stalled for two seconds. The current UI stays
  active. Reconnect and retry the push.
- `ERR display` means a scene has a different logical width, height or
  pixel format. Build every scene for the same display as the built-in UI.
  The receiver checks this before suspending the current UI.
- `ERR activate` reports a failed start or replacement. `ERR first-frame`
  after `ACTIVE` means confirmation failed and the receiver attempted to
  resume the built-in UI. A `builtin <id>` suffix reports a resumed built-in
  UI with redraw scheduled, `retained <id>` reports a retained app handle,
  and `no-ui` reports that no app is active. Power-cycle to recover the
  built-in UI if necessary.
- Send `STATUS` to inspect the current bundle ID and its confirmation
  (`FRAME`, `TRANSFER` or `unconfirmed`). This also helps when the uploader
  loses the terminal reply.

## Check the touch callback (optional)

Use this check on boards with a touch controller. On the C3 knob board,
the WASM replay checks the named button callback. For UART0 run
`python -m serial.tools.miniterm --dtr 0 --rts 0 --echo --eol LF "$PORT" 460800`.
For native USB run the following command.

```sh
python -m serial.tools.miniterm --echo --eol LF "$PORT" 115200
```

Enter `INFO`, tap the moved button once and enter `INFO` again. In both
`INFO <package-id> <tap-count>` replies, the ID should match the upload receipt and the
second count should be one higher. Exit with **Ctrl+]** before the next push.
