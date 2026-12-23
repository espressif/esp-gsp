# Performance statistics

**ESP-GSP 1.13.0 and LVGL 9.6.0** run identical assets, layouts and requested updates on ESP32-S3 and ESP32-P4. At matched frame rates, **GSP substantially lowers CPU utilization**: on P4, both scroll a 1,024-row virtual list at 58.17 FPS, while GSP uses 10.77% CPU versus 38.74% for LVGL (−72.2%).

**Data** [Per-case CSV](../../assets/performance/gsp-1.13.0-lvgl-9.6.0/comparison.csv) · [Per-boot CSV](../../assets/performance/gsp-1.13.0-lvgl-9.6.0/boots.csv) · [Resources CSV](../../assets/performance/gsp-1.13.0-lvgl-9.6.0/resources.csv) · [Measurement record](../../assets/performance/gsp-1.13.0-lvgl-9.6.0/measurement.json) · [Compact profile](../../assets/performance/gsp-1.13.0-lvgl-9.6.0/compact.yaml) · [GSP hardware benchmark](hardware-benchmark.md)

## Results at a glance

**How to read the tables:** FPS and CPU pairs are **GSP / LVGL**. Relative to LVGL, the Difference column shows the relative CPU change when FPS is within ±5%, or the FPS ratio otherwise. CPU is averaged across all cores (50% on a dual-core chip equals one full core).

Each column covers five workloads: S3 and 360 MHz P4 compare compact GSP against native LVGL widgets on fixed layouts; 400 MHz P4 compares lists, images and animation using byte-identical preconverted RGB565 photos on both sides. GSP uses default target acceleration; LVGL uses one software draw unit.

<div class="gsp-statistics">

| Metric | S3 · 240 MHz | P4 · 360 MHz | P4 · 400 MHz |
| --- | ---: | ---: | ---: |
| GSP leads by more than 5% in FPS | 1 | 1 | 0 |
| Similar FPS (±5%) | 4 | 4 | 5 |
| LVGL leads by more than 5% in FPS | 0 | 0 | 0 |
| GSP CPU reduction at similar FPS | 42.6% | 46.8% | 57.8% |

</div>

- **Fixed panel:** updating four live readings uses **58.2%** less CPU on S3 and **59.1%** less on P4 at the same frame rate.
- **Lists and photos:** P4 uses **72.2%** less CPU on the 1,024-row list; scrolling 64 preconverted RGB565 photos runs at 58.17 FPS / 24.52% CPU on GSP versus 56.18 FPS / 45.72% CPU on LVGL (**−46.4%** CPU).
- **Synchronized animation:** both play four Cube views at 25.00 FPS, with **6.11%** CPU on GSP versus 35.90% on LVGL (**−83.0%** CPU).

<details>
<summary>Calculation and downloads</summary>

Each workload uses the median of three independent boots. CPU reduction across similar-FPS workloads is `1 − geometric mean(GSP CPU / LVGL CPU)` with equal weights. `comparison.csv` (55 rows), `boots.csv` (165 per-boot rows) and `resources.csv` (12 builds) also include alternative baking profiles, runtime PNG decoding and scheduling tests.

</details>

## Fixed decoration and live data

The panel contains 32 cards, 96 fixed labels and four live readings, all requesting 60 Hz updates. On the first four cases S3 runs near 42 FPS and P4 near 60 FPS; the last case changes all 32 translucent layers simultaneously to stress runtime blending.

**ESP32-S3 · 240 MHz · RGB · 800×480**

<div class="gsp-statistics">

| Workload | FPS | CPU % | Difference |
| --- | ---: | ---: | ---: |
| Fixed panel + four readings | 42.18 / 42.04 | 18.75 / 44.82 | CPU −58.2% |
| 16 fixed translucent layers + marker | 42.18 / 42.18 | 15.25 / 22.53 | CPU −32.3% |
| 32 fixed translucent layers + marker | 42.18 / 42.11 | 21.42 / 35.16 | CPU −39.1% |
| Fixed scales + live readings | 42.18 / 42.05 | 32.18 / 51.18 | CPU −37.1% |
| 32 changing layers | 4.33 / 2.30 | 54.47 / 52.51 | FPS 1.89× |

