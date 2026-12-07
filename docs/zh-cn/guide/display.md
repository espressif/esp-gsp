# 显示集成

## BSP 的职责

ESP-GSP 消费 `esp_display_present_target_config_t`，不会猜测面板时序、总线引脚、物理旋转、Framebuffer 所有权或字节序。这些值由 BSP 配置，并提供逻辑尺寸与编译场景一致的显示目标。

例程覆盖 SPI、QSPI、RGB 和 MIPI-DSI 等显示链路。使用时根据开发板原理图配置引脚、时序和面板参数。

## 面板类别

帧内存位置决定 Presenter 策略：

| 面板类别 | 帧内存 | AUTO 行为 |
|---|---|---|
| RGB / MIPI-DSI | 面板持续扫描 Host Framebuffer | 三缓冲局部渲染，要求三块 Framebuffer |
| 带 TE 的 SPI / QSPI | 面板内部 GRAM | 脏区传输与 TE 同步 |
| 不带 TE 的 SPI / QSPI | 面板内部 GRAM | 自由运行的脏区传输 |

应用应准确描述硬件并让 Presenter 选择策略。不能根据 SoC 推断面板接口，同一个 SoC
可以搭配多种显示链路。

当前 `esp_display_present` 的 AUTO 模式不会在 Framebuffer 不足时自动退回双缓冲。
只有两块 Framebuffer 的开发板，应显式选择兼容的 `DOUBLE_PARTIAL` 或无旋转的
`DOUBLE_DIRECT` 模式，并提供对应数量的缓冲区。

## 像素格式与分辨率

`gsp_add_bundle()` 默认 RGB565。只有真实显示/Presenter 链路使用 RGB888 时才选择 RGB888：

```cmake
gsp_add_bundle(${COMPONENT_LIB}
    SCENES "../scenes/dashboard.json"
    PIXEL_FORMAT rgb888)
```

场景尺寸是 BSP 选定旋转后的逻辑尺寸。在开发板上检查画面方向和触控坐标映射。

## 触控

可传入 `esp_lcd_touch_handle_t`。AUTO 模式在中断可用时采用中断，否则轮询；强制中断模式在无有效中断链路时明确失败。触控坐标应由 BSP 转换到逻辑显示方向。

## 内存受限的 GRAM 面板

分区渲染通过 `target.drawbuf` 共用一个 Draw Buffer Pool。`lines` 控制条带高度，零值
从 32 KiB 默认预算推导。自由运行 GRAM 默认两个 Buffer；TE 同步和 Framebuffer
修复路径在多核目标及内存检查允许时也可能选择两个，否则为一个，自动选择的第二块
分配失败时可以回退。需要固定单缓冲时显式设置 `buffers = 1`。
产品需要不同内存上限时显式设置 `lines`，只有传输链路能消费
PSRAM 时才设置 `in_psram`。条带高度超过逻辑屏幕或 Buffer 数超过两个会被拒绝。

RGB/MIPI-DSI 使用 Framebuffer；`target.drawbuf` 只影响其可选修复路径分区缓冲区。

## 旋转

场景始终使用逻辑坐标。Presenter 根据目标旋转把逻辑脏区和像素映射到物理面板。
场景分辨率必须匹配旋转后的逻辑方向；非方形屏幕旋转 90°/270° 时宽高需要交换。

当前 Presenter 的自由运行 GRAM 和 `DOUBLE_DIRECT` 路径不支持逻辑旋转。
需要 Presenter 旋转时，使用兼容的 TE 合成或 Framebuffer full/partial 模式；
这与 BSP 已在面板驱动中配置的物理方向不同。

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

## 所有权边界

应用/BSP 拥有硬件描述和产品策略，ESP-GSP 拥有逻辑脏区、命令回放、转场和帧规划，
Presenter 拥有目标分类、Framebuffer 一致性、物理变换、Cache 同步、TE/DMA/PPA
传输和完成栅栏。应用与框架不得绕过 Presenter 重复注册 Panel Callback 或自行修复
Framebuffer；自定义板级集成只需提供一个准确的显示目标。

## 检查显示效果

先验证准确板级 Profile，再分别观察颜色通道、旋转、裁剪、撕裂、转场、Arc/线条粗细和触控边缘。导航行为见[导航、视口与手势](navigation.md)。
