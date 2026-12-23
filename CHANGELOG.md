# Changelog

## 1.13.0

GSPC 0.14.0 · Simulator 1.13.0 · Studio 0.17.0 · Configuration ABI 5

Rebuild the core, configuration bridge and callers with `esp_display_present` `^2.0.0` (joint release: 2.1.0). Do not mix ABI 4 binaries.

- Support ESP32-C61/ST77926, single-core ESP32-S31 and button/encoder navigation.
- Share decoded images, trim caches on swipe cancellation and prefer PSRAM for P4 scene metadata.
- Speed up charts and RGB565 blending. Fix scene fonts, caret placement and switch state.
- Unify 68 benchmark cases and report update cadence, CPU load and drag return latency (protocol 32).
- Improve simulator reloads, frame statistics and timer diagnostics.
- Check scenes and previews with the DeepSeek plugin and MCP server (both 0.2.0).

## 1.12.2

Use with GSPC 0.13.0 and standalone simulator 1.12.2. Compatible with Studio 0.16.0. Configuration ABI 4.

- Fix P4/S31 rendering with restricted memory, wide glyphs, and odd-stride RGB565 gradients.
- Use scalar rendering on single-core S31 source builds and diagnose incompatible prebuilt builds at configure time.
- Speed up RGB565 fades and ESP32-C3 constant-color blending.
- Fix documentation links in standalone Registry examples.

## 1.12.1

Use with GSPC 0.13.0, Studio 0.15.0 and simulator 1.12.1. Configuration ABI 4.

- Fix P4 DSI / S31 RGB external-assets PSRAM defaults and P4-EYE benchmark display power.
- Fix setup, Bundle deployment instructions and `--watch` startup. Harness 0.1.3 corrects installation guidance and Bundle context checks.
- Document the ESP32-P4 SDK requirement for PPA quarter-turn rotation.

## 1.12.0

Use with Studio 0.15.0, GSPC 0.13.0 and simulator 1.12.0. Configuration ABI remains 4.
Extended PNG color types and embedded EAF4 require GRB 1.10 support.

- Reduce redraw work and accelerate eligible ARGB8888 drawing on ESP32-P4. Refresh the S3/P4 benchmarks.
- Retain UI state through Light-sleep and display rebuilds. Use event-driven idle and retryable shutdown.
- Share streamed font catalogs. Play standalone EAF4 and bound EAF4 import memory. Protect displayed frames from EAF4 and JPEG decode errors.
- Opt into PNG, PNG8 or alpha trimming and check decoder requirements at build time.
- Compile localized scenes and wrap supported RTL text.
- Verify bundles, draft LVGL migrations and reload simulator scenes. DeepSeek Harness is optional.

## 1.11.0

Use with GSPC 0.12.0, simulator 1.11.0 and Studio 0.14.0. Configuration ABI remains 4.
Use esp_display_present 1.2.4 for partial redraw recovery after cancelled or rejected frames.

- Animate layered artwork with timelines, two-bone IK, raster warp grids and local alpha masks. Spring tracks restart from the current pose, and paused blends and springs resume in place.
- Align wrapped labels, ellipsize the last visible line, narrow text redraws and repaint repeated text updates in template widgets. Dynamic text can use PSRAM, and GFB 1.3 supports lossless glyph compression.
- Reduce RGB blending and PNG decode costs, and avoid repeated scene scans on partial redraws. Layered DIRECT redraws use in-place bands on ESP32-P4/S31 (RGB565 and RGB888) or optional RGB565 staging on ESP32-S3.
- Schedule media and timers by deadline, report exhausted timer capacity, refresh decoded image slots and preserve the active UI when an LCD pause times out.
- Let swipes skip utility scenes, validate goto requests and cancel pending swipes on explicit navigation or runtime disable.
- Resolve viewport targets by name or index and handle scene changes during cancellation. Apply actions in order, let input take over existing tweens, preserve additive motion and clamp animated values to their rendering limits.
- Bind list components once in native simulator previews and validate callbacks from recycled rows.
- Check project diagnostics and bundle budgets with `gspc verify`, preview interactions in the simulator and [reload UI bundles over native USB](examples/usage/device_live_reload/README.md).

## 1.10.4

Use with GSPC 0.11.3 and simulator 1.10.4. Configuration ABI 4 and resource formats are unchanged.

