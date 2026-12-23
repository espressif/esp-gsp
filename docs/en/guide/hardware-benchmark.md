# Hardware performance statistics

## Protocol 32: results at a glance

**ESP-GSP 1.13.0** spans **6 chip families, 4 display interfaces and 12 hardware configurations** (816 single-lap measurements across 68 cases on 12 boards) for hardware sizing. See [GSP and LVGL performance statistics](performance.md) for matched cross-framework comparisons.

**Data** [Per-case CSV](../../assets/performance/gsp-1.13.0-benchmark-p32/cases.csv) · [Resources CSV](../../assets/performance/gsp-1.13.0-benchmark-p32/resources.csv) · [Measurement record JSON](../../assets/performance/gsp-1.13.0-benchmark-p32/measurement.json)

- **Gauge updates:** six arc gauges targeting 30 Hz achieved 29.80–29.99 FPS across all configurations (6.68–71.03% CPU).
- **Synchronized animation:** across 9 normal-update configurations, the four-view GIF page matched the 20 FPS source (19.96–20.20 FPS).
- **Drag cancellation:** 67 returns produced 424 transition frames with zero frameless completions.

**How to read the tables:** cells show **FPS / CPU** (submitted FPS / all-core utilization). Match interface, resolution and pixel format before comparing CPU.

<details>
<summary>Hardware configurations and measurement setup</summary>

ESP-GSP 1.13.0 · GSPC 0.14.0 · ESP Display Present 2.1.0 · ESP-IDF `1c8a2feb813`

<div class="gsp-statistics gsp-hardware-stats">

| Configuration | Cores × MHz | Format | Stress mode |
| --- | --- | --- | --- |
| ESP32-C3 SPI · 240×240 | 1 × 160 | RGB565 | native |
| ESP32-C5 QSPI · 480×480 | 1 × 240 | RGB565 | native |
| ESP32-C61 QSPI · 320×480 | 1 × 160 | RGB565 | native |
| ESP32-S3 SPI · 320×240 | 2 × 240 | RGB565 | native |
| ESP32-S3 QSPI · 360×360 | 2 × 240 | RGB565 | full |
| ESP32-S3 RGB · 800×480 | 2 × 240 | RGB565 | native |
| ESP32-S31 RGB · 480×480 | 2 × 320 | RGB565 | full |
| ESP32-S31 RGB · 800×480 | 2 × 320 | RGB565 | native |
| ESP32-S31 RGB888 · 800×480 | 2 × 320 | RGB888 | native |
| ESP32-P4 SPI · 240×240 | 2 × 400 | RGB565 | native |
| ESP32-P4 DSI 360 MHz · 1024×600 | 2 × 360 | RGB565 | full |
| ESP32-P4 DSI 400 MHz · 1024×600 | 2 × 400 | RGB565 | native |

</div>

9 boards ran normal updates (`native`); 3 ran full repaint (`full`), requesting a full-screen background update every 1 ms only on the 35 stress pages. The 23 paced cases always use `native`, and the ten transitions/gestures keep their own timing. App size includes embedded benchmark assets; free heap is sampled at GSP startup; drag cancellation measures from release through return to origin. S31 RGB565 uses 800×480 landscape (0°), unlike the portrait protocol 30 profile below. ESP32-S31 QSPI appears only in the protocol 30 archive below.

</details>

### Dashboard, gauges and orbit animation

Energy dashboard (20 Hz), six arc gauges (30 Hz) and eight orbiting satellites (60 Hz), each over a 3 s window.

<div class="gsp-statistics gsp-hardware-stats">

| Configuration | Dashboard · 20 Hz | Gauges · 30 Hz | Orbit · 60 Hz |
| --- | ---: | ---: | ---: |
| ESP32-C3 SPI · 240×240 | 12.20 / 99.85% | 29.92 / 71.03% | 14.57 / 99.73% |
| ESP32-C5 QSPI · 480×480 | 17.79 / 99.09% | 29.97 / 36.99% | 15.93 / 99.73% |
| ESP32-C61 QSPI · 320×480 | 11.62 / 97.24% | 29.93 / 49.06% | 20.21 / 95.69% |
| ESP32-S3 SPI · 320×240 | 19.92 / 24.08% | 29.92 / 13.20% | 45.64 / 47.23% |
| ESP32-S3 QSPI · 360×360 | 19.93 / 30.87% | 29.80 / 23.33% | 28.31 / 59.14% |
| ESP32-S3 RGB · 800×480 | 19.96 / 40.41% | 29.93 / 26.44% | 11.45 / 53.08% |
| ESP32-S31 RGB · 480×480 | 19.99 / 14.91% | 29.93 / 13.31% | 30.17 / 33.23% |
| ESP32-S31 RGB · 800×480 | 19.97 / 17.06% | 29.99 / 13.90% | 40.32 / 53.89% |
| ESP32-S31 RGB888 · 800×480 | 19.97 / 18.61% | 29.99 / 13.67% | 22.99 / 52.60% |
| ESP32-P4 SPI · 240×240 | 19.99 / 9.42% | 29.99 / 6.68% | 59.94 / 16.92% |
| ESP32-P4 DSI 360 MHz · 1024×600 | 19.97 / 16.88% | 29.83 / 12.61% | 36.12 / 54.18% |
| ESP32-P4 DSI 400 MHz · 1024×600 | 19.99 / 13.93% | 29.84 / 10.12% | 41.80 / 53.43% |

</div>

On P4 DSI 400 MHz · 1024×600, `ORBIT` achieved a P95 commit gap of 27.026 ms.

<details>
<summary>Unchanged coordinates versus skipped slots (CACHED)</summary>

`CACHED` targets 60 Hz: C3 ran all 180 updates (27 with unchanged integer coordinates, 153 commits); S31 RGB888 · 800×480 skipped 51 slots and committed all 129 executed updates.

</details>

### Normal updates and full-repaint pressure

Compares one versus 64 overlapping translucent layers and the four-view GIF page; `full` rows include forced full-screen background repaints.

<div class="gsp-statistics gsp-hardware-stats">

| Configuration | 1 layer | 64 layers | Four GIF views |
| --- | ---: | ---: | ---: |
| ESP32-C3 SPI · 240×240 · native | 154.18 / 93.39% | 16.65 / 99.89% | 20.15 / 71.47% |
| ESP32-C5 QSPI · 480×480 · native | 142.67 / 98.31% | 5.26 / 99.83% | 20.12 / 30.03% |
| ESP32-C61 QSPI · 320×480 · native | 150.10 / 91.54% | 10.36 / 89.47% | 20.16 / 37.72% |
| ESP32-S3 SPI · 320×240 · native | 247.10 / 34.46% | 23.22 / 51.51% | 20.13 / 8.97% |
| ESP32-S3 QSPI · 360×360 · full | 69.94 / 78.73% | 15.28 / 55.10% | 69.69 / 75.02% |
| ESP32-S3 RGB · 800×480 · native | 35.66 / 11.35% | 7.65 / 50.35% | 20.12 / 15.93% |
| ESP32-S31 RGB · 480×480 · full | 60.53 / 16.23% | 24.19 / 43.74% | 60.39 / 15.07% |
| ESP32-S31 RGB · 800×480 · native | 61.30 / 6.52% | 20.42 / 50.40% | 20.19 / 7.67% |
| ESP32-S31 RGB888 · 800×480 · native | 42.53 / 4.55% | 25.64 / 52.66% | 20.17 / 8.07% |
| ESP32-P4 SPI · 240×240 · native | 249.92 / 10.92% | 66.67 / 50.12% | 20.20 / 4.06% |
| ESP32-P4 DSI 360 MHz · 1024×600 · full | 60.88 / 30.45% | 16.40 / 52.64% | 60.50 / 27.67% |
| ESP32-P4 DSI 400 MHz · 1024×600 · native | 60.86 / 5.36% | 18.01 / 51.48% | 19.96 / 4.88% |

