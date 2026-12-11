# 安装与集成

[在电脑上运行示例](#在电脑上运行示例)，可以看到 C 代码驱动的进度条。要在产品屏幕上显示自己的场景，从[集成到现有 ESP-IDF 工程](#开始之前)开始。

## 在电脑上运行示例

打开已配置 ESP32-C3 支持的 ESP-IDF 6.0 或更高版本终端，准备 Python 3.10+、
CMake 3.20+ 和本机 C11 编译器。从 Component Registry 创建示例：

<!-- gsp-version:registry-example -->
```sh
idf.py create-project-from-example "espressif/esp-gsp=1.12.2:usage/hello_world"
cd hello_world
python -m pip install -U esp-gsp-tools
```
<!-- /gsp-version:registry-example -->

在示例目录中选择支持的目标芯片以安装工程依赖，再启动本机模拟器。无需连接开发板。

```sh
idf.py set-target esp32c3
python managed_components/espressif__esp-gsp/tools/sim_bridge/run.py --project pc
```

已有解压后的组件和工具管理器时，可在组件根目录直接运行
`python tools/sim_bridge/run.py --project examples/usage/hello_world/pc`。这个本机构建使用 CMake 和 C 编译器。

浏览器中会显示每 250 ms 更新一次的进度条。模拟器运行与固件相同的 C 定时器和控件更新函数。
只想预览场景或在无窗口环境中截图时，见[模拟器参考](reference/simulator.md)。

## 开始之前

集成到现有工程时，先在当前终端导出 ESP-IDF 6.0 或更高版本，ESP32-S31 使用
6.1 或更高版本。根据屏幕选择场景尺寸和像素格式。BSP 提供显示目标
`esp_display_present_target_config_t`。如果使用触摸，还需提供与逻辑画面方向一致的
`esp_lcd_touch_handle_t`。

## 添加组件

在工程根目录运行：

<!-- gsp-version:dependency-command -->
```sh
cd /path/to/your/esp-idf-project
idf.py add-dependency "espressif/esp-gsp^1.12.2"
```
<!-- /gsp-version:dependency-command -->

也可以在 `main/idf_component.yml` 中声明同一依赖：

<!-- gsp-version:dependency-manifest -->
```yaml
dependencies:
  espressif/esp-gsp: "^1.12.2"
```
<!-- /gsp-version:dependency-manifest -->

开发本地组件时，使用 `override_path` 选择源码目录：

<!-- gsp-version:local-override -->
```yaml
dependencies:
  espressif/esp-gsp:
    version: "^1.12.2"
    override_path: /absolute/path/to/esp-gsp
```
<!-- /gsp-version:local-override -->

ESP32-S31 的 Registry 预编译包需要双核 FreeRTOS。在 `idf.py menuconfig` 中
取消勾选 **Run FreeRTOS only on first core**（`CONFIG_FREERTOS_UNICORE`）即可使用该包。
如果工程必须使用单核，请按上面的方式选择 ESP-GSP 源码。PIE 只在 Core 1 可用，
单核源码构建会用标量实现处理原本由 PIE 加速的渲染操作。
如果旧的源码构建缓存了 `ESP_GSP_BUILD_PREBUILT=ON`，可传入一次
`-D ESP_GSP_BUILD_PREBUILT=OFF`，或使用新的构建目录。

## 安装编译器管理工具

```sh
python -m pip install -U esp-gsp-tools
```

CMake 通过工具管理器下载并缓存组件 `.gspc_version` 指定的编译器。
离线构建和工程版本固定方式见[编译器选择](guide/workflow.md#编译器选择)。

## 编写第一个场景

在工程根目录创建 `scenes/main.json`。这个场景包含进度条和开关，无需字体或图片。

```json
{
  "screen": "main",
  "w": 320,
  "h": 240,
  "screen_bg": "#101820",
  "objects": [
    {
      "type": "progress",
      "parent": -1,
      "name": "load",
      "x": 40,
      "y": 96,
      "w": 240,
      "h": 24,
      "value": 30,
      "fg_color": "#4CC9F0"
    },
    {
      "type": "toggle",
      "parent": -1,
      "name": "power",
      "x": 128,
      "y": 164,
      "w": 64,
      "h": 32,
      "fg_color": "#4361EE",
      "callback": "power_changed"
    }
  ]
}
```

`name` 让应用可以读写控件，`callback` 声明交给应用处理的事件。
添加字体或图片时，使用相对于场景文件的路径。更多完整示例见[控件库](components/index.md)。

## 在工程构建中编译场景

在 `main/CMakeLists.txt` 中注册 Bundle：

```cmake
idf_component_register(
    SRCS "app_main.c"
    PRIV_REQUIRES esp-gsp)

gsp_add_bundle(${COMPONENT_LIB})
```

默认按文件名排序编译 `scenes/*.json`，将场景和资源嵌入 RGB565 Bundle，并生成
`bundle_gsp.h` 和各场景头文件。其他像素格式、场景路径和 Bundle 名称见[构建配置](reference/configuration.md)。

## 首次启动前：任务栈与 CRC 校验

启动 ESP-GSP 的任务也负责校验 Bundle。示例设置
`CONFIG_ESP_MAIN_TASK_STACK_SIZE=20480`。若从自建任务启动 UI，为该任务预留同等栈空间。
缩减前，使用产品的字体、解码器和日志配置测量 `uxTaskGetStackHighWaterMark()`。

默认保留 Bundle CRC 校验。只有其他可信机制已校验资源时才使用 `disable_bundle_crc`。
如启动卡顿，保留任务看门狗并排查原因。

## 启动 ESP-GSP

传入 BSP 的显示目标和可选的触控句柄，启动 Bundle 并连接应用状态与事件：

```c
#include "esp_gsp_esp_lcd.h"
#include "bundle_gsp.h"

static void on_ui_event(esp_gsp_handle_t ui,
                        const esp_gsp_event_t *event,
                        void *user_ctx)
{
    (void)ui;
    (void)user_ctx;
    if (gsp_main_event_is_power_changed(event)) {
        /* 通知应用任务，不要在回调中阻塞。 */
    }
}

void app_main(void)
{
    esp_display_present_target_config_t display;
    ESP_ERROR_CHECK(board_display_init(&display));

    esp_lcd_touch_handle_t touch = NULL;
    (void)board_touch_init(&touch); /* 可选。 */

    esp_gsp_config_t app = gsp_bundle_config();
    esp_gsp_esp_lcd_config_t lcd = ESP_GSP_ESP_LCD_CONFIG_INIT();
    lcd.display = display;
    lcd.touch = touch;

    esp_gsp_handle_t ui;
    ESP_ERROR_CHECK(esp_gsp_esp_lcd_start(&app, &lcd, &ui));
    ESP_ERROR_CHECK(esp_gsp_on_event(ui, on_ui_event, NULL));
    ESP_ERROR_CHECK(gsp_main_load_set_value(ui, 60));
}
```

将 `board_display_init()` 和 `board_touch_init()` 替换为产品 BSP 的初始化函数。
面板配置、帧缓冲、旋转、字节序和触控映射可参考[例程硬件配置](../../examples/common/hw_init)。

## 构建、烧录并查看 API

以 ESP32-P4 为例：

```sh
idf.py set-target esp32p4
idf.py build
```

选择实际开发板的目标芯片，ESP32-H4 和 ESP32-S31 使用
`idf.py --preview set-target <target>`。确认面板引脚、时序与开发板一致后，运行
`idf.py -p PORT flash monitor`，将 `PORT` 换成开发板串口。

构建后，打开 `bundle_gsp.h` 查看当前场景的控件操作和事件函数。示例中，
`gsp_main_load_set_value()` 更新进度条，`gsp_main_event_is_power_changed()` 识别开关事件。

## 工程可选设置

若要单独固定本工程的编译器版本，可在工程根目录创建 `.gspc_version`：

<!-- gsp-version:compiler-pin -->
```sh
python -c "from pathlib import Path; Path('.gspc_version').write_text('0.13.0\n', encoding='utf-8')"
idf.py build
```
<!-- /gsp-version:compiler-pin -->

工程版本标记优先于组件标记，显式设置的 `GSPC_EXECUTABLE` 优先级最高。
升级组件后，请核对工程固定版本是否仍然兼容。见[兼容性说明](reference/compatibility.md)。

若编译器报告容量不足，打开 `idf.py menuconfig` 并进入 `Component config -> ESP-GSP`。
容量与内存设置见 [Kconfig 指南](reference/kconfig.md)，应用状态、事件与资源的日常开发见[工程工作流](guide/workflow.md)。