- Reduce RGB565 rendering, JPEG decoding and glyph lookup work. Draw eligible solid placeholders without decoding.
- Release inactive media, allow image swaps to be retried when cache space returns, and refresh idle displays when new images are ready.
- Keep ESP32-S31 render-task stacks out of RTC memory.
- Expose simulator frame counts to native application backends.

## 1.10.3

Use with GSPC 0.11.2 and simulator 1.10.3. Runtime ABI and resource formats are unchanged.

- Add LVGL migration guidance; fix example Wi-Fi state and display rotation.
- Add `gspc bundle-info` with optional release expectation checks.
- Publish FPS, CPU and resource statistics with offline hardware benchmark data tools.
- Reduce arc, text update and RGB565 drawing work; add static bake storage budgets.

## 1.10.2

- Update packaged Editor download links and collaboration setup for Studio 0.12.0.

Use with GSPC 0.11.1 and simulator 1.10.2. Runtime behavior and formats are unchanged.

## 1.10.1

Use with GSPC 0.11.1, simulator 1.10.1 and esp_display_present ^1.2.0.

- Improve authoring queries, font metrics and safe draft repair.
- Reduce font, raster, scroll snapshot and image encoding work; compare final animation encodings under `size`.
- Fix PPA/JPEG hardware boundary handling.

Resource formats and configuration ABI 4 are unchanged. Rebuild target archives for delivery.
Shared rotation fixes are delivered separately in esp_display_present.

## 1.10.0

Use with GSPC 0.11.0, simulator 1.10.0 and esp_display_present ^1.2.0.

- Add browser/Worker and Node.js compilation, with signed archives and npm packages.
- Compact uniform and row-uniform animations with `codec: "size"`.
- Accelerate constant rows, C3 RGB565 blends, S3 RGB888 fills and shimmer spans.
- Add an opt-in C3 horizontal-gradient cache, disabled by default.
- Track compiler pins and button artwork; reuse unchanged source compiler builds.
- Reduce S31 PSRAM-XIP fence contention and fix Benchmark grid and prebuilt support.

Configuration ABI 4 requires a clean rebuild of GSPC, the core, project-config
bridge and callers; ABI-3 libraries cannot be mixed. Pin `.gspc_version` to 0.11.0.
Execution reports use schema 3; schema 2 remains available for older reports.
Compiled resource formats are unchanged.

## 1.9.1

Use with GSPC 0.10.1, simulator 1.9.1 and esp_display_present ^1.2.0.

- Update the matching compiler release with typed component parameters, defaults and editor metadata.
- Preserve component parameter error locations and expose structured daemon request errors.
- Add compiler source semantics, verified component detach and transform checks, and asset inspection for editor integrations.
- Expose optional browser simulator geometry queries with current world/clipped bounds, runtime revision and frame identity for editor picking.
- Fix overlapping List/Wheel drag selection to follow authored paint order instead of list pool order.
- Add bilingual GUI Editor download, operation and agent collaboration guides; clarify Arc value-binding requirements for pointer interaction.

Runtime/simulator ABI and binary format versions are unchanged.

## 1.9.0

Use with GSPC 0.10.0, simulator 1.9.0 and esp_display_present ^1.2.0.

- Fix Drawer takeover, reversal, snapshot reuse and lifecycle handling.
- Add Session ownership results, opt-in paused snapshot trimming and safe decoder teardown.
- Add atomic Dropdown captions and readback while preserving selection and callbacks.
- Add grouped frame receipts, cancellation, failure recovery and named Backend queries.
- Replace flush/decode tick polling with event/lock waits; share image caches and prequery P4 alignment.
- Bound compiler encoding caches, align reports and export archive-bound stack evidence.
- Add opt-in RGB565 offline and JPEG decode dithering; preserve default pixels and codecs.
- Import MP4/AVI/MOV/WebM as compiled animations and accelerate C3 half-black fills.
- Add an optional two-framebuffer budget; keep the three-buffer default.
- Refine five showcases, externalize media, and add control geometry and design checks.

Existing setters and static resources remain compatible. Regenerate resources for
dynamic Dropdowns (GMD 1.4). Optional hardware confirmation can delay later frames.

## 1.8.0

Use with GSPC 0.9.0 and simulator 1.8.0.

