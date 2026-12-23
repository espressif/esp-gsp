# 通过 USB 更新真机界面

[English](README.md)

首次烧录固件后，修改场景并通过 USB 推送新的 `.gspb`，就能移动屏幕上的按钮，继续使用原来的 C 回调。复位开发板后，屏幕会恢复固件内置的布局。

## 首次烧录

使用支持目标芯片的 ESP-IDF 6.x。C61 连接 **CP2102N USB 转串口**，其他板默认连接**原生 USB Serial/JTAG**。按屏型选择场景，所有配置均使用 RGB565。

| IDF 目标 | 屏幕与触摸 | 要修改的场景 | 按钮 `x` 的改法 |
|---|---|---|---|
| `esp32c3` | GC9A01 SPI 240×240 旋钮板，4 MB Flash，无 PSRAM | [preview_240.json](scenes/preview_240.json) | 容器内的 `x` 14 → 44，`w` 140 → 110 |
| `esp32c61` | ST77926 QSPI 320×480，集成触摸，8 MB Flash / 2 MB PSRAM | [preview_320x480.json](scenes/preview_320x480.json) | 16 → 160 |
| `esp32p4` | P4 v3.1，EK79007 DSI 1024×600，GT911 | [preview.json](scenes/preview.json) | 160 → 600 |
| `esp32s3` | ST77916 QSPI 360×360，CST816S（默认） | [preview_360.json](scenes/preview_360.json) | 40 → 176 |
| `esp32s3` | LCD-EV SUB3 RGB 800×480，GT1151 | [preview_800.json](scenes/preview_800.json) | 100 → 460 |
| `esp32s31` | CO5300 QSPI 480×480，CST9217 或 CST9220 | [preview_480.json](scenes/preview_480.json) | 50 → 256 |

新版 Mosaico 的 QSPI 时钟和复位分别接 GPIO42 和 GPIO44。设好目标芯片后，运行 `idf.py --preview menuconfig`，在 **Example HW Init** 下启用 **Use revised Mosaico LCD and CST9220 touch wiring**。此时触摸 SDA/SCL 使用 GPIO56/3。默认接线的时钟和复位是 GPIO44/42，CST9217 使用 GPIO0/1。

S3 LCD-EV SUB3 和 S31 Mosaico 默认使用原生 USB。若接在 USB 转串口上，请先选择屏型，将 **Channel for console output** 设为 **None**，再启用 **GSP device live reload → Send previews over UART0**。UART0 波特率为 460800，S3 RGB 使用 GPIO43/44（TX/RX），S31 使用 GPIO58/59。每次推送都加 `--uart`。S3 QSPI 的背光占用 GPIO44，请使用原生 USB。

C61 支持 0° 和 180° 旋转。保留控制台 **None**，UART0（TX 11、RX 10）专供推送，使用 460800 波特率、8N1、无流控。等屏幕显示 **Count taps** 后再打开端口。推送时加 `--uart`，脚本先释放 RTS，再释放 DTR，避免 CP2102N 打开串口时复位并丢失当前预览。

换用其他开发板时，请核对 `hw_init` 中的屏幕和触摸引脚、`sdkconfig.defaults.<target>` 中的 PSRAM 设置，以及 USB 接口的实际接线。S31 并行 RGB 配置用原生 USB 引脚 GPIO33/34 传输 LCD 数据。

在 ESP-IDF 终端中进入示例目录。
如果示例提取自组件包，且尚未指定配套的 GSPC，可用 `python -m pip install esp-gsp-tools` 安装编译器管理工具。

1. 运行 `python -m serial.tools.list_ports -v` 查找端口。在 Linux 上，UART0 选择 CP2102N（通常是 `/dev/ttyUSB0`），原生 USB 选择 **USB JTAG/serial debug unit**。如果连着多块板，按 USB 序列号区分。
2. 在当前终端将 `PORT` 设为查到的端口。例如 Linux 用 `PORT=/dev/ttyACM0`，macOS 用 `PORT=/dev/cu.usbmodem101`，Windows PowerShell 用 `$PORT = 'COM5'`。烧录或推送前先关闭占用该端口的串口监视器。

```sh
idf.py set-target esp32p4
```

C3、C61 和 S3 分别将目标改为 `esp32c3`、`esp32c61` 和 `esp32s3`。S31 使用 ESP-IDF 6.1 或更高版本，运行 `idf.py --preview set-target esp32s31`，
后续 `idf.py` 命令（包括烧录）也加上 `--preview`。使用 S3 LCD-EV SUB3 时，烧录前还需运行
`idf.py menuconfig`，在 **Example HW Init → Example board/display profile** 中选择 **16-bit RGB 800x480**。
再按 `/` 搜索 `ESP32S3_DATA_CACHE_LINE_64B`，将 **Data cache line size** 设为 **64 Bytes**，
使 RGB 帧缓冲按 64 字节对齐。默认的 QSPI 配置无需此项调整。

```sh
idf.py -p "$PORT" flash
```

启动后，C3 的设置卡片会出现 **Apply** 按钮。其余屏幕左侧会出现 **Count taps** 按钮。

## 移动按钮并推送

打开所选屏型对应的场景，按表中示例修改按钮的位置，保留回调名 `count_tap`。资源包的尺寸和像素格式应与屏幕匹配。C3 用内部 RAM 接收，单包上限 32 KiB。其余配置用 PSRAM 接收，C61 单包上限 512 KiB，其他板为 2 MiB。切换期间需要同时为当前包和新包留出空间。

**首次推送。** 三个系统都可以用以下命令复用固件构建时的编译器和工程配置。

```sh
cmake --build build --target __idf_main_gsp_bundle
```

**UART0（C61、启用串口的 S3 RGB 或 S31）**

