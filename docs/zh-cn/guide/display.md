# 显示集成

## 从 ESP-GSP 1.12 升级

ESP-GSP 1.12.2 使用 Present 1.x。Present 2.x 改动了显示配置的字段位置。
旧版预编译库搭配新头文件，可能链接成功却读错配置。

1. 保存工程、`sdkconfig`、`dependencies.lock` 和工具版本。
   检查 `components/` 和 `override_path`，避免误用旧组件。
   在已有的 `idf_component.yml` 中将 `espressif/esp-gsp` 更新为
   `^1.13.0`。若应用或 BSP 将 `espressif/esp_display_present` 固定在 1.x，需改用兼容的 2.x
   版本。以组件仓库的 1.12.2 Hello World 为例，需同时更新 `main/idf_component.yml` 中的 GSP
   和 `components/hw_init/idf_component.yml` 中的 Present。含显示配置的 BSP 也要重新编译。
2. 使用 GSPC 0.14.0。检查工程的 `.gspc_version` 和 `GSPC_EXECUTABLE` 是否仍指向旧版。
   配置 ABI 5 要求在干净目录中重建核心库、工程配置桥接层和调用方。
   CMake 会拒绝 GSPC 0.13.0（ABI 4）。
3. 运行 `idf.py -B build-gsp-113 reconfigure`。在 `dependencies.lock` 中确认 ESP-GSP 1.13.x
   和 Present 2.x，再运行 `idf.py -B build-gsp-113 build`。独立打包的资源也要重新生成。
   在 Studio 的 **项目设置 → 编译与预览配置 → 选择构建目录…** 中
   选择 `build-gsp-113`。DeepSeek Harness 和 GSP MCP 不读取这项设置，调用时也要传入
   `"build_dir": "build-gsp-113"`。
4. 在构建输出中检查应用镜像大小和目标应用分区的剩余空间。
   用 `idf.py -B build-gsp-113 -p PORT flash monitor` 烧录同一构建目录的固件。
   在实际面板上检查首帧、触摸坐标和暂停恢复。如需回退，一起恢复原工程、配置、依赖锁和工具，
   在干净的构建目录中重新编译。

与 LVGL 共用 Presenter 时，使用 `esp_lv_present` 0.2.x 和 LVGL 9.5 及以上的 9.x 版本。
在创建绑定的任务中停止 LVGL 绑定，等待 `esp_display_presenter_quiesce()` 成功，再用原暂停令牌恢复 GSP。

## BSP 的职责

ESP-GSP 消费 `esp_display_present_target_config_t`，不会猜测面板时序、总线引脚、物理旋转、Framebuffer 所有权或字节序。这些值由 BSP 配置，并提供逻辑尺寸与编译场景一致的显示目标。

例程覆盖 SPI、QSPI、RGB 和 MIPI-DSI 等显示链路。使用时根据开发板原理图配置引脚、时序和面板参数。

## 面板类别

帧内存位置决定 Presenter 策略：

| 面板类别 | 帧内存 | AUTO 行为 |
|---|---|---|
| RGB / MIPI-DSI | 面板持续扫描 Host Framebuffer | 双缓冲或三缓冲局部渲染 |
| 带 TE 的 SPI / QSPI | 面板内部 GRAM | 合成完整帧，按 TE 信号开始发送。可按整行分段传输 |
| 不带 TE 的 SPI / QSPI | 面板内部 GRAM | 自由运行的脏区传输 |

应用应准确描述硬件并让 Presenter 选择策略。不能根据 SoC 推断面板接口，同一个 SoC
可以搭配多种显示链路。

`esp_display_present` 2.x 的 AUTO 模式在两块帧缓冲时选择 `DOUBLE_PARTIAL`，
三块时选择 `TRIPLE_PARTIAL`。在 `target.fb` 中提供驱动拥有的帧缓冲地址和数量，
或将数量留为零，让 Presenter 查询 RGB 或 MIPI-DSI 面板驱动。不支持单块扫描缓冲。