- Improve large/CFF glyph rendering, font catalog lifetimes, high-index glyphs and render-task stack handling.
- Fix widget visibility and pan cancellation; preserve input order through static optimizations, transition endpoints, fixed paint and scrolling indicators.
- Extend SVG imports, referenced-part baking and transforms; add vector opacity and native/optional DEFLATE animation patches.
- Precompile RGB565 animation spans, palettes and frame reuse; reduce player memory and retain precise damage.
- Improve image encoding and sparse patches; reduce vector work and redundant redraws; accelerate C3 blends and fix unaligned RGB565 fills.
- Add build contexts, diagnostics and resource reports; share image payloads and source fingerprints during compilation.
- Improve simulator property writes, verified input and waits for new events; reject stale callback checks and identify resource snapshots.
- Reduce retained transition memory, coalesce fixed-paint repairs, fence asynchronous copies and preserve sessions when recovery or shutdown fails.

### Upgrading from 1.7.0

Require FreeType ^2.14.3. Regenerate bundles, headers and build contexts with
GSPC 0.9.0; rebuild libraries, PC Backends and applications with
ESP-GSP/simulator 1.8.0. GSB 2.22 vector opacity
and GRB 1.6–1.8 animation variants require this runtime pair. Public ABI
versions are unchanged. The runtime enforces the linked rasterizer's minimum stack
(32 KiB in standard builds), preserving larger settings. Size resident sessions
for their most demanding app. Compiled animation canvases and group workspaces
now respect `ANIM_MAX_FRAME_BYTES`; an oversized player is skipped with a warning.
For callback-backed Canvas content, request repaint through
`esp_gsp_canvas_invalidate()` or `esp_gsp_canvas_invalidate_dirty()`; repeating a
numeric/color setter may no longer schedule a redraw.
Accelerator copy timeouts disable the affected engine while retaining in-flight
buffers until completion; a permanent hardware stall requires reset.
For older versions, also follow the intervening upgrade notes.

Pause/session operations return `ESP_ERR_NOT_FINISHED` with a retained token
when recovery fails. Retry `esp_gsp_esp_lcd_resume_paused()` for a pause token,
or `esp_gsp_esp_lcd_resume(session, NULL, ...)` for an empty session. A failed
`esp_gsp_esp_lcd_session_destroy()` retains ownership for destruction retry;
release borrowed resources only after success.

## 1.7.0

Use with GSPC 0.8.0 and simulator 1.7.0.

- Add ESP32-H4, ESP32-C2 and classic ESP32 packages.
- Add opt-in application-specific runtime linking with dynamic capability declarations and bundle admission checks.
- Reduce rendering, binding, text and idle work; bound command batches and preserve shared accelerator settings.
- Preserve PNG alpha and JPEG colors; support JPEG on alpha targets and fix animation timing and callbacks.
- Isolate Canvas views and expose request-scoped image publication.
- Fix paint/hit order, TabView selection, dynamic geometry, template animation damage, scrolling and snapshots.
- Improve PC Backend loading, input, timers and error handling.

### Upgrading from 1.6.0

Require `esp_display_present ^1.1.2`. Regenerate affected scenes and headers with
GSPC 0.8.0, and rebuild precompiled libraries, PC Backends and applications with
runtime/simulator 1.7.0.
New paint order and dynamic hit geometry use GSB 2.20/2.21.
Existing resource replay and public ABI versions are unchanged.

## 1.6.0

Use with GSPC 0.7.0 and simulator 1.6.0.

- Add Grid and wrapped Row/Column layouts, reusable components and Button press styles with edge jitter tolerance.
- Add application hooks, observers and named, length-checked Canvas APIs.
- Reduce rendering work, retained memory and stack use; support optional feature linking.
- Improve JPEG scaling and image memory handling; fix PNG/QOI/RLE decoding and PIE isolation.
- Use the consuming firmware's tick rate and require `esp_display_present ^1.1.1` for the TE wakeup fix.
- Improve diagnostics, simulator sessions and native backends; fix animated navigation and build/package integration.
- Add trusted in-process simulator Backends using `.so`, `.dll` or `.dylib`
  libraries on Linux, Windows and macOS, with defensive ABI and exact GSP
  version validation before application code starts.
- Reduce Socket Backend latency by disabling Nagle on accepted TCP connections,
  while retaining the out-of-process transport for isolation and diagnostics.
