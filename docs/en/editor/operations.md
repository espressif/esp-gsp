# Basic Operations

## Your first preview

1. Choose **Try an Example** on the welcome screen. The built-in panel runs offline without a board or ESP-IDF.
2. Select a widget and change its text or color in the right panel. Press **F5** to simulate, try the controls, then press **F5** to return to editing.
3. Choose **Save as Project…** to keep an editable copy. Use **Open Project** to reopen that directory.

For an existing scene, [open its project](index.md). Save the project before setting up
[AI Collaboration](collaboration.md). For browser previews and command-line screenshots,
see [Simulator Preview and Testing](../configuration/simulator-preview.md).

### Preview Hello World for ESP32-C61

Open `examples/usage/hello_world` in the ESP-GSP repository. If the scene references `../fonts/DejaVuSans.ttf` and that file is missing, copy `examples/common/fonts/DejaVuSans.ttf` into the example's `fonts/` directory.

For a Registry example, run `idf.py set-target esp32c61` in the extracted `hello_world` directory before the first build. This prepares `fonts/DejaVuSans.ttf`. For a UI-only preview without ESP-IDF, you can instead open the scene and use **Styles → Scene Settings → Default Font → ↗ Reference Font File** to select a shared `DejaVuSans.ttf`. This changes the scene's font path without copying the file.

1. Choose **Open Project** and select the `hello_world` directory. Each resolution defines the same `hello` scene, so compile one variant at a time.
2. In **Project Settings → Build and Preview**, select the C61 Bundle if you have built the firmware. Otherwise choose **Manual Preview** and select one file under **Scenes for Manual Export**. Use `scenes/hello_320x480.json` at 0° or 180° and `scenes/hello_480x320.json` at 90° or 270°.
3. Open that scene and press **F5** to check the layout. The timer in `main/hello_ui.c` updates the progress bar every 250 ms. Run the example's PC app or firmware to see it advance. The PC app reads the panel and rotation from the local `sdkconfig` and defaults to 800×480 without a panel selection.

Use **Export → Export Rebuildable Standalone UI…** to share the scene sources. For a precompiled package, select the C61 target in ESP-IDF if needed, add `DEPLOYABLE` to `gsp_add_bundle` in the example's `main/CMakeLists.txt`, run `idf.py build`, then choose **Refresh Project** and select that Bundle.

## Creating a scene

1. Click the **+** button in the scene tab bar.
2. Enter a file name. New scenes default to the `scenes/` directory.
3. Set the scene dimensions and background in the right-side **Styles → Scene
   Settings** (样式 → 场景设置) panel.

Scenes are ordinary JSON files. The editor writes them directly; no
intermediate project format is involved.

## Adding widgets

- From the widget palette, drag a widget onto the canvas.
- Or right-click the canvas / object tree and choose **Add** from the context
  menu.
- Drag an image from the asset panel onto the canvas to create an image widget.

Dropped widgets enter the topmost container at the drop position, or the scene
root if there is none; hold **Alt** to place them at the root. Use the property
inspector to fine-tune position (`x`, `y`), size (`w`, `h`) and type-specific fields.

## Selecting and transforming

- **Click** to select a single widget.
- **Ctrl+Click** or drag a marquee to multi-select.
- Drag selection handles to resize.
- Drag the widget body to reposition.
- Use the **object tree** on the left to navigate the hierarchy, reorder
  siblings or change parent relationships.

## Editing properties

The right-side panel shows every editable field for the selected widget.
Fields are grouped by category.

- **Name** — set a stable `name` for elements the application must address at
  runtime. The compiler generates typed C helpers from this name.
- **Callback** — set `callback` for actions that must reach the application.
- **Style / theme** — style edits create local overrides. Clearing a style
  override restores the inherited value.

All property changes are immediately reflected in the WASM preview.

## Managing assets

- **Reference an existing file** — click the **↗** icon next to an asset field
  to reference a file already on disk, including files outside the project.
- **Import a copy** — click **+** to copy a file into the project's `assets/`
  directory. Imports are validated by the compiler before being exposed.
- **Replace** — replacing an image preserves the existing layout dimensions.
  Use the explicit fit-to-source action to update dimensions from the new file.