</div>

<details>
<summary>Message list, moving objects and grid scrolling</summary>

<div class="gsp-statistics gsp-hardware-stats">

| Configuration | Message list | Moving objects | Grid scroll |
| --- | ---: | ---: | ---: |
| ESP32-C3 SPI · 240×240 · native | 71.56 / 98.59% | 30.59 / 99.58% | 34.17 / 81.39% |
| ESP32-C5 QSPI · 480×480 · native | 38.15 / 95.18% | 63.92 / 98.85% | 26.35 / 90.97% |
| ESP32-C61 QSPI · 320×480 · native | 21.18 / 82.97% | 29.44 / 89.76% | 10.38 / 42.50% |
| ESP32-S3 SPI · 320×240 · native | 30.30 / 16.05% | 33.58 / 19.01% | 15.79 / 11.00% |
| ESP32-S3 QSPI · 360×360 · full | 52.40 / 70.73% | 55.65 / 71.76% | 49.23 / 69.79% |
| ESP32-S3 RGB · 800×480 · native | 28.15 / 49.85% | 35.33 / 30.88% | 10.73 / 26.61% |
| ESP32-S31 RGB · 480×480 · full | 60.43 / 29.04% | 60.45 / 24.01% | 52.52 / 24.20% |
| ESP32-S31 RGB · 800×480 · native | 61.00 / 30.48% | 61.16 / 17.92% | 33.69 / 19.51% |
| ESP32-S31 RGB888 · 800×480 · native | 42.33 / 32.25% | 42.34 / 15.66% | 29.39 / 23.58% |
| ESP32-P4 SPI · 240×240 · native | 181.82 / 16.40% | 84.83 / 15.34% | 37.31 / 6.25% |
| ESP32-P4 DSI 360 MHz · 1024×600 · full | 60.50 / 44.26% | 60.67 / 34.45% | 46.76 / 38.87% |
| ESP32-P4 DSI 400 MHz · 1024×600 · native | 60.57 / 27.30% | 60.71 / 12.97% | 36.77 / 20.69% |

</div>

</details>

### Return after drag cancellation

Return transition frames and P95 completion time after drag cancellation (3–7 returns per single-lap run).

<div class="gsp-statistics gsp-hardware-stats">

| Configuration | Returns | Return frames | Frameless returns | P95 ms |
| --- | ---: | ---: | ---: | ---: |
| ESP32-C3 SPI · 240×240 | 5 | 20 | 0 | 135.454 |
| ESP32-C5 QSPI · 480×480 | 4 | 16 | 0 | 155.705 |
| ESP32-C61 QSPI · 320×480 | 4 | 12 | 0 | 141.726 |
| ESP32-S3 SPI · 320×240 | 5 | 20 | 0 | 128.082 |
| ESP32-S3 QSPI · 360×360 | 6 | 46 | 0 | 115.680 |
| ESP32-S3 RGB · 800×480 | 3 | 9 | 0 | 143.234 |
| ESP32-S31 RGB · 480×480 | 7 | 49 | 0 | 115.048 |
| ESP32-S31 RGB · 800×480 | 7 | 56 | 0 | 119.165 |
| ESP32-S31 RGB888 · 800×480 | 6 | 36 | 0 | 124.137 |
| ESP32-P4 SPI · 240×240 | 7 | 56 | 0 | 102.027 |
| ESP32-P4 DSI 360 MHz · 1024×600 | 6 | 48 | 0 | 114.637 |
| ESP32-P4 DSI 400 MHz · 1024×600 | 7 | 56 | 0 | 114.056 |

</div>

### Firmware size and memory headroom

<div class="gsp-statistics gsp-hardware-stats">

| Configuration | App MiB | Free SRAM KiB | Largest SRAM block KiB | Free PSRAM MiB |
| --- | ---: | ---: | ---: | ---: |
| ESP32-C3 SPI · 240×240 | 2.25 | 57.37 | 22.00 | 0.00 |
| ESP32-C5 QSPI · 480×480 | 2.51 | 89.10 | 42.00 | 6.83 |
| ESP32-C61 QSPI · 320×480 | 2.46 | 61.41 | 31.00 | 1.16 |
| ESP32-S3 SPI · 320×240 | 2.31 | 93.19 | 54.00 | 13.22 |
| ESP32-S3 QSPI · 360×360 | 2.35 | 91.32 | 52.00 | 12.46 |
| ESP32-S3 RGB · 800×480 | 2.62 | 102.96 | 63.00 | 9.40 |
| ESP32-S31 RGB · 480×480 | 2.15 | 182.05 | 118.00 | 10.80 |
| ESP32-S31 RGB · 800×480 | 2.22 | 178.23 | 114.00 | 24.70 |
| ESP32-S31 RGB888 · 800×480 | 2.32 | 191.19 | 128.00 | 23.11 |
| ESP32-P4 SPI · 240×240 | 1.88 | 225.71 | 156.00 | 28.72 |
| ESP32-P4 DSI 360 MHz · 1024×600 | 2.41 | 202.94 | 88.00 | 22.16 |
| ESP32-P4 DSI 400 MHz · 1024×600 | 2.40 | 204.22 | 132.00 | 22.17 |

</div>

C3 has no PSRAM; startup heap deltas and build hashes are included in the downloadable CSV and JSON (joined by `board`).

## Protocol 30 archive: 13 configurations in both modes

These earlier measurements used two independent boots per mode. The case set and timing differ from protocol 32. Do not pool or directly compare the two protocols.

The complete 58-case ESP-GSP 1.13.0 benchmark covers **six chip families, four display interfaces and 13 hardware configurations**, from the single-core 160 MHz ESP32-C3 to the dual-core ESP32-P4. Normal updates and full-repaint pressure report FPS, CPU and memory separately. See [GSP / LVGL performance statistics](performance.md) for the LVGL comparison.

Data: [Per-case results CSV](../../assets/performance/gsp-1.13.0-benchmark/cases.csv) · [Resource costs CSV](../../assets/performance/gsp-1.13.0-benchmark/resources.csv) · [Measurement record JSON](../../assets/performance/gsp-1.13.0-benchmark/measurement.json)

<details>
<summary>What the CSV files contain</summary>

<div class="gsp-statistics gsp-hardware-stats">

| File | Contents |
| --- | --- |
| cases.csv | 13 configurations × 2 modes × 58 cases: frames, time, FPS, CPU, two-run ranges and sampled memory increases. |
| resources.csv | 13 configurations × 2 modes: resolution, frequency, presentation, Flash and RAM. Memory fields use bytes. |

</div>

</details>

<details>
<summary>Earlier measurements</summary>

- **1.12.0** (two configurations retested) [Per-case results CSV](../../assets/performance/gsp-1.12.0-benchmark/cases.csv) · [Resource costs CSV](../../assets/performance/gsp-1.12.0-benchmark/resources.csv) · [Measurement record JSON](../../assets/performance/gsp-1.12.0-benchmark/measurement.json)
- **1.10.3** (11 configurations) [Per-case results CSV](../../assets/performance/gsp-1.10.3-benchmark/cases.csv) · [Resource costs CSV](../../assets/performance/gsp-1.10.3-benchmark/resources.csv)

</details>

### Results at a glance

