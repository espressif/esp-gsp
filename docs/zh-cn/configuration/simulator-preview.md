# 模拟器预览与测试

烧录前，先用模拟器回答三个问题：场景能否编译、首帧是否正确、输入流程是否符合预期。
编写界面时使用浏览器预览，CI 中使用无窗口运行；涉及应用状态时，再使用 API 或 Backend。
面板时序、颜色、触控映射和性能仍需在开发板上确认。

完整的命令行、API 和后端参考请参阅[模拟器参考](../reference/simulator.md)。

## 准备模拟器

通过 `esp-gsp-tools` 工具链管理器获取模拟器：

```sh
python -m pip install -U esp-gsp-tools
python -m gsp.execute --version '<ESP-GSP version>' sim --capabilities
```

`<ESP-GSP version>` 取自 `idf_component.yml` 的 `version` 字段。也可以设置
`GSP_SIM_EXECUTABLE` 环境变量指向已有的可执行文件。获取方式详见
[模拟器参考 — 获取模拟器](../reference/simulator.md#获取模拟器)。

下文命令使用 `gsp_sim_host` 代表模拟器。通过管理器调用时替换为
`python -m gsp.execute --version '<ESP-GSP version>' sim`。

## 交互式浏览器预览

### 一条命令预览与热重载（推荐）

无需手工打包或配置 ESP-IDF 工程，直接用组件自带的 `sim_bridge/run.py` 预览任意场景，并支持保存自动热重载：

```sh
python managed_components/espressif__esp-gsp/tools/sim_bridge/run.py \
  --scenes scenes/main.json --watch
```

修改 `scenes/main.json` 或其引用的图片、字体、组件后，工具会自动重编并在同一浏览器地址刷新画面；若修改存在语法错误，终端会打印报错并保留当前画面直到修正。
需要预览多语言或 RTL 排版时，可直接传入 `--i18n i18n.json --locale ar`（修改翻译文件同样会触发 `--watch` 自动重载）。
需要无窗口快速截屏时，改用 `--headless --dump final.png` 即可。

### 手动打包与启动

如果需要直接控制底层命令，也可以先用 GSPC 打包[快速开始中的场景](../getting-started.md#编写第一个场景)，再手动启动模拟器：

```sh
gspc pack scenes/main.json --deployable -o app.gspb
gsp_sim_host --bundle app.gspb --frames 0
```

离线环境可以把配套的 `gspc` 和 `gsp_sim_host` 放在同一目录并设置环境变量 `GSP_TOOLS_DIR`，构建与预览均会自动发现。

宿主将预览 URL 输出到 stderr；在浏览器中打开该地址，可使用：

- 实时 Canvas 渲染模拟画面；
- 鼠标点击和拖拽映射为指针输入；
- 25 %–400 % 缩放；
- 场景导航按钮（◀ ▶ ↺）；
- 分标签的日志面板，显示回调事件和运行时输出。

在编写场景时使用此模式，可以实时查看布局变化、动画和导航效果，无需 Target 构建。
关闭浏览器不会停止宿主；按 Ctrl-C 或通过控制 API 发送 `quit` 退出。

## Headless 测试与截图

用于 CI 或自动化检查时，不启动浏览器，运行结束后保存最后一帧画面：

```sh
gsp_sim_host --bundle app.gspb --headless \
    --frames 3 --dump final.png --dump-format png
```

添加脚本化输入以验证交互路径：

```sh
gsp_sim_host --bundle app.gspb --headless \
    --tap 160 120 --wait 5 --tap 80 200 \
    --dump result.png --dump-format png
```

脚本化的 `--tap`、`--drag` 和 `--wait` 操作按出现顺序执行。更复杂的序列建议使用
API 通道。

## 多模拟器实例

同一台机器上运行多个模拟器时，建议手动指定互不相同的端口，不要依赖自动分配。
按需明确设置 `--visual-listen`、TCP `--api-listen` 和 `--backend-listen`，并记录每个
端点对应的 Bundle 和工程。

如果抓取的模拟器图片与预期场景差异很大，应先核对连接端点与 Bundle，再排查 UI。
此时可能仍有其他模拟器在运行，包括由非当前工程启动的实例。

## 复用 C UI 业务代码

已安装的 ESP-GSP 组件包含 `tools/sim_bridge`，可把 UI 业务 `.c` 与原生兼容库一起编译为
sim_host 默认加载的 Backend 动态库，并同时生成可选的 Socket 可执行文件。业务代码
继续使用 `esp_gsp.h` 和 gspc 生成的组件 API；Python 只负责构建与启动。

准备 Python 3.10+、CMake 3.20+、本机 C11 编译器和 `esp-gsp-tools`。
IDF 工程解析 ESP-GSP 依赖后（例如执行 `idf.py reconfigure`），在应用根目录运行
组件附带的示例：

```sh
python -m pip install -U esp-gsp-tools
python managed_components/espressif__esp-gsp/tools/sim_bridge/run.py \
  --project managed_components/espressif__esp-gsp/examples/usage/hello_world/pc
```

Windows 使用开发者终端和 `C:/path/to/tool.exe` 路径。原生构建不要求激活 ESP-IDF
环境，也不需要编译器或模拟器的实现源码。启动器在两种模式下都通过 `--ready-file`
确认宿主就绪。宿主支持动态 Backend ABI 1 和动态库加载时，启动器使用 Backend 动态库。
宿主报告 `dynamic_backend_loader_supported: false` 时，启动器会自动使用 Socket Backend。

接入自己的 C UI 代码时，按[bridge CMake 示例](../../../tools/sim_bridge/README.md#add-your-own-application)
创建 `pc/` 工程，再使用 `--project pc`。启动器自动调用 `python -m gsp.execute`：
GSPC 版本取应用根目录的 `.gspc_version`，没有则取组件中的标记；模拟器 `sim`
版本取组件 `idf_component.yml` 的 `version`。首次使用自动下载、校验并缓存预编译工具。
`--gspc` / `GSPC_EXECUTABLE`、`--host` / `GSP_SIM_EXECUTABLE` 可覆盖可执行文件；
`--sim-version` / `GSP_SIM_VERSION` 只覆盖管理器选择的模拟器版本。
`--component-dir` / `ESP_GSP_COMPONENT_DIR` 可指定其他已安装组件。
默认构建输出在当前工作目录的 `build/` 下，不写入 `managed_components`。
使用解压后的组件时调整组件路径即可，不需要源码仓库。

CMake 将场景以 `--deployable` 打包，在同次构建中生成匹配的 `bundle_gsp.h`，并构建
两种 Backend。启动器默认把动态库加载进 sim_host、打开浏览器并在退出时停止会话；
动态库内嵌的 ESP-GSP 版本及其 Backend ABI 必须与 sim_host 精确匹配。加
`--socket-backend` 可改用独立进程和回环 TCP。`--headless --duration 3` 可进行限时
无窗口运行；`build.py` 使用相同构建参数但不启动。宿主就绪不表示业务初始化完成。

示例的分层如下：

- `hello_world/main/hello_ui.c`：设备与 PC 共用的定时更新逻辑。
- `hello_world/main/app_main.c`：仅设备端的面板、触控与 GSP 启动。
- `hello_world/pc/platform_pc.c`：PC 生命周期入口。
- `benchmark/pc`：直接复用已经拆分的 `main/bench_workload.c`，演示查询和动画，
  不包含完整硬件性能测试。
- `sim_bridge_media/pc`：可移植 List/Grid binder、QOI 图片和 Canvas 离屏绘制；
  使用同一启动命令替换 project 路径即可运行。

默认动态库和 Socket 可执行文件入口会在 `gsp_bridge_app_init()` 返回后持续处理
事件和定时器，业务代码无需自行调用 `gsp_sim_bridge_poll()`。初始化和回调应尽快返回。
如果改用自定义 `open/poll/close` 入口，就必须在 Backend 线程中持续轮询，**没有输入时
也不能停止**。`open()` 不会启动后台事件派发线程。阻塞式命令读取会让点击回调等到
下一次输入才执行，即使宿主仍在绘制画面。应使用非阻塞输入，或让输入线程通过队列
把命令交给 Backend 线程执行。参见[自定义入口示例](../../../tools/sim_bridge/README.md#custom-entry-point-keep-the-event-loop-running)。

移植自己的工程时，先把驱动、RTOS 任务和硬件服务隔离到应用 HAL/PC Mock。
第一版要求所有 GSP 调用在同一个 Backend 业务线程中执行；回调内可以同步调用
已支持 API，工作线程需经应用队列交接数据。支持范围包括常用状态读写、标量属性、
动画、事件、定时器和部分导航。报告 `capabilities.bridge_media_version: 1` 的宿主
还支持原生动态 List/Grid binder、PNG/JPEG/QOI COPY 图片以及 Canvas push/draw。
binder 可同步更新行；Canvas 回调仍先画完整本地离屏缓冲，支持时小脏区使用紧凑
patch 传输，大改动使用全帧。时机与分块方式
不同于设备端，回调内的 GSP 状态写入会被拒绝。进入场景时需重新注册 draw callback。
`capabilities.bridge_image_version: 1` 进一步支持图片 BORROW/TAKE、完成/释放
回调和缓存键。传输仍会复制；原生输入保留到 GSP 释放或本地会话关闭。
`canvas_try_push*` 不执行网络 I/O，立即返回本地 8 帧队列的接收结果；满队列返回
TIMEOUT 且不转移所有权。已接收缓冲应保持不可改写直到 release；poll 或后续同步
RPC 执行上传，release 不表示宿主接受或呈现。`capabilities.bridge_fence_version: 1`
支持 `esp_gsp_flush` 等待宿主渲染尝试，但不等待动画、图片解码或浏览器呈现。
应先 poll 完成本地待上传/待绘制的 Canvas 工作，否则 flush 返回 INVALID_STATE。
超时不取消栅栏，后续 poll/RPC 继续处理应答。
共享头文件中未实现的函数会在链接时失败。

完整 CMake 接入接口、生命周期与限制见组件中的
[bridge README](../../../tools/sim_bridge/README.md)，协议说明见[模拟器参考](../reference/simulator.md)。

## API 驱动自动化

启用 JSON-RPC 控制通道以进行编程控制：

```sh
gsp_sim_host --bundle app.gspb --frames 0 --api-enable \
    --api-json app_gsp.api.json
```

然后从任意 JSON-RPC 客户端驱动模拟器。典型验证流程：

1. `capabilities` — 确认画面尺寸、场景数和 `named_api`。
2. `list_objects` / `inspect_object` — 发现当前场景中的目标对象。
3. `tap_object` / `set_property` — 按名注入输入或设置状态。
4. `wait_component` — 检查 `capabilities.wait_component_version` 后，等待
   PageFlow/Drawer 静止并达到预期值；`wait` 仅数帧，不保证动画完成。
5. `screenshot` — 截图保存结果。
6. `quit` — 关闭模拟器。

通道支持 stdio（默认）、回环 TCP 和 Unix 套接字。当自动化需要独占输入且浏览器
预览同时打开时，设置 `--input-mode api-exclusive`。
sidecar 必须与 bundle 来自同一次编译；没有 sidecar 时使用坐标输入和数值 bind。

## 带后端的全栈模拟

为同时测试应用逻辑和 UI，连接应用后端：

```sh
gsp_sim_host --bundle app.gspb --frames 0 \
    --backend-listen tcp://127.0.0.1:8684 \
    --backend-required --api-enable
```

后端在用户操作 UI 时接收 `callback` 通知，并通过 `set_text`、`set_value`、
`drawer_open`、`page_flow_set_page`、`list_snap` 和 `goto_scene` 等方法驱动画面更新。
启用 Backend 后，应用状态写入和场景导航均由 Backend 专属：浏览器控件和 API 调用
不能绕过业务后端。
API 通道仍可执行输入、按名检查、等待和截图；状态写入与 `goto_scene` 必须由
Backend 发送。

如果要复用设备端 C 业务逻辑，建议把 LCD、touch、GPIO、Wi-Fi、NVS 和 FreeRTOS
初始化隔离在平台层。业务层保留 timer、`esp_gsp_on_event()` 和 `esp_gsp_*` UI
调用；组件附带的 `sim_bridge` 使用本机 C 编译器及自动选择的预编译工具构建。
原生库将异步 `list_bind` 和带令牌校验的 `row_publish` 转接为本地 C
binder，PNG/JPEG/QOI 图片与完整 Canvas 帧使用 COPY 型二进制上传；宿主渲染任务
不会等待 Backend 回调。Canvas Direct Draw 在 PC 事件循环中先离屏绘制再上传。
上传成功只表示接受，不代表完成解码或渲染；Canvas push 成功时在返回前调用提供的
释放回调，与设备端延迟释放不同。所有权、未支持 API 和令牌生命周期见桥接库 README
与模拟器参考。

此模式适合验证数据绑定、事件处理和多场景流转，无需目标硬件。

## 选择合适的模式

| 目标 | 推荐方式 |
|---|---|
| 可视化编写和布局迭代 | 交互式浏览器预览 |
| CI 中的快速渲染检查 | Headless + `--dump` |
| 交互回归测试 | Headless + `--tap` / `--drag` 脚本 |
| 复杂自动化或 AI agent 测试 | API 通道（`--api-enable`） |
| 端到端应用逻辑验证 | 后端 + API 通道 |

## 在开发板上运行

模拟器适合在烧录前检查布局、文字和交互。烧录后检查面板接线、显示方向、字节序、
触控映射和性能；具体步骤见[显示集成](../guide/display.md)。
