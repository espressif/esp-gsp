# Light-sleep

This example uses the shared `hw_init` board profiles. The
ESP32-S3 ST77916 QSPI path keeps the panel powered. The ESP32-P4 EK79007
MIPI-DSI path detaches the presenter and touch binding, releases the DSI bus
and PHY regulator, then reinitializes and rebinds the display on wake.
The P4 example reuses its touch controller.

After five seconds without touch activity and with no finger held down, the application pauses GSP and
waits for three seconds. GSP parks its renderer and decoder, drains display
and accelerator work, and preserves the UI state. The application releases
its power-management lock while it waits. ESP-IDF can then enter automatic
Light-sleep and use the FreeRTOS deadline to resume the application.

A GSP pointer observer reports touch activity while the display is active.
Activity observed during pause preparation cancels that standby attempt.
A timed FreeRTOS wait wakes the application on both boards. If a display
transition keeps failing, the demo logs the failing operation and stops.

## Build and try

Use ESP-IDF 6.0 or later and the GSPC version that matches your GSP component.
Put the compiler on PATH or set `GSPC_EXECUTABLE` to its absolute path.
Run from this example directory and replace `PORT` with the board's
programming port.

```sh
idf.py set-target esp32s3
idf.py build
idf.py -p PORT flash
```

Use `esp32p4` instead for the EK79007 board. Run `idf.py -p UART_PORT monitor`
on the board's configured UART console to view the standby log.

After flashing the matching board, set the switch and observe that its state
is retained while **UI resumes** increments. The **GSP Light-sleep example**
menuconfig submenu sets the inactivity timeout and wait duration.

The log reports the length of the application's wait. With ESP-IDF PM
profiling enabled, the example dumps PM lock and sleep statistics after the
first resume. Use the IDF sleep count to check entry and board current to
measure power.

## Integration boundary

The scene defines the UI. The application owns PM configuration, inactivity
and the wake deadline. GSP provides event-driven waits and serializes UI
pause, hardware binding and resume. The board profile owns the panel and
touch handles. Put product-specific GPIO wakeup, panel power and storage
policies in the application or BSP.
