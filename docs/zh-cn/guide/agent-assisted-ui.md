# Agent 辅助 UI 开发

使用工程选中的 GSPC，可以查询控件、检查场景，并找到应用要调用的 C 接口。以下命令也可直接在终端使用。

在 [DeepSeek Harness](#deepseek-harness) 中使用原生插件。其他支持本地工具的客户端可[配置 GSP MCP](#gsp-mcp)。
要编辑 Studio 当前打开的工程，请用 [Studio MCP](../editor/collaboration.md)。只需要编写指引时，可[安装 Skill](#安装-skill)。

## 试玩 ESP32-C3 热推示例

[在浏览器中试玩](https://docs.espressif.com/projects/esp-gsp/master/zh-cn/guide/agent-assisted-ui/index.html#c3-playground)

[查看 USB 热推说明](../../../examples/usage/device_live_reload/README_zh.md)

## 按任务查找

| 想做什么 | 从哪里开始 |
|---|---|
| 选择控件 | 浏览[控件库](../components/index.md)，或运行 `gspc cards --list` 查看类型和用途。 |
| 用已选控件编写场景 | `gspc cards --brief --guide --resolve-aliases label button` 一次返回编写规则、对象片段、字段类型和枚举、动态字段、布局字段及 `doc_paths`。省略 `--brief` 可查看卡片所选字段的详细定义，`example_path` 指向完整场景。 |
| 检查已有工程或独立场景 | 用 `gspc verify --context <路径>` 读取已有构建上下文（用 `gspc doctor . --build build` 获取路径），也可直接传入场景和目标参数。ESP32-S3 带 PSRAM 的例子是 `gspc verify scenes/main.json --platform-soc esp32s3 --psram`。按需附加 `--layout-check`、`--include-api` 或 `--budget-flash <字节>`。排查图片体积用 `gspc image-audit`，比对热推/OTA 兼容性用 `gspc bundle-diff`。 |
| 判断 C 能否修改某个属性 | 运行 `gspc authoring scenes/main.json --object power --runtime-property color`（也支持 `x`/`y`/`w`/`h`/`opacity` 与颜色别名），查看对象的源位置和当前可用的 C setter。缺少 setter 时，`existing_binding` 说明现有绑定的用途；有可行的新增声明时，`suggestion.add` 给出经编译核对的字段。可加 `--context <路径>` 复用目标配置。 |
| 从 C 更新命名控件 | 运行 `gspc api --context <路径> --name NAME` 查询对象或回调的 C 签名。没有构建上下文时，按目标 Bundle 的 `SCENES` 注册顺序传入实际选用的场景文件。若 `pc/` 下有 `sim_bridge` 工程，也可用 `python managed_components/espressif__esp-gsp/tools/sim_bridge/build.py --project pc --api [NAME...]` 查询这些签名。C 代码包含生成的 Bundle 头文件（默认为 `bundle_gsp.h`）。见[运行时与生成 API](runtime-api.md)。 |
| 在电脑上试界面 | 只看布局、多语言/RTL、控件或声明式动作时可用[场景预览](../configuration/simulator-preview.md)（`sim_bridge/run.py --scenes ... --watch [--i18n i18n.json --locale ar]`）。运行应用自己的 C 回调或定时器时，用 [sim_bridge](../../../tools/sim_bridge/README.md)（`run.py --scenario-schema` 可输出紧凑的场景格式速查）。 |
| 多语言、EAF 静态转换与 LVGL 迁移 | 运行 `gspc i18n check --i18n i18n.json scenes/*.json` 审计缺译、占位符与字宽溢出；用 `gspc eaf-convert` 将 `.eaf` 静态转码为原生动画，或用 `gspc eaf4-export` 生成独立播放文件；用 `gspc migrate-scan <lvgl目录> --emit-skeleton out/` 评估 LVGL 工程并生成场景骨架。 |
| 在真机上预览布局、颜色或资源 | 沿用工程现有的上板流程。若当前固件已有兼容接收端，可按[USB 热推示例](../../../examples/usage/device_live_reload/README_zh.md)只打包并推送资源包。示例重启后恢复固件内置界面。 |
| Light-sleep 唤醒后保留 UI 状态 | 按[待机生命周期](lifecycle.md#接入-esp-idf-light-sleep)接入。沿用应用的唤醒策略，根据板级显示资源的所有权选择保屏或重建。 |
| 交付重启后仍可用的界面 | 更新工程在启动时加载的资源。若资源包内置于应用，用更新后的资源和代码构建并烧录应用。重启开发板，确认界面及其交互。 |

安装了 `jq` 时，可以单独查询某个字段的类型和允许值：

```sh
gspc cards label | jq '.cards[0].fields[] | select(.name == "text_wrap")'
```

根据 `doc_paths` 在组件包的 `docs/zh-cn/` 或 `docs/en/` 下查找控件文档。
部分字段只在卡片的 `more_fields` 中列名，完整定义见对应的控件页或[编写参考](../reference/authoring.md)。

查询时间线和骨骼属性时，打开构建生成的 `*.api.json`。`timeline_writable` 表示时间线能否驱动该属性，受关节驱动的属性还会在 `derived_from_joint` 中给出关节名。

## 不装 ESP-IDF，先试一个场景

在空目录中把[入门场景](../getting-started.md#编写第一个场景)保存为 `scenes/main.json`。
在 `scenes/` 同级创建 `.gspc_version`，写入 `0.14.0`。将 `GSPC_EXECUTABLE` 和 `GSP_SIM_EXECUTABLE`
分别设为[编译器和模拟器](../reference/compatibility.md#预编译文件下载)的绝对路径。
在 Harness 中打开这个目录，或将它传给 GSP MCP 的 `--workspace`。

在 Harness Web 中输入 `/gsp`，选择 `gsp-check`，再输入“预览首帧”。
支持 MCP 提示模板的客户端可在生成配置时加上 `--prompts`，连接后选择 `gsp-check`，在 `task` 中填写需求。
若客户端没有这些入口，可让模型按以下步骤逐项操作。

1. 用 `{}` 调用 `gsp_project_context`，按返回的 `next_call` 检查场景。
2. 用 `{"mode":"preview"}` 调用 `gsp_verify_interaction`，打开 `visual.screenshot_path` 查看首帧。
   如需同时检查包大小，可加入 `"budget_flash_bytes":65536`。
3. 用 `{"object":"power","callback":"power_changed"}` 再调用同一工具，验证开关的点按回调。
4. 用 `{"mode":"api","query":"load"}` 调用 `gsp_query`，查看进度条的 C 接口。若有多个场景，请加上 `scene` 指定文件。

工具只查找 `scenes/` 第一层的 `*.json`，每次调用都会临时编译找到的唯一场景。请核对结果中的 `configuration.scene`。
若目录中有多个场景，请传入同一次部署包构建生成的 `artifact` 和 `api`，修改后重新打包。

## DeepSeek Harness

原生插件用于检查磁盘文件。要读取 Studio 中打开的场景，请参阅[连接 Harness 和 Studio](../editor/collaboration.md#deepseek-harness)。两者可在同一会话中使用。

`gsp-deepseek-harness` 需要单独安装或升级。插件 0.2.0 已在 Linux 上用 Harness 0.2.2-rc.5 和 0.3.0-rc.1 至 0.3.0-rc.4 验证。
首次安装命令行工具可使用 Node.js 24.22.3 及以上的 24.x 版本或 26.13.1 及以上版本，
执行 `npm install -g @deepseek-ai/dsh@0.3.0-rc.4 pnpm@11`。
请在启动 Harness 的终端依次运行 `node --version`、`pnpm --version`、`dsh --version`。
命令行安装离线包也需要 [pnpm](https://pnpm.io/installation)。

使用随版本提供的插件包，或从 [ESP-GSP 仓库](https://github.com/espressif/esp-gsp) 获取 1.13.0 源码。
进入 `integrations/deepseek-harness`，确认 `package.json` 中版本为 `0.2.0` 后执行 `npm pack --ignore-scripts`。
将生成的 `gsp-deepseek-harness-0.2.0.tgz` 放在目标电脑的固定目录中。Registry 组件和 Studio 协作脚本包均不含插件源码。

**网页版。** 在工程目录运行 `dsh --profile web`。在 Harness 0.3.0-rc.4 的 **Settings → Models** 中配置对话模型。
请勿将密钥写进工程文件。在 **Plugins → Add plugin** 中输入离线包的绝对路径，
选择 **Install → Enable now**，在 **Installed** 中核对插件版本。若已有可信插件索引，
可在 **Discover** 搜索 `ESP-GSP`。索引未收录时仍可用 **Add plugin** 安装。

**命令行。** 在离线包所在目录执行以下命令。请将 `web` 换成实际使用的配置名，例如 `headless`。

```sh
dsh plugin --profile web add --offline "$PWD/gsp-deepseek-harness-0.2.0.tgz"
```

0.2.0 在 [npm](https://www.npmjs.com/package/gsp-deepseek-harness) 发布后，
首次安装可在 **Add plugin** 输入 `gsp-deepseek-harness@0.2.0`。
已有 npm 安装时，进入 **Installed → gsp-deepseek-harness → Versions**，
选择 **Update to 0.2.0 → Update**。命令行安装和升级均可执行
`dsh plugin --profile web add gsp-deepseek-harness@0.2.0`。重新启动对应配置后再验证。

离线升级时，在 **Add plugin** 输入新包的绝对路径，或用新包重复上述离线命令。请保留原路径下的旧包。升级时若 `ENOENT` 指向旧 `.tgz`，将旧包放回原处后重试。
若旧包已丢失，在同一配置执行 `dsh plugin --profile web remove gsp-deepseek-harness`，再安装新版。

如需回退，先在当前配置中移除插件 0.2.0，再将 Harness 恢复到 0.2.2-rc.5，最后在同一配置中装回插件 0.1.3。旧插件只支持这个 Harness 版本。

**预览首帧。** 在 [Studio 0.17.0](../editor/operations.md) 中导出独立 UI 源码目录。
启动 Harness 前，请先[下载对应的工具](../reference/compatibility.md#预编译文件下载)，
将 `GSPC_EXECUTABLE` 和 `GSP_SIM_EXECUTABLE` 分别设为 GSPC 0.14.0 和模拟器 1.13.0 的可执行文件绝对路径。
解压后的文件名为 `gspc` 和 `sim`，Windows 下为 `gspc.exe` 和 `sim.exe`。
打开同时包含 `delivery.json` 和 `build-context.json` 的导出根目录，保留其中的 `output/` 子目录。
让助手按顺序调用下表中的工具。
Harness 插件和 [GSP MCP](#gsp-mcp) 的 `gsp_*` 工具检查磁盘文件。编辑独立导出副本不会同步回原工程。
若要修改 Studio 当前打开的场景，请连接 [Studio MCP](../editor/collaboration.md)，先调用 `get_editor_state`。

| 工具 | 参数 | 检查结果 |
| --- | --- | --- |
| `gsp_project_context` | `{}` | 工程路径、编译器版本和场景顺序 |
| `gsp_verify` | `{"budget_flash_bytes":65536}` | 查看诊断，本例将 Bundle 上限设为 64 KiB |
| `gsp_verify_interaction` | `{"mode":"preview"}` | 在 `visual.screenshot_path` 查看首帧 PNG |

等 `gsp_project_context {}` 返回后，有 `next_call` 时可按其继续。只检查一个场景时，从 `scenes` 中选取实际路径。
如果助手自行添加了无关参数，可一次只指定一个工具和一组输入。例如在 Studio 试用工程的源码导出目录中，
可以说“只调用 `gsp_verify`，参数仅为 `{"scene":"ui/scenes/main.json"}`，告诉我首个错误和对应字段”。

预览首帧时，控件可以不命名。要验证点按，请先给目标控件和回调命名，
调用时去掉 `"mode":"preview"`，传入 `object` 和 `callback`。

查询字段时，可给 `gsp_query` 传入 `{"query":"button、slider"}`，一次最多查询 8 个控件，默认返回简卡。
需要编写示例或特效模板时，传入 `{"mode":"guide","query":"container button"}`。
省略 `mode` 时，指定 `recipe_budget_bytes` 也会选用指南模式。

预览返回 `studio_compile_failed` 时，先按 `diagnostics` 中的错误修复源码，再次预览。
该字段最多列出 8 条错误。若缺少这个字段或需要完整报告，再按 `next_call` 调用 `gsp_verify`。

如果返回 `preview_only: true`，插件只在临时副本中补齐了预览元数据。原配置的包大小以 `gsp_verify` 为准。
如需验证点击或限制预览包大小，请在固件的 `gsp_add_bundle` 中加入 `DEPLOYABLE`，重新构建，
在 Studio 刷新上下文后重新导出。

源码预览在临时目录编译，保留原有的 `output/`。如使用预编译包，打开同时包含
`delivery.json` 和 `firmware-context.json` 的目录，调用 `gsp_project_context` 后按返回的
`next_call` 进行预览，只需准备模拟器。
插件会核对 `delivery.json` 中的 Bundle 哈希。如需编辑场景，请获取源码交付包。
点击回调验证见同版源码中的 `integrations/deepseek-harness/README.md`。

**手动工程。** 手动创建的 Studio 工程可用 `gsp_verify` 的 `scene` 参数检查单个场景。只有一个场景时，按 `gsp_project_context` 返回的 `next_call` 检查即可。
要预览本机编译结果，每次修改后在 Studio 重新编译可部署的 Bundle。确认 `.gsp-editor/last-compile.json` 中的 `success` 为 `true`，
调用 `gsp_verify_interaction` 时选择 `preview` 模式，将 `bundlePath` 和同目录对应的 `*_gsp.api.json` 分别传给 `artifact` 和 `api`。
此操作只检查编译产物。要核对完整配置，请导出源码。

**ESP-IDF 工程。** 在已激活 ESP-IDF 环境的终端中启动 Harness，打开应用目录。
更改 CMake 注册项或目标配置后，重新构建工程以刷新 Bundle 配置。若 ccache 在沙箱中无法写入，
可用 `IDF_CCACHE_ENABLE=0` 启动，或将 `CCACHE_DIR` 和 `CCACHE_TEMPDIR` 指向工程内可写的目录。

## GSP MCP

支持本地 stdio 的 MCP 客户端可以检查磁盘上的工程。请获取
[ESP-GSP 仓库](https://github.com/espressif/esp-gsp) 的 1.13.0 源码或解压 MCP 0.2.0 源码包，保留解压后的目录结构。
Registry 组件和 Studio 协作脚本包不含此服务。

在使用 Node.js 20+ 的终端中设置工具和工程的绝对路径。`GSP_REPO` 是含 `integrations/` 的根目录，
`GSP_WORKSPACE` 是要检查的工程目录，`GSPC` 和 `GSP_SIM` 分别指向配套的
[编译器和模拟器](../reference/compatibility.md#预编译文件下载) 可执行文件。安装依赖需要联网或已有 npm 缓存。

在启动 MCP 服务的机器上执行以下命令。将 `mcpServers` 换成下表对应的格式。
Windows 上使用 `gspc.exe` 和 `sim.exe` 的绝对路径。
只预览 Studio 预编译包时，去掉下方命令中的 `--gspc "$GSPC"`。若使用 `codex mcp add`，则去掉 `--env "GSPC_EXECUTABLE=$GSPC"`。

```sh
npm ci --ignore-scripts --prefix "$GSP_REPO/integrations/codex-mcp"
node "$GSP_REPO/integrations/codex-mcp/config.js" --workspace "$GSP_WORKSPACE" --gspc "$GSPC" --sim "$GSP_SIM" --format mcpServers
```

| 客户端 | `--format` | 配置合并位置 |
| --- | --- | --- |
| Claude Code | `mcpServers` | `.mcp.json` |
| Cursor、Cursor Agent CLI | `mcpServers` | `.cursor/mcp.json`。使用 Cursor Agent CLI 时，核对命令后执行 `cursor-agent mcp enable esp_gsp`，用 `cursor-agent mcp list-tools esp_gsp` 查看工具 |
| [OpenClaw](https://docs.openclaw.ai/cli/mcp/registry) | `openclaw` | 合并到 `~/.openclaw/openclaw.json` 的 `mcp.servers`，用 `openclaw mcp probe esp_gsp --json` 检查 |
| [MCPorter](https://github.com/openclaw/mcporter/blob/main/docs/config.md) | `mcpServers` | `config/mcporter.json`。若要跳过其他客户端的配置，在顶层设置 `"imports": []`。用 `mcporter list --json` 查看工具 |
| [TRAE IDE](https://docs.trae.cn/ide_add-mcp-servers) | `mcpServers` | 在 **设置 → MCP** 启用项目级 MCP，使用 `.trae/mcp.json` |
| [TRAE CLI 2.0](https://docs.trae.cn/cli_mcp) | `codex` | 受信任工程的 `.trae/traecli.toml` |
| [百度 Comate AI IDE（Zulu）](https://comate.baidu.com/docs/IDE%E5%8A%9F%E8%83%BD/MCP/) | `mcpServers` | 在 Zulu 中打开**更多 → MCP → + 配置**，把服务合并到项目的 `.comate/mcp.json`，使用前核对调用请求 |
| [ZCode](https://zcode.z.ai/cn/docs/mcp-services) | `mcpServers` | **MCP 服务器 → 新建 → 工作区 → JSON**，粘贴只含一个服务的完整 JSON，保留 `mcpServers`。核对后启用并信任该服务，再新开会话 |
| [Cline](https://docs.cline.bot/mcp/mcp-overview) | `mcpServers` | 扩展中打开 **MCP Servers → Configure → Configure MCP Servers**。CLI 默认使用 `~/.cline/data/settings/cline_mcp_settings.json` |
| [Cherry Studio](https://cherryai.com.cn/docs/zh-cn/advanced-basic/extensions/mcp/) | `mcpServers` | 在**设置 → MCP → 添加 → 从 JSON 导入**粘贴完整 JSON。在工具页核对自动批准选项，再将工具分配给智能体 |
| Qwen Code | `mcpServers` | 工程内的 `.qwen/settings.json`。用 `qwen mcp list` 检查状态。若等待批准，先核对命令，再运行 `qwen mcp approve esp_gsp`，新建会话 |
| Gemini CLI | `mcpServers` | `.gemini/settings.json`。[Android Studio](https://developer.android.com/studio/gemini/add-mcp-server) 内置的 Gemini 不支持本地 stdio。 |
| Kimi Code CLI、WorkBuddy | `mcpServers` | `.kimi-code/mcp.json` 或 `.workbuddy/mcp.json` |
| [Qoder CLI](https://docs.qoder.com/cli/mcp-reference)、[Factory Droid](https://docs.factory.com/harness/mcp) | `mcpServers` | `.qoder/settings.local.json` 或 `.factory/mcp.json` |
| [Devin CLI](https://docs.devin.ai/cli/extensibility/mcp/configuration) 3000.3+ | `mcpServers` | `.devin/mcp_config.local.json` |
| [Junie CLI](https://junie.jetbrains.com/docs/junie-cli-mcp-configuration.html) | `mcpServers` | 受信任工程的 `.junie/mcp/mcp.json` |
| [JetBrains AI Assistant](https://www.jetbrains.com/help/ai-assistant/mcp.html) | `mcpServers` | **Settings → Tools → AI Assistant → Model Context Protocol (MCP) → Add → STDIO**。在 **Server level** 选择当前工程。 |
| [Antigravity CLI](https://antigravity.google/docs/mcp/?tab=cli) | `mcpServers` | 工程内的 `.agents/mcp_config.json`。全局入口为 `~/.gemini/config/mcp_config.json`，1.6.1 的 `agy mcp list` 只查全局配置。 |
| [Kiro IDE](https://kiro.dev/docs/mcp/configuration/)、[Continue 的 VS Code 扩展](https://docs.continue.dev/customize/deep-dives/mcp) | `mcpServers` | `.kiro/settings/mcp.json` 或 `.continue/mcpServers/mcp.json` |
| GitHub Copilot CLI、使用 Copilot harness 的 VS Code | `copilot` | 受信任工程根目录的 `.mcp.json` |
| VS Code 已有的本地配置（`servers`） | `vscode-legacy` | `.vscode/mcp.json` |
| OpenCode v1、Kilo CLI | `opencode` | `opencode.json` 或 `kilo.json` 的 `mcp` 下 |
| OpenCode v2 | `opencode-v2` | `opencode.jsonc` 的 `mcp.servers` 下 |
| [Mistral Vibe CLI](https://docs.mistral.ai/vibe/code/cli/mcp-servers) | `vibe` | 在受信任的工程中，向 `.vibe/config.toml` 添加一个 `[[mcp_servers]]` 条目。逐项确认工具调用。 |
| Zed | `zed` | `.zed/settings.json` → `context_servers` |
| 手动配置 Codex | `codex` | `~/.codex/config.toml` |

登录客户端前，可先运行 `npm test --prefix "$GSP_REPO/integrations/codex-mcp"`，用临时工程检查本地服务。
再从已核实的工程连接，查看是否列出 4 个工具。OpenCode v2 初次运行时，建议先启动会话再检查 `mcp list`。

TRAE IDE 的 `command` 不能含空格。若 Node.js 路径含空格，请确认客户端能在 `PATH` 找到 `node`，再将 `command` 改为 `node`。
TRAE CLI 可直接复用 `codex` 输出的 TOML。同一服务只注册一次。

使用 Continue 时，在 VS Code 中打开并保存上述文件，在 **Tools → MCP Servers → esp_gsp** 核对四个工具。
使用支持工具的模型，在 Agent 模式下逐次确认调用。Qoder CLI 仅在信任工程后加载本机配置，登录后再验证调用。

VS Code 新建 Copilot 配置优先用工程根目录的 `.mcp.json`。在受信任的工作区中运行
`MCP: List Servers`。若 Copilot 会话尚未启动，可选 `Show locally configured servers…`
→ `esp_gsp` → `Start Server`，检查是否列出 4 个工具。请勿在两个配置文件中重复注册。

已安装 [ESP-IDF 扩展](https://docs.espressif.com/projects/vscode-esp-idf-extension/zh_CN/latest/additionalfeatures/language-tools.html)时，
保留原有服务，单独添加 `esp_gsp`，将 `--workspace` 指向同一应用目录。构建和烧录继续使用 ESP-IDF。

使用 [Zed 外部智能体](https://zed.dev/docs/ai/external-agents)时，
只在 Zed 或智能体一侧注册服务。遇到同名配置，Gemini CLI 和 Junie CLI 可能连接到不同工程。
若 Junie 显示 0 个工具，请先让它启用 `esp_gsp`，再逐项确认调用。

LM Studio 可选 `mcpServers`，在客户端中打开本地 MCP 的 JSON 配置。
在 CodeBuddy Code 中，取出 `mcpServers.esp_gsp` 对应的对象，补上
`"type": "stdio"`，再将整个对象作为 `cbc mcp add-json -s local esp_gsp` 的最后一个 JSON 参数。
服务已连接时，对话仍可能要求登录。登录后调用 `gsp_project_context`，确认返回的是当前工程。

命令只打印配置，不修改客户端。请保留其他服务，只合并 `esp_gsp` 一项，避免提交本机路径。
授权前检查启动命令和工程目录。切换工程时用新的 `--workspace` 重新生成配置，直接复制会继续指向原工程。
只在一个位置定义 `esp_gsp`。例如，Copilot CLI 在未信任的目录会跳过工程配置，可能仍连接到全局配置中的旧工程。
从目标工程根目录重连，调用 `gsp_project_context` 并传入 `{}`，核对 `project.path` 和编译器版本后再验证场景。
若客户端无法启动本地进程，可直接使用上面的 GSPC 命令。要编辑 Studio 当前打开的场景，
请连接 [Studio MCP](../editor/collaboration.md)，先调用 `get_editor_state`。

### 一起加载技能和工具

支持本地 [Agent Plugins](https://agent-plugins.org/compatible-clients) 的客户端可一次加载 `esp-gsp-ui` 技能和四个工具。
**此方式与上面的服务配置二选一**。保留源码包里的 `LICENSE`、`skills/` 和 `integrations/`，运行上面的 `npm ci`，
在仓库外指定一个尚不存在的目录。客户端的 `PATH` 需要包含 Node.js 20+。使用预编译导出时省略 `--gspc "$GSPC"`。

```sh
node "$GSP_REPO/integrations/codex-mcp/config.js" --workspace "$GSP_WORKSPACE" --gspc "$GSPC" --sim "$GSP_SIM" --plugin-dir "$HOME/esp-gsp-local"
```

检查 `mcp.json` 中的本机绝对路径。保留原位置的源码包，生成的目录仅供本机使用。

- [Copilot CLI](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference) 运行 `copilot --plugin-dir "$HOME/esp-gsp-local"`，仅在本次会话中加载。
- [OpenClaw](https://docs.openclaw.ai/plugins/bundles) 运行 `openclaw plugins install "$HOME/esp-gsp-local"`，按提示核对权限。用 `openclaw plugins inspect esp-gsp --json` 检查 `bundleFormat` 是否为 `agent`，`bundleCapabilities` 是否包含 `mcpServers`。

在上述 Copilot 会话或新开的 OpenClaw 会话中，调用名称以 `gsp_project_context` 结尾的工具，核对返回的工程路径。仅看到技能还不能确认工具已加载。

切换工程或工具时，生成到**另一个新目录**，让 Copilot 改用新路径。
OpenClaw 安装的是副本。先核对新目录中的 `mcp.json`，保存已安装 `esp-gsp` 副本中的个人改动。
在 OpenClaw 2026.12.16 上，可用 `openclaw plugins install --force --no-enable "$HOME/esp-gsp-local-b"`
将安装副本替换为新目录的内容，同时保留启用或禁用状态。

### goose CLI 单次会话

安装上述依赖后，可用 [goose](https://goose-docs.ai/docs/guides/goose-cli-commands/) 启动一次本地会话。
在 Bash 中保留内层引号以支持空格。示例假定路径不含双引号。

```sh
GSPC_EXECUTABLE="$GSPC" GSP_SIM_EXECUTABLE="$GSP_SIM" \
goose session --with-extension "esp_gsp:node \"$GSP_REPO/integrations/codex-mcp/server.js\" --workspace \"$GSP_WORKSPACE\""
```

### Codex CLI 快捷注册

安装依赖后先运行 `codex mcp get esp_gsp`。下方命令**仅用于首次全局注册**。
重复运行 `add` 可能重置工具禁用列表、超时等个人设置。

```sh
codex mcp add esp_gsp --env "GSPC_EXECUTABLE=$GSPC" --env "GSP_SIM_EXECUTABLE=$GSP_SIM" -- node "$GSP_REPO/integrations/codex-mcp/server.js" --workspace "$GSP_WORKSPACE"
codex mcp get esp_gsp
```

新开 Codex 会话，用 `/mcp` 查看连接，调用 `gsp_project_context` 核对工程和编译器版本。
再按 [DeepSeek Harness](#deepseek-harness) 中的同一组工具检查、预览和点按。
`gsp_verify_interaction` 会启动模拟器并写入临时图片，若提示授权请先检查调用内容。
使用 `codex exec --json` 时要逐项核对工具调用状态。即使退出码为 0，单项调用也可能被拒绝。

已有配置请生成 `codex` 格式，只更新原条目中 `command`、`args` 和 `env` 下两个可执行文件的路径。
保留工具权限等其他设置。新开会话核对 `project.path`。用 `codex mcp remove esp_gsp` 移除注册。

## 安装 Skill

[ESP-GSP 仓库](https://github.com/espressif/esp-gsp) 中的 `skills/esp-gsp-ui` 可引导智能体
选择工程实际使用的 GSPC、查阅组件文档、校验场景并预览。将整个目录连同 `references/`
一起复制到所用智能体的技能目录即可。
如需交接 Studio 中打开的工程，请使用 Studio 脚本 ZIP 中的 `skills/gsp-editor-collaboration`。

**按工程安装。** 使用 [skills CLI](https://skills.sh/docs/cli) 时，将 `GSP_REPO` 设为本地 ESP-GSP 源码根目录。
在应用目录执行以下命令，只保留实际使用的客户端。

```sh
npx skills@1.11.0 add "$GSP_REPO" --skill esp-gsp-ui --project --copy --agent claude-code cursor qwen-code
```

确认安装位置后再继续。部分客户端共用 `.agents/skills/`。在 Copilot CLI 中运行
`copilot skill list --json`，检查实际选中的 `esp-gsp-ui` 目录是否包含 `references/`。
单独导入 `SKILL.md` 可能遮住同名的完整副本。新开会话，让智能体使用 `esp-gsp-ui`，
运行 `gspc doctor` 并报告选中的编译器版本。

**通过 Codex 安装。** 也可以让 `$skill-installer` 从 `espressif/esp-gsp` 的 `master` 分支安装
`skills/esp-gsp-ui`。下一轮对话通过 `$esp-gsp-ui` 调用。

Skill 属于 GitHub 开发体验，不进入
ESP-IDF 组件压缩包。使用托管组件的工程仍然包含中英文文档、控件示例与生成参考，
Skill 会读取这些与组件版本匹配的内容。未安装 Skill 时，也可以直接按本指南运行
`gspc doctor`、`gspc cards` 和 `gspc diagnose`。

## 迁移 LVGL 场景

提供原工程路径及需要迁移的页面或流程即可。Skill 会读取相关调用、实际选中的 LVGL
头文件、配置与构建信息，无须提前确认版本。可以请求只评估、迁移单页或迁移完整应用。

```text
使用 $esp-gsp-ui，把 /path/to/lvgl-project 的设置页迁移为原生 GSP 场景和 C 集成。
保留亮度提交时机、Wi-Fi 状态及返回重进行为，保持原有视觉意图。
构建受影响应用，通过真实输入核对状态，并说明尚未完成的部分。
```

要还原原界面，请提供原始素材和需要保留的 LVGL 界面状态截图，并说明哪些地方要改。
如需比较性能，在同一块板上用相同负载测量两个版本。

Skill 的 `references/lvgl-migration.md` 说明语义差异和集成检查。

## 提供有效需求

从参考设计开始时，提供独立参考图、原始素材、字体文件、逻辑尺寸，以及需要实现的
状态和动作。普通场景编写不依赖设计工具插件。交互控件和动态文字保持原生对象，
静态装饰使用独立图片；用实际输入和应用状态验证功能，并与独立设计对照画面。
运行时文字变化不会自动推动兄弟对象重排。

提供工程路径，描述希望实现的页面行为即可。Skill 会从现有工程读取芯片、显示、
Bundle 和工具配置。新工程可在需求中补充相关的显示尺寸或方向；已有工程配置会优先
用于确定这些信息，工程中没有表达且会影响产品行为的选择可以直接写在需求里。

页面状态、动态数据、导航、可用资源和需要检查的交互，都有助于明确需求。
无需事先了解生成 API 名称或资源 slot 规则。

创建页面时可以这样描述：

```text
在这个 ESP-IDF 工程中使用 $esp-gsp-ui。为 480x320 RGB888 显示创建
scenes/settings.json，包含亮度 Slider、Wi-Fi Toggle、语言 Dropdown 和返回动作。
接入生成 API，构建工程，并在模拟器中预览页面。
```

使用参考图时，应说明它是视觉参考，还是必须随产品发布的真实资源。静态图不能说明
按下、禁用、滚动、加载、错误和导航行为；这些状态有要求时应在需求中明确。

修改现有 UI 时，应描述具体行为，而不是要求无差别重写：

```text
使用 $esp-gsp-ui 为 scenes/setup.json 增加应用数据驱动的 Wheel。
选项由应用提供，加载后可能变化；尽量保留当前选中项，支持空列表，
并预览滚动和选择行为。
```

排查问题时，描述操作步骤和预期结果即可：

```text
使用 $esp-gsp-ui 排查：点击 Enter 切换到时钟页后，同一位置的卡片也被触发。
请在模拟器中复现、定位并修复，让一次触摸只触发起始页面。
```

## 工程配置与场景诊断

`doctor` 的 `build_contract` 包含目标、组件名称和源码路径。构建目录与当前工程或芯片不符时，可从
`stale_reasons` 查看原因。Bundle 上下文为 `pending` 时先构建该 Bundle；修改 CMake、sdkconfig 或 Profile 后重新生成上下文。
上下文诊断会同时检查注册的场景、共享资源和工程容量。常见报错和 `--fix` 的用法见[诊断说明](../configuration/troubleshooting.md#结构化修复建议)。

## 预览结果与交互

- **场景来源。** daemon 的 `compile/preview` 通过 `success`、`stale`、`inputIdentity` 和 `artifactIdentity` 标明本次输入与实际展示的 Bundle。编译失败时，画面可能仍显示上一次成功结果。预览使用同一次编译的 Bundle 和 API 文件。
- **布局与文字。** 编译器支持 `scene_inspection` 时，可通过 `inspect: {"name":"title"}` 查找初始位置由哪个对象或样式控制。编译级 `GSPC-TEXT-CLIPPED` 会指出初始静态文字的裁切。daemon 的 `diagnostics/pull` 可在 `doctor/get` 声明支持时选择 `level: "compile"`。
- **点击与切页。** 用坐标点击检查重叠控件，可通过 `callbacks: []` 表达空白区域不应触发回调。用 `wait_component` 等待 Drawer 或 PageFlow 停稳，切页后用 `wait_scene` 观察当前页面。键盘读取、截图对比与输入断言见[原生场景测试](../../../tools/sim_bridge/README.md#repeatable-application-checks)。

## 选择预览路径

在已安装 ESP-GSP 组件、且提供 `pc/CMakeLists.txt` 的应用根目录运行：

```sh
python -m pip install -U esp-gsp-tools
python managed_components/espressif__esp-gsp/tools/sim_bridge/run.py --project pc
```

浏览器可以操作由应用 C 代码驱动的界面。新工程可先[运行 Hello World 示例](../getting-started.md#在电脑上运行示例)。
先在应用目录创建 `pc/check.json`。Hello World 可用以下内容测试截图。

```json
{"schema_version":1,"steps":[{"action":"screenshot","file":"hello.png"}]}
```

在上面的启动命令后加 `--scenario pc/check.json`。运行后查看输出目录里的 `hello.png` 和 `report.json`。
如果应用有 `power` 开关和 `power_changed` 回调，还可以参考[开关测试示例](../../../tools/sim_bridge/README.md#repeatable-application-checks)，检查回调和状态，等滑块到位后再截图。
面板方向、触控映射和刷新时序见[显示集成](display.md)。

## 验收组合更新

多个更新需要共同完成时，使用[目标帧回执 RPC](update-receipts.md#模拟器与-ai-操作)。
保留返回的原样回执 ID，确认结果为 `COMPLETE` 后再比较目标区域与参考图；根据后端能力和实际到达
的阶段区分渲染证据与设备显示证据。验收结束后调用 `release_update` 释放回执，
目标或画面对比失败时也应释放。
