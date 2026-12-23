---
name: esp-gsp-ui
description: Create and change ESP-GSP scenes and their ESP-IDF C integration, including migration from existing LVGL projects. Use for UI requirements or reference images, widget/layout selection, dynamic data and events, GSPC diagnostics, and simulator or display troubleshooting.
---

# ESP-GSP UI

Produce scene JSON and application integration compatible with the component
and GSPC actually selected by the application. Reuse the project's existing
Bundle registration, names, target, assets and build conventions.

## Select the task path

- **Migrate an LVGL scene:** read [LVGL migration](references/lvgl-migration.md)
  to discover relevant source behavior and produce native GSP integration.
  The user need not know the LVGL version. Follow the requested scope and
  distinguish preserved behavior from requested improvements.
- **Create or modify a screen:** inspect the affected scenes and callers, query
  the relevant widget cards/examples, edit JSON and validate through the selected
  compile or owning build. Inspect changed visuals and interactions in preview.
- **Reconstruct a reference design:** read [design reconstruction](references/design-reconstruction.md)
  for assets/fonts, native controls, independent visual references and settled-state checks.
- **Connect live data, events, collections or Canvas:** read
  [application integration](references/application-integration.md), then the
  selected component's relevant public API guide and generated headers.
- **Resolve tools, target settings or an unfamiliar project:** read
  [project context](references/project-context.md). Discover facts from files;
  ask only for product choices the project and conversation do not establish.
- **Preview or test behavior:** read
  [preview and automation](references/preview.md). Use a standalone simulator
  for declarative scene behavior, and the native `sim_bridge` for portable
  application C callbacks, timers and state. Use the board for panel, timing,
  peripherals and device performance.
- **Preview scene edits on a board already running a USB live reload receiver:**
  follow `examples/usage/device_live_reload/README.md` in the selected ESP-GSP
  component to pack and push just the Bundle. Reset restores the example's
  embedded UI. For persistent delivery, deploy the project's boot-time Bundle
  and verify the UI after restart.

Read only references needed by the current task. Keep validation proportional
to the change and honor the user's requested scope.

## Establish the selected contract

For a Studio export, open the directory containing `delivery.json`. With
GSP MCP or DeepSeek Harness, start with `gsp_project_context`. Use the tool
name advertised by the client, including any server prefix. Confirm that
`project.path` is the intended app before testing scenes, especially after
switching workspaces. Check
`build-context.json` for source inputs. For a precompiled delivery with
`firmware-context.json`, follow `next_call` to preview without a compiler.

For ESP-IDF, identify the application root, active component, GSPC executable, Bundle and
affected scenes. Use `gspc doctor <project> --build <build-dir>` for an existing
build and reuse its observed Bundle context for checks and previews. Resolve
missing tools, contexts or target facts through the
[project context reference](references/project-context.md); refresh the report
when the selected tool, project or build metadata changes.

For several known controls, use
`gspc cards --brief --guide --resolve-aliases <widget> <widget>...`
when available to get compact authoring rules, object fragments, field types/enums,
dynamic/layout fields, and `doc_paths` in one call.
Use `gspc cards <widget>` for detailed definitions of selected fields,
or `gspc cards --list` to discover summaries when advertised. Each card links
to a complete scene via `example_path` and to the widget page via `doc_paths`.
That page covers fields listed by name in `more_fields`. Export full
Schema/docs/inventory only when the task needs them. Read the selected component's language-matched
`docs/en/` or `docs/zh-cn/`; source pages live in `docs/src/content/docs/`.

## Author the smallest complete change

For requirements or a reference image, determine screen states, hierarchy,
dynamic values, actions, assets and acceptance criteria. A reference image is
visual guidance unless identified as a product asset. Reconstruct text and
controls as native objects. Preserve existing scene and callback names when
modifying a screen. Use `parent_name` by default for new parent relationships
so they survive insertion or reordering. Each referenced name must identify
exactly one object in the scene. Array order still controls paint and hit testing.

Use the selected version's layout, styles, themes and reusable components
where they fit the design. Keep layout, static content and declarative actions
in scene JSON; product state and blocking work belong to the application;
panel timing, rotation and touch mapping belong to the BSP. Use declarative
navigation for ordinary scene changes, application callbacks for history, and
`stack_pop` for a StackView.

Preserve explicit `SCENES`, Bundle `SYMBOL` and pixel format. For a new ordinary
registration, use `scenes/*.json` and `gsp_add_bundle(${COMPONENT_LIB})`.
Names are for application-controlled objects; callbacks are for behavior that
crosses into product code. Inspect dynamic declarations before choosing a
setter. Compiler-derived collection/slot demand should remain compiler-owned.

## Validate and integrate

Validate meaningful JSON changes with the owning build or a target-configured
compile/preview, using that run's diagnostics and artifacts for integration and
preview. Reuse a successful check while inputs, scene set and resolved options
remain unchanged. Verify application C changes through their owning build.

