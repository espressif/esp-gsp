# ESP-GSP

[English](README.md) | 简体中文 | [在线文档](https://docs.espressif.com/projects/esp-gsp/master/zh-cn/index.html)

ESP-GSP（Espressif Graphics Scene Processor）是乐鑫为 ESP-IDF 打造的预编译 UI
框架。GSPC 把 JSON 场景和资源编译成 Bundle，同时生成 C 头文件。应用通过头文件中的
接口更新控件，运行时把 Bundle 中的界面绘制到应用提供的 ESP-LCD 显示目标。

```text
JSON + 资源 -> GSPC ─┬─ Bundle (.gspb) -> 运行时 -> 显示屏
                    └─ C 头文件        -> 应用
```

可以把 Bundle 嵌入固件，也可以在运行时加载兼容的可部署 `.gspb`。
[USB 热推示例](examples/usage/device_live_reload/README_zh.md)展示了如何移动按钮并继续使用原来的 C 回调。ESP32-C61 使用 USB 转 UART0。ESP32-C3、P4、S3、S31 默认使用原生 USB，S3 RGB 和 S31 Mosaico 也可选择 UART0。

## 主要特性

| 能力 | 说明 |
|---|---|
| 构建期 UI | 用 JSON Schema 校验场景，编译资源，生成确定性的 Bundle |
| 生成 API | 通过类型化接口访问命名控件，通过事件判断函数识别已声明的回调 |
| 嵌入式运行时 | 内存用量可配置，支持 RGB565 和 RGB888 渲染 |
| UI 能力 | 控件、布局、List、Grid、模板、导航、媒体和 Canvas |
| 输入 | 点击、拖动、滚动、滑动，以及可选的应用层双点手势 |
| 显示路径 | 支持 RGB、MIPI-DSI、SPI、QSPI，并保留软件回退路径 |
| 可视化编辑器 | ESP-GSP Studio 提供画布编辑、实时 WASM 预览、结构化场景编辑和 Agent 协作 |

## 使用条件

- **ESP-IDF 6.0** 或更高版本；ESP32-S31 使用 6.1 或更高版本。
- **Python 3.10** 或更高版本，用于运行 `esp-gsp-tools` 工具链管理器。
- 应用或 BSP 能够初始化一个 `esp_lcd` 显示目标。

## 快速体验

已有本仓库源码时，可直接按 [Hello World 示例](examples/usage/hello_world/README.md)在电脑上预览或在开发板上运行。使用已发布版本时，从 ESP Component Registry 创建示例：

<!-- gsp-version:registry-example -->
```sh
idf.py create-project-from-example "espressif/esp-gsp=1.13.0:usage/hello_world"
cd hello_world
python -m pip install -U esp-gsp-tools
```
<!-- /gsp-version:registry-example -->

支持的芯片包括 ESP32、ESP32-C2/C3/C5/C6/C61/H4、ESP32-S3、ESP32-P4 和 ESP32-S31。
其中 H4 与 S31 需要 ESP-IDF 的 `--preview` target 参数。
ESP32-S31 单核 FreeRTOS 工程会自动选择标量库。

示例自带 ESP32-C3、ESP32-C61、ESP32-S3、ESP32-P4 和 ESP32-S31 的配置文件。请选择与你的
开发板一致的配置，烧录前核对面板引脚和时序。

编译器使用当前 ESP-IDF Python 环境。如果 PATH 里已经有配套的 `gspc`，可以离线
使用；否则 CMake 会通过工具管理器自动下载。源码构建、Windows 可执行文件、版本固定和离线使用见
[编译器选择](docs/zh-cn/guide/workflow.md#编译器选择)。

## 集成到现有工程

已在用 1.12 的工程，请按[升级步骤](docs/zh-cn/guide/display.md#从-esp-gsp-112-升级)一起更新现有依赖、显示库和编译器。

首次接入 ESP-GSP 时，在 ESP-IDF 工程根目录运行以下命令。

<!-- gsp-version:dependency-command -->
```sh
idf.py add-dependency "espressif/esp-gsp^1.13.0"
python -m pip install -U esp-gsp-tools
```
<!-- /gsp-version:dependency-command -->

然后在工程根目录的 `scenes/` 中编写场景 JSON。需要从应用代码读写的元素，记得给
它加上稳定的 `name`；需要回传到应用逻辑的操作，给它设置 `callback`：

```json
{
  "screen": "main", "w": 320, "h": 240,
  "objects": [
    {"type": "progress", "parent": -1, "name": "load",
     "x": 24, "y": 80, "w": 272, "h": 18, "value": 0},
    {"type": "toggle", "parent": -1, "name": "power",
     "callback": "power_changed", "x": 128, "y": 140, "w": 64, "h": 32}
  ]
}
```

在应用组件的 CMake 中注册 Bundle：

```cmake
idf_component_register(SRCS "app_main.c" PRIV_REQUIRES esp-gsp)
gsp_add_bundle(${COMPONENT_LIB})
```

下次构建时，框架会自动完成以下工作：

1. 校验所有场景和引用的资源；
2. 编译资源，打包成一个可嵌入的 Bundle；
3. 生成 `bundle_gsp.h` 和各场景的类型化头文件；
4. 把 JSON 和资源注册为构建依赖——修改后自动重编。

生成的文件不需要提交到版本控制，也不应手动修改。

从 `gsp_bundle_config()` 和 `ESP_GSP_ESP_LCD_CONFIG_INIT()` 开始初始化，
然后调用生成的 `gsp_<scene>_<name>_*()` 函数即可。完整的集成步骤和显示启动代码见
[中文快速入门](docs/zh-cn/getting-started.md)。

## 重要运行约束

- **界面放 JSON，业务放应用**：布局和声明式行为写在 JSON 中，产品状态和阻塞操作
  放在应用任务中处理。
- **异步提交**：ESP-IDF 上的生成式设置函数是异步的。只在明确需要同步的地方调用
  `esp_gsp_flush()`。
- **先停生产者，再停框架**：调用 `esp_gsp_stop()` 前，先停掉外部数据生产者。
  框架回调中不要做阻塞操作。
- **一个 Bundle 对应一种配置**：使用统一的逻辑场景分辨率和固定的输出格式
  （RGB565 或 RGB888）。面板时序、旋转、字节序和触控映射由 BSP 负责。

## 文档

| 你想做什么 | 从这里开始 |
|---|---|
| 安装并运行第一个场景 | [中文快速入门](docs/zh-cn/getting-started.md) |
| 查看帧率、CPU 和资源数据 | [性能数据统计](docs/zh-cn/guide/performance.md) |
| 按芯片、接口和分辨率查看基准 | [硬件性能统计](docs/zh-cn/guide/hardware-benchmark.md) |
| 理解推荐的开发流程 | [工程工作流](docs/zh-cn/guide/workflow.md) |
| 用 AI Agent 编写和验证界面 | [Agent 辅助 UI 开发](docs/zh-cn/guide/agent-assisted-ui.md) |
| 安装或升级 DeepSeek Harness 插件 | [DeepSeek Harness 配置](docs/zh-cn/guide/agent-assisted-ui.md#deepseek-harness) |
| 在支持本地 MCP 的客户端检查、预览和测试 UI | [配置 GSP MCP](docs/zh-cn/guide/agent-assisted-ui.md#gsp-mcp) |
| 编写 JSON、选择字段 | [场景指南](docs/zh-cn/guide/scenes.md) 与 [字段参考](docs/zh-cn/reference/authoring.md) |
| 了解某个控件的用法 | [控件库](docs/zh-cn/components/index.md) |
| 连接应用状态 | [运行时与生成 API](docs/zh-cn/guide/runtime-api.md) |
| 配置内存和功能 | [配置模型](docs/zh-cn/configuration/index.md) 与 [Kconfig](docs/zh-cn/reference/kconfig.md) |
| 集成显示链路 | [显示集成](docs/zh-cn/guide/display.md) |
| 可视化设计和预览场景 | [ESP-GSP Studio 可视化编辑器](docs/zh-cn/editor/index.md) |
| 不用硬件就预览 | [模拟器预览](docs/zh-cn/configuration/simulator-preview.md) |
| 排查问题 | [故障排查](docs/zh-cn/configuration/troubleshooting.md) |
| 查询 C 函数声明 | [公共函数参考](docs/zh-cn/reference/api-functions.md) |

[文档入口](docs/README.md)汇总了完整的英文和中文文档。仓库还提供用于产品展示的
[场景示例](examples/scenarios/README.md)和用于性能测量的
[`benchmark`](examples/performance/benchmark/README.md)。

## 接入方式选择

- 用 GSPC 构建界面结构。需要动态界面时使用属性和模板，需要展示应用数据时使用集合
  控件，编码图片使用运行时媒体接口，连续像素流使用 Canvas。
- 双指缩放需要应用自行处理：从双触点手势中计算缩放比例，再更新目标控件或 Canvas。
- 静态标签可直接使用[从右到左的文字](docs/zh-cn/guide/scenes.md#从右到左的文字)。
  运行时更新的文字可按需启用双向排布。

## 安全问题报告

ESP-GSP 目前不在乐鑫漏洞奖励计划的范围内。欢迎通过[乐鑫产品安全页面](https://www.espressif.com/en/node/9599)
私下报告安全问题。乐鑫不承诺为此类报告提供奖金。

## 许可证

Espressif Modified MIT License，见 [LICENSE](LICENSE)。
