# Benchmark coverage and acceptance

Protocols 31 and 32 share 68 cases: 23 paced pages, 35 stress pages and 10 transition
or gesture workloads. Every case repeats during its dwell window. A full run
warms one lap, measures the next, displays results outside the measurement,
and continues. `P_*` names below are stable case IDs, not performance scores.

## Application operations

The [shared manifest](main/bench_cases.inc) maps 23 paced cases
to all 16 LVGL 9.6 Benchmark and 7 Embedded Wizard V16 GraphicsAccelerator
operation categories. `rect_blend` runs here even when disabled by the EW
ESP32 profile. Some workloads cover both lists. This is **category coverage**,
not identical object counts, assets, renderer paths or framework scores.

- The opening sequence exercises two tilted orbits with eight moving, scaling
  sprites, 24 spectrum bands, ARGB motion, two live series (48 points at 240 px wide, otherwise 60) plus a
  charge dial, 24 scrolling cards and two cached translucent surfaces.
- `LIVE` recomposes two offscreen surfaces (160×120 on wide displays, 40×30 elsewhere) before moving them;
  `CACHED` reuses the warmed frames. Each applies opacity once per surface.
  `OPACITY` instead blends individual elements. `OVERLAY` adds a color wash.
- `CLEAR` cycles a full-screen solid below the static header/footer. `PAN`
  translates a tiled background. Single, nine-rectangle and half-opacity
  fills are separate. The eight-image cases use opaque, per-pixel alpha,
  fixed-angle alpha and masked sources. `MASK` uses an authored alpha mask;
  `RGB_OPA` and `ARGB_OPA` move the same images as `RGB` and `ARGB` with
  eight fixed per-image opacities (48 through 244). They measure image
  blending, not an animated opacity setter. RGB888 is not an RGB565 comparison.
- A departures board, clipped reader, six activity arcs and moving device
  cards exercise text and layout. `ENERGY` is a GSP dashboard, not a
  reproduction of LVGL Widgets. All business data is deterministic simulation.

The generated lab scene is excluded from swipe targeting. No generated
media is checked in. Build with applications off when comparing against a
pressure-only image; bundle identity and memory residency are different.

## Controls and exercised behavior

`test_scene_coverage.py` compares every resolution against GSPC's widget
inventory (34 types). This proves authored presence; the driver and
acceptance columns describe the additional runtime coverage.

| Authored types | Cases | Repeated behavior / acceptance |
| --- | --- | --- |
| `rect`, `container`, `shape` | `SINGLE`, `TILES`, `CARDS`, `P_SHAPES`, `P_GRAD`, `P_LOAD1/8/32/64` | Value/color/theme changes, rounded borders and vector shapes; load tiers have identical prefix geometry and alpha, positive rendered frames required |
| `layer` | `BLEND`, `CACHED`, `OVERLAY`, `P_STORM` and page ownership | Translucent fills, nested layers, scrim, moving mixed content; repaint requests and actual region output recorded |
| `label` | `LABELS`, `READER`, `SCROLL` | Text replacement, wrapping, glyph reuse and color blending; full-screen text clips at its viewport |
| `image` | `RGB`, `ARGB`, `P_QOI`, `P_SCALE`, `P_ROTATE`, `PAN` | Opaque/alpha images, dynamic QOI publication, scaling and arbitrary/cardinal rotation; command failures rejected, rotation requires two commands per update |
| SVG `image` | Eight `P_VECTOR_*` cases below | Shared device/simulator drivers; positive updates, exact command counts and zero errors required; eye case also requires observed open/closed states |
| `arc`, `needle`, `clock` | `DIALS`, `P_CLOCK` | Six arc value ramps, clock and independent needle updates; API error counters and rendered frames |
| `spinner`, `progress`, `slider` | `P_MOTION`, `SCROLL`, `P_WIDGETS`, `P_DRAWER` | Continuous animation/value ramps and real slider input in the drawer |
| `button`, `toggle`, `checkbox`, `radio` | `P_WIDGETS`, `P_DRAWER` | Synthetic press/release, boolean value changes and drawer actions; this is not exhaustive hit-target or accessibility qualification |
| `list`, `wheel` | `P_WIDGETS`, `P_WHEEL` | Bound rows, repeated absolute scrolling, three momentum rollers, snapping/fade; lists are emptied on exit and restored on re-entry |
| `grid` | `P_GRID` | 24-cell industrial gallery, cell binding and repeated synthetic drags; positive binds/drags and zero errors required |
| `message_list` | `P_MESSAGES` | Bidirectional scrolling once per completed frame; reset to 32 messages, prepend four at 750 ms and append one at 2250 ms; action counters and API errors checked |
| `page_flow`, `stackview` | `P_FLOW`, `P_STACK` | PageFlow must complete at least three moves across all three pages with settled page/offset reads; animated stack push/pop records API failures |
| `drawer` | `P_DRAWER` | Repeated edge drag, open-state check, slider/toggle/button interaction, close-state check; positive equal open/close counts and zero errors required |
| `dropdown` | `P_DROPDOWN`, `P_COMPOSITES` | Dedicated menu open/select/read-back loop; verified selections must be positive with zero errors |
| `tabview`, `table`, `keyboard`, `msgbox` | `P_COMPOSITES` | Three tabs, 20 seconds each on C61, 15 on C3 and 12 elsewhere: data table, bounded typing/deletion, repeated modal show/hide; keyboard final text must match the expected string and exceed 63 bytes |
| `chart` | `P_WIDGETS`, `ENERGY` | Static geometry in the widget case; two live series appended at 20 Hz in the dashboard |