For a single-step check without writing artifacts (diagnostics, layout check,
resource budget and optional C API signatures):

```sh
# With an existing ESP-IDF build context:
gspc verify --context <selected-bundle.context.json> --layout-check --include-api

# Without a build context, with ESP32-S3 and PSRAM as an example:
gspc verify scenes/main.json --platform-soc esp32s3 --psram --layout-check --include-api
```

Use `gspc diagnose --context <selected-bundle.context.json>` or
`gspc diagnose scenes/main.json --format json` for structured diagnostics.
Pass the project's target and options when working without a context.
Use source locations and reported `suggestions` to repair errors. Daemon
`diagnostics/pull` returns schema diagnostics by default. Select
`level: "compile"` with the build context for target and resource checks.

Use `gspc image-audit` for image costs and missing assets,
`gspc bundle-diff old.gspb new.gspb` for live-reload or OTA compatibility,
`gspc eaf-convert` for native compiled animations, and `gspc eaf4-export`
for standalone playback files. Use `gspc i18n` for translation audits and
C headers, and `gspc migrate-scan <lvgl-dir>` for LVGL migration and draft scenes.

When a requested C setter is unclear, use
`gspc authoring SCENE --object NAME --runtime-property KEY` when available
(supports bindings and bounded dynamic geometry `x`/`y`/`w`/`h`/`opacity`).
Read `existing_binding` before changing a bound object. A setter under
`suggestion` becomes available only after applying its fields and rebuilding.

Use `gspc api --context <bundle.context.json> --name NAME` to inspect a named
object or callback's C signatures. Without a build context, pass scene files
in bundle order. For an unwrapped, start-aligned row or column, set
`"dynamic_reflow": true` and name the container and its direct children. Call
the generated `_reflow` helper after size and visibility changes have been
applied by the render task. In the callback queuing those changes, use
`_reflow_layout(gsp, visible, sizes, scroll_offset, &content_size)` with
application values in direct-child declaration order. A NULL array uses
committed or fixed values.
For dynamic text, choose `font_charset` (`@ascii`, `@digits`, or the actual
characters) or a UTF-8 `font_charset_file`. Set it on the widget for a local
vocabulary or on the scene for a shared default.

Generate the Bundle and headers for the application build. Inspect
`<symbol>_gsp.h`, per-scene headers and matching `*.api.json`; use generated
typed setters, event helpers and collection/template APIs. Fix source inputs
and use the sidecar's declared property keys, which can differ from JSON field names,
then regenerate outputs. Build application changes through the owning ESP-IDF
project. For ownership, lifecycle or special data APIs, load the
[application integration reference](references/application-integration.md).

When existing layout is ambiguous, use optional compiler `inspect` in the same
preview to identify source and layout owners before editing coordinates. Follow
the [project context reference](references/project-context.md); keep the user's design.

For daemon previews, verify `result.success`, `stale: false`, `inputIdentity`,
`artifactIdentity` and the matching Bundle/API sidecar before accepting the
returned Bundle. `compile/previewProject` invalidates changed compiler settings
and referenced assets/components and recompiles dirty screens.

## Verify and deliver

Browser and API input share a simulator session by default. Use
`api-exclusive` for repeatable automation and `browser-exclusive` when the
browser needs sole control. Keep the project/Bundle identity with each session.
Full setup and commands are in
[preview and automation](references/preview.md).

For changed application behavior, use actual input through the owning project's
test path. Reuse the shared C Backend when it covers that behavior:

- Derive acceptance paths from the requested behavior and affected states,
  covering input boundaries, confirm/cancel, return/reenter and empty/error states.
- Use optional scenario `checks`/`check` labels to track assertion coverage and
  keep failed or unverified items visible rather than counting them as passed.
- For a bar and label that must match, submit `VALUE` and `TEXT` from one sample
  with `esp_gsp_update_submit`. Check the receipt for partial failure. Verify
  both in one screenshot, including after pause, drag-out and resume if supported.
- When advertised, use `get_property` and `wait_property` for scalar runtime state,
  `wait_keyboard_text` for keyboard buffers, and callback events plus
  screenshots for behavioral and visual verification.
- Review `GSPC-TEXT-CLIPPED` diagnostics (box dimensions, line height and omitted
  lines) and adjust unintended text clipping while preserving intentional
  clipping or ellipsis.
- Because compiled bounds describe initial layout, verify overlapping controls,
  modal layers and dynamically moved geometry by probing target coordinates
  with exact `callbacks` expectations and checking the resulting application
  state and screenshots.

Summarize changed sources, build/preview entry points and completed checks in
the user's language. For visual work, inspect a captured screenshot against the
user's acceptance criteria and include it. Report verification layers
and remaining gaps using the [preview verification scope](references/preview.md).
Keep generated files in the normal build tree and implementation documentation
focused on public behavior, actual dependencies and established constraints.
