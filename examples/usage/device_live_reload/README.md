# Reload a UI over USB

[简体中文](README_zh.md)

Flash the firmware once, edit a scene and push the new `.gspb` over USB.
The layout changes while the button keeps its C callback. Reset the board
to restore the embedded layout.

## Flash the example once

Use ESP-IDF 6.x with support for your target, a board with PSRAM, and a data
cable on the board’s **native USB Serial/JTAG** port. Choose the row that
matches your display. All four profiles use RGB565.

| IDF target | Display and touch | Scene to edit | Move button `x` |
|---|---|---|---|
| `esp32p4` | P4 rev. v3.1, EK79007 DSI 1024×600, GT911 | [preview.json](scenes/preview.json) | 160 → 600 |
| `esp32s3` | ST77916 QSPI 360×360, CST816S (default) | [preview_360.json](scenes/preview_360.json) | 40 → 176 |
| `esp32s3` | LCD-EV SUB3 RGB 800×480, GT1151 | [preview_800.json](scenes/preview_800.json) | 100 → 460 |
| `esp32s31` | CO5300 QSPI 480×480, CST9217 | [preview_480.json](scenes/preview_480.json) | 50 → 256 |

On another board, check the LCD and touch pin mapping in `hw_init`, the PSRAM
settings in `sdkconfig.defaults.<target>`, and the connector wiring.
The S31 parallel RGB profile uses the native USB pins (GPIO33/34) for LCD data.

Run the commands from the example directory in an ESP-IDF terminal.
For an extracted example, install the compiler manager with
`python -m pip install esp-gsp-tools` if you have not supplied a matching GSPC.

1. Run `python -m serial.tools.list_ports -v` to find the board's port. On
   Linux it usually appears as **USB JTAG/serial debug unit**. If several
   boards are connected, match the USB serial number.
2. Set `PORT` to the port you found. Examples are `PORT=/dev/ttyACM0` on
   Linux, `PORT=/dev/cu.usbmodem101` on macOS and `$PORT = 'COM5'` in
   Windows PowerShell. Close any serial monitor before flashing or pushing.

```sh
idf.py set-target esp32p4
```

Use `esp32s3` for ESP32-S3. For ESP32-S31, use ESP-IDF 6.1 or later, run
`idf.py --preview set-target esp32s31` and include `--preview` in later
`idf.py` commands, including flashing. For the S3 LCD-EV SUB3, run
`idf.py menuconfig` and select **Example HW Init → Example board/display profile →
16-bit RGB 800x480** before flashing.

```sh
idf.py -p "$PORT" flash
```

The **Count taps** button should appear on the left.

## Move the button and push

Open the scene from your row and change the button’s `x` as shown.
Keep `callback` set to `count_tap`. The package must match the display
dimensions and pixel format. The upload limit is 2 MiB. Allow enough free PSRAM to hold the new package
while the current UI is active.

**First push (all three systems).** These commands reuse the compiler and
settings from the firmware build.

```sh
cmake --build build --target __idf_main_gsp_bundle
python push.py --port "$PORT" build/esp-idf/main/gsp_gen_bundle/bundle.gspb
```

The button should move to the right. On DSI/RGB, `FRAME <package-id>` confirms
the first framebuffer refresh. On QSPI, `TRANSFER <package-id>` confirms the
first frame was transferred to the panel. Check the visible result on the display.

**Faster layout edits (default RGB565 settings).** Call the firmware's
GSPC directly. Use `gspc` if it is on PATH. If you set `GSPC_EXECUTABLE`,
use `"$GSPC_EXECUTABLE"` in Bash/zsh or `& $env:GSPC_EXECUTABLE` in PowerShell.


```sh
gspc pack scenes/preview.json --platform-soc esp32p4 --psram --deployable -o build/preview.gspb
python push.py --port "$PORT" build/preview.gspb
```

The direct command above is for P4. For S3 or S31, substitute both the scene
path and the IDF target from your row.

For a remote or container build, copy the resulting `.gspb` and `push.py` to the
USB-connected computer and run the uploader there with Python 3.8+ and
pySerial (`python -m pip install pyserial`).

### If the push fails

- `Timed out waiting for READY` — check that the example is running. On a
  board with a separate USB-to-UART bridge, select the native USB Serial/JTAG port.
- `ERR timeout` — the transfer stalled for two seconds. The current UI stays
  active. Reconnect and retry the push.

## Check the touch callback (optional)

```sh
python -m serial.tools.miniterm --echo --eol LF "$PORT" 115200
```

Enter `INFO`, tap the moved button once and enter `INFO` again. In both
`INFO <package-id> <tap-count>` replies, the ID should match the upload receipt and the
second count should be one higher. Exit with **Ctrl+]** before the next push.