ESP32-S3 使用 RGB 屏时，选择 **Data cache line size → 64 Bytes**
（`CONFIG_ESP32S3_DATA_CACHE_LINE_64B=y`），让驱动能提供按 64 字节对齐的帧缓冲。
地址未对齐会导致创建 Presenter 时返回 `ESP_ERR_INVALID_ARG`。
还需在驱动中启用反弹缓冲（bounce buffer）。若驱动无法查询帧缓冲信息，
将 `target.hw.rgb_bounce_buffer` 设为实际的 `bounce_buffer_size_px > 0` 判断结果。
只设此标志不会分配缓冲。

ESP32-S31 的 RGB 持续扫屏与渲染、帧复制共用内存带宽。800×480 RGB888 示例请求
18 MHz 像素时钟，开启 PSRAM XIP（`CONFIG_SPIRAM_XIP_FROM_PSRAM=y`），
LCD DMA 突发长度为 128 字节。GSP 沿用驱动默认的 PPA 突发长度。

出现 `LCD underrun` 时，先核实 PSRAM 实际频率、总线位宽和 XIP 设置。
在板卡支持的范围内提高可用内存带宽，或按面板时序要求降低刷新率。
用负载最高的动效复测，覆盖首帧和持续滚动。比较渲染器时保持面板时序一致。
Presenter 可选的 `CONFIG_ESP_DISPLAY_PRESENT_DMA2D_BURST_32` 影响固件中
所有 Presenter 的 DMA2D 帧复制，单独调整它不能保证扫屏稳定。

固定面板的应用可在 Presenter 2.1 的 **Linked display backends** 中仅链接所需后端，
减少 Flash 占用。RGB/MIPI-DSI 选 `ESP_DISPLAY_PRESENT_BACKENDS_FB`，
无 TE 的 Panel IO 选 `ESP_DISPLAY_PRESENT_BACKENDS_REGION`，
TE 同步选 `ESP_DISPLAY_PRESENT_BACKENDS_TE`。运行时需要切换这些模式时保留全部后端，
AUTO 无法启用已裁剪的后端。Presenter 2.0 没有该构建选项。

使用 Presenter 2.1、两个 Panel IO 绘制缓冲且未启用 TE 时，还可试用
`CONFIG_ESP_DISPLAY_PRESENT_REGION_INLINE`。它省去后台提交任务，改由调用方提交每个分块。
请在相同更新频率下比较 CPU 占用、调用耗时和最大连续 DMA 空闲块。
如果高频小区域刷新或低优先级任务无法按时完成，请保留后台提交。

## 像素格式与分辨率

`gsp_add_bundle()` 默认 RGB565。只有真实显示/Presenter 链路使用 RGB888 时才选择 RGB888：

```cmake
gsp_add_bundle(${COMPONENT_LIB}
    SCENES "../scenes/dashboard.json"
    PIXEL_FORMAT rgb888)
```

场景尺寸是 BSP 选定旋转后的逻辑尺寸。在开发板上检查画面方向和触控坐标映射。

## 触控

可传入 `esp_lcd_touch_handle_t`。AUTO 模式在中断可用时采用中断，否则轮询；强制中断模式在无有效中断链路时明确失败。

## 内存受限的 GRAM 面板

分区渲染通过 `target.drawbuf` 共用一个 Draw Buffer Pool。`lines` 控制条带高度，零值
从 32 KiB 默认预算推导。自由运行 GRAM 默认两个 Buffer；TE 同步和帧缓冲
局部渲染模式在多核目标及内存检查允许时也可能选择两个，否则为一个，自动选择的第二块
分配失败时可以回退。需要固定单缓冲时显式设置 `buffers = 1`。
产品需要不同内存上限时显式设置 `lines`，只有传输链路能消费
PSRAM 时才设置 `in_psram`。条带高度超过逻辑屏幕或 Buffer 数超过两个会被拒绝。

