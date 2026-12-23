# ESP-GSP for DeepSeek Harness

Check ESP-GSP scenes, preview a GSP Studio source export, or verify a named interaction before flashing an ESP-IDF application.

在 DeepSeek Harness 中检查 ESP-GSP 场景、预览 Studio 源码交付、验证点击回调和资源包大小。

## Install or upgrade · 安装与升级

This plugin has its own release cycle. Updating ESP-GSP leaves existing Harness profiles unchanged.
Use Harness 0.2.2-rc.5 or 0.3.x starting with 0.3.0-rc.1.
Follow the [Harness](https://github.com/deepseek-ai/deepseek-harness) Node.js requirement.
The tested 0.3.0 RCs require Node.js 24.22.3 or later in the 24.x line, or 26.13.1 or later.
The CLI uses [pnpm](https://pnpm.io/installation) even for offline archives. For a new setup, run
`npm install -g @deepseek-ai/dsh@0.3.0-rc.4 pnpm@11`. Check all three commands in the terminal that starts Harness.

支持 Harness 0.2.2-rc.5 或从 0.3.0-rc.1 起的 0.3.x。Node.js 版本以 Harness 要求为准。
已测试的 0.3.0 候选版要求 Node.js 24.x（至少 24.22.3）或 26.13.1 及以上版本。
命令行安装离线包也需要 pnpm。首次安装可用上面的命令安装 Harness 和 pnpm 11。
请在启动 Harness 的终端检查以下三条命令。若找不到命令，补装缺少的工具后重新打开终端。

```sh
node --version
pnpm --version
dsh --version
```

Run `dsh --profile web` in your project. Configure your model in **Settings → Models** before chatting.
Keep credentials out of the project. In Harness Web 0.3.0-rc.4, use **Plugins → Add plugin** with the absolute path to the new
`.tgz` to install or upgrade offline. Select **Install → Enable now**.
After publication, first-time users can enter `gsp-deepseek-harness@0.2.0` instead.
To upgrade an npm installation, open **Installed → gsp-deepseek-harness → Versions**
and choose **Update to 0.2.0 → Update**.

**Discover** only searches indexes you add. Enable **Plugins → Experimental plugins → Custom plugin indexes**.
In **Discover**, use **Add index source** for the first trusted URL or **Manage index sources…**
in the index menu for additional URLs. Search for `ESP-GSP`. If it is missing, use **Add plugin**.
If **Install** still appears after installation, refresh and check **Installed** before retrying.

在工程目录运行 `dsh --profile web`，对话前在 **Settings → Models** 中配置模型。请勿将密钥写进工程。
插件独立升级。在 Harness Web 0.3.0-rc.4 的 **Plugins → Add plugin** 中输入新 `.tgz` 包的绝对路径，
选择 **Install → Enable now** 即可离线安装或升级。
npm 发布后，首次安装也可输入 `gsp-deepseek-harness@0.2.0`。
已有 npm 安装时，进入 **Installed → gsp-deepseek-harness → Versions**，选择 **Update to 0.2.0 → Update**。

**Discover** 只搜索自行添加的索引。在 **Plugins → Experimental plugins** 启用 **Custom plugin indexes**。
首次用 **Discover → Add index source** 添加可信索引地址。已有索引时，从索引菜单进入 **Manage index sources…**。
搜索 `ESP-GSP`，若未收录可直接用 **Add plugin**。安装后若仍显示 **Install**，先刷新并在 **Installed** 核对版本和启用状态。

For offline installation, copy the supplied archive to the target machine. After publication,
you can also create it on a connected machine with `npm pack gsp-deepseek-harness@0.2.0`.
离线安装请复制随版本提供的插件包。发布后，也可在联网电脑上执行
`npm pack gsp-deepseek-harness@0.2.0`，将生成的文件复制到目标电脑。

For the CLI, replace `web` with your profile. Desktop manages its own profile.
命令行请将 `web` 换成实际使用的配置名。以下两种安装方式任选其一。

```sh
# From the archive directory · 在离线包所在目录执行
dsh plugin --profile web add --offline "$PWD/gsp-deepseek-harness-0.2.0.tgz"

# After npm publication · 发布后安装或更新
dsh plugin --profile web add gsp-deepseek-harness@0.2.0
```

Windows PowerShell with the archive in the current folder · 在压缩包所在目录打开 PowerShell

```powershell
dsh plugin --profile web add --offline (Resolve-Path .\gsp-deepseek-harness-0.2.0.tgz).Path
```

Restart the selected profile, run `gsp_project_context` and check `project.path`.
重启对应配置，在工程目录调用 `gsp_project_context`，核对 `project.path`。

Keep the offline archive in place. If an upgrade reports `ENOENT` for the old `.tgz`, restore it
at the original path and retry. If it is lost, remove the plugin from the same profile with
`dsh plugin --profile web remove gsp-deepseek-harness`, then install the new archive.

To roll back, remove plugin 0.2.0 from that profile first. Restore Harness 0.2.2-rc.5
before reinstalling plugin 0.1.3 in the same profile. That plugin requires this exact Harness version.

请保留原路径下的离线包。升级时若 `ENOENT` 指向旧 `.tgz`，将旧包放回原处后重试。
若旧包已丢失，在同一配置执行 `dsh plugin --profile web remove gsp-deepseek-harness`，再安装新版。

如需回退，先在当前配置中移除插件 0.2.0，再将 Harness 恢复到 0.2.2-rc.5，最后在同一配置中装回插件 0.1.3。旧插件只支持这个 Harness 版本。

### Try a guided check · 按需引导

In Harness Web, type `/gsp`, select `gsp-check` and describe what to verify. For example,
`/gsp-check Preview the first frame and report its size`. The shortcut loads a short guide
for this request. If the menu is unavailable, ask for `gsp_project_context {}` directly.

在 Harness Web 输入 `/gsp`，选择 `gsp-check` 并描述要验证的内容，例如
`/gsp-check 预览首帧并告诉我图片尺寸`。选用时才加载简短指南。若没有菜单，可直接让模型调用
`gsp_project_context {}`。

If you installed the plugin in the headless profile, run the command below.
A project skill with the same name takes precedence.
若插件安装在 headless 配置中，可运行以下命令。工程中的同名技能优先。

```sh
dsh --profile headless '/gsp-check Preview the first frame'
```

## Connect to an open scene · 连接打开的场景

The four plugin tools inspect files on disk. For the open scene, keep Studio 0.17.0 running.
In **AI Collaboration → Client format**, choose **DeepSeek Harness Web** for the experimental
**Connectors → Local command** form, or **DeepSeek Harness · headless** for a local `--patch` file.
In Harness 0.3.0-rc.4, call `get_editor_state` and verify the project root before editing.

插件的四个工具检查磁盘文件。若需查看已打开的场景，请保持 Studio 0.17.0 运行。
在 **AI 协作 → 客户端格式** 选择 **DeepSeek Harness Web**，按字段填写实验功能
**Connectors → Local command**，或选择 **DeepSeek Harness · headless** 复制本机 `--patch` 配置。
在 Harness 0.3.0-rc.4 中先调用 `get_editor_state` 核对工程根目录，再开始修改。

## Preview a Studio export · 预览 Studio 交付包

For source exports, open the directory containing `delivery.json` and `build-context.json`.
For offline use, set `GSPC_EXECUTABLE` and
`GSP_SIM_EXECUTABLE` **before starting Harness**. For Studio 0.17.0 with ESP-GSP 1.13.0,
use GSPC 0.14.0 and simulator 1.13.0 (`sim` or `sim.exe` in the downloaded archive). A trusted export's `toolchain/gspc` works on its original
platform and architecture. The plugin never runs the export's rebuild script.

使用源码交付包时，打开含 `delivery.json` 和 `build-context.json` 的导出根目录。离线使用请在启动 Harness 前设置 `GSPC_EXECUTABLE` 和 `GSP_SIM_EXECUTABLE`。
Studio 0.17.0 搭配 ESP-GSP 1.13.0 时，两者分别指向 GSPC 0.14.0 和模拟器 1.13.0（下载包中的 `sim` 或 `sim.exe`）。
在相同系统和架构上，可以显式指定可信交付包内的 `toolchain/gspc`。向助手发送以下请求即可体验完整流程。

For example, with both tools extracted to `C:\GSP` · 两个工具解压到 `C:\GSP` 时可在同一 PowerShell 中设置

```powershell
$env:GSPC_EXECUTABLE = 'C:\GSP\gspc.exe'
$env:GSP_SIM_EXECUTABLE = 'C:\GSP\sim.exe'
```

> Start with `gsp_project_context {}`. Wait for its result. Check this Studio export with `gsp_verify {"budget_flash_bytes":65536}`. If it passes, call `gsp_verify_interaction {"mode":"preview"}` and show the first frame. Otherwise report the file, field and suggested fix.
>
> 先单独调用 `gsp_project_context {}`。等它返回后，用 `gsp_verify {"budget_flash_bytes":65536}` 检查当前 Studio 导出工程。通过后用 `gsp_verify_interaction {"mode":"preview"}` 展示首帧。若检查失败，请指出文件、字段和修复建议。

| Tool | Arguments | Result · 结果 |
| --- | --- | --- |
| `gsp_project_context` | `{}` | Compiler, scene order and context · 编译器、场景顺序和配置 |
| `gsp_verify` | `{"budget_flash_bytes":65536}` | Fresh Bundle size and diagnostics · 当前源码的资源包大小和诊断 |
| `gsp_verify_interaction` | `{"mode":"preview"}` | PNG at `visual.screenshot_path` · 首帧预览，控件可不命名 |

Studio source previews compile in a temporary directory, preserve `output/` and save the PNG under
`.gsp-visual-*/` in the project. If the firmware omits deployment metadata, a plain preview adds it
to the temporary copy and returns `preview_only: true`. Use `gsp_verify` for the original Bundle size.
For a tap or a size limit on the preview itself, add `DEPLOYABLE` to the firmware's `gsp_add_bundle`
call, rebuild, refresh the Studio build context and export again.
For a precompiled export, open the directory containing `delivery.json` and `firmware-context.json`. Follow `next_call` from `gsp_project_context` to preview and check the delivered Bundle hash without GSPC.
For a manual Studio project, pass `scene` to `gsp_verify`. With one scene, follow `gsp_project_context`'s `next_call`. If the project has no compiler pin, set `GSPC_EXECUTABLE` to the matching compiler and restart the tool server.
To preview a local build, compile a deployable Bundle in Studio after each edit. Check `success` in
`.gsp-editor/last-compile.json`. Pass its `bundlePath` as `artifact` and the adjacent `*_gsp.api.json` as `api`
to `gsp_verify_interaction` in preview mode. This checks the compiled files. Export the source for full Bundle checks.
For `studio_compile_failed`, fix the errors in `diagnostics` and retry. Use `next_call` for a missing or incomplete report.
A software preview cannot verify device frame rate or physical touch.

源码预览在临时目录重新编译，保留原始 `output/`，截图保存在工程下的 `.gsp-visual-*/`。
固件缺少可部署元数据时，普通预览只在临时副本中补齐并返回 `preview_only: true`。用 `gsp_verify` 核对原配置的包大小。
若要验证点击或直接限制预览包大小，请在固件的 `gsp_add_bundle` 中加入 `DEPLOYABLE`，重新构建，在 Studio 刷新上下文后重新导出。
使用预编译包时，打开含 `delivery.json` 和 `firmware-context.json` 的导出根目录，按 `gsp_project_context` 返回的 `next_call` 预览并核对资源包哈希，无需安装编译器。
手动创建的 Studio 工程可用 `gsp_verify` 的 `scene` 参数检查单个场景。只有一个场景时，按 `gsp_project_context` 返回的 `next_call` 检查即可。工程未指定编译器版本时，请用 `GSPC_EXECUTABLE` 指定匹配的编译器，然后重启 Harness。
要预览本机编译结果，每次修改后在 Studio 重新编译可部署的 Bundle。确认 `.gsp-editor/last-compile.json` 中的 `success` 为 `true`，
调用 `gsp_verify_interaction` 时选择 `preview` 模式，将 `bundlePath` 和同目录对应的 `*_gsp.api.json` 分别传给 `artifact` 和 `api`。
此操作只检查编译产物。要核对完整配置，请导出源码。
预览返回 `studio_compile_failed` 时，先按 `diagnostics` 修复错误并重试。缺少诊断或需要完整报告时，再按 `next_call` 复查。
软件预览无法验证实板帧率和实体触摸。

## ESP-IDF and standalone projects · ESP-IDF 与独立场景

For a standalone scene directory, put the compiler version (for example, `0.14.0`) in `.gspc_version` next to `scenes/`. If you set `GSPC_EXECUTABLE`, its version must match that file. Wait for `gsp_project_context` before checking a scene. For a single file, follow `next_call`. In API mode, `gsp_query` can use that file automatically. With multiple files, set `scene`.
独立场景目录需要在 `scenes/` 同级放置 `.gspc_version`，文件内容为工程使用的编译器版本，例如 `0.14.0`。设置 `GSPC_EXECUTABLE` 时，指定的编译器须与该版本一致。先等 `gsp_project_context` 返回场景路径，再发起检查。只有一个文件时可直接按 `next_call` 调用。`gsp_query` 的 API 模式会自动选中唯一场景，多个文件时用 `scene` 指定。

| Tool | What it does |
| --- | --- |
| `gsp_project_context` | Finds the project, compiler, configured target and registered Bundles. If there are several applications, pick one with `project`. |
| `gsp_query` | Looks up widgets, authoring guides and properties, or finds the C API for an object or callback. A registered scene can use its Bundle's shared components and configuration. |
| `gsp_verify` | Checks a scene or the recorded Bundle configuration and optional byte budget. Use `scope: "firmware"` to run the ESP-IDF build. |
| `gsp_verify_interaction` | Loads a deployable Bundle and its paired API in WASM. Use preview mode for a PNG or the default tap mode to check a named callback. |

指定 `project` 可在多工程目录中选择应用。外置构建目录用 `build_dir` 指定。默认点击模式需提供 `object` 和 `callback`，显式指定 `artifact` 和 `api` 时只验证这对已有文件。

Use `build_dir` for a custom `idf.py -B` directory, and `bundle` when a scene belongs to several Bundles. The plugin reuses the project's GSPC selection, including `GSP_TOOLS_DIR`, a `GSPC_EXECUTABLE` override or its version pin. Start Harness from an activated ESP-IDF environment for firmware builds.

Fast checks mark the recorded Bundle snapshot as `untracked` in `configuration.freshness`. Known configuration changes return `stale_bundle_context` with the affected file. Build the Bundle after changing its CMake registration or target settings. Reconfiguring CMake alone does not refresh the snapshot. Changes to an existing scene can reuse its configuration.

If a firmware build reports that ccache cannot write its temporary files in the Harness sandbox, start Harness with `IDF_CCACHE_ENABLE=0` and retry.

## Author and verify an interaction

For field lookup, call `gsp_query` with `{"query":"button,slider"}`. The default returns brief cards.
Use up to eight widget names. For syntax examples and effect templates, add `"mode":"guide"`.
Providing `recipe_budget_bytes` also selects guide mode when `mode` is omitted.

给 `gsp_query` 传入 `{"query":"button、slider"}` 可一次查询多个控件的字段。需要示例或特效模板时，
加上 `"mode":"guide"`。指定 `recipe_budget_bytes` 时可省略 `mode`。

For nested scenes, try `{"mode":"guide","query":"container button"}`. Use `parent_name` to reference a parent with a unique name in the scene. Keep control and callback names stable.

For a self-contained 240×240 template, call `gsp_query` with `{"mode":"guide","query":"flip_card"}`. Other choices include `carousel`, `glass`, `charging_orb` and `effect` (shimmer). When the project compiler provides `result.widgets[].recipe`, save its `scene` as `scene.json` in a new directory and write each filename and SVG string from `assets` beside it. Run `gsp_verify` with scene scope. Older compilers may return only a fragment.

Add `"recipe_budget_bytes":65536` in guide mode to compare each unmodified 240×240 template with a 64 KiB limit. Check `reference_fits.rgb565` or `reference_fits.rgb888` on the card. Missing or null values mean unknown. These standalone Host bundle sizes exclude firmware and RAM. Recheck the final target Bundle with `gsp_verify` and `budget_flash_bytes`. For a static readout, set `charging_orb.charging` to false to avoid redrawing a large animated halo.

For a standalone project with a compiler pin and one `*.json` file directly in `scenes/`, call `gsp_verify_interaction` directly with
`{"mode":"preview"}` or a named tap. Each call builds a private copy. Include `budget_flash_bytes` to check its size.
For an explicit build, run the following command and pass `artifact` and `api` from that build.

独立工程固定编译器版本且 `scenes/` 第一层只有一个 `*.json` 文件时，可直接用 `{"mode":"preview"}` 调用 `gsp_verify_interaction`。
工具会临时编译当前场景。把 `budget_flash_bytes` 放在同一次调用中即可同时检查大小。
也可自行打包，传入同次生成的 `artifact` 和 `api`。

```sh
gspc pack --deployable scenes/home.json -o preview.gspb \
  --gen-dir generated --api-header generated/bundle_gsp.h
```

For ESP-IDF builds, `report.firmware_budget` describes the application image and partition table in the build directory. A device flashed with a different table can have a different capacity.

After building the application, call `gsp_verify_interaction` with the authored names.

```json
{
  "object": "apply_button",
  "callback": "apply"
}
```

The tool uses the deployable Bundle and API sidecar registered by the build. Use `build_dir` for an external build and `bundle` to choose a context when several Bundles are registered. Rebuild after editing the scene. For standalone outputs in the workspace, pass both `artifact` and `api` from the same build. First-frame previews support unnamed widgets. A tap requires a named target and callback.

For registered Ninja builds, the plugin checks the selected build target before and after WASM verification without running any build steps. Rebuild if it reports changed or missing inputs, such as a referenced image. `artifact_freshness.status` is `scene_only` when the Ninja graph is unavailable or the shell sandbox blocks the check.

To also check the initial screen before the tap, add `reference_png` with an approved opaque PNG from the same display profile. Optionally pass `allow_changes: [{"x":16,"y":80,"w":208,"h":20}]`. Pixels outside those regions must match. Omitting the regions compares the whole screen. The simulator must support screenshot comparison version 1.

The optional `visual` result includes pixel counts, unexpected bounds, and paths and SHA256 values for the captured screenshot and diff. Harness writes these PNGs to a temporary `.gsp-visual-*` directory in the selected project so the files remain available after the sandboxed command exits. The project needs to be writable for this check. Unexpected pixels fail the tool even when the tap produces the expected callback.

A supporting simulator returns the captured frame's `frame_info` with submitted damage, plus
`visual.first_outside_pixel` with reference and actual RGB values when a pixel fails.
The allowed-change mask applies to the image comparison. The newer GSPC sidecar also provides
`resource_budget` with the same Bundle SHA-256, stored bytes and per-scene resource estimates.
Application RAM peaks require a device measurement. Existing sidecars without the ledger
return `resource_budget.status: "unavailable"`.

Set `budget_flash_bytes` to check the byte size of this exact Bundle in the same call. The report includes `bundle_budget`, and an over-budget Bundle fails verification.

Use `GSP_SIM_EXECUTABLE` for a specific simulator or place `sim` or `gsp_sim_host` in `GSP_TOOLS_DIR` or its `bin` subdirectory. With a versioned ESP-GSP component, the plugin can also resolve the simulator through `esp-gsp-tools`. Allow the selected executable and input files in the Harness shell policy if required.

In tap mode, the result reports the verified tap target, observed callbacks, simulator version and both input SHA256 values. For registered builds, it includes `artifacts.bundle` and `artifacts.api_json`. A missing expected callback returns `failed`. An unusable simulator or mismatched API returns `error`.
