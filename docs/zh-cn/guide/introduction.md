# 介绍

用 JSON 描述 ESP-IDF 界面，用 C 在设备运行时更新它。

## 一个进度条怎样显示到屏幕上

1. [Hello World 场景](../../../examples/usage/hello_world/scenes/hello_320.json) 定义了名为
   `load` 的进度条。它的位置、大小和初始值都在场景中设置。
2. 构建 ESP-IDF 工程时，GSPC 生成两份产物：Bundle 包含场景及其资源，C 头文件提供访问
   `load` 的类型化接口。
3. [应用定时器](../../../examples/usage/hello_world/main/hello_ui.c) 每 250 毫秒调用一次
   `gsp_hello_load_set_value(ui, state->load)`。运行时重绘变化区域，再提交到 BSP 配置的显示目标。

## 职责边界

| 内容 | 负责层 |
|---|---|
| 结构、外观、静态资源 | 场景 JSON |
| 校验、资源转换、Bundle/API 生成 | GSPC |
| 产品状态、网络、存储、传感器 | 应用任务 |
| 屏幕时序、旋转、缓冲区、触控映射 | BSP 与 ESP-LCD 显示目标 |
| 渲染、输入分发、组件状态 | ESP-GSP 运行时 |

触摸控件需要把事件交给应用处理时，在场景中声明 `callback`。应用处理完事件后，可调用生成的接口更新显示值。

## 选择数据接口

- 相机、视频等持续更新的像素使用 Canvas。
- PNG、JPEG 等编码图片的替换使用运行时图片 API。
- 大型数据集合使用 List、Grid、Wheel 或 Message List，通过可见项复用控制内存。

继续阅读[安装与集成](../getting-started.md)，或浏览[控件库](../components/index.md)。
实测帧率和 CPU 占用见[框架性能对比](performance.md)和[各芯片与屏幕的基准数据](hardware-benchmark.md)。