**How to read the tables:** cells show FPS / CPU. CPU is averaged across all cores, so about 50% on a dual-core chip means one core is fully busy. Resolutions and pixel formats differ, so results support hardware planning rather than ranking chips. Match the interface, logical resolution and pixel format first. Then check FPS and CPU for your workload and free memory after initialization.

- **Animation:** four-view GIF pages run at 19.93–20.25 FPS on all 13 configurations, keeping pace with the 20 FPS source. Dual-core chips use no more than 17.73% CPU; single-core chips peak at 65.71% (ESP32-C3 SPI · 240×240).
- **Moving content:** every configuration reaches at least 29.73 FPS, up to 102.08 FPS on ESP32-P4 SPI · 240×240.
- **Full-screen drag:** 16.40–48.85 FPS, including pauses in input replay.

### Normal updates

Each scene retains its own update cadence.

#### Text, images and moving content

<div class="gsp-statistics gsp-hardware-stats">

| Configuration | Text updates | Static move | Grid scroll |
| --- | ---: | ---: | ---: |
| ESP32-C3 SPI · 240×240 | 49.92 / 97.93% | 31.82 / 99.45% | 32.18 / 77.50% |
| ESP32-C5 QSPI · 480×480 | 31.24 / 67.26% | 63.96 / 98.75% | 29.05 / 83.61% |
| ESP32-C61 QSPI · 320×480 | 23.77 / 70.58% | 29.73 / 90.21% | 8.97 / 45.06% |
| ESP32-S3 SPI · 320×240 | 30.30 / 13.06% | 49.88 / 24.40% | 20.25 / 9.81% |
| ESP32-S3 QSPI · 360×360 | 64.52 / 75.65% | 70.34 / 74.04% | 40.04 / 39.55% |
| ESP32-S3 RGB · 800×480 | 35.28 / 47.53% | 35.21 / 31.13% | 14.93 / 29.79% |
| ESP32-S31 QSPI · 480×480 | 29.98 / 12.41% | 30.41 / 8.57% | 27.57 / 10.33% |
| ESP32-S31 RGB · 480×480 | 60.40 / 20.32% | 60.34 / 15.40% | 42.14 / 14.29% |
| ESP32-S31 RGB · 480×800 | 61.10 / 32.75% | 61.14 / 20.00% | 16.88 / 14.59% |
| ESP32-S31 RGB888 · 800×480 | 42.39 / 21.79% | 42.38 / 16.05% | 29.71 / 21.03% |
| ESP32-P4 SPI · 240×240 | 80.00 / 11.28% | 102.08 / 16.97% | 38.40 / 5.04% |
| ESP32-P4 DSI 360 MHz · 1024×600 | 60.65 / 24.37% | 60.72 / 16.94% | 36.42 / 23.96% |
| ESP32-P4 DSI 400 MHz · 1024×600 | 60.68 / 19.41% | 60.65 / 13.15% | 39.29 / 20.00% |

</div>

#### Animation updates

Both GIF sources are 120×120 at 20 FPS. The GIF page has four synchronized views and the sparse GIF page has one. Approaching 20 FPS means playback keeps pace with the source.

<div class="gsp-statistics gsp-hardware-stats">

| Configuration | GIF page | Sparse GIF page |
| --- | ---: | ---: |
| ESP32-C3 SPI · 240×240 | 20.25 / 65.71% | 20.16 / 58.25% |
| ESP32-C5 QSPI · 480×480 | 20.16 / 27.54% | 20.15 / 20.81% |
| ESP32-C61 QSPI · 320×480 | 20.16 / 38.79% | 20.17 / 30.27% |
| ESP32-S3 SPI · 320×240 | 20.13 / 9.62% | 20.20 / 8.34% |
| ESP32-S3 QSPI · 360×360 | 20.14 / 17.73% | 20.23 / 15.36% |
| ESP32-S3 RGB · 800×480 | 20.16 / 16.47% | 20.15 / 12.01% |
| ESP32-S31 QSPI · 480×480 | 20.23 / 6.93% | 20.17 / 6.05% |
| ESP32-S31 RGB · 480×480 | 20.16 / 7.06% | 20.20 / 5.40% |
| ESP32-S31 RGB · 480×800 | 20.18 / 8.26% | 20.25 / 6.52% |
| ESP32-S31 RGB888 · 800×480 | 20.17 / 8.48% | 20.19 / 6.55% |
| ESP32-P4 SPI · 240×240 | 20.16 / 4.20% | 20.15 / 3.53% |
| ESP32-P4 DSI 360 MHz · 1024×600 | 19.98 / 6.45% | 19.96 / 4.85% |
| ESP32-P4 DSI 400 MHz · 1024×600 | 19.93 / 4.96% | 19.95 / 3.68% |

</div>