</div>

**ESP32-P4 v1.3 · 360 MHz · MIPI-DSI · 1024×600**

<div class="gsp-statistics">

| Workload | FPS | CPU % | Difference |
| --- | ---: | ---: | ---: |
| Fixed panel + four readings | 59.98 / 59.98 | 6.53 / 15.97 | CPU −59.1% |
| 16 fixed translucent layers + marker | 59.99 / 59.86 | 6.04 / 10.46 | CPU −42.3% |
| 32 fixed translucent layers + marker | 59.99 / 59.86 | 9.24 / 16.16 | CPU −42.8% |
| Fixed scales + live readings | 59.99 / 59.94 | 9.76 / 16.44 | CPU −40.6% |
| 32 changing layers | 7.63 / 5.47 | 49.47 / 49.63 | FPS 1.39× |

</div>

Under 32-layer simultaneous color updates, GSP reaches 1.89× (S3) and 1.39× (P4) the LVGL frame rate. Because full-area multi-layer blending stays under 10 FPS on both chips, interactive animations should limit overlap or the changing region.

## Lists, images and animation

**ESP32-P4 v3.1 · 400 MHz · MIPI-DSI · 1024×600**

Both lists recycle visible rows, and all 64 160×120 images use byte-identical RGB565 pixel data. Animations share the same GIF sources (256×256 25 FPS Cube; four synchronized 120×120 20 FPS views plus 16 live readings), preprocessed at build time by GSP and decoded at runtime by LVGL.

<div class="gsp-statistics">

| Workload | FPS | CPU % | Difference |
| --- | ---: | ---: | ---: |
| 1,024-row virtual list | 58.17 / 58.17 | 10.77 / 38.74 | CPU −72.2% |
| 16 scrolling images | 58.17 / 58.17 | 23.69 / 40.70 | CPU −41.8% |
| 64 scrolling images | 58.17 / 56.18 | 24.52 / 45.72 | CPU −46.4% |
| Four synchronized Cube views | 25.00 / 25.00 | 6.11 / 35.90 | CPU −83.0% |
| Four GIF views + 16 readings | 60.44 / 60.18 | 16.41 / 18.05 | CPU −9.1% |

</div>

### Preconverted images versus runtime decoding

When LVGL decodes PNG at runtime instead (both image caches are capped at 2 MiB, while 64 decoded images total 2.34 MiB), GSP’s build-time conversion avoids repeated decoding:

<div class="gsp-statistics">

| Workload | FPS | CPU % | Difference |
| --- | ---: | ---: | ---: |
| 16 scrolling images | 58.17 / 33.05 | 23.69 / 47.33 | FPS 1.76× |
| 64 scrolling images | 58.17 / 5.27 | 24.52 / 49.55 | FPS 11.04× |

</div>

### Commit intervals for 64 scrolling images

<div class="gsp-statistics">

| 64 photos | P95 ms | P99 ms | Skipped / 900 |
| --- | ---: | ---: | ---: |
| GSP | 17.40 | 33.74 | 0 |
| LVGL PNG | 303.35 | 304.47 | 817 |
| LVGL RGB565 | 18.34 | 19.06 | 44 |

</div>

GSP completed all 900 scheduled updates with zero skips and a lower P95 (17.40 ms). The back-and-forth path repeats a coordinate every 32 steps at each turn, where GSP omits redundant redraws (291 commits per 300 updates), so raw P99 reflects those doubled turnaround gaps.

### Scheduling animation and live readings

On the mixed page, raising the application update task priority above the render task (1 → 5, render task at 4) eliminated all 36 skipped reading updates across all three boots, lowered P95 to 17.16 ms and added 0.47 percentage points of median CPU:

<div class="gsp-statistics">