RGB 和 MIPI-DSI 的 `DOUBLE_PARTIAL` 和 `TRIPLE_PARTIAL` 模式会先在此缓冲池中
绘制条带，再复制到驱动的帧缓冲。增大条带高度可以减少提交次数，但会增加工作内存。
分区渲染时，首帧开始前或在已绑定的渲染任务中调用 `esp_display_presenter_get_drawbuf()`，
可查询实际行数（`lines`）、数量（`count`）和每块容量（`bytes`）。
渲染开始后，从其他任务调用可能返回 `ESP_ERR_INVALID_STATE`。
若只需检查条带缓冲数量，可在控制任务中调用 `esp_display_presenter_get_effective_config()`
读取 `tile_count`。

例如，ESP32-C61 搭配宽 320 像素的 ST77926 屏时，单块 RGB565 缓冲
用 32 行占 20 KiB，改成 40 行需要连续的 25 KiB。增大条带时还要核对
SPI 总线允许的最大传输量。在实际业务负载下同时测量最低剩余内部堆和拖动延迟。
全刷帧率提高时，手势响应仍可能变慢。

## 旋转

场景始终使用逻辑坐标。Presenter 根据目标旋转把逻辑脏区和像素映射到物理面板。
场景分辨率必须匹配旋转后的逻辑方向；非方形屏幕旋转 90°/270° 时宽高需要交换。

Present 2.x 支持不带 TE 的 Panel IO 旋转传输，需要暂存空间。FULL 和 DIRECT
模式旋转时还需要一块逻辑画布。以 320×480 的 ST77926 为例，旋转 90° 或 270°
需要 480×320 场景。物理 X 起点和宽度的 4 像素对齐要求随之转到逻辑 Y 起点和高度，
请将 `lcd.render_alignment.y_pixels` 和 `height_pixels` 设为 4。

SPI 和 QSPI 的 `spi_bus_config_t.max_transfer_sz` 要能容纳发往面板的最大单次颜色数据。
使用 ESP-IDF 6.2 时，请勿依赖 LCD 驱动拆分超长传输。旋转后的条带可能大于原绘图缓冲。
ST77926 示例取绘图块字节数与 `CONFIG_ESP_DISPLAY_PRESENT_IO_STAGING_SLOT_BYTES`
中的较大值。若日志出现 `txdata transfer > host maximum`，请先检查这一上限。

按面板物理坐标校准 `lcd.touch`。GSP 通过 `esp_display_presenter_map_point()`
将每个触点映射到场景。若 BSP 已同时旋转面板和触控，Presenter 旋转保持 0°，避免重复转换。