Supported asset types include raster images (JPEG, PNG), SVG, bitmap
animations, fonts (TTF/OTF) and video files (MP4, AVI, MOV, WebM — requires
FFmpeg for compilation).

## Scene settings

Open the right-side **Styles → Scene Settings** panel:

- **Dimensions** (`w`, `h`) and **background** (`screen_bg`).
- **Swipe policy** and **default font / font size**.
- **Advanced settings** (collapsed by default): extra character corpus, UTF-8
  corpus file, font byte budget and top-level actions.

Project defaults apply only when creating new scenes; explicit control font
settings take priority over scene defaults.

### Open a settings page with a button

1. Put Home and Settings in the same bundle. On the Home button, choose
   **Properties → Events**, set **Click → Go to Scene**, then select Settings
   under **Scene** in **Jump Target**. The layer group targets the current scene.
2. On Settings, open **Styles → Scene Settings**. Set **Include in Swipe
   Navigation** to **Skip** to keep Settings out of the swipe order. Set
   **Allow Swiping Away** to **Disallow** to block swipes from Settings.
3. Add a Back button with Home as its destination. In the simulator, check
   both buttons and swipe in both directions. If a target is marked invalid,
   check the [bundle order](../guide/navigation.md) and select it again.

## Undo and redo

Each scene has its own undo stack. Use **Ctrl+Z** / **Ctrl+Shift+Z** (or
**Cmd** on macOS) for undo and redo. Clean scene changes enter undo history.
External changes that conflict with local edits pause auto-save and present
both versions.

## Preview and simulation

- The canvas provides a live WASM preview after each edit.
- Press **F5** or choose **Project → Start/Stop Simulation** to run the interactive preview.
- For headless or CI preview, use the standalone simulator as described in
  [Simulator preview](../configuration/simulator-preview.md).

## Exporting

For standalone UI delivery without a firmware build context, choose **Manual Preview**
in **Project Settings → Build and Preview** and select scenes under
**Scenes for Manual Export**. Only checked scenes enter the manual
Bundle and the standalone UI directory. Scene IDs start at `#0`. Unchecking
and rechecking a scene moves it to the end. Check numeric jump targets after
changing the order. Firmware builds use the CMake `SCENES` order.

If you see `GSPC-RS-SCENE-VIEWPORT`, compare the scene dimensions. Switching
scenes keeps the display size fixed, so larger scenes can be clipped. For
different panel sizes, export a separate Bundle for each size.

Open the **Export** (导出) panel for three delivery paths:

1. **ESP-IDF integration** — continue with an existing ESP-IDF application.
   The generated interaction API and C headers are produced by the owning
   CMake build.
2. **Standalone UI directory** — a rebuildable directory with scene inputs,
   the matching compiler, licenses and a `rebuild.cjs` script. Run it with
   Node.js 22+ on the recorded OS/architecture.
3. **Precompiled package** — select a firmware Bundle build context with
   `DEPLOYABLE` enabled. **Manual Preview** cannot supply this context.
   If needed, add `DEPLOYABLE` to the firmware's `gsp_add_bundle(...)` call and run `idf.py build`.
   Choose **Project Settings → Refresh Project** and select the rebuilt Bundle.
   The manifest records toolchain, runtime contracts, Profile,
   capacities and scene order.

Compile results remain visible and include a file manager entry. The most
recent export result is saved per project.

## Keyboard shortcuts

| Action | Shortcut |
|---|---|
| Undo | Ctrl+Z |
| Redo | Ctrl+Shift+Z |
| Save | Ctrl+S |
| Compile | Ctrl+B |
| Start or stop simulation | F5 |
| Return to editing during simulation | Esc |
| Delete selected | Delete |

## Tips

- **Auto-save** triggers 500 ms after the last edit. Pointer gestures (drag,
  resize) save when they finish.
- **File watching** reconciles external changes after 250 ms, with a 5-second
  polling fallback and focus reconciliation.
- Before removing `.gsp-editor/`, resolve any pending collaboration batches.
  Recover and save drafts, then back up any recovery records and snapshots you
  need outside that directory. The directory also holds editor settings.
  Scene sources are stored in the project.