| Mixed page | FPS / CPU | Skipped / 900 | P95 ms | P99 ms |
| --- | ---: | ---: | ---: | ---: |
| GSP | 60.44 / 16.41% | 36 | 18.69 | 18.73 |
| GSP priority experiment | 60.58 / 16.88% | 0 | 17.16 | 18.65 |
| LVGL PNG | 60.18 / 18.04% | 7 | 18.90 | 18.92 |
| LVGL RGB565 | 60.18 / 18.05% | 6 | 18.91 | 18.95 |

</div>

Tune update task priority according to application latency requirements.

## Flash and memory use

Tables below list complete application firmware sizes, static SRAM and minimum free heap at runtime (higher free heap is better).

### Fixed layouts: Flash and CPU trade-offs

With the compact resource profile, GSP shrinks complete firmware size by **71.4%** (S3) and **77.3%** (P4) relative to uncapped baking—within 110–115 KiB of LVGL while retaining **25.8 KiB** (S3) and **29.6 KiB** (P4) more free internal heap at the low-water mark.

<div class="gsp-statistics">

| Configuration | App MiB | Static SRAM KiB | Min free internal KiB | Min free PSRAM MiB |
| --- | ---: | ---: | ---: | ---: |
| S3 · LVGL | 0.96 | 109.99 | 116.77 | 12.89 |
| S3 · GSP compact | 1.07 | 110.22 | 142.56 | 12.76 |
| S3 · GSP 128 KiB | 1.18 | 110.22 | 145.25 | 12.65 |
| S3 · GSP uncapped | 3.74 | 110.22 | — | — |
| P4 · LVGL | 1.13 | 128.83 | 202.51 | 27.42 |
| P4 · GSP compact | 1.24 | 132.84 | 232.07 | 27.27 |
| P4 · GSP 128 KiB | 1.38 | 132.84 | 232.07 | 27.14 |
| P4 · GSP uncapped | 5.49 | 132.84 | 232.07 | 23.03 |

</div>

- **Flash-focused:** for RGB565 panels with PSRAM, start from the [compact profile](../../assets/performance/gsp-1.13.0-lvgl-9.6.0/compact.yaml) (64 KiB per-page baking cap + `a8_rle` font compression) to stay close to LVGL firmware size while preserving substantial CPU savings.
- **CPU-focused:** uncapped baking lowers 32-fixed-layer CPU on P4 from 9.24% to **3.26%** (the uncapped S3 image exceeds 3 MiB and is build-only). Initial GSP frames match byte for byte across all three profiles at both resolutions. See [configuration model](../configuration/index.md).

### List, image and animation application

<div class="gsp-statistics">

| Configuration | App MiB | Static SRAM KiB | Min free internal KiB | Min free PSRAM MiB |
| --- | ---: | ---: | ---: | ---: |
| GSP | 4.06 | 132.44 | 206.00 | 24.32 |
| LVGL PNG | 3.89 | 128.44 | 203.57 | 22.52 |
| LVGL RGB565 | 3.96 | 130.19 | 214.69 | 24.43 |

</div>

## Measurement setup

- **Stack:** ESP-GSP 1.13.0, GSPC 0.14.0, LVGL 9.6.0, ESP-IDF `1c8a2feb813` and `esp_display_present` 2.1.0 (RGB565, triple-buffered partial updates). GSP uses default SoC acceleration; LVGL uses one software draw unit (PPA not tested).
- **Sampling:** 11 configurations × 3 independent boots, 1 s warm-up + three 5 s windows per case (33 boots, 495 windows), reported as per-boot medians. FPS and P95/P99 measure Present engine commit returns; CPU is all-core non-idle utilization.
- **Memory:** static SRAM from IDF size; heap lows are medians of per-boot minimums; PSRAM includes resident code and assets.

### Multi-page memory tuning