ESP32-P4 使用 PPA 进行 90°/270° 旋转时，应使用包含
[PPA SRM 旋转修复](https://github.com/espressif/esp-idf/commit/469aa16c3502c6860dbc70511dcb2f922bc6c57d)
或相应分支回移的 ESP-IDF SDK。旧驱动在 MIPI-DPI 扫描期间处理某些条带尺寸时，
可能永久等待 PPA 完成。修复位于 SDK 驱动，现有 GSP 显示配置可以保持不变。

## 提交与硬件加速

普通场景使用 `ESP_DISPLAY_PRESENT_MODE_AUTO`，运行时会选择脏区渲染、硬件加速或软件路径。需要调优时，在目标板上比较帧生成和显示提交耗时，再调整显示策略。

## 转场

场景转场通常保留快照。内存受限时可在启动前用 `esp_gsp_config_set()` 将
`ESP_GSP_FIELD_ENABLE_TRANSITION_SNAPSHOTS` 设为零，请求低内存路径。Slide 和
Fade-through-black 可在显示契约允许时直接按分区渲染；Cross-fade 没有两份快照时
回退为零快照 Fade-through-black，但最终场景状态不能丢失。

## 渲染与 SDK 配套

绘制优化自动生效，包括原生 RGB888 图片透明度处理，无需新增应用 API。
比较性能时，分别检查帧生成和显示提交耗时。

当 Presenter 提供 PSRAM 中的 DIRECT 帧缓冲时，ESP32-P4 和 ESP32-S31 会将符合条件的
RGB565、RGB888 多层区域按行分带绘制。P4 按 L2 缓存容量选择每带的行数，S31 每带最多覆盖
24 KiB 帧缓冲，两者都直接写入已有帧缓冲。简单背景以及包含自绘、遮罩或网格变形的场景
沿用常规 DIRECT 路径。通过 Panel IO 传输到面板内置 GRAM 的显示器使用 PARTITION
契约及其绘图缓冲，即使芯片配有 PSRAM 也是如此。

ESP32-S3 产品若使用 RGB565 DIRECT 在 PSRAM 帧缓冲上叠加多张图片，可开启
`CONFIG_ESP_GSP_S3_DIRECT_SCRATCH`。每帧仅在绘制复杂区域时临时使用最多 16 KiB
内部 RAM，画完即释放。内部 RAM 紧张时直接绘入帧缓冲，分区模式继续使用原有绘图缓冲。
同时使用 DIRECT 和分区模式的产品，可在最终固件上比较开关前后两种模式的帧耗，再决定是否开启。

ESP32-S31 从 PSRAM 执行指令时，加速同步函数会放入内部指令内存以减少缓存冲突。
这会占用少量内部内存，具体大小取决于链接对齐；硬件加速的选择和同步逻辑不变。
源码构建启用编译期 LTO 时会跳过此布局调整，避免因此关闭组件的 LTO；预编译库消费端仍可使用。

P4 使用预编译库时，应在 ESP-IDF 中设置与开发板一致的芯片修订版本。
`CONFIG_ESP32P4_SELECTS_REV_LESS_V3` 选择 v3 之前的库，其他 P4 配置选择 v3 及之后
的库；修改修订版本后重新配置并构建。DMA2D 适配代码随消费端 ESP-IDF 编译，
使驱动配置结构与所用 SDK 保持一致。

### ESP32-P4 在应用启动前复位

如果日志停在进入 `app_main` 之前，请保留启动日志、ELF 和 SDK 提交号，
用这次构建的 ELF 解析返回地址。双核 ESP32-P4 若在创建任务时偶发
`Store access fault`，请核对 [esp-idf#19369](https://github.com/espressif/esp-idf/issues/19369)，
优先采用已包含修复的 SDK。此时应用尚未初始化显示缓冲。

在 ESP-IDF 6.1.1 上，可用自己的应用复验 P4-EYE 基准示例的规避方法。
将 `examples/performance/benchmark/main/bench_p4_eye_cache.c` 复制到应用的 `main` 目录，
在 `main/CMakeLists.txt` 的 `idf_component_register()` 后加入下列代码。
工程已有 `cache_hal_init` 包装时请跳过。

```cmake
option(APP_P4_L1D_PRELOAD "Test conservative P4 L1D preloading" OFF)
if(APP_P4_L1D_PRELOAD AND CONFIG_IDF_TARGET_ESP32P4
   AND CONFIG_ESP32P4_REV_MIN_FULL GREATER_EQUAL 300 AND CONFIG_SPIRAM_XIP_FROM_PSRAM
   AND NOT CONFIG_FREERTOS_UNICORE AND NOT CONFIG_APP_BUILD_TYPE_PURE_RAM_APP
   AND NOT CONFIG_CACHE_ARBITER_LIVELOCK_FIX AND IDF_VERSION_MAJOR EQUAL 6
   AND IDF_VERSION_MINOR EQUAL 1 AND IDF_VERSION_PATCH EQUAL 1)
    target_sources(${COMPONENT_LIB} PRIVATE "bench_p4_eye_cache.c")
    target_link_options(${COMPONENT_LIB} INTERFACE "-Wl,--wrap=cache_hal_init")
endif()
```

用 `idf.py -DAPP_P4_L1D_PRELOAD=ON build` 构建，在链接映射中确认出现
`__wrap_cache_hal_init`。在同板同负载下与 `OFF` 对比，复测连续复位、断电重启和帧耗时。
该选项会调整整个应用的 L1D 预取策略。ESP-GSP 库本身保留应用的配置。
升级 SDK 后移除规避代码并重新验证。

## 刷新期间调节亮度

如果亮度命令与画面刷新共用 SPI 或 QSPI 面板，请将滑块的最终值交给负责显示的应用任务。
渲染和事件回调只传递请求。暂停其他提交者后，按[显示生命周期](lifecycle.md)操作。

1. 调用 `esp_gsp_esp_lcd_pause(ui, timeout_ms, &token)`，仅在返回 `ESP_OK` 时发送面板命令。
   `ESP_ERR_TIMEOUT` 表示原 UI 仍在运行。`ESP_ERR_NOT_FINISHED` 返回的令牌仅用于恢复 UI。
2. 等命令结束后再恢复显示。即使亮度设置失败，也要调用
   `esp_gsp_esp_lcd_resume_paused(token, &ui)`。恢复成功前保留令牌和借用的资源。

暂停会释放已解码的图片，恢复会触发全屏重绘。需要连续调光时，硬件支持独立背光控制的板卡优先使用独立通道。

## 排查内存不足

- 遇到 `Render stack low` 时，记录以字节为单位的 `allocated` 和 `minimum_free`。
  先将回调中的大缓冲区移出渲染栈，必要时增大 `esp_gsp_esp_lcd_config_t.task_stack_size`，重复同一交互验证。
- 图片或显示缓冲分配失败时，用与申请内存相同的能力标志调用 `heap_caps_get_largest_free_block()`，
  对比其他服务启动前后的最大连续块与申请大小。通过[图片内存统计](media-and-data.md)区分
  图片缓存、输入和解码开销，再排查其他堆占用。

### SPI 或 QSPI 首帧正常，启动其他服务后卡住

以 ESP32-S31 Mosaico 的 480×480 RGB565 CO5300 为例，先区分绘制缓冲和排队传输的临时副本。
若同一时刻有 10 个 8 KiB 的中转缓冲，仅副本就占 80 KiB。实际开销取决于驱动和队列。
在首帧和 Wi-Fi、音频并发高峰，分别对 `MALLOC_CAP_INTERNAL | MALLOC_CAP_DMA` 调用
`heap_caps_get_free_size()`、`heap_caps_get_minimum_free_size()` 和
`heap_caps_get_largest_free_block()`，比较当前余量、历史最低余量和最大连续块。

- 芯片、IDF、驱动和缓冲都支持 PSRAM 直接 DMA 时，在创建 IO 前设置
  `io_config.flags.psram_dma_direct = true`。让 `target.hw.spi_psram_dma_direct`
  与创建时的标志一致。仅修改后者无法启用驱动功能。
- 试用 `target.drawbuf.buffers = 1`，与自动配置比较可用内存和吞吐。应用命令队列与 SPI 传输队列各自独立。
- 若自定义 BSP 要求物理窗口的 X 起点和宽度按 4 像素对齐，局部发送且不旋转时将
  `lcd.render_alignment.x_pixels` 和 `lcd.render_alignment.width_pixels` 设为 4。
  本例的 TE 整屏发送从 0 开始，宽度 480 已满足约束。其他屏请按各自驱动要求设置。

## 所有权边界

应用/BSP 拥有硬件描述和产品策略，ESP-GSP 拥有逻辑脏区、命令回放、转场和帧规划，
Presenter 拥有目标分类、Framebuffer 一致性、物理变换、Cache 同步、TE/DMA/PPA
传输和完成栅栏。应用与框架不得绕过 Presenter 重复注册 Panel Callback 或自行修复
Framebuffer；自定义板级集成只需提供一个准确的显示目标。

## 检查显示效果

先验证准确板级 Profile，再分别观察颜色通道、旋转、裁剪、撕裂、转场、Arc/线条粗细和触控边缘。导航行为见[导航、视口与手势](navigation.md)。
