# AURA climate control / 240×240


A rotary climate controller for ESP32-C3-LCDkit with the GC9A01 round SPI
screen, RGB565, no PSRAM and rotation 0. A quiet native arc and climate icons frame
a 72-pixel temperature readout. Five font sizes and per-control English/numeric
glyph sets keep large numerals separate from the body alphabet. Four PageFlow pages contain temperature, mode,
sleep timer and quick presets. Setpoint and mode are explicit; the idle dial
remains still.

## Controls

- Rotate to adjust temperature (16–30°C in 0.5°C steps), Heat/Cool/Off, or a
  0–12 hour sleep timer.
- Short press advances to the next page; hold 800 ms to return home. Settings
  apply immediately except on the preset page. Timer expiry selects Off.
- On **Quick preset**, rotate to preview Home (22°C), Away (18°C) or Night
  (19°C). Press to apply the heating preset and return home; hold to leave
  without applying. An existing sleep timer is preserved.
- In the PC preview, use the side −/+ targets, centre press and footer back
  target. Horizontal pointer movement drags the full page; knob page changes
  are immediate.

Room temperature is simulated at 20.5°C. The encoder defaults are GPIO10 (A),
GPIO6 (B) and GPIO9 (press), configurable under **Thermostat encoder**.
GPIO9 is a boot strap and must be released during reset. Debounced actions pass
through a bounded queue to the UI. Page observation and the sleep timer run on
separate timers.

## Build

From this directory after exporting ESP-IDF:

```sh
idf.py set-target esp32c3 build
```


## PC preview

Install `esp-gsp-tools` in your ESP-IDF environment before configuring the
example. Once the dependencies are installed, preview **your copy** from the
extracted example directory.

```sh
python managed_components/espressif__esp-gsp/tools/sim_bridge/run.py --project pc
```


The PC backend shares the application controller with the device.

The firmware's **Thermostat readout** setting defaults to **Whole number**.
**Independent digits** updates only the labels whose digits change.
**Rolling digits** also animates those digits in their clipping windows for
120 ms. Fast turns update the changed digits immediately. Rolling resumes
after three quiet navigation polls (about 100–150 ms). Both alternate modes
are experimental. Measure the whole page, including the dial redraw.


Artwork sources are listed in [assets](scenes/assets/README.md).

The AURA face uses Ubuntu Light numerals, Ubuntu Regular captions and the
retained vector scale in `scenes/artwork/aura-scale.svg`. Font licenses are
retained with the shared fonts and copied into the packaged example.