- **Metadata in PSRAM:** PSRAM-enabled P4 builds enable `CONFIG_ESP_GSP_SCENE_STORAGE_PSRAM` by default; text-heavy UIs can also evaluate `CONFIG_ESP_GSP_TEXT_STORAGE_PSRAM` to preserve internal SRAM.
- **Decoded image window:** `CONFIG_ESP_GSP_SCENE_IMAGE_WINDOW` defaults to `0` (LRU within budget); set `1` for the current page only or `2` to retain adjacent pages. Caches trim automatically after swipe completion or cancellation.
- **Inspection:** identical static images in a bundle share decoded pixels; read `decoded.current_bytes` from `esp_gsp_image_memory_stats()` on device and inspect bundle composition with `bundle-info` in the [build workflow](workflow.md).

## Historical comparisons: GSP 1.12.0 and earlier

<details>
<summary>Show 1.12.0 and earlier historical data</summary>

**GSP 1.12.0 and LVGL 9.6.0** run the same assets, layouts and requested updates on ESP32-S3 and ESP32-P4. Historical results are marked GSP 1.10.3.

**Data** [Comparison CSV](../../assets/performance/gsp-1.12.0-lvgl-9.6.0/comparison.csv) · [Resource CSV](../../assets/performance/gsp-1.12.0-lvgl-9.6.0/resources.csv) · [Measurement record](../../assets/performance/gsp-1.12.0-lvgl-9.6.0/measurement.json) · [1.10.3 historical data](../../assets/performance/gsp-1.10.3-lvgl-9.6.0/comparison.csv) · [Historical resources](../../assets/performance/gsp-1.10.3-lvgl-9.6.0/resources.csv) · [More hardware configurations](hardware-benchmark.md)

<details>
<summary>What the CSV files contain</summary>

| File | Contents |
| --- | --- |
| `comparison.csv` · 75 records | FPS, CPU, P95 commit intervals and skipped update requests with observed boot ranges. Version-comparison results are included for the workloads retested across GSP versions. |
| `resources.csv` · 23 records | Complete application Flash, static SRAM and minimum available SRAM / PSRAM by version. |

</details>

#### Results at a glance

**How to read the tables** Values are GSP / LVGL. The Difference column shows the FPS ratio for differences above 5% and the relative CPU change otherwise. CPU is averaged across cores, so 50% is one fully busy core on a dual-core chip. Non-animation updates request 60 Hz.

<div class="gsp-statistics">

| Metric | ESP32-S3 | ESP32-P4 |
| --- | ---: | ---: |
| Comparable results | 42 | 14 |
| GSP more than 5% faster | 27 | 3 |
| Similar FPS (within ±5%) | 15 | 11 |
| LVGL more than 5% faster | 0 | 0 |
| GSP CPU reduction at similar FPS | 50.6% | 70.2% |
| FPS ratio, ten core scenarios | 1.90× | 1.42× |

</div>

- **Fixed decoration and live updates.** At similar FPS, GSP CPU changes by −69% on the S3 HMI and −56% on the P4 instrument scene relative to LVGL.
- **Image scrolling.** On P4, the 16-crop scene submits at 58.17 / 30.44 FPS and the 64-crop scene at 58.17 / 4.41 FPS.
- **Lists and animation.** The S3 1024-row list runs at 41.97 / 11.72 FPS and four Cube views at 11.80 / 6.15 FPS.

<details>
<summary>How the overview is calculated</summary>

- **Comparable results.** The overview includes the 1.12.0 main-profile retests. Idle, interaction, frame preparation and the PPA reference are reported separately. Ratios from 0.95 to 1.05 count as similar.
- **CPU reduction:** `1 − geometric mean(GSP CPU / LVGL CPU)` across the similar-FPS cases.
- **Core scenes.** The geometric mean weights the five fixed-decoration and five image, list and animation scenes equally. Omitting the 64-PNG case gives 1.53× on S3 and 1.11× on P4.

</details>

#### Where GSP gains come from

GSP completes work that can be decided at build time to reduce runtime computation:

- **Pre-rendered fixed content (baking):** backgrounds, scales, cards and other fixed decoration are composed into images at build time, then reused and composed with live values and markers at runtime.
- **Preconverted images:** PNGs become runtime assets at build time, avoiding on-device decoding of the original PNG; compressed assets still require decoding.
- **Preprocessed animation:** GIFs become animation resources with preprocessed frame differences, reducing frame preparation and redraw work on the device.

The LVGL cases use native objects and PNG / GIF playback paths, with interfaces that can be built and changed flexibly at runtime. Fixed content and known assets provide more opportunities for GSP preprocessing; this can increase Flash use, as shown in [Memory and Flash](#memory-and-flash).

#### Fixed decoration and live updates

GSP bakes fixed decoration while values and markers update live. LVGL uses native objects with the same layout. The 32 changing-layer scene updates the blended content itself. In a separate same-board release A/B on P4, the instrument scene used 5.75% CPU on GSP 1.11.0 and 5.70% on 1.12.0.

<div class="gsp-statistics">

**ESP32-S3**

| Scene | FPS | CPU % | Difference |
| --- | ---: | ---: | ---: |
| Fixed HMI + four live values | 42.17 / 42.17 | 12.00 / 38.47 | CPU −69% |
| 16 fixed translucent layers + moving marker | 42.18 / 42.17 | 7.51 / 18.89 | CPU −60% |
| 32 fixed translucent layers + moving marker | 42.17 / 42.17 | 7.58 / 30.89 | CPU −75% |
| Fixed instrument scales + live readings | 42.18 / 42.01 | 28.79 / 46.17 | CPU −38% |
| 32 large changing layers | 4.25 / 2.96 | 49.94 / 50.19 | FPS 1.44× |

**ESP32-P4**

| Scene | FPS | CPU % | Difference |
| --- | ---: | ---: | ---: |
| Fixed HMI + four live values | 59.99 / 59.95 | 4.00 / 13.05 | CPU −69% |
| 16 fixed translucent layers + moving marker | 59.98 / 59.89 | 1.97 / 8.88 | CPU −78% |
| 32 fixed translucent layers + moving marker | 59.98 / 59.83 | 1.97 / 14.42 | CPU −86% |
| Fixed instrument scales + live readings | 59.99 / 59.96 | 5.70 / 12.89 | CPU −56% |
| 32 large changing layers | 7.09 / 5.34 | 49.42 / 49.47 | FPS 1.33× |

</div>

#### Images and lists

Both setups use the same 160×120 PNG crops and a 2 MiB image-cache budget. GSP preconverts the crops, and LVGL decodes and caches them on the device. The 64 crops occupy about 2.34 MiB decoded. Both lists reuse visible rows. In the 1024-row list release A/B, GSP 1.11.0 → 1.12.0 measures 16.05 → 41.97 FPS on S3 and 15.67% → 11.26% CPU on P4.

<div class="gsp-statistics">

**ESP32-S3**

| Scene | FPS | CPU % | Difference |
| --- | ---: | ---: | ---: |
| 1024-row list | 41.97 / 11.72 | 45.39 / 49.88 | FPS 3.58× |
| 16 PNG crops scrolling | 13.21 / 6.93 | 49.72 / 50.06 | FPS 1.91× |
| 64 PNG crops scrolling | 12.85 / 1.00 | 49.73 / 49.96 | FPS 12.8× |

**ESP32-P4**

| Scene | FPS | CPU % | Difference |
| --- | ---: | ---: | ---: |
| 1024-row list | 58.18 / 58.10 | 11.27 / 39.74 | CPU −72% |
| 16 PNG crops scrolling | 58.17 / 30.44 | 22.77 / 46.64 | FPS 1.91× |
| 64 PNG crops scrolling | 58.17 / 4.41 | 24.02 / 49.42 | FPS 13.2× |

</div>

#### Animation updates

Both play the same source GIFs: GSP converts them into animation resources at build time, while LVGL uses its native GIF playback.

##### Normal playback

One asset plays at original size and follows its source timing. FPS counts successful submissions of new source pictures.

<div class="gsp-statistics">

**ESP32-S3**

| Single asset | Source FPS | FPS | CPU % | Difference |
| --- | ---: | ---: | ---: | ---: |
| Scanning GIF (120×120) | 20 | 19.96 / 20.10 | 4.27 / 10.39 | CPU −59% |
| Sparse-change GIF (120×120) | 20 | 19.97 / 20.04 | 3.07 / 12.55 | CPU −76% |
| Cube (256×256) | 25 | 24.99 / 20.28 | 16.87 / 49.90 | FPS 1.23× |
| Paper (256×256) | 26.32 average | 26.28 / 19.11 | 36.56 / 45.72 | FPS 1.38× |

**ESP32-P4** (400 MHz)

| Single asset | Source FPS | FPS | CPU % | Difference |
| --- | ---: | ---: | ---: | ---: |
| Scanning GIF (120×120) | 20 | 19.99 / 20.05 | 0.87 / 1.77 | CPU −51% |
| Sparse-change GIF (120×120) | 20 | 20.03 / 20.10 | 0.62 / 2.17 | CPU −71% |
| Cube (256×256) | 25 | 24.98 / 25.09 | 1.50 / 8.15 | CPU −82% |
| Paper (256×256) | 26.32 average | 26.31 / 26.31 | 3.21 / 8.14 | CPU −61% |

</div>

Paper uses variable 30 / 70 ms delays; its source FPS is the loop average.

##### Multiple animations with live UI

Several animation views play in sync, with live values added in the second case. The counts include all whole-page submissions, including updates triggered by live values. In same-board retests from GSP 1.10.3 to 1.12.0, S3 four-view Cube changed from 15.07 to 11.80 FPS, and P4 mixed-animation CPU changed from 12.59% to 13.93%. The independent S3 release A/B measured 11.77 FPS on 1.11.0 and 11.80 FPS on 1.12.0. The P4 release A/B measured 14.29% CPU on 1.11.0 and 13.91% on 1.12.0.

<div class="gsp-statistics">

**ESP32-S3**

| Scene | FPS | CPU % | Difference |
| --- | ---: | ---: | ---: |
| Four synchronized Cube views | 11.80 / 6.15 | 49.73 / 49.85 | FPS 1.92× |
| Four synchronized animations + 16 live values | 42.21 / 16.88 | 40.09 / 50.02 | FPS 2.50× |

**ESP32-P4**

| Scene | FPS | CPU % | Difference |
| --- | ---: | ---: | ---: |
| Four synchronized Cube views | 25.05 / 24.98 | 6.68 / 38.66 | CPU −83% |
| Four synchronized animations + 16 live values | 60.30 / 60.16 | 13.93 / 17.45 | CPU −20% |

</div>

##### Continuous frame-preparation throughput

Each frame is prepared in order into an RGB565 buffer in PSRAM without waiting for source delays. GSP reaches 2.12×–18.1× the LVGL preparation rate. The measurement ends when the RGB565 playback frame is ready.

<div class="gsp-statistics">

| Single asset | S3 frames/s | S3 ratio | P4 frames/s | P4 ratio |
| --- | ---: | ---: | ---: | ---: |
| Scanning GIF (120×120) | 12,869 / 1,077 | 12.0× | 30,704 / 2,590 | 11.9× |
| Sparse-change GIF (120×120) | 8,779 / 485 | 18.1× | 18,600 / 1,264 | 14.7× |
| Cube (256×256) | 618 / 93 | 6.63× | 2,189 / 223 | 9.81× |
| Paper (256×256) | 184 / 87 | 2.12× | 656 / 237 | 2.77× |

</div>

#### Dragging and dropdown interaction

These S3 software-input replays pass functional end-state checks on both frameworks. The table reports observed loads during each native interaction replay. Inertia and release curves differ, so the results neither rank smoothness by frame count nor establish CPU efficiency at equal smoothness.

<div class="gsp-statistics">

| Action | CPU % | Difference |
| --- | ---: | ---: |
| Full-screen page drag | 20.95 / 42.05 | CPU −50% |
| Short drag and rebound | 19.74 / 23.04 | CPU −14% |
| List swipe and selection | 41.10 / 48.37 | CPU −15% |
| Pull-down panel | 19.02 / 28.30 | CPU −33% |
| Dropdown selection | 1.79 / 9.71 | CPU −82% |

</div>

#### More scenarios

The S3 drawing cases follow LVGL benchmark workload families. The tables report individual workloads. Sensor-value and status-paragraph updates reach 42.15 / 12.65 and 42.15 / 15.03 FPS.

<details>
<summary>Transforms and controls (14 cases)</summary>

<div class="gsp-statistics">

| Scene | FPS | CPU % | Difference |
| --- | ---: | ---: | ---: |
| Flat HMI + four live values | 42.17 / 42.17 | 10.86 / 33.21 | CPU −67% |
| PNG scaling | 42.15 / 42.14 | 14.50 / 29.10 | CPU −50% |
| PNG rotation | 42.15 / 42.14 | 15.68 / 35.07 | CPU −55% |
| Sensor value updates | 42.15 / 12.65 | 29.27 / 49.82 | FPS 3.33× |
| Status paragraph updates | 42.15 / 15.03 | 22.54 / 49.76 | FPS 2.80× |
| Progress, switches and arcs | 42.17 / 42.15 | 20.41 / 22.25 | CPU −8% |
| 40-row list scrolling | 42.16 / 13.83 | 42.77 / 50.04 | FPS 3.05× |
| Sparse dashboard updates | 42.15 / 42.15 | 6.70 / 11.50 | CPU −42% |
| Live dashboard | 42.14 / 42.14 | 16.36 / 35.16 | CPU −53% |
| Moving card | 42.16 / 42.15 | 11.87 / 11.47 | CPU +3% |
| 8 changing translucent layers | 42.15 / 38.50 | 43.23 / 50.12 | FPS 1.09× |
| 32 changing translucent layers | 9.97 / 8.75 | 49.88 / 49.94 | FPS 1.14× |
| Fixed control panel and live foreground | 42.15 / 42.14 | 14.68 / 22.13 | CPU −34% |
| Static idle | 0.00 / 0.00 | 0.64 / 1.41 | — |

</div>

Static pages stop submitting on demand; 0 FPS does not indicate a stall.

</details>

<details>
<summary>Drawing and composition (15 cases)</summary>

<div class="gsp-statistics">

| Scene | FPS | CPU % | Difference |
| --- | ---: | ---: | ---: |
| Full-screen background recolor | 17.45 / 15.86 | 49.87 / 49.88 | FPS 1.10× |
| Moving background | 13.56 / 3.77 | 50.03 / 49.95 | FPS 3.59× |
| Single rectangle recolor | 42.15 / 42.14 | 15.29 / 14.26 | CPU +7% |
| Nine rectangles recolor | 27.22 / 23.61 | 49.95 / 49.80 | FPS 1.15× |
| Moving opaque images | 26.84 / 13.55 | 49.76 / 49.59 | FPS 1.98× |
| Moving alpha images | 18.37 / 13.83 | 49.82 / 49.83 | FPS 1.33× |
| Moving and rotating alpha images | 28.21 / 18.53 | 49.94 / 49.80 | FPS 1.52× |
| Label recolor | 24.83 / 8.78 | 49.63 / 49.94 | FPS 2.83× |
| Multi-screen text scrolling | 9.97 / 5.43 | 49.71 / 49.80 | FPS 1.84× |
| Multiple live arcs | 12.41 / 7.11 | 49.69 / 49.95 | FPS 1.75× |
| Moving complex cards | 25.06 / 18.53 | 49.03 / 49.33 | FPS 1.35× |
| Moving cards + translucent overlay | 11.07 / 7.57 | 49.85 / 49.98 | FPS 1.46× |
| Individually translucent cards | 22.90 / 15.74 | 49.12 / 49.56 | FPS 1.45× |
| 40 complex cards scrolling | 10.29 / 7.40 | 49.88 / 49.98 | FPS 1.39× |
| Mixed controls | 42.15 / 36.55 | 27.27 / 49.83 | FPS 1.15× |

</div>

</details>

#### Memory and Flash

The fixed-decoration suites trade Flash for CPU. GSP retains page contexts and LVGL creates the current page on demand. ↓ means lower is better and ↑ means higher is better. The complete fixed-decoration app uses 2.76 MiB more Flash than LVGL on S3 and 4.34 MiB more on P4.

<div class="gsp-statistics">

| Complete application | Flash MiB ↓ | Static SRAM KiB ↓ | Minimum free SRAM KiB ↑ | Minimum free PSRAM MiB ↑ |
| --- | ---: | ---: | ---: | ---: |
| Fixed decoration · P4 | 5.44 / 1.10 | 131.93 / 128.71 | 222.50 / 207.78 | 23.08 / 27.44 |
| Fixed decoration · S3 | 3.69 / 0.93 | 113.13 / 112.99 | 133.00 / 105.02 | 10.07 / 12.87 |
| Images, lists and animation · P4 | 4.02 / 3.87 | 131.93 / 128.71 | 201.71 / 207.53 | 24.35 / 22.53 |
| Images, lists and animation · S3 | 3.86 / 3.70 | 113.13 / 112.99 | 103.87 / 104.76 | 9.78 / 7.96 |
| Single-GIF suite · P4 | 1.87 / 1.78 | 131.23 / 128.04 | 208.59 / 247.16 | 26.52 / 26.61 |
| Single-GIF suite · S3 | 1.72 / 1.62 | 113.25 / 113.13 | 109.37 / 143.23 | 11.94 / 12.04 |
| Single-page flat HMI · S3 | 2.24 / 1.48 | 113.13 / 112.99 | 138.36 / 106.54 | 11.54 / 10.54 |
| Transforms and controls · S3 | 2.32 / 1.48 | 101.88 / 101.73 | 109.62 / 130.16 | 9.75 / 12.23 |
| Drawing and composition · S3 | 1.11 / 0.97 | 101.88 / 101.73 | 131.98 / 82.28 | 12.46 / 12.58 |

</div>

#### Scope

The comparisons capture the cited configurations, including GSP build-time preprocessing and LVGL native objects, PNG and GIF decoders. The published scope excludes optional LVGL preconverted assets, image sequences and alternative decoders.

#### Test environment

<div class="gsp-statistics">

| Chip | CPU | PSRAM | Display |
| --- | ---: | ---: | ---: |
| ESP32-S3 | 240 MHz | 16 MiB | RGB · 800×480 · PCLK 18 MHz |
| ESP32-P4 | 360 MHz (single-GIF suite 400 MHz) | 32 MiB | MIPI-DSI · 1024×600 |

</div>

The main profile uses GSP 1.12.0 / GSPC 0.13.0, LVGL 9.6.0, ESP-IDF `b6293eeb209`, `esp_display_present` 1.2.2 and RGB565. Both use AUTO presentation. GSP uses its default SoC acceleration policy, and the main LVGL profile uses software rendering. The current comparison CSV reports P4 LVGL PPA with TRIPLE_FULL as a separate reference.

<details>
<summary>Measurement definitions</summary>

- **FPS:** successful frame submissions per second, rather than optical screen refreshes. Single-animation and mixed-page counting scopes are specified in their sections.
- **CPU:** the Difference column gives relative changes calculated from unrounded values, rather than percentage-point differences in CPU use.
- **Repeated measurements:** two independent boots after warm-up, aggregated per boot before taking the median. CSV ranges are observations, not confidence intervals; ±5% is an FPS classification rule, not statistical equivalence.
- **Resources:** complete application costs. Static SRAM comes from the ELF; minimum free memory is the median of the minimum free heap from each boot. PSRAM includes resident code and dynamic allocations and must not be added directly to ELF payloads. KiB / MiB mean 1,024 / 1,048,576 bytes.

</details>

</details>
