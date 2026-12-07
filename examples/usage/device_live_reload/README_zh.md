# 通过 USB 更新真机界面

[English](README.md)

首次烧录固件后，修改场景并通过 USB 推送新的 `.gspb`，就能移动屏幕上的按钮，继续使用原来的 C 回调。复位开发板后，屏幕会恢复固件内置的布局。

## 首次烧录

使用支持目标芯片的 ESP-IDF 6.x 和带 PSRAM 的开发板，通过数据线连接板上的**原生 USB Serial/JTAG** 接口。按屏型选择下表中的场景，四种配置均使用 RGB565。

| IDF 目标 | 屏幕与触摸 | 要修改的场景 | 按钮 `x` 的改法 |
|---|---|---|---|
| `esp32p4` | P4 v3.1，EK79007 DSI 1024×600，GT911 | [preview.json](scenes/preview.json) | 160 → 600 |
| `esp32s3` | ST77916 QSPI 360×360，CST816S（默认） | [preview_360.json](scenes/preview_360.json) | 40 → 176 |
| `esp32s3` | LCD-EV SUB3 RGB 800×480，GT1151 | [preview_800.json](scenes/preview_800.json) | 100 → 460 |
| `esp32s31` | CO5300 QSPI 480×480，CST9217 | [preview_480.json](scenes/preview_480.json) | 50 → 256 |

换用其他开发板时，请核对 `hw_init` 中的屏幕和触摸引脚、`sdkconfig.defaults.<target>` 中的 PSRAM 设置，以及 USB 接口的实际接线。S31 并行 RGB 配置用原生 USB 引脚 GPIO33/34 传输 LCD 数据。

在 ESP-IDF 终端中进入示例目录。
如果示例提取自组件包，且尚未指定配套的 GSPC，可用 `python -m pip install esp-gsp-tools` 安装编译器管理工具。

1. 运行 `python -m serial.tools.list_ports -v` 查找端口。在 Linux 上通常显示为 **USB JTAG/serial debug unit**。如果连着多块板，按 USB 序列号区分。
2. 在当前终端将 `PORT` 设为查到的端口。例如 Linux 用 `PORT=/dev/ttyACM0`，macOS 用 `PORT=/dev/cu.usbmodem101`，Windows PowerShell 用 `$PORT = 'COM5'`。烧录或推送前先关闭占用该端口的串口监视器。

```sh
idf.py set-target esp32p4
```

S3 将目标改为 `esp32s3`。S31 使用 ESP-IDF 6.1 或更高版本，运行 `idf.py --preview set-target esp32s31`，
后续 `idf.py` 命令（包括烧录）也加上 `--preview`。使用 S3 LCD-EV SUB3 时，烧录前还需运行
`idf.py menuconfig`，在 **Example HW Init → Example board/display profile** 中选择 **16-bit RGB 800x480**。

```sh
idf.py -p "$PORT" flash
```

启动后，屏幕左侧应出现 **Count taps** 按钮。

## 移动按钮并推送

打开所选屏型对应的场景，按表中示例修改按钮的 `x`，保留回调名 `count_tap`。资源包的尺寸和像素格式应与屏幕匹配。每个包最大 2 MiB，接收时需要在当前界面运行的同时为新包留出足够的空闲 PSRAM。

**首次推送。** 三个系统都可以用以下命令复用固件构建时的编译器和工程配置。

```sh
cmake --build build --target __idf_main_gsp_bundle
python push.py --port "$PORT" build/esp-idf/main/gsp_gen_bundle/bundle.gspb
```

按钮应移到屏幕右侧。DSI/RGB 屏返回 `FRAME <包 ID>`，表示已确认新包的首次帧缓冲刷新。QSPI 屏返回 `TRANSFER <包 ID>`，表示首帧已传输到面板。可以在屏幕上核对显示效果。

**加快后续调试。** 使用示例默认的 RGB565 配置时，可以直接调用固件构建所用的 GSPC。如果它在 PATH 中，使用下方的 `gspc` 即可。如果已设置 `GSPC_EXECUTABLE`，请将 `gspc` 换成 `"$GSPC_EXECUTABLE"`（Bash/zsh）或 `& $env:GSPC_EXECUTABLE`（PowerShell）。


```sh
gspc pack scenes/preview.json --platform-soc esp32p4 --psram --deployable -o build/preview.gspb
python push.py --port "$PORT" build/preview.gspb
```

上面的直接打包命令以 P4 为例。使用 S3 或 S31 时，把场景路径和 `--platform-soc` 的值一起换成表中对应项。

如果在远程电脑或容器内构建，可将生成的 `.gspb` 和 `push.py` 复制到连接开发板的电脑。推送只需 Python 3.8+ 和 pySerial（`python -m pip install pyserial`）。

### 推送失败时

- `Timed out waiting for READY` 表示设备未应答。确认示例已经启动。如果板上还有 USB 转串口桥，请在 `PORT` 中选择原生 USB Serial/JTAG 对应的端口。
- `ERR timeout` 表示传输停滞了两秒，当前界面仍可用。重新连接后再次推送即可。

## 验证触摸回调（可选）

```sh
python -m serial.tools.miniterm --echo --eol LF "$PORT" 115200
```

输入 `INFO`，点一次移到右侧的按钮，再次输入 `INFO`。两次回复的格式都是 `INFO <包 ID> <点击次数>`。包 ID 应与推送回执一致，第二次的点击次数应增加 1。下次推送前按 **Ctrl+]** 退出串口终端。