- Build executable and shared-library variants from `gsp_add_backend()`, and use
  the shared library by default in the PC Backend runner.
- Stop dispatching application callbacks after an in-process Backend observes
  host shutdown, including timers that become due at the shutdown boundary.

### Upgrading from 1.5.1

Rebuild precompiled libraries, generated headers and applications together.

- Cancelled contacts emit `cancel` instead of `release/click`; use it to stop actions started by `press`.
- Canvas rejects shared resource views, including legacy push APIs. Stop and flush Canvas before switching to image setters.
- Image buffers on PSRAM targets no longer fall back to internal RAM. Reserve PSRAM for the decode working set or reduce image sizes.

Reconfigure and rebuild PC Backend build directories. Their generated manifest
changes from version 1 to version 2 and now contains `backend_library`; stale
manifests are rejected by the current build helper. Dynamic Backend libraries
must be rebuilt against ESP-GSP 1.6.0 because the simulator requires an exact
GSP version match.

`tools/sim_bridge/run.py` now loads the shared library by default; use this mode
for lower simulator call latency. Pass `--socket-backend` to retain the 1.5.1
out-of-process behavior, including process isolation. Only load trusted dynamic
Backend libraries because they run inside the simulator process.

## 1.5.1

- Reduce Bundle loading overhead by reusing validated startup views, using
  indexed bind lookup, and accelerating CRC checks on P4/S31.
- Keep CRC enabled by default and make explicit opt-out cover GSPB and all
  nested GSB/GRB/GFB checks while retaining structural validation.
- Protect PIE rendering from rounding modes set by other tasks and reduce
  solid-fill and rounded-border work.
- Repaint raw bind effect updates across both old and new image bounds, and
  accept non-negative signed values for unsigned component properties.
- Decode runtime PNGs into the placeholder's alpha layout; reject transparent
  pixels on opaque targets before writing the destination.

### Upgrading from 1.5.0

Use GSPC 0.6.1 with ESP-GSP and simulator 1.5.1. Public ABI and binary format
versions are unchanged. Regenerate headers to obtain the corrected Image setters.
Remove `cyclic` from List objects, including `cyclic: false`; Wheel and PageFlow
continue to support it.

Deployable `make_config()` now inherits the CRC policy passed to `open()`.
After opening with `verify_crc=false`, set `config.disable_bundle_crc=false`
if runtime creation should verify the package again.

## 1.5.0

- Improve gestures, page transitions and component motion events.
- Reduce rendering memory usage and speed up bundle validation and startup.
- Fix transparency, timer and diagnostic concurrency, image handling and chart redraws.
- Extend simulator automation and PC bridge controls.
- Expand HMI examples and media setup; add GSPC image policies and authoring improvements.

### Upgrading from 1.4.0

Use GSPC 0.6.0 with ESP-GSP and simulator 1.5.0. Rebuild bundles, generated headers
and application code with matching libraries. Existing bundles and public ABI versions
remain supported; new transparency features require the matching runtime.

- GSPC now rejects previously ignored invalid or unknown widget fields.
- Default `CONFIG_ESP_GSP_DRAG_START_PX` changes 24 → 12 and
  `CONFIG_ESP_GSP_SCENE_SWIPE_MIN_FLING_PX` changes 32 → 24; explicit settings are unchanged.