## Rendering and runtime mechanisms

| Mechanism | Workload and evidence |
| --- | --- |
| Native damage vs forced full repaint | Separate build modes; compare per-case requests, region plans and output pixels within the same mode |
| Template instances vs authored objects | `P_MOVE` creates/destroys and moves instances; `P_STATIC_MOVE` moves retained objects |
| Canvas callback and dirty publication | `P_STREAM` draws into borrowed destination rows and invalidates the old/new moving band; logs publication count and dirty-area ratio. The small no-PSRAM profile uses a smaller surface |
| GIF / animation patches | Four infinite-loop radar players in `P_ANIM`; two distant changing 8×8 regions in `P_ANIM_SPARSE`. Native mode exposes partial-update behavior |
| Lossless / lossy image paths | Compiled assets plus dynamic QOI; decoder and scaling backend counters identify actual routes. A PNG source filename does not prove runtime PNG decoding |
| Cache-free dynamic images | `P_QOI` exercises same-size QOI publication. `P_SCALE` scales four compiled RAW images because encoded region decoding cannot scale. Cache-enabled profiles additionally scale a dynamically published 80×60 QOI. The fingerprint distinguishes these paths |
| JPEG acceleration / fallback | Board-dependent eligibility and logged hardware/software/fallback counters; neither chip name nor visual appearance proves hardware execution |
| Programmatic scene transitions | Four slide directions, cross-fade and fade-through-black; completion, frame count and selected path are recorded |
| Synthetic gestures | Commit, cancel, flick and slide-fade. Protocol 32 observes the return animation for cancellation; a scene switch, missing visual frame or missing end callback is invalid |
| Saturation | `P_STORM` attempts nine updates per callback; only the 35 stress pages request repaint in full mode. Accepted updates are not rendered frames |
| Capacity scaling | Fixed-alpha, fixed-size rectangle tiers 1/8/32/64; geometry and count are validated. Includes shared scene overhead, not a pure blend kernel |
| Result isolation | Physical touch is disabled by default. Real touch in diagnostic mode invalidates the log. Result cards and their display time are outside scored windows |
| All-core CPU utilization | Since protocol 30, raw per-core idle deltas are retained with at most one tick of endpoint excess clipped. CPU and FPS share disjoint 64-bit ESP_TIMER windows; the aggregate sums raw counters and adjustments |

The 23 paced rows must reconcile the driver schedule, frame counter, CPU
window and successful commit receipts. Each other row requires positive
`work` units and zero errors, independently of the background pressure timer.
Units identify activity within that case, not a common unit of throughput.
For example, the check counts dynamic publication for QOI, decoded patches
for GIF, actual draw callbacks for Canvas and completed operations for
transitions. The `1/8/32/64` ladder measures increasing overlap; cached
and live layers differ in whether they regenerate pixels during sampling.
Protocol 32 counts unchanged integer positions only for workloads driven
entirely by translation. It does not scan framebuffer contents or count
skipped timer slots as successful updates. The raw FPS and commit-gap
statistics include deliberate intervals without redraw.