See [single-GIF statistics](performance.md#animation-updates) for the playback comparison with LVGL.

#### Dragging and dropdown interaction

<div class="gsp-statistics gsp-hardware-stats">

| Configuration | Page drag | Drawer | Dropdown |
| --- | ---: | ---: | ---: |
| ESP32-C3 SPI · 240×240 | 26.58 / 89.84% | 28.03 / 67.32% | 3.99 / 46.90% |
| ESP32-C5 QSPI · 480×480 | 20.47 / 87.73% | 14.76 / 73.36% | 3.99 / 15.94% |
| ESP32-C61 QSPI · 320×480 | 17.67 / 73.11% | 13.04 / 65.81% | 3.99 / 24.93% |
| ESP32-S3 SPI · 320×240 | 25.94 / 11.45% | 19.69 / 11.40% | 3.99 / 6.86% |
| ESP32-S3 QSPI · 360×360 | 43.55 / 53.42% | 31.95 / 42.11% | 3.99 / 8.92% |
| ESP32-S3 RGB · 800×480 | 16.40 / 46.19% | 13.32 / 40.27% | 4.00 / 11.69% |
| ESP32-S31 QSPI · 480×480 | 26.15 / 14.07% | 20.82 / 12.39% | 3.99 / 5.18% |
| ESP32-S31 RGB · 480×480 | 45.99 / 22.71% | 33.59 / 18.62% | 3.99 / 4.61% |
| ESP32-S31 RGB · 480×800 | 45.68 / 36.02% | 34.87 / 29.54% | 3.99 / 5.93% |
| ESP32-S31 RGB888 · 800×480 | 33.81 / 39.80% | 26.80 / 33.42% | 4.00 / 5.98% |
| ESP32-P4 SPI · 240×240 | 48.85 / 7.48% | 35.48 / 6.59% | 3.99 / 3.10% |
| ESP32-P4 DSI 360 MHz · 1024×600 | 44.85 / 49.56% | 31.83 / 36.51% | 4.00 / 4.39% |
| ESP32-P4 DSI 400 MHz · 1024×600 | 46.04 / 40.61% | 33.10 / 30.48% | 3.98 / 3.34% |

</div>

Interaction FPS includes pauses in input replay. It does not establish the control's refresh limit.

### Full-repaint pressure

The 48 ordinary pages request a full-screen background update every 1 ms, while the ten transition and drag cases keep their normal cadence. The table divides total frames across all 58 cases by total sampled time and is read separately from normal updates.

<details>
<summary>Archived aggregate for reference only</summary>

<div class="gsp-statistics gsp-hardware-stats">

| Configuration | 58-case average FPS | CPU % |
| --- | ---: | ---: |
| ESP32-C3 SPI · 240×240 | 34.37 | 96.00 |
| ESP32-C5 QSPI · 480×480 | 21.91 | 82.40 |
| ESP32-C61 QSPI · 320×480 | 17.29 | 77.92 |
| ESP32-S3 SPI · 320×240 | 28.55 | 19.71 |
| ESP32-S3 QSPI · 360×360 | 47.50 | 66.85 |
| ESP32-S3 RGB · 800×480 | 18.52 | 49.24 |
| ESP32-S31 QSPI · 480×480 | 27.58 | 16.62 |
| ESP32-S31 RGB · 480×480 | 55.19 | 27.95 |
| ESP32-S31 RGB · 480×800 | 53.20 | 39.64 |
| ESP32-S31 RGB888 · 800×480 | 38.92 | 39.11 |
| ESP32-P4 SPI · 240×240 | 76.01 | 15.13 |
| ESP32-P4 DSI 360 MHz · 1024×600 | 52.77 | 43.94 |
| ESP32-P4 DSI 400 MHz · 1024×600 | 54.14 | 37.51 |

</div>

</details>

### Flash and memory

The table describes the normal-update firmware. Flash covers the complete 58-case test application and embedded assets, rather than the GSP library alone. Startup increases include display framebuffers and UI initialization.

<div class="gsp-statistics gsp-hardware-stats">

| Configuration | App in Flash MiB | Static internal RAM KiB | Startup SRAM increase KiB | Startup PSRAM increase MiB |
| --- | ---: | ---: | ---: | ---: |
| ESP32-C3 SPI · 240×240 | 2.18 | 101.40 | 182.53 | 0.00 |
| ESP32-C5 QSPI · 480×480 | 2.51 | 106.12 | 174.11 | 0.27 |
| ESP32-C61 QSPI · 320×480 | 2.44 | 101.93 | 127.85 | 0.24 |
| ESP32-S3 SPI · 320×240 | 2.25 | 119.31 | 174.49 | 0.21 |
| ESP32-S3 QSPI · 360×360 | 2.34 | 120.73 | 175.00 | 0.73 |
| ESP32-S3 RGB · 800×480 | 2.63 | 111.17 | 172.95 | 2.55 |
| ESP32-S31 QSPI · 480×480 | 2.17 | 136.96 | 183.84 | 1.82 |
| ESP32-S31 RGB · 480×480 | 2.14 | 128.31 | 196.93 | 2.26 |
| ESP32-S31 RGB · 480×800 | 2.48 | 127.76 | 205.67 | 3.63 |
| ESP32-S31 RGB888 · 800×480 | 2.37 | 127.76 | 188.38 | 5.19 |
| ESP32-P4 SPI · 240×240 | 1.82 | 141.07 | 151.23 | 1.27 |
| ESP32-P4 DSI 360 MHz · 1024×600 | 2.52 | 130.39 | 184.10 | 5.17 |
| ESP32-P4 DSI 400 MHz · 1024×600 | 2.51 | 129.56 | 183.88 | 5.17 |

</div>

<details>
<summary>Flash and memory for full-repaint firmware</summary>

<div class="gsp-statistics gsp-hardware-stats">

| Configuration | App in Flash MiB | Static internal RAM KiB | Startup SRAM increase KiB | Startup PSRAM increase MiB |
| --- | ---: | ---: | ---: | ---: |
| ESP32-C3 SPI · 240×240 | 2.18 | 101.40 | 182.53 | 0.00 |
| ESP32-C5 QSPI · 480×480 | 2.51 | 106.12 | 174.11 | 0.27 |
| ESP32-C61 QSPI · 320×480 | 2.44 | 101.93 | 127.85 | 0.24 |
| ESP32-S3 SPI · 320×240 | 2.25 | 119.31 | 174.49 | 0.21 |
| ESP32-S3 QSPI · 360×360 | 2.34 | 120.73 | 175.00 | 0.73 |
| ESP32-S3 RGB · 800×480 | 2.63 | 111.17 | 172.95 | 2.55 |
| ESP32-S31 QSPI · 480×480 | 2.17 | 136.96 | 183.84 | 1.82 |
| ESP32-S31 RGB · 480×480 | 2.15 | 128.31 | 196.93 | 2.26 |
| ESP32-S31 RGB · 480×800 | 2.48 | 127.76 | 205.67 | 3.63 |
| ESP32-S31 RGB888 · 800×480 | 2.37 | 127.76 | 188.38 | 5.19 |
| ESP32-P4 SPI · 240×240 | 1.82 | 141.07 | 151.23 | 1.27 |
| ESP32-P4 DSI 360 MHz · 1024×600 | 2.52 | 130.39 | 184.10 | 5.17 |
| ESP32-P4 DSI 400 MHz · 1024×600 | 2.51 | 129.56 | 183.88 | 5.17 |

</div>

</details>

<details>
<summary>Free memory after initialization</summary>

<div class="gsp-statistics gsp-hardware-stats">

| Configuration / mode | Free SRAM KiB | Largest SRAM block KiB | Free PSRAM MiB |
| --- | ---: | ---: | ---: |
| ESP32-C3 SPI · 240×240 / normal | 68.20 | 48.00 | 0.00 |
| ESP32-C3 SPI · 240×240 / full repaint | 68.20 | 48.00 | 0.00 |
| ESP32-C5 QSPI · 480×480 / normal | 83.91 | 36.00 | 7.73 |
| ESP32-C5 QSPI · 480×480 / full repaint | 83.91 | 36.00 | 7.73 |
| ESP32-C61 QSPI · 320×480 / normal | 56.23 | 31.00 | 1.76 |
| ESP32-C61 QSPI · 320×480 / full repaint | 56.23 | 31.00 | 1.76 |
| ESP32-S3 SPI · 320×240 / normal | 88.27 | 49.00 | 13.59 |
| ESP32-S3 SPI · 320×240 / full repaint | 88.27 | 49.00 | 13.59 |
| ESP32-S3 QSPI · 360×360 / normal | 86.33 | 47.00 | 12.99 |
| ESP32-S3 QSPI · 360×360 / full repaint | 86.33 | 47.00 | 12.99 |
| ESP32-S3 RGB · 800×480 / normal | 97.83 | 58.00 | 10.86 |
| ESP32-S3 RGB · 800×480 / full repaint | 97.83 | 58.00 | 10.86 |
| ESP32-S31 QSPI · 480×480 / normal | 181.60 | 118.00 | 12.12 |
| ESP32-S31 QSPI · 480×480 / full repaint | 181.60 | 118.00 | 12.12 |
| ESP32-S31 RGB · 480×480 / normal | 177.28 | 114.00 | 11.70 |
| ESP32-S31 RGB · 480×480 / full repaint | 177.28 | 114.00 | 11.70 |
| ESP32-S31 RGB · 480×800 / normal | 169.12 | 106.00 | 26.00 |
| ESP32-S31 RGB · 480×800 / full repaint | 169.12 | 106.00 | 26.00 |
| ESP32-S31 RGB888 · 800×480 / normal | 186.41 | 122.00 | 24.54 |
| ESP32-S31 RGB888 · 800×480 / full repaint | 186.41 | 122.00 | 24.54 |
| ESP32-P4 SPI · 240×240 / normal | 218.50 | 148.00 | 29.03 |
| ESP32-P4 SPI · 240×240 / full repaint | 218.50 | 148.00 | 29.03 |
| ESP32-P4 DSI 360 MHz · 1024×600 / normal | 196.37 | 88.00 | 24.41 |
| ESP32-P4 DSI 360 MHz · 1024×600 / full repaint | 196.37 | 88.00 | 24.41 |
| ESP32-P4 DSI 400 MHz · 1024×600 / normal | 197.61 | 128.00 | 24.42 |
| ESP32-P4 DSI 400 MHz · 1024×600 / full repaint | 197.61 | 128.00 | 24.42 |

</div>

Measured after display and UI initialization, rather than the minimum across the full replay.

</details>

### All 58 cases

Expand the tables for per-case FPS. The CSV files retain per-case CPU, memory and observed ranges across the two runs.

<details>
<summary>Normal updates: all 58 cases, FPS</summary>

<div class="gsp-statistics gsp-hardware-stats gsp-case-list">

| Case | ESP32-C3 SPI · 240×240 | ESP32-C5 QSPI · 480×480 | ESP32-C61 QSPI · 320×480 | ESP32-S3 SPI · 320×240 | ESP32-S3 QSPI · 360×360 | ESP32-S3 RGB · 800×480 | ESP32-S31 QSPI · 480×480 | ESP32-S31 RGB · 480×480 | ESP32-S31 RGB · 480×800 | ESP32-S31 RGB888 · 800×480 | ESP32-P4 SPI · 240×240 | ESP32-P4 DSI 360 MHz · 1024×600 | ESP32-P4 DSI 400 MHz · 1024×600 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| rect x1 | 81.69 | 93.27 | 76.80 | 97.45 | 53.31 | 29.25 | 30.98 | 43.74 | 44.39 | 33.78 | 97.95 | 44.38 | 44.64 |
| rect x9 | 71.51 | 74.31 | 48.35 | 83.86 | 70.78 | 35.53 | 32.46 | 60.43 | 61.35 | 42.56 | 153.99 | 60.93 | 61.08 |
| containers | 19.61 | 20.11 | 17.09 | 19.83 | 29.83 | 22.11 | 20.89 | 29.38 | 29.69 | 35.15 | 32.10 | 29.89 | 30.56 |
| shapes | 10.99 | 10.07 | 7.97 | 17.83 | 21.75 | 15.76 | 18.74 | 24.45 | 24.85 | 31.96 | 24.91 | 24.87 | 24.89 |
| clock needles | 8.71 | 7.85 | 9.55 | 62.52 | 38.80 | 24.82 | 27.59 | 60.26 | 60.88 | 42.54 | 62.41 | 60.43 | 60.37 |
| gradients | 32.31 | 34.88 | 23.81 | 30.30 | 46.82 | 20.99 | 30.00 | 60.49 | 61.12 | 42.44 | 80.00 | 60.60 | 60.59 |
| opa fills | 28.90 | 16.77 | 18.05 | 31.84 | 31.08 | 18.05 | 21.07 | 33.03 | 34.04 | 37.78 | 41.02 | 33.48 | 33.92 |
| opa layers | 26.15 | 12.80 | 17.96 | 26.91 | 27.17 | 16.47 | 20.40 | 27.92 | 28.04 | 35.87 | 29.88 | 27.02 | 27.69 |
| overlay | 17.85 | 15.14 | 11.95 | 16.52 | 19.70 | 11.78 | 16.75 | 20.59 | 20.54 | 33.63 | 20.43 | 19.53 | 20.55 |
| labels | 62.66 | 60.05 | 43.69 | 83.22 | 74.78 | 35.37 | 30.00 | 60.39 | 61.09 | 42.45 | 187.42 | 60.64 | 60.70 |
| screen text | 18.62 | 15.08 | 11.47 | 16.51 | 18.52 | 9.67 | 15.65 | 20.55 | 20.62 | 27.33 | 20.53 | 18.60 | 19.61 |
| scroll rows | 49.92 | 31.24 | 23.77 | 30.30 | 64.52 | 35.28 | 29.98 | 60.40 | 61.10 | 42.39 | 80.00 | 60.65 | 60.68 |
| arcs x6 | 40.80 | 67.29 | 53.08 | 84.89 | 51.78 | 29.92 | 25.87 | 44.42 | 45.99 | 34.86 | 97.38 | 45.82 | 45.42 |
| img rgb x9 | 54.23 | 37.02 | 28.57 | 57.59 | 73.59 | 34.84 | 30.04 | 60.42 | 61.24 | 42.52 | 80.00 | 60.51 | 60.67 |
| img argb x9 | 30.24 | 22.46 | 18.16 | 57.06 | 58.57 | 21.27 | 29.87 | 60.23 | 55.24 | 42.31 | 80.00 | 52.07 | 58.57 |
| img qoi x9 | 24.68 | 32.56 | 16.19 | 30.30 | 38.90 | 35.20 | 29.92 | 60.34 | 61.22 | 42.47 | 176.35 | 60.98 | 60.84 |
| image scale | 51.35 | 41.50 | 31.14 | 30.30 | 40.90 | 20.32 | 30.01 | 60.44 | 61.05 | 42.41 | 62.28 | 60.41 | 60.40 |
| image rotation | 62.49 | 61.86 | 61.00 | 62.59 | 60.31 | 35.53 | 39.86 | 60.50 | 61.18 | 42.51 | 62.09 | 60.50 | 60.41 |
| vector resize | 50.53 | 61.52 | 53.82 | 62.59 | 60.69 | 35.41 | 30.19 | 60.28 | 61.14 | 42.47 | 62.06 | 60.46 | 60.50 |
| vector rotation | 39.78 | 55.00 | 39.99 | 62.55 | 60.12 | 35.25 | 29.97 | 60.34 | 60.99 | 42.49 | 62.23 | 60.45 | 60.44 |
| vector tint | 39.53 | 53.88 | 53.77 | 54.73 | 52.85 | 35.52 | 36.12 | 54.35 | 54.61 | 42.53 | 54.17 | 54.25 | 54.06 |
| vector morph | 56.14 | 61.65 | 50.05 | 62.59 | 60.40 | 35.40 | 30.03 | 60.35 | 61.07 | 42.46 | 62.18 | 60.65 | 60.62 |
| vector move | 41.28 | 60.88 | 60.73 | 62.64 | 60.23 | 35.48 | 36.32 | 60.33 | 61.19 | 42.49 | 61.91 | 60.47 | 60.46 |
| vector fit | 31.46 | 42.06 | 31.36 | 62.11 | 56.99 | 34.98 | 29.97 | 60.27 | 60.92 | 42.46 | 62.09 | 60.47 | 60.45 |
| vector paints | 46.33 | 61.12 | 60.84 | 62.59 | 60.44 | 35.40 | 39.94 | 60.43 | 61.25 | 42.54 | 62.26 | 60.49 | 60.49 |
| vector eyes | 13.00 | 14.84 | 14.47 | 15.47 | 17.78 | 12.59 | 13.24 | 19.56 | 22.36 | 18.36 | 43.70 | 22.92 | 23.53 |
| effects mixed | 25.89 | 51.24 | 35.83 | 74.06 | 59.09 | 35.32 | 29.96 | 60.38 | 61.00 | 42.27 | 181.58 | 60.43 | 60.42 |
| gram_te | 213.17 | 242.74 | 199.84 | 249.75 | 79.39 | 35.45 | 39.91 | 60.35 | 61.20 | 42.51 | 241.97 | 60.50 | 60.49 |
| wallpaper | 18.48 | 9.54 | 10.41 | 17.85 | 22.51 | 12.43 | 18.66 | 24.41 | 24.52 | 31.15 | 24.72 | 22.74 | 23.43 |
| static move | 31.82 | 63.96 | 29.73 | 49.88 | 70.34 | 35.21 | 30.41 | 60.34 | 61.14 | 42.38 | 102.08 | 60.72 | 60.65 |
| moving | 32.54 | 67.19 | 33.21 | 69.31 | 72.60 | 35.24 | 31.45 | 60.39 | 61.15 | 42.46 | 103.76 | 60.45 | 60.44 |
| grid album | 32.18 | 29.05 | 8.97 | 20.25 | 40.04 | 14.93 | 27.57 | 42.14 | 16.88 | 29.71 | 38.40 | 36.42 | 39.29 |
| messages | 42.74 | 38.16 | 21.22 | 53.85 | 65.30 | 26.70 | 29.94 | 60.39 | 60.99 | 42.27 | 80.00 | 60.60 | 60.64 |
| widgets | 34.90 | 52.70 | 34.82 | 173.22 | 77.74 | 35.40 | 33.89 | 60.40 | 61.08 | 42.41 | 264.27 | 60.48 | 60.47 |
| page flow | 7.57 | 4.79 | 4.78 | 10.79 | 17.96 | 5.29 | 10.79 | 18.26 | 17.93 | 13.95 | 25.11 | 17.56 | 17.95 |
| stack view | 43.69 | 12.50 | 12.37 | 30.60 | 58.27 | 12.76 | 29.96 | 60.20 | 56.79 | 42.12 | 86.06 | 56.54 | 60.27 |
| composites | 17.37 | 17.94 | 11.61 | 24.52 | 24.09 | 11.56 | 16.05 | 25.19 | 25.51 | 19.01 | 28.25 | 25.10 | 25.16 |
| drawer | 28.03 | 14.76 | 13.04 | 19.69 | 31.95 | 13.32 | 20.82 | 33.59 | 34.87 | 26.80 | 35.48 | 31.83 | 33.10 |
| wheels x3 | 105.31 | 79.76 | 57.35 | 136.91 | 59.92 | 25.90 | 26.03 | 47.78 | 48.79 | 32.30 | 361.89 | 46.59 | 46.70 |
| anim gif x4 | 20.25 | 20.16 | 20.16 | 20.13 | 20.14 | 20.16 | 20.23 | 20.16 | 20.18 | 20.17 | 20.16 | 19.98 | 19.93 |
| anim sparse | 20.16 | 20.15 | 20.17 | 20.20 | 20.23 | 20.15 | 20.17 | 20.20 | 20.25 | 20.19 | 20.15 | 19.96 | 19.95 |
| render storm | 6.34 | 4.41 | 4.07 | 16.22 | 9.94 | 5.23 | 18.76 | 30.13 | 25.54 | 22.56 | 73.25 | 22.27 | 26.30 |
| slide left | 31.92 | 16.81 | 15.37 | 26.43 | 38.71 | 13.54 | 27.53 | 46.99 | 44.81 | 34.06 | 72.26 | 43.49 | 47.23 |
| slide right | 31.53 | 16.79 | 15.39 | 26.43 | 38.76 | 13.54 | 27.48 | 47.00 | 44.85 | 33.87 | 72.20 | 43.44 | 47.15 |
| slide up | 33.88 | 16.89 | 15.36 | 25.86 | 38.85 | 12.78 | 27.41 | 47.01 | 46.36 | 32.94 | 72.25 | 41.97 | 45.89 |
| slide down | 33.84 | 16.88 | 15.36 | 25.86 | 38.95 | 12.79 | 27.59 | 46.98 | 46.34 | 33.08 | 72.25 | 41.97 | 45.90 |
| cross fade | 29.97 | 6.66 | 7.12 | 20.53 | 18.95 | 5.54 | 27.01 | 44.38 | 35.09 | 26.80 | 70.80 | 28.20 | 31.16 |
| fade through black | 30.30 | 9.95 | 10.43 | 25.34 | 31.31 | 8.97 | 27.02 | 44.41 | 30.95 | 19.58 | 71.56 | 26.94 | 29.97 |
| drag commit | 26.58 | 20.47 | 17.67 | 25.94 | 43.55 | 16.40 | 26.15 | 45.99 | 45.68 | 33.81 | 48.85 | 44.85 | 46.04 |
| drag cancel | 18.38 | 17.36 | 13.88 | 19.55 | 31.20 | 14.78 | 21.91 | 35.62 | 35.20 | 29.66 | 31.29 | 37.74 | 38.54 |
| drag flick | 10.97 | 7.61 | 7.30 | 10.77 | 15.04 | 6.44 | 10.89 | 16.42 | 16.43 | 13.47 | 19.00 | 16.44 | 16.96 |
| drag slide fade | 20.49 | 13.52 | 12.13 | 25.92 | 41.99 | 15.32 | 25.82 | 44.81 | 41.98 | 33.03 | 48.73 | 32.73 | 37.57 |
| blend load x1 | 153.64 | 142.81 | 166.55 | 249.58 | 79.73 | 35.41 | 39.85 | 60.38 | 61.33 | 42.64 | 239.90 | 61.01 | 61.02 |
| blend load x8 | 52.57 | 31.21 | 43.48 | 30.30 | 55.38 | 34.91 | 29.97 | 60.53 | 61.17 | 42.60 | 79.99 | 60.46 | 60.45 |
| blend load x32 | 27.02 | 9.25 | 13.97 | 31.21 | 22.92 | 12.26 | 20.78 | 30.32 | 30.25 | 42.31 | 79.89 | 28.16 | 31.75 |
| blend load x64 | 16.66 | 5.09 | 9.39 | 23.21 | 14.02 | 7.64 | 17.15 | 24.14 | 17.38 | 25.63 | 66.58 | 15.72 | 18.01 |
| dropdown select | 3.99 | 3.99 | 3.99 | 3.99 | 3.99 | 4.00 | 3.99 | 3.99 | 3.99 | 4.00 | 3.99 | 4.00 | 3.98 |
| motion | 41.71 | 30.26 | 25.59 | 36.33 | 41.20 | 23.75 | 28.92 | 44.51 | 43.69 | 42.05 | 50.74 | 45.51 | 46.40 |

</div>

</details>

<details>
<summary>Full-repaint pressure: all 58 cases, FPS</summary>

<div class="gsp-statistics gsp-hardware-stats gsp-case-list">

| Case | ESP32-C3 SPI · 240×240 | ESP32-C5 QSPI · 480×480 | ESP32-C61 QSPI · 320×480 | ESP32-S3 SPI · 320×240 | ESP32-S3 QSPI · 360×360 | ESP32-S3 RGB · 800×480 | ESP32-S31 QSPI · 480×480 | ESP32-S31 RGB · 480×480 | ESP32-S31 RGB · 480×800 | ESP32-S31 RGB888 · 800×480 | ESP32-P4 SPI · 240×240 | ESP32-P4 DSI 360 MHz · 1024×600 | ESP32-P4 DSI 400 MHz · 1024×600 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| rect x1 | 59.96 | 31.75 | 26.36 | 30.62 | 69.70 | 26.55 | 30.00 | 60.27 | 61.20 | 42.67 | 79.98 | 60.62 | 60.60 |
| rect x9 | 44.61 | 31.29 | 22.56 | 30.30 | 66.82 | 25.72 | 30.02 | 60.40 | 61.14 | 42.52 | 80.00 | 60.48 | 60.47 |
| containers | 28.11 | 25.69 | 17.72 | 30.30 | 55.17 | 23.55 | 30.02 | 60.42 | 61.13 | 42.52 | 80.00 | 60.41 | 60.42 |
| shapes | 14.74 | 13.02 | 9.44 | 30.30 | 43.40 | 18.31 | 29.04 | 60.16 | 61.18 | 42.58 | 80.00 | 60.38 | 60.38 |
| clock needles | 8.23 | 7.25 | 8.24 | 30.46 | 34.16 | 16.45 | 25.58 | 60.17 | 50.01 | 42.29 | 80.00 | 58.91 | 60.39 |
| gradients | 32.24 | 23.74 | 18.43 | 30.30 | 46.66 | 15.09 | 30.00 | 60.47 | 61.00 | 42.47 | 80.00 | 60.32 | 60.57 |
| opa fills | 40.28 | 19.56 | 20.60 | 30.45 | 47.56 | 19.66 | 29.03 | 60.49 | 61.17 | 42.57 | 80.00 | 60.53 | 60.38 |
| opa layers | 39.23 | 14.76 | 19.60 | 30.30 | 47.59 | 17.65 | 27.70 | 60.16 | 55.54 | 42.59 | 80.00 | 49.99 | 58.72 |
| overlay | 38.01 | 27.75 | 19.60 | 30.30 | 47.94 | 18.59 | 29.07 | 60.20 | 58.82 | 42.60 | 80.00 | 55.51 | 60.54 |
| labels | 50.41 | 31.23 | 24.48 | 30.43 | 65.84 | 25.29 | 29.94 | 60.44 | 60.94 | 42.39 | 80.00 | 60.68 | 60.53 |
| screen text | 44.89 | 27.03 | 18.18 | 30.30 | 43.88 | 15.34 | 27.65 | 60.38 | 58.82 | 34.46 | 80.00 | 41.66 | 47.62 |
| scroll rows | 49.08 | 31.24 | 23.80 | 30.30 | 63.52 | 25.00 | 29.97 | 60.28 | 60.93 | 42.32 | 80.00 | 60.61 | 60.58 |
| arcs x6 | 35.59 | 25.69 | 20.81 | 30.30 | 33.22 | 16.57 | 20.02 | 30.21 | 35.58 | 36.79 | 77.28 | 39.83 | 45.73 |
| img rgb x9 | 52.61 | 31.24 | 22.06 | 30.46 | 66.28 | 22.81 | 29.98 | 60.41 | 61.06 | 42.55 | 80.00 | 60.69 | 60.76 |
| img argb x9 | 29.87 | 14.87 | 11.92 | 30.30 | 38.19 | 13.02 | 23.98 | 60.13 | 35.71 | 42.30 | 80.00 | 29.41 | 34.57 |
| img qoi x9 | 16.87 | 15.32 | 10.62 | 30.30 | 38.56 | 18.99 | 27.90 | 60.31 | 56.33 | 42.38 | 80.00 | 60.81 | 60.73 |
| image scale | 50.38 | 31.26 | 24.62 | 30.30 | 38.93 | 16.13 | 29.96 | 60.31 | 61.04 | 42.28 | 80.00 | 60.29 | 60.30 |
| image rotation | 53.10 | 30.79 | 24.72 | 30.30 | 61.23 | 24.36 | 29.92 | 60.28 | 61.11 | 42.27 | 80.00 | 60.45 | 60.45 |
| vector resize | 35.67 | 25.58 | 20.78 | 30.30 | 52.20 | 22.05 | 27.86 | 60.30 | 60.95 | 42.27 | 80.00 | 60.39 | 60.41 |
| vector rotation | 29.55 | 22.86 | 18.22 | 29.42 | 45.28 | 20.38 | 26.59 | 60.35 | 57.98 | 42.30 | 79.98 | 60.40 | 60.42 |
| vector tint | 32.27 | 31.41 | 27.02 | 30.30 | 66.53 | 25.70 | 29.97 | 60.39 | 60.97 | 42.33 | 80.00 | 60.47 | 60.47 |
| vector morph | 39.56 | 24.53 | 20.01 | 30.30 | 52.68 | 22.32 | 29.07 | 60.28 | 60.94 | 42.26 | 80.00 | 60.41 | 60.41 |
| vector move | 30.61 | 29.56 | 24.18 | 30.30 | 64.26 | 25.07 | 29.94 | 60.35 | 61.00 | 42.31 | 79.99 | 60.44 | 60.45 |
| vector fit | 25.77 | 20.48 | 17.14 | 27.98 | 40.92 | 19.46 | 25.51 | 60.29 | 53.24 | 42.26 | 76.28 | 60.41 | 60.38 |
| vector paints | 24.58 | 26.57 | 20.72 | 30.30 | 64.42 | 24.54 | 29.93 | 60.39 | 60.97 | 42.33 | 80.00 | 60.45 | 60.47 |
| vector eyes | 25.33 | 23.84 | 20.34 | 30.30 | 40.84 | 17.71 | 23.93 | 60.33 | 49.31 | 42.24 | 80.00 | 60.40 | 60.39 |
| effects mixed | 17.59 | 20.87 | 14.90 | 29.67 | 34.30 | 17.29 | 25.64 | 60.28 | 52.44 | 42.29 | 76.47 | 60.32 | 60.33 |
| gram_te | 58.87 | 31.34 | 31.27 | 30.30 | 68.28 | 27.63 | 29.92 | 60.36 | 61.02 | 42.32 | 80.00 | 60.48 | 60.49 |
| wallpaper | 33.33 | 12.49 | 13.70 | 30.30 | 49.10 | 17.72 | 29.91 | 60.40 | 61.11 | 42.51 | 80.00 | 49.99 | 58.81 |
| static move | 30.25 | 25.71 | 17.13 | 30.30 | 55.58 | 23.16 | 29.85 | 60.36 | 61.09 | 42.46 | 80.00 | 60.62 | 60.70 |
| moving | 31.19 | 25.75 | 17.02 | 30.30 | 55.18 | 23.34 | 29.88 | 60.30 | 60.94 | 42.26 | 80.00 | 60.43 | 60.43 |
| grid album | 52.01 | 29.74 | 21.02 | 33.93 | 66.32 | 25.23 | 29.85 | 59.28 | 52.18 | 41.66 | 99.96 | 58.68 | 58.74 |
| messages | 37.68 | 25.29 | 15.40 | 30.30 | 50.17 | 19.70 | 29.86 | 60.28 | 61.06 | 42.25 | 80.00 | 60.54 | 60.49 |
| widgets | 23.37 | 21.78 | 14.84 | 30.30 | 51.81 | 19.79 | 29.92 | 60.39 | 61.02 | 42.36 | 80.00 | 60.44 | 60.45 |
| page flow | 37.03 | 22.72 | 15.86 | 29.51 | 55.52 | 18.93 | 29.94 | 59.30 | 59.85 | 42.41 | 79.81 | 59.23 | 60.42 |
| stack view | 42.59 | 10.78 | 10.12 | 28.03 | 50.22 | 11.45 | 29.90 | 60.32 | 56.77 | 42.09 | 79.49 | 60.16 | 60.21 |
| composites | 30.63 | 22.52 | 13.86 | 30.23 | 46.75 | 17.75 | 28.88 | 60.23 | 59.10 | 41.96 | 79.96 | 58.19 | 60.32 |
| drawer | 43.71 | 23.82 | 18.36 | 29.14 | 58.29 | 22.05 | 29.92 | 58.16 | 58.67 | 42.25 | 79.03 | 58.42 | 59.39 |
| wheels x3 | 49.94 | 25.00 | 20.55 | 30.30 | 55.10 | 20.72 | 29.90 | 60.43 | 60.88 | 42.41 | 80.00 | 60.38 | 60.38 |
| anim gif x4 | 54.10 | 30.08 | 29.29 | 30.46 | 69.73 | 27.36 | 29.95 | 60.35 | 61.00 | 42.31 | 80.00 | 60.50 | 60.50 |
| anim sparse | 58.46 | 31.77 | 32.33 | 30.48 | 68.57 | 28.26 | 29.94 | 60.39 | 60.96 | 42.46 | 80.00 | 60.43 | 60.43 |
| render storm | 6.33 | 4.42 | 4.07 | 16.21 | 9.93 | 4.06 | 18.77 | 30.13 | 20.97 | 18.17 | 73.28 | 17.91 | 20.93 |
| slide left | 31.86 | 16.89 | 15.40 | 26.44 | 38.65 | 13.55 | 27.37 | 46.99 | 44.82 | 33.77 | 71.94 | 43.51 | 47.21 |
| slide right | 31.45 | 16.87 | 15.40 | 26.44 | 38.74 | 13.54 | 27.47 | 47.00 | 44.86 | 33.72 | 71.91 | 43.44 | 47.22 |
| slide up | 33.77 | 16.92 | 15.40 | 25.87 | 38.82 | 12.79 | 27.53 | 47.00 | 46.34 | 32.79 | 71.88 | 41.97 | 45.90 |
| slide down | 33.84 | 16.91 | 15.39 | 25.86 | 38.80 | 12.81 | 27.56 | 46.99 | 46.34 | 32.78 | 71.86 | 41.97 | 45.90 |
| cross fade | 29.99 | 6.68 | 7.12 | 20.53 | 18.92 | 5.45 | 26.97 | 44.38 | 35.16 | 26.72 | 70.60 | 28.19 | 31.13 |
| fade through black | 30.30 | 9.99 | 10.42 | 25.37 | 31.28 | 8.97 | 27.00 | 44.41 | 31.06 | 19.60 | 71.03 | 26.95 | 29.98 |
| drag commit | 26.47 | 20.47 | 17.73 | 25.94 | 43.57 | 16.39 | 26.20 | 45.77 | 45.71 | 33.59 | 48.91 | 44.97 | 45.46 |
| drag cancel | 18.33 | 17.42 | 14.01 | 19.54 | 31.15 | 14.78 | 21.89 | 35.69 | 35.28 | 29.64 | 31.32 | 37.70 | 38.86 |
| drag flick | 10.45 | 7.63 | 7.31 | 10.76 | 15.19 | 6.44 | 10.93 | 16.26 | 16.75 | 13.45 | 19.05 | 16.61 | 17.01 |
| drag slide fade | 20.43 | 13.61 | 12.16 | 25.93 | 42.07 | 15.36 | 25.91 | 44.85 | 42.07 | 33.12 | 48.84 | 32.69 | 37.56 |
| blend load x1 | 52.61 | 30.30 | 29.56 | 30.30 | 69.22 | 26.55 | 29.97 | 60.39 | 61.17 | 42.51 | 80.00 | 60.94 | 60.93 |
| blend load x8 | 53.95 | 24.39 | 25.63 | 30.30 | 50.51 | 21.47 | 29.92 | 60.25 | 60.97 | 42.64 | 80.00 | 60.37 | 60.36 |
| blend load x32 | 33.64 | 9.64 | 15.31 | 30.30 | 25.79 | 11.88 | 21.62 | 30.15 | 30.30 | 42.34 | 80.00 | 28.86 | 32.75 |
| blend load x64 | 20.15 | 5.24 | 10.33 | 25.63 | 15.21 | 7.55 | 17.11 | 24.15 | 17.70 | 26.31 | 76.92 | 16.40 | 18.86 |
| dropdown select | 50.65 | 30.08 | 24.62 | 30.30 | 65.00 | 24.98 | 29.96 | 60.43 | 61.13 | 42.35 | 80.00 | 60.63 | 60.58 |
| motion | 48.55 | 25.47 | 21.26 | 30.30 | 46.21 | 20.66 | 25.19 | 60.34 | 52.56 | 42.40 | 80.00 | 60.38 | 60.38 |

</div>

</details>

A cancelled drag may submit no image; interaction completion must also be checked through its functional outcome.

### Hardware configurations

Results include both rendering and display output costs.

<details>
<summary>Display and processor configurations</summary>

<div class="gsp-statistics gsp-hardware-stats gsp-board-list">

| Configuration | CPU MHz | Interface | Logical → panel | Rotation | Format |
| --- | ---: | ---: | ---: | ---: | ---: |
| ESP32-C3 SPI · 240×240 | 160 | SPI | 240×240 → 240×240 | 0° | RGB565 |
| ESP32-C5 QSPI · 480×480 | 240 | QSPI | 480×480 → 480×480 | 0° | RGB565 |
| ESP32-C61 QSPI · 320×480 | 160 | QSPI | 320×480 → 320×480 | 0° | RGB565 |
| ESP32-S3 SPI · 320×240 | 240 | SPI | 320×240 → 320×240 | 0° | RGB565 |
| ESP32-S3 QSPI · 360×360 | 240 | QSPI | 360×360 → 360×360 | 0° | RGB565 |
| ESP32-S3 RGB · 800×480 | 240 | RGB | 800×480 → 800×480 | 0° | RGB565 |
| ESP32-S31 QSPI · 480×480 | 320 | QSPI | 480×480 → 480×480 | 0° | RGB565 |
| ESP32-S31 RGB · 480×480 | 320 | RGB | 480×480 → 480×480 | 0° | RGB565 |
| ESP32-S31 RGB · 480×800 | 320 | RGB | 480×800 → 800×480 | 270° | RGB565 |
| ESP32-S31 RGB888 · 800×480 | 320 | RGB | 800×480 → 800×480 | 0° | RGB888 |
| ESP32-P4 SPI · 240×240 | 400 | SPI | 240×240 → 240×240 | 0° | RGB565 |
| ESP32-P4 DSI 360 MHz · 1024×600 | 360 | MIPI-DSI | 1024×600 → 1024×600 | 0° | RGB565 |
| ESP32-P4 DSI 400 MHz · 1024×600 | 400 | MIPI-DSI | 1024×600 → 1024×600 | 0° | RGB565 |

</div>

The ESP32-C5 Badge uses a 480×480 QSPI display. Its pixel workload differs from the historical 466×466 panel. See the resource CSV for presentation settings. Unreported fields are blank. Match `board` and `mode` to the build hashes in the measurement record. Use the example instructions for CMake profiles, which may differ from the measurement labels.

</details>

### Measurement method

<details>
<summary>Sampling details and repeatability</summary>

ESP Display Present 2.1.0. Tests use GSP 1.13.0, GSPC 0.14.0 and ESP-IDF `1c8a2feb813`. Each configuration and mode is measured in two independent runs, with warm-up before all 58 cases.

- **FPS**: total frames divided by total sampled time, rather than optical screen refresh. The ordinary driver uses 16 ms; text, effect, scroll and static-move callbacks use 4 ms. Text updates simulate scrolling by rewriting eight rows.
- **CPU**: non-idle runtime divided by total capacity across all configured cores.
- **Animation**: each view is 60×60 when the logical width is below 320, and 120×120 otherwise.
- **Full-repaint pressure**: each full-screen request need not produce a frame. On C3, cross-fade falls back to fade-through-black when snapshots are unavailable.
- **Memory**: startup increases track heap changes from application entry to UI startup; per-case increases are sampled values, rather than exact peaks. ELF external-RAM payload and heap increases must not simply be added.

KiB = 1,024 bytes; MiB = 1,048,576 bytes.

Protocol 30 used `GSP_BENCH_FULL_REPAINT=OFF` for normal updates and `ON` for full repaint. The boot order was native/full/full/native. FPS and CPU use pooled counters from both boots per mode. The [current example](../../../examples/performance/benchmark/README.md#data-collection-and-publication) uses protocol 32 and cannot reproduce these historical results directly.

Across configuration/mode pairs, the largest relative range in whole-suite weighted FPS between runs is 0.56%, and the largest CPU range is 0.16 percentage points. Per-case ranges are in the CSV; these observed ranges are not confidence intervals.

</details>
