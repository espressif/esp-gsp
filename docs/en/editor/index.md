# ESP-GSP Studio guide

ESP-GSP Studio is a standalone visual editor for ESP-GSP projects. It provides
a canvas-based design surface, real-time WASM preview, property inspection,
structural editing and agent collaboration.

## Try online

Open the [online editor (beta)](https://gsp-editor-online.pages.dev/) in your
browser to edit scenes without installing the desktop application.

## Download

Choose a Studio release from the compatibility table.

| ESP-GSP project version | GSPC | Studio |
| --- | --- | --- |
| 1.13.0 | 0.14.0 | [0.17.0](#studio-0170) |
| 1.12.0–1.12.2 | 0.13.0 | [0.16.0](#studio-0160) |
| 1.11.0 | 0.12.0 | [0.14.0](#studio-0140) |
| 1.10.4 | 0.11.3 | [0.13.0](#studio-0130) |

### Studio 0.17.0

Includes GSPC 0.14.0 and the ESP-GSP 1.13.0 WASM simulator.
[Try an example](operations.md) or [connect an AI assistant](collaboration.md).
The installer includes offline editing and preview. Download the separate scripts
only if you need a standalone copy for collaboration.

Projects pinned to GSPC 0.13.0 open read-only in Studio 0.17.0. To keep editing
without migrating, use [Studio 0.16.0](#studio-0160). For firmware projects, follow
the [upgrade and rollback steps](../guide/display.md#upgrading-from-esp-gsp-112)
for ESP-GSP, Present and the toolchain. Update any project-owned `.gspc_version`
to 0.14.0. No new pin is required.

For a source delivery that uses a 0.13.0 `build-context.json`, upgrade and
rebuild the original project, then export again. Keep the generated context
intact. An older Studio version in editor metadata alone does not lock a project.

- [Windows x64 installer](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.17.0-win-x64.exe)
- [Linux x64 AppImage](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.17.0-linux-x86_64.AppImage)
- [Linux x64 DEB](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.17.0-linux-amd64.deb)
- [Collaboration scripts](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.17.0-scripts.zip)
- [SHA-256 checksums](https://dl.espressif.com/AE/gsp/gsp-editor/SHA256SUMS-0.17.0.txt)

### Studio 0.16.0

Studio 0.16.0 bundles the 1.12.0 WASM simulator and GSPC 0.13.0. Choose English,
简体中文 (Simplified Chinese), or **Use System Language** from **Language / 语言**
on the welcome screen, in the toolbar, or in the application menu.

- [Windows x64 installer](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.16.0-win-x64.exe)
- [Linux x64 AppImage](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.16.0-linux-x86_64.AppImage)
- [Linux x64 DEB](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.16.0-linux-amd64.deb)
- [Collaboration scripts](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.16.0-scripts.zip)
- [SHA-256 checksums](https://dl.espressif.com/AE/gsp/gsp-editor/SHA256SUMS-0.16.0.txt)

### Studio 0.15.0

Studio 0.15.0 uses its bundled 1.12.0 simulator to preview 1.12.0 and 1.12.1 projects.

- [Windows x64 installer](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.15.0-win-x64.exe)
- [Linux x64 AppImage](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.15.0-linux-x86_64.AppImage)
- [Linux x64 DEB](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.15.0-linux-amd64.deb)
- [Collaboration scripts](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.15.0-scripts.zip)
- [SHA-256 checksums](https://dl.espressif.com/AE/gsp/gsp-editor/SHA256SUMS-0.15.0.txt)

### Studio 0.14.0

- [Windows x64 installer](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.14.0-win-x64.exe)
- [Linux x64 AppImage](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.14.0-linux-x86_64.AppImage)
- [Linux x64 DEB](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.14.0-linux-amd64.deb)
- [Collaboration scripts](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.14.0-scripts.zip)
- [SHA-256 checksums](https://dl.espressif.com/AE/gsp/gsp-editor/SHA256SUMS-0.14.0.txt)

### Studio 0.13.0

- [Windows x64 installer](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.13.0-win-x64.exe)
- [Linux x64 AppImage](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.13.0-linux-x86_64.AppImage)
- [Linux x64 DEB](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.13.0-linux-amd64.deb)
- [Collaboration scripts](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.13.0-scripts.zip)
- [SHA-256 checksums](https://dl.espressif.com/AE/gsp/gsp-editor/SHA256SUMS-0.13.0.txt)

## Install

The examples use version 0.17.0. Substitute your downloaded filename for other releases.
Check the file against the matching SHA-256 list with `sha256sum` on Linux or
`Get-FileHash` in Windows PowerShell.

- Windows x64: run the downloaded `.exe` installer.
- Linux x64: make the downloaded AppImage executable and run it, for example
  `chmod +x "ESP-GSP Studio-0.17.0-linux-x86_64.AppImage"`.
  On Debian/Ubuntu, run `sudo apt install "./ESP-GSP Studio-0.17.0-linux-amd64.deb"`.

If the AppImage reports missing FUSE support, use the DEB on Debian or Ubuntu.
The Windows 0.16.0 and 0.17.0 candidate installers are unsigned. Check your installation
policy on managed devices.

Editing and preview use the bundled toolchain. To build device firmware, set up
ESP-IDF as described in [Getting Started](../getting-started.md).

## Open a project

On the Studio welcome screen, choose **Try an Example** (试用示例) to edit a small control panel. Press **F5** to simulate it and **F5** again to return to editing before choosing **Save as Project…** (另存为项目…).

To start from scratch, choose **New Project** (新建项目) and select an empty
folder or an ESP-IDF project root with no GSP scenes yet. Set the scene size
and font, then choose **Create** to create `scenes/main.json`. Drag a widget
onto the canvas and press **F5** to preview it.

For Chinese titles, open **Styles → Scene Settings → Default Font** and choose a
font that covers both the new text and the existing labels. The example’s DejaVu
Sans lacks Chinese glyphs. Use **Reference Font File** to try a font locally.
Check its license before sharing a copy with your project.

Use **Open Project** (打开工程) to open a GSP project directory.
Studio discovers source files and build information without changing scenes or
copying resources. Existing editor metadata is optional. Connecting to the
collaboration service can create local state files under `.gsp-editor/`.

Scene JSON remains directly compilable by GSPC. Resource paths are relative to
the original scene file. `.gsp-editor/` holds editor metadata and unsaved drafts.
Recover and save any drafts before removing it.

To try the motion controls, open `examples/usage/motion/` in the Studio version
that matches your ESP-GSP checkout. To run a compiled `.gspb` directly, use the
[standalone simulator](../configuration/simulator-preview.md).

## Feature overview

- **Canvas editing** — drag, resize and visually arrange widgets on a design
  surface. Selection, multi-select and alignment tools are available.
- **Property inspector** — edit widget properties in a structured panel.
  Property origins distinguish local values, styles and themes.
- **Real-time preview** — the bundled WASM simulator renders the current scene
  after each change. Use **Simulate / F5** for animation playback.
- **Scene management** — create, rename, delete and reorder scenes from tabs.
  Drag a tab or press Alt+Left/Right to reorder scenes and update numeric jumps.
  Without a build context, match the firmware's `SCENES` list to the files and
  numbers in **Scenes for Manual Export**. Omitting `SCENES` sorts files by name.
  With a build context, Studio can update a literal `SCENES` list. Rebuild and
  refresh the context. Edit computed lists in CMake.
- **Undo / redo** — each scene maintains its own undo history.
- **Auto-save** — visual edits are saved after 500 ms of inactivity; pointer
  gestures save when they finish.
- **External changes** — Studio watches scenes, shared components and project
  settings. Choose **Back Up Draft and Reload from Disk** to keep your edits
  in `.gsp-editor/drafts/` and load the external changes.
- **Draft recovery** — reopen the project and choose **Restore Draft**. Autosave
  resumes after recovery. Review conflicting settings and components before
  applying the draft. **Cancel** keeps both versions. If a shared file has moved,
  restore it to its original path first.
- **Component editing** — edit shared components in-place, copy to create
  independent variants, or detach with compiler verification.
- **Asset management** — import images, fonts and video with compiler
  validation. Replacement preserves existing layout dimensions.
- **Export** — continue in ESP-IDF, export a rebuildable standalone UI
  directory, or export precompiled resources for a firmware Bundle.

## Bundled toolchain

Each Studio release bundles a matching compiler, schema and WASM runtime for
preview and export.

**Project Settings** → **Bundled Toolchain** (随包工具链) shows the actual
versions, platform and verification status. Native project compatibility uses
the required compiler version and format/ABI contracts. Unsupported native
requirements disable content editing but leave source and recovery accessible.

The bundled toolchain uses configuration ABI 5; see the
[compatibility contract](../reference/compatibility.md).

## Build context

For projects with an existing ESP-IDF build, open **Project Settings** →
**Build and Preview** (编译与预览配置) and select a build directory and
Bundle. The editor discovers contexts through `gspc doctor <project> --build
<build-dir>`. This provides scene order, Profile, component directories,
compiler passes and capacity limits.

Without a build context, choose **Manual Preview** (手动预览配置) to set preview
and export options yourself. The toolbar shows the active mode.

## Next steps

- [Basic operations](operations.md) — common editing workflows.
- [AI collaboration](collaboration.md) — use CLI or MCP to hand off editing
  to an AI agent.