- Example media downloads at build time; prepare a cache for
  [offline builds](examples/README.md#example-asset-retrieval).

## 1.4.0

- Reduce Flash and RAM usage with optional font/JPEG support and scene-local resources.
- Improve Arc rendering and resource handling.
- Add clipping, state images, cyclic wheels, and dynamic chart series.
- Improve diagnostics, resource budgets, and build compatibility.
- Fix scrolling, text layout, generated APIs and image preparation.
- Improve resource diagnostics and UI development guidance.
- Add agent-oriented GSPC cards, versioned API sidecars and named simulator automation.
- Reduce component package size while retaining all supported targets and examples.

Update GSPC and ESP-GSP together. Applications using runtime TTF data must enable
[dynamic font support](docs/en/guide/media-and-data.md#raster-images-and-fonts).

## 1.3.1

- Fix a crash when clearing message lists during session changes.
- Fix text alignment, ellipsis and multiline layout in dynamic labels and template rows.
- Preserve list state when layout updates or binding submissions fail.

## 1.3.0

- Add SVG rendering, visual effects and animation controls.
- Add filesystem media and font loading.
- Improve rendering, message lists and resource management.
- Update platform compatibility, examples and packaging.

Use GSPC 0.4.0 and simulator 1.3.0. JPEG quality follows the Profile;
set `quality: 80` to retain the previous default. SVG support increases firmware size.

## 1.2.0

- Use the separately maintained `esp_display_present` ^1.0.2 dependency.
- Add runtime image rotation, automatic UI capacity sizing and longer dynamic text.
- Improve message updates, image scaling, low-memory behavior and diagnostics.
- Add native application backends and the portable `tools/sim_bridge` integration,
  with PC examples and dynamic List/Grid, image and Canvas support.
- Fix packaged Benchmark builds and startup page visibility.

Use GSPC 0.3.0 with this release.

## 1.1.0

- Complete bilingual API, Widget, configuration and compatibility documentation.
- Improve standalone-tool setup and detect incompatible compilers at configure time.
- Support the conventional `scenes/` directory and configurable prebuilt packages.
- Distribute GSPC and simulators separately from the firmware component.
- Add the installable ESP-GSP UI authoring Skill and clarify control events.

## 1.0.0

- Publish ESP-GSP and `esp_display_present` under the official `espressif`
  Component Registry namespace.
- Align examples and documentation with the 1.0.0 release.

## 0.2.10

- Use a separately installed, compatible GSPC through `GSPC_EXECUTABLE`.
- Allow packaged simulators to open existing `.gspb` files without GSPC.

## 0.2.7

- Fix prebuilt-package integration with Registry-installed `esp_display_present`.

## 0.2.6

- Fix touch support when linking prebuilt ESP-IDF packages.

## 0.2.5

- Add the public Simulator session SDK and SDL, headless, Web and ESP-IDF adapters.
- Improve packaged simulator integration and preserve legacy CMake target support.

Breaking changes in the display-present and LCD-host APIs:

- `esp_display_presenter_begin_frame()` renamed to
  `esp_display_presenter_begin_next_frame()`; the frame timeline is now
  presenter-owned and render areas are returned up front.
- `esp_display_presenter_acquire_region()`/`esp_display_presenter_submit_region()`
  renamed to `esp_display_presenter_acquire_buffer()`/
  `esp_display_presenter_submit_buffer()`; submission takes an explicit
  logical area and stride.
- Presenter buffer configuration unified under `drawbuf`
  (`drawbuf_bytes` replaces the per-partition sizing).
- Removed `esp_display_presenter_get_completed_transfer()`/
  `esp_display_presenter_get_completed_present()`; completion tickets are
  now private to the presenter, use `esp_display_presenter_quiesce()`.
- `esp_gsp_esp_lcd_pause()` now yields an opaque pause token consumed by
  `esp_gsp_esp_lcd_resume_paused()`, which resumes the exact paused UI and
  forces its first frame to redraw in full.

## 0.2.4

- Fix loading empty scenes and scenes without optional components.

## 0.2.3

- Fix a watchdog timeout when switching applications during PPA rendering.

## 0.2.2

- Add Dropdown `open_direction`: `down` (default) or `up`.

## 0.2.1

- Size image caches and UI capacities from scene requirements.
- Apply effective configuration consistently and reject incompatible bundles.
- Improve configuration handling for prebuilt packages.

## 0.2.0

- Apply application `menuconfig` settings to prebuilt libraries and diagnose
  insufficient UI capacities.
- Add native and WebAssembly simulators to the component package, with improved
  image and dynamic-font support.

Regenerate 0.1.x bundles and generated configuration files with GSPC 0.2.0.

## 0.1.3

- Improve CMake integration for Registry-installed components.

## 0.1.2

- Fix managed-component integration and dynamic CJK font support in prebuilt packages.

## 0.1.1

- Add generated List helpers and improve low-memory media and transitions.
- Fix the Dropdown indicator and improve integration documentation.
- Add the ESP-GSP UI authoring Skill.

## 0.1.0

- Introduce JSON scenes, generated C APIs, RGB565/RGB888 rendering and ESP-LCD support.
- Add controls, layouts, lists, navigation, gestures, text, media and Canvas.
- Provide a host simulator and device examples.
