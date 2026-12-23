# Simulator Preview and Testing

Use the simulator before flashing to answer three practical questions: does the
scene compile, does the first frame look right, and does the input flow work?
Use the browser preview while authoring, headless runs in CI, and the API or
Backend when application state must be involved. A board is still required to
check panel timing, colors, touch mapping and performance.

For the complete command-line, API, and backend reference see the
[Simulator reference](../reference/simulator.md).

## Obtaining the simulator

In [Studio](../editor/index.md), press **F5** to run the built-in simulator.
In **Manual Preview**, simulation starts at scene `#0` even when another tab
is active. Check the order in **Project Settings → Build and Preview → Scenes for Manual Export**.

For a standalone browser preview or automation, set up the
[tool commands](../reference/compatibility.md#tool-commands) for your project.
Run `gsp_sim_host --capabilities` in the same terminal and check that
`runtime_version` matches the ESP-GSP component. For offline use, see
[Obtaining the simulator](../reference/simulator.md#obtaining-the-simulator).

For an offline Registry build, extract the matching `gspc` and `sim` binaries (`gspc.exe` and `sim.exe` on Windows) into one directory.
Set `GSP_TOOLS_DIR` to that directory for CMake and `sim_bridge/run.py`. The preview script also accepts a simulator named `gsp_sim_host`.
In the [ESP-IDF extension for VS Code](https://docs.espressif.com/projects/vscode-esp-idf-extension/en/latest/settings.html),
add `GSP_TOOLS_DIR` with an absolute path to the workspace setting `idf.customExtraVars`, then reconfigure.
Set the variable separately in any external terminal.

Avoid square brackets in project and build paths. If you see `ambiguous path`, move
the project to a path without brackets and configure a fresh build directory.
Use Ninja for native preview builds when available.

## Interactive browser preview

### One-command preview with live reload (recommended)

Use `scenes/main.json` from [Getting Started](../getting-started.md#3-add-a-scene).
Run this from an application with ESP-GSP installed in `managed_components`.
For an unpacked component, use the full path to its `tools/sim_bridge/run.py`.
If you only have the two tools, skip to [manual packing](#manual-pack-and-launch).

```sh
python managed_components/espressif__esp-gsp/tools/sim_bridge/run.py \
  --scenes scenes/main.json --watch
```

Whenever `scenes/main.json` or its referenced images, fonts or components change, the preview rebuilds and reloads on the same browser URL. If an edit fails validation, the diagnostic prints to the terminal while the previous preview stays open. Pass `--i18n i18n.json --locale ar` to live-preview localized and RTL layouts (edits to translation files also trigger `--watch` reloads), or replace `--watch` with `--headless --dump final.png` for one screenshot.

The runner reuses compiled simulator code only within this session. Each reload starts a fresh UI. The terminal reports time until the simulator is ready. For reloads, timing starts when the change is detected and excludes browser repaint.

### Manual pack and launch

Pack the [Getting Started scene](../getting-started.md#3-add-a-scene) to create `app.gspb` and its `app_gsp.api.json` for named automation.

```sh
gspc pack scenes/main.json --deployable --api-header app_gsp.h -o app.gspb
gsp_sim_host --bundle app.gspb --api-json app_gsp.api.json --frames 0
```

Open the URL printed in the terminal. Check the resolution and pixel format below the display.

1. The preview shrinks to fit the window. Select **1:1** to inspect individual pixels, then **Fit** to restore automatic scaling.
2. Click or drag on the display. Use **Reset** to start over. For bundles with multiple scenes, use **‹** and **›** to switch scenes.
3. Open **Logs → Events** to check the callback name, scene and argument. Without a matching API entry, the log shows the action ID. C/WASI output appears in a separate tab. Open **Help** to see why a control is unavailable.
4. For AI assistance, choose **Copy details** and include the steps and expected result. The JSON excludes file paths, logs and scene assets.

Closing the tab leaves the simulator running. Press Ctrl+C in the terminal or send `quit` through the control API to stop it.

## Headless testing and screenshots

For CI or automated checks, run without a browser and capture the final
frame:

```sh
gsp_sim_host --bundle app.gspb --headless \
    --frames 3 --dump final.png --dump-format png
```

Tap the example’s power switch. Compare `result.png` with `final.png` to check that it switched on.

```sh
gsp_sim_host --bundle app.gspb --headless \
    --tap 160 180 --wait 15 \
    --dump result.png --dump-format png
```

Scripted `--tap`, `--drag`, and `--wait` actions execute in order. For
complex sequences, prefer the API channel.

## Multiple simulator instances

When running multiple simulators on one machine, assign explicit, distinct
ports instead of relying on automatic allocation. In particular, set
`--visual-listen`, TCP `--api-listen`, and `--backend-listen` ports as needed,
and keep each endpoint associated with its bundle and project.

If a captured simulator image differs greatly from the expected scene, verify
the endpoint and bundle before diagnosing the UI. Another simulator, including
one started by a different project, may still be running and serving the image.

## Reuse C UI business logic

The installed ESP-GSP component includes `tools/sim_bridge`, a native C compatibility
library and CMake integration for building UI `.c` files as a sim_host
Backend shared library and an optional Socket executable. Business sources
keep using `esp_gsp.h` and generated component helpers. Python builds and
supervises the session.

Install Python 3.10+, CMake 3.20+ (3.21+ for Visual Studio or Xcode generators), a native C11 compiler and `esp-gsp-tools`.
After `idf.py reconfigure` installs ESP-GSP, copy the example once from the
application root so CMake can prepare fonts outside `managed_components`.
For later previews, run only the last command.

```sh
python -m pip install -U esp-gsp-tools
python -c "import shutil; shutil.copytree('managed_components/espressif__esp-gsp/examples/usage/hello_world', 'hello_world')"
python managed_components/espressif__esp-gsp/tools/sim_bridge/run.py --project hello_world/pc
```

On Windows, use a compiler developer terminal and `C:/path/to/tool.exe`
paths. The native build does not require an active ESP-IDF environment or
the compiler/simulator implementation sources.
The runner uses `--ready-file` in both modes. It loads the Backend shared
library on hosts that support dynamic Backend ABI 1 and shared-library loading.
When the host reports `dynamic_backend_loader_supported: false`, the runner
starts the Socket Backend automatically.

For your own C UI sources, create a `pc/` project using the
[bridge CMake example](../../../tools/sim_bridge/README.md#add-your-own-application),
then use `--project pc`. The runner selects GSPC through `python -m gsp.execute`
using the application's `.gspc_version`, falling back to the component's
marker. It selects `sim` using the component's `idf_component.yml` version.
The first use downloads/verifies/caches those precompiled tools.
`--gspc` / `GSPC_EXECUTABLE` and `--host` / `GSP_SIM_EXECUTABLE` override binary
paths; `--sim-version` / `GSP_SIM_VERSION` overrides only the managed simulator
version. `--component-dir` / `ESP_GSP_COMPONENT_DIR` selects a different installed
component. Default build output is under the working directory's `build/`,
not `managed_components`. For an unpacked component, adjust only the component
path; no source repository is required.

CMake packs scenes with `--deployable`, generates matching `bundle_gsp.h`
headers, and builds both Backend forms. The runner loads the shared library,
opens the browser, and stops the session on exit. The library's embedded
ESP-GSP version and Backend ABI must exactly match sim_host. Pass
`--socket-backend` to run the executable in a separate process over loopback
TCP. Add `--headless --duration 3` for a bounded run, or use `build.py` with
the same build arguments to build without launching. Host readiness does not
mean business initialization is complete.

The examples demonstrate the split:

- `hello_world/main/hello_ui.c`: shared device/PC timer-driven UI logic.
- `hello_world/main/app_main.c`: device-only display, touch and GSP startup.
- `hello_world/pc/platform_pc.c`: PC lifecycle adapter.
- `benchmark/pc`: directly compiles the already-separated
  `main/bench_workload.c`, demonstrating reads and animations, not full
  hardware benchmark measurements.
- `sim_bridge_media/pc`: portable List/Grid binders, QOI images and Canvas
  offscreen drawing; select this project with the same runner command.

The supplied shared-library and Socket executable entry points keep events and
timers running after `gsp_bridge_app_init()` returns; business code does not need
to call `gsp_sim_bridge_poll()` itself. Initialization and callbacks must return
promptly. If you replace the entry point with your own `open/poll/close` loop,
you must keep polling on the Backend thread even while no input arrives.
`open()` does not start a background dispatcher. Blocking command reads can
leave a click pending until the next input, even while the host keeps rendering.
Use nonblocking input or an input worker that hands commands to the Backend
thread. See the [custom entry-point example](../../../tools/sim_bridge/README.md#custom-entry-point-keep-the-event-loop-running).

Isolate drivers, RTOS tasks and hardware services behind an application
HAL/PC mock. Version 1 requires one Backend calling thread; callbacks can
make synchronous supported GSP calls, while workers hand data over through
application queues. The bridge maps common state access, scalar properties,
animations, events, timers and selected navigation APIs. Hosts advertising
`capabilities.bridge_media_version: 1` also support native dynamic List/Grid
binders, COPY PNG/JPEG/QOI images and Canvas push/draw APIs. Binders can make
synchronous row updates. Canvas callbacks instead draw a full local offscreen
surface; small dirty regions use packed wire patches when supported, while
large changes use full frames. Timing and tile partitioning differ from the device,
and GSP mutations inside draw callbacks are rejected. Re-register draw
callbacks on scene entry. `capabilities.bridge_image_version: 1` additionally
supports image BORROW/TAKE helpers, completion/release callbacks and cache
keys. The wire still copies; native sources remain retained until GSP input
release or local shutdown. `canvas_try_push*` admits into an eight-frame local
queue without socket I/O; full queues return TIMEOUT without taking ownership.
Keep accepted buffers immutable until their release callback. Poll or a later
synchronous RPC uploads them. Use upload and completion results to track host processing.
With `capabilities.bridge_fence_version: 1`, `esp_gsp_flush` waits for a host
render attempt, not animations, image decoding or browser presentation. First
poll to finish pending local Canvas work; otherwise flush returns INVALID_STATE.
Timeout does not cancel the fence; later poll/RPC handles its reply.
Unimplemented declarations from the shared headers fail at link time.

See the component's [bridge README](../../../tools/sim_bridge/README.md) for the CMake interface,
lifecycle and limitations, and the [Simulator reference](../reference/simulator.md)
for the protocol.

## API-driven automation

Enable the JSON-RPC control channel for programmatic access:

```sh
gsp_sim_host --bundle app.gspb --frames 0 --api-enable \
    --api-json app_gsp.api.json
```

Use a JSON-RPC client with `Content-Length` framing. Wait for each reply before the next step.

1. `capabilities` — confirm display size, scene count and `named_api`.
2. `list_objects` / `inspect_object` — discover the target in the current scene.
3. `tap_object` / `set_property` — drive named input or state.
4. `wait_component` — wait for PageFlow/Drawer to settle at the expected value;
   check `capabilities.wait_component_version` first. `wait` only counts frames.
5. `screenshot` — capture the result.
6. `quit` — shut down.

The channel supports stdio (default), loopback TCP, and Unix sockets. Set
`--input-mode api-exclusive` when the automation must be the sole input
source and the browser preview is open simultaneously.
The sidecar must come from the same compile as the bundle. Without one, use
coordinate input and numeric bindings.

## Full-stack simulation with a backend

To test application logic alongside the UI, connect an application backend:

```sh
gsp_sim_host --bundle app.gspb --frames 0 \
    --backend-listen tcp://127.0.0.1:8684 \
    --backend-required --api-enable --api-json app_gsp.api.json
```

This starts the simulator and pauses frames until a backend connects. Run the
[Python backend](../reference/simulator.md#backend-python-example) in another terminal.
For C applications, follow [Reuse C UI business logic](#reuse-c-ui-business-logic) to start both together.

The backend receives `callback` notifications when the user interacts with
the UI and drives the display through `set_text`, `set_value`, `drawer_open`,
`page_flow_set_page`, `list_snap`, `goto_scene`, and other state methods. While
the backend endpoint is enabled, application state writes and scene navigation
are backend-exclusive: browser controls and API calls cannot bypass the
business backend.
The API channel may still perform input, named inspection, waits and screenshots;
state writes and `goto_scene` must be sent by the backend.

To reuse device-side C application logic, keep LCD, touch, GPIO, Wi-Fi, NVS,
and FreeRTOS initialization in a platform layer. Keep timers,
`esp_gsp_on_event()`, and `esp_gsp_*` UI calls in the application layer. A
native `sim_bridge` compatibility library is included in the component and
builds with a native C compiler and the automatically selected precompiled tools.
The native library maps asynchronous `list_bind` notifications and
token-checked `row_publish` to local C binders, and uses COPY binary uploads
for PNG/JPEG/QOI images and full Canvas frames. The host render task never
waits for a Backend callback. For Canvas direct-draw, the PC adaptation runs
the callback offscreen in the native event loop and uploads the result.
Successful upload means acceptance, not completed decoding or rendering;
Canvas push invokes the supplied release callback before returning on success, unlike
device-side deferred release. See the bridge README and simulator reference
for ownership, unsupported APIs and token lifetime rules.

This mode is suitable for verifying data binding, event handling, and
multi-scene flow without target hardware.

## Choosing the right mode

| Goal | Recommended approach |
|---|---|
| Visual authoring and layout iteration | Interactive browser preview |
| Quick render check in CI | Headless with `--dump` |
| Regression test for interactions | Headless with `--tap` / `--drag` scripting |
| Complex automation or AI agent testing | API channel (`--api-enable`) |
| End-to-end application logic | Backend + API channel |

## Run on the board

Use the simulator to check layout, text and interaction before flashing. Check panel
wiring, orientation, byte order, touch mapping and performance on the target board;
see [Display integration](../guide/display.md).