```sh
python push.py --uart --port "$PORT" build/esp-idf/main/gsp_gen_bundle/bundle.gspb
```

**原生 USB Serial/JTAG 开发板**

```sh
python push.py --port "$PORT" build/esp-idf/main/gsp_gen_bundle/bundle.gspb
```

按钮应向右移动。新界面启动后，设备先返回 `ACTIVE <包 ID>`。上传以同一包 ID 的首帧回执为准。显示后端用 `FRAME` 确认帧缓冲已呈现，或用 `TRANSFER` 确认已完成面板传输。可以在屏幕上核对显示效果。

**加快后续调试。** 先构建一次默认 RGB565 固件，确保字体已就绪。之后可直接用同一版本的 GSPC。如果它在 PATH 中，使用下方的 `gspc` 即可。如果已设置 `GSPC_EXECUTABLE`，请将 `gspc` 换成 `"$GSPC_EXECUTABLE"`（Bash/zsh）或 `& $env:GSPC_EXECUTABLE`（PowerShell）。
如果固件构建使用 `esp-gsp-tools`，请将下方的 `gspc` 换成 `python -m gsp.execute --version 0.14.0 gspc`。


```sh
gspc pack scenes/preview.json --platform-soc esp32p4 --psram --deployable -o build/preview.gspb
python push.py --port "$PORT" build/preview.gspb
```

上面的直接打包命令以 P4 为例。使用 S3 或 S31 时，把场景路径和 `--platform-soc` 的值一起换成表中对应项。使用 UART0 时还需加 `--uart`。C61 使用以下命令。

```sh
gspc pack scenes/preview_320x480.json --platform-soc esp32c61 --psram --deployable -o build/preview.gspb
python push.py --uart --port "$PORT" build/preview.gspb
```

C3 按以下命令打包并读取逐页资源账本。32 KiB 是示例的 Bundle 上传上限，App 分区余量和内部堆需要在设备上分别核对。

```sh
gspc pack scenes/preview_240.json --platform-soc esp32c3 --deployable --api-header build/preview.h -o build/preview.gspb
gspc verify --context build/preview.context.json --budget-flash 32768
```

ESP32-C3 GC9A01 样板使用 4 MB Flash 的大单 App 分区，配置无 PSRAM。
实测 App 占用 1,028,800 / 1,536,000 B，余量 507,200 B。单个 USB Bundle 上限为 32 KiB。
实板连续替换两份 4,880 B 的 Bundle 后，内部堆低水位为 152,456 B，最大连续空闲块为 114,688 B。
修改工程后可用 `idf.py build` 的分区报告复核 App 余量，并通过 C3 USB 协议发送 `HEAP`，
按顺序读取当前空闲、低水位和最大连续空闲块。

推送经 WASM 验收的 Bundle 时，将 `gsp_verify_interaction` 的结构化结果保存为 `verified-interaction.json`。使用 ESP-IDF 构建时，将下方的 `build/preview.gspb` 换成报告中的 `artifacts.bundle` 路径。使用 UART0 时，在 `verified` 后加上 `--uart`。

```sh
python push.py verified --port "$PORT" --verify-report verified-interaction.json build/preview.gspb
```

Agent 工作流使用 `verified` 命令。该命令要求提供报告，并在打开串口前检查交互是否通过、Bundle 字节是否与报告中的 SHA256 一致。

C3 示例可在 `verified` 命令中加上 `--c3-preview-reference approved.png`。生成报告时，验收 `counter` / `count_tap`，把 `reference_png` 指向已批准的 240×240 PNG，并设置 `budget_flash_bytes: 32768`。发送前会确认完整首帧与参考图一致，且同一个 Bundle 通过包体预算。

如果在远程电脑或容器内构建，可将生成的 `.gspb` 和 `push.py` 复制到连接开发板的电脑。推送只需 Python 3.8+ 和 pySerial（`python -m pip install pyserial`）。

### 推送失败时

- 发送器先读 `CAPS <最大字节数>`，按当前设备的接收上限预检。实际分配还受可用堆和最大连续块影响。
- 收不到 `CAPS` 或 `READY` 时，先关闭串口监视器。使用 UART0 时请核对串口和 `--uart` 参数。使用原生 USB 时请选择 USB Serial/JTAG。
- `ERR timeout` 表示传输停滞了两秒，当前界面仍可用。重新连接后再次推送即可。
- `ERR display` 表示某个场景的逻辑宽高或像素格式与内置界面不同。设备会在暂停当前界面前拒绝这个包。请按上表核对所有场景，重新打包。
- `ERR activate` 表示启动或替换失败。收到 `ACTIVE` 后再收到 `ERR first-frame`，表示首帧确认失败，设备已尝试恢复内置界面。后缀 `builtin <包 ID>` 表示内置界面已恢复并安排重绘，`retained <包 ID>` 表示应用句柄仍保留，`no-ui` 表示当前没有激活界面。必要时复位回到内置界面。
- 发送 `STATUS` 可查看当前包 ID 及 `FRAME`、`TRANSFER` 或 `unconfirmed` 状态。串口丢失最终回执时可用它核对。

## 验证触摸回调（可选）

这一节适用于带触摸控制器的板卡。C3 旋钮板的按钮回调可通过 WASM 输入回放验证。UART0 使用
`python -m serial.tools.miniterm --dtr 0 --rts 0 --echo --eol LF "$PORT" 460800`。
原生 USB 使用以下命令。

```sh
python -m serial.tools.miniterm --echo --eol LF "$PORT" 115200
```

输入 `INFO`，点一次移到右侧的按钮，再次输入 `INFO`。两次回复的格式都是 `INFO <包 ID> <点击次数>`。包 ID 应与推送回执一致，第二次的点击次数应增加 1。下次推送前按 **Ctrl+]** 退出串口终端。
