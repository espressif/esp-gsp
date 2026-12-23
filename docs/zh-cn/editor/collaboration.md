# AI 协作

ESP-GSP Studio 支持基于文件的协作协议，允许 AI Agent（或外部脚本）编辑原生
GSP 场景文件，同时由编辑器提供验证、预览和恢复功能。

编辑器协调工程级的 **交接**（handoff）：它会刷新本地草稿、暂停人类内容编辑、
让外部写入方修改文件，然后在写入方完成后验证并重新加载完整的批次。

## 在 Studio 连接 AI 助手

1. 安装 Node.js 22 或更高版本，打开已保存的工程，保持 Studio 运行。
2. 打开 **AI 协作**，选择 **客户端格式**，核对本机路径。使用 [DeepSeek Harness](#deepseek-harness) 时按下方说明操作。使用 JSON 或 TOML 时点击 **复制 MCP 配置**，只合并当前工程的 `gsp-editor`。
3. 请助手先调用 `get_editor_state` 和 `get_diagnostics`，核对 `root`、当前场景和诊断结果。Studio 关闭后客户端仍能列出工具。
4. 交接编辑时，等 `begin_batch` 返回 `batch.id` 后再写文件。停止写入后，将该值作为 `id` 传给 `finish_batch`。若验证失败，先用 `resume_batch` 恢复写入，修正后重新提交。
5. 重新加载成功后调用 `wait_for_preview`。确认 `success: true` 后再调 `screenshot_preview`。若等待失败或截图带有 `stale: true`，请先检查 `get_diagnostics`，避免误用旧图。

若桌面客户端报 `spawn node ENOENT`，在终端运行 `node -p process.execPath`，把启动命令改为输出的绝对路径。
若客户端不允许命令带空格，请确保它的 `PATH` 能找到 `node` 并重启客户端。

请在能读取同一工程路径、能通过 `127.0.0.1` 连接 Studio 的环境中运行 MCP 服务。远程主机或容器通常有独立的回环接口。

支持 `mcpServers` 的客户端可使用通用 JSON。其他格式及配置文件位置见[客户端对照表](../guide/agent-assisted-ui.md#gsp-mcp)。
使用 Studio 复制的 `gsp-editor` 配置，跳过表格上方的安装和生成命令。仅在启用或查询服务时
把服务名换成 `gsp-editor`，检查是否列出 20 个 Studio 工具。请勿套用磁盘工程的注册命令。如需同时使用 `esp_gsp` 检查磁盘文件，请分别授权。

Continue 的 VS Code 扩展 2.0.0 能返回预览状态，但无法把 MCP 图片传给模型。
调用 `inspect_objects` 时传入 `includeScreenshot: false` 可核对文字、源码位置和边界。请在 Studio 中查看画面。

当 `get_editor_state.inputPending` 为 `true` 时，当前字段仍在编辑，即使 `dirty` 为 `false` 也要等用户完成输入。重新读取文档版本后再用 `select` 或 `reveal` 切换对象。

撤销已完成的批次或继续中断的操作，请参阅[恢复](#恢复)。使用 AppImage 时，挂载路径可能在重启后改变，请重新复制配置或使用固定目录中的[独立脚本](index.md#下载)。

修改 `goto` 前，先读取 `get_editor_state`。目标文件在 `project.scenePaths` 中的下标就是
从 0 开始的 `scene` 编号。若没有该列表，先检查所选 Bundle、缺失文件和手动预览顺序。
`scene.swipe` 控制能否从本页滑出，`scene.swipe_target` 控制能否滑入，默认都允许。
具体操作见 [场景设置](operations.md#场景设置)。

## DeepSeek Harness

Harness 0.3.0-rc.4 支持同时用[原生插件](../guide/agent-assisted-ui.md#deepseek-harness)检查磁盘文件，用 Studio 查看打开的场景。每个配置环境选择一种连接方式。

- **网页版**。在 Studio 选择 **DeepSeek Harness Web**。在 Harness 的 **Plugins → Experimental plugins** 启用 **Connectors**。
  进入 **Connectors → Add MCP server → Local command**，分别复制名称和启动命令。
  点两次 **Add argument**，依次粘贴脚本路径和工程目录，不加引号。
  确认命令可信后保存，点 **Test connection** 检查是否识别到 20 个工具。
- **命令行**。在 Studio 选择 **DeepSeek Harness · headless**，点击 **复制 MCP 配置**，将 YAML 保存在本机的 `studio.yml` 中。
  先确认 headless 配置可以正常对话。下面的只读命令会调用模型。YAML 只配置 Studio 连接，请勿将模型密钥写入其中。
  替换文件路径后，在已打开的工程目录运行以下检查。

```sh
dsh --profile headless --patch "/path/to/studio.yml" --permission-mode read-only "调用 get_editor_state，报告工程根目录和文档版本。"
```

如需单独检查本机连接，可运行下方的 `gsp-agent.cjs status`，无需模型。即使连接测试成功，也要核对返回的工程根目录。切换工程后重新复制配置。请勿将本机路径提交到共享仓库。

同时使用磁盘插件时，请在 Harness 中也打开新工程。分别检查 `get_editor_state` 的 `root`
和 `gsp_project_context` 的 `project.path`，确认两者都指向要操作的工程后再编辑。

## 前提条件

- ESP-GSP Studio 必须正在运行，且已打开目标工程。
- Node.js 22 或更高版本。
- 协作 CLI 脚本 `gsp-agent.cjs`，可从以下位置获取：
  - **已安装的应用** — 位于应用的 `resources/` 目录中。
  - **源码仓库** — 编辑器仓库中的 `scripts/gsp-agent.cjs`。
  - **独立下载** — [下载协作脚本包](index.md#下载)。

解压独立脚本包后，使用 `scripts/` 下的文件，并保持 `gsp-editor-mcp.cjs` 与
`gsp-agent.cjs` 位于同一目录。

## 快速上手

在同一终端分步执行，将路径替换为本机实际路径。保留引号，以支持含空格的目录。

```sh
node "/path/to/gsp-agent.cjs" status "/path/to/My UI"
node "/path/to/gsp-agent.cjs" begin "/path/to/My UI"
```

等 `begin` 成功后再修改 JSON 和资源。全部写入停止后，将下方的 `BATCH_ID` 替换为返回的 `batch.id`。如需审查，先执行 `ready`。

```sh
node "/path/to/gsp-agent.cjs" ready "/path/to/My UI" "BATCH_ID"
node "/path/to/gsp-agent.cjs" finish "/path/to/My UI" "BATCH_ID"
```

## CLI 命令

### `status`

```sh
node "/path/to/gsp-agent.cjs" status "/path/to/My UI"
```

报告当前工程状态、选中的 Bundle/工具链以及是否存在活跃的协作会话。

### `begin`

```sh
node "/path/to/gsp-agent.cjs" begin "/path/to/My UI"
```

开始新的协作会话。编辑器会刷新所有待保存的人类草稿并进入内容只读模式。
返回一个 **batch ID**，后续命令必须使用该 ID。

- 使用相同的 `requestId` 重试 `begin` 会返回原始结果，不会重复快照。
- 已有的活跃或中断的批次必须先解决后才能开始新批次。

### `ready`

```sh
node "/path/to/gsp-agent.cjs" ready "/path/to/My UI" "BATCH_ID"
```

声明外部写入方已停止修改文件，并捕获当前文件状态用于审查。`ready` 后编辑器
可以显示修改前后的差异和预览。

如果需要继续修改，使用 `resume` 恢复写入。

### `resume`

```sh
node "/path/to/gsp-agent.cjs" resume "/path/to/My UI" "BATCH_ID"
```

在 `ready` 后恢复未完成的批次，允许在再次调用 `ready` 或 `finish` 前进行
额外的文件写入。

### `finish`

```sh
node "/path/to/gsp-agent.cjs" finish "/path/to/My UI" "BATCH_ID"
```

使用选中的 GSPC 和 Bundle 上下文验证完整工程，然后重新加载编辑器。

- `success: true` 表示编译器接受了该批次。
- 需单独检查 `reload.status` — 挂起或失败的重新加载不会撤销已接受的结果。
  先处理 Studio 中未保存的修改，再调用 `retry_reload`。已成功的批次不会重复加载。
- 验证失败会保留批次和诊断。用 `resume` 恢复写入，修复后用**新的** `requestId` 调用 `finish`。

### `cancel`

```sh
# 保留修改后的文件：
node "/path/to/gsp-agent.cjs" cancel "/path/to/My UI" "BATCH_ID"

# 恢复批次前的文件：
node "/path/to/gsp-agent.cjs" cancel "/path/to/My UI" "BATCH_ID" --restore
```

不带 `--restore` 时，修改后的文件保留在磁盘上。带 `--restore` 时，编辑器
恢复到 `begin` 时的快照。

### `restore`

```sh
node "/path/to/gsp-agent.cjs" restore "/path/to/My UI" "COMPLETED_BATCH_ID"
```

从之前完成的批次恢复文件。如果受影响的文件在批次之后又被修改，则拒绝恢复。

### `batch_status`

在超时或中断后按 batch ID 查询批次状态。即使 `session.json` 已被移除，
终端结果仍可读取。

## 批次范围与限制

- 批次覆盖工程根目录下的常规源文件。
- **排除**：生成的/构建/缓存目录、符号链接、外部源码和资源。
- **快照限制**：128 MiB。
- 工程根目录外的共享资源可以被引用，但不能作为本工程批次的一部分进行编辑。

## 恢复

在 Studio 中重新打开工程，先看顶部协作提示。批次尚未结束时，编辑器处于只读状态。

- **写入中断**。按[编辑器横幅](#编辑器横幅)中的说明选择校验、保留或放弃改动。
- **恢复中断**。在顶部协作提示中继续恢复。Studio 会逐个记录文件的恢复进度，重启后可接着处理。
- **批次已结束**。没有正在处理的批次时，打开 **协作记录与恢复**，或使用 CLI 的 `restore` 命令。
  如果目标文件在批次结束后有新改动，Studio 会阻止恢复，以免覆盖这些改动。

## MCP 连接

对于支持 MCP（Model Context Protocol）的 AI Agent，Studio 还提供 MCP stdio
适配器：

```json
{
  "mcpServers": {
    "gsp-editor": {
      "command": "node",
      "args": [
        "/path/to/gsp-editor-mcp.cjs",
        "/path/to/project"
      ]
    }
  }
}
```

适配器脚本可从以下位置获取：
- **已安装的应用** — `resources/gsp-editor-mcp.cjs`。
- **源码仓库** — `scripts/gsp-editor-mcp.cjs`。
- **独立下载** — [下载协作脚本包](index.md#下载)。

MCP 工具包括：

| 工具 | 用途 |
|---|---|
| `get_editor_state` | 工程状态、工具链、当前文档 |
| `get_diagnostics` | 当前场景的编译器诊断 |
| `screenshot_preview` | 捕获渲染预览 PNG |
| `wait_for_preview` | 等待预览渲染完成 |
| `select` | 按索引选择控件（需要当前文档版本） |
| `reveal` | 滚动画布以显示某个控件 |
| `begin_batch` | 开始协作会话 |
| `ready_batch` | 声明写入完成以供审查 |
| `resume_batch` | 在 `ready` 后恢复写入 |
| `finish_batch` | 验证并接受批次 |
| `cancel_batch` | 取消会话 |
| `restore_batch` | 从已完成的批次恢复文件 |

适配器与 CLI 共享经过认证的本地编辑器服务。私有 HTTP 桥接不是公共 MCP HTTP
端点。

## 协作 Skill

Studio 脚本 ZIP 和打包应用均包含 `skills/gsp-editor-collaboration/SKILL.md`。将其安装到你的 Agent Skill 目录即可使用编辑器交接和
证据检查工作流：

```sh
mkdir -p ~/.codex/skills
cp -R "/path/to/gsp-editor/skills/gsp-editor-collaboration" ~/.codex/skills/
```

## 编辑器横幅

若横幅显示 **接管已停止的批次…**，先停止 Agent 和其他写入任务，再点击该按钮。
断线或超时不代表写入已停止。点击 **已确认停止写入** 后，Studio 会捕获本批改动。

通过 `ready` 或手动接管确认写入已停止后，可选择如何处理当前批次。

- **完成并校验** — 校验工程。通过后接受改动并重新加载，校验失败则保留未结束的批次。
- **结束并保留文件** — 不经校验直接结束批次，保留磁盘上现有的工程文件。
- **恢复交接前文件** — 按快照还原源文件，并移除本批新增的文件。

若恢复或编辑器文件操作中断，只能用 **恢复交接前文件** 处理该批次。已开始的恢复会从中断处继续。

## 最佳实践

1. 始终先调用 `begin` 并等待成功后再写入文件。
2. 编辑时保留未知的 JSON 字段和已有的资源路径。
3. 在 `finish` 前使用 `ready`，以便编辑器捕获审查快照。
4. 验证失败时先检查诊断，再用 `resume` 恢复写入。修复后用新的 `requestId` 调用 `finish`。
5. 对于大规模变更，考虑使用独立的 worktree 及其自身的构建上下文。
6. 不要将工程根目录外的文件作为批次的一部分进行编辑。