## Vector feature matrix

| Supported feature | Device/simulator benchmark | Additional correctness evidence |
| --- | --- | --- |
| Dynamic width/height, color and A8 silhouettes | `P_VECTOR_SIZE` | Host bounds and full/tiled pixel parity |
| Arbitrary/cardinal rotation | `P_VECTOR_ROTATE` | Host geometry/reference comparisons |
| Monochrome tint and reusable coverage | `P_VECTOR_TINT` | Host cache identity/budget checks |
| Matching-path morph, named group selection | `P_VECTOR_MORPH` | 101 progress values, endpoints, invalid topology rejection |
| Integer translation | `P_VECTOR_MOVE` | Public position setters and unchanged source dimensions |
| Contain, cover, stretch, nonuniform fit, Q16.16 scale | `P_VECTOR_FIT` | Host scale/rotation/region tests; cover clips to the image box |
| Solid fills, alpha overlap, even-odd holes, curves, expanded strokes, local use/transforms | `P_VECTOR_STYLE` | Same-direction ring contours distinguish even-odd from nonzero; visible/hidden silhouettes; safe import normalization of metadata, unused gradients, single-paint opacity and redundant viewport clipping |
| Selected paths/groups, canvas-preserving placement, independent motion, combined morph/position animation | `P_VECTOR_EYES` | No hardcoded part bounds; measured open/closed readback and pupil/lid pixel checks |
| RGB565/RGB888, cache enabled/disabled | All vector cases across board profiles | Host cached/tiled equality, allocation reuse and cache-budget limits |
| Static SVG in templates, malformed input and coordinate limits | Dedicated Host/compiler tests, not a separate device score | Template rendering, truncated payloads, missing/duplicate IDs and bounds rejection |

The eye case uses solid occluders on a uniform background, not dynamic SVG
clipping. Gradients, SVG masks/clip paths, arbitrary topology changes and
template morphing are unsupported and must not be presented as passing cases.
The visible suite covers the supported visual operations; lower-level safety
and template contracts remain explicit Host/compiler gates.


Validate each intended target and display configuration independently,
including its resolution, pixel format, rotation and transfer interface.
Simulator geometry, serial stability and physical panel correctness are
different gates. Photographs or direct observation are needed to accept colors,
orientation, tearing and perceived motion. Device-port mappings belong to the
local test environment, not the benchmark's supported configuration contract.

## Interpreting measurements

- The suite is broad feature/performance coverage, not proof of every API,
  control state, format/backend combination or application integration.
- Warm-up populates caches. Cached JPEG composition is not a
  repeated cold JPEG-decode benchmark; read actual decoder counters before
  attributing a page's score to a codec or accelerator.
- `LIVE` and `CACHED` check Canvas frame publication. Use dedicated tests
  for buffer ownership edge cases, filesystem/network image sources,
  dynamic font loading and deployable metadata updates.
- CPU utilization is the normalized whole-system scheduled non-idle estimate
  described in [README.md](README.md#metrics), with task-switch and boundary
  snapshot overhead. FreeRTOS attributes interrupt runtime to the interrupted
  task; this does not isolate ISR time. Power and optical refresh are not measured.
  Frame throughput and renderer busy time are separate metrics.
- Transition p50/p95 use the latest at most 16 completions; they are not
  whole-run frame-time percentiles. Heap sampling is not an exact peak trace.
- Compare runs with the same content, resolution, panel, buffering,
  accelerator policy, instrumentation and software revisions.

## Mixed effects regression

`P_EFFECTS` (`effects mixed`) runs at every resolution: charging
orb, pulse with retained foreground/background opacity, flip card, carousel,
static baked glass, a cached SVG and alternating runtime QOI images. The
measured trailer requires nonzero updates, five accepted command submissions
per update, zero submission errors and successful asynchronous image
publication with no failures. The 32x32 QOI inputs also match the placeholder
on no-cache targets; global media checks still validate the complete cycle. Use `GSP_BENCH_SOAK_CASE=P_EFFECTS` for focused
stress. The host opacity oracle verifies static versus runtime pixels and
incremental damage in RGB565/RGB888; serial counters do not replace visual
acceptance of effects, clipping or panel output.
