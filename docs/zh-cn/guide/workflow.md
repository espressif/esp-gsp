# 工程工作流

## 先锁定产品约束

在已有工程里调整布局或样式时，沿用工程的显示和 Bundle 配置即可。
新建工程或更换显示屏时，核对 IDF target、逻辑分辨率、RGB565/RGB888 Bundle 格式、面板接口、旋转、字节序、触控方向、可用 PSRAM 和负责 Bundle 的应用组件。

## 把修改放到正确层级

| 修改 | 负责层 |
|---|---|
| 布局、样式、静态文字与资源 | 场景 JSON |
| 数值、可见性、选择和导航 | 生成式 C API |
| 网络、存储、传感器和业务状态 | 应用任务 |
| 相机、视频、实时像素 | Canvas API |
| 面板时序、缓冲、旋转、触控映射 | BSP/显示目标 |

## 优先默认集成路径

固件自带 UI 时，在应用组件中使用：

```cmake
gsp_add_bundle(${COMPONENT_LIB})
```

它会按名称顺序编译 `scenes/*.json`，默认使用 RGB565。只有产品偏离约定时才显式提供
`SCENES`、`SYMBOL` 或 `PIXEL_FORMAT`。`DYNAMIC_FONT`、`IMAGE_CACHE_BYTES`、
`PROFILE` 也按需添加。

整套布局需要随资源包更新时，用 `DEPLOYABLE` [独立于固件加载整套 UI](lifecycle.md#独立于固件加载整套-ui)。
只替换现有布局中的图片或动画时，用 [`gsp_add_assets()` 导出媒体包](external-assets.md)。

显示提交默认使用 `ESP_DISPLAY_PRESENT_MODE_AUTO`；需要调优时，
结合目标板的性能测量调整。

## 为生成 API 编写场景

应用需要更新的对象使用稳定 `name`，需要应用响应的动作使用 `callback`，纯装饰对象
保持未命名。固定结构写入场景，复用结构使用 Template，大集合使用 List/Grid/Wheel/
Message List，连续像素使用 Canvas。所有字段都以[场景编写参考](../reference/authoring.md)
为准，使用该版本定义的字段。

## 先构建，再写集成代码

先编译场景，再编写集成代码。生成的 `<symbol>_gsp.h` 是当前 Bundle 的准确应用接口。使用生成头文件中的声明和编辑器补全；接口变更通过修改 JSON 后重新构建完成。

- 场景的 `name`、`callback`、动态属性、Template 或列表变化后重新构建。
- 普通业务优先生成的类型化函数；通用公共 API 只处理数据驱动需求。
- Raw ID 是高级兼容面；只有真实的通用集成需要时才定义 `GSP_BUNDLE_ENABLE_RAW_IDS`。

## 连接产品状态

应用是产品状态的唯一事实源。UI 事件只请求操作，应用完成业务状态变化后再通过生成
Setter 写回 UI：

```text
UI 回调 → 短消息/通知 → 应用任务
应用状态变化 → 生成 Setter → 渲染任务提交
```

Setter 在 ESP-IDF 上异步执行，成功表示已接受。事件、Timer、集合 Binder、图片释放和
Canvas 回调不得阻塞；存储、网络、应用解码和停止操作都交给应用任务。仅在测试、截图
或有序同步边界使用 `esp_gsp_flush()`。

## 选择数据路径

| 数据形态 | 路径 |
|---|---|
| 构建期图片或字体 | 场景相对资源 |
| 偶尔替换的编码图片 | 命名 Image Setter 或 `esp_gsp_set_image*()` |
| 相机、视频或连续像素 | Canvas Frame 或 Direct Draw |
| 大型应用集合 | List/Grid/Wheel Binder 与复用行 |
| 动态会话数据 | Message List |
| 固定重复结构 | 场景 Template |

选择所有权或缓存配置前阅读[媒体与应用数据](media-and-data.md)。

## 编译器辅助开发

在工程根目录使用与固件构建相同的 GSPC：

```sh
gspc doctor . --build build
gspc cards slider
gspc diagnose scenes/main.json --format json
gspc verify scenes/main.json --platform-soc esp32s3 --psram --layout-check --include-api
gspc image-audit scenes/main.json --platform-soc esp32s3 --psram --format text
gspc bundle-diff old.gspb new.gspb --format text
```

`cards` 返回控件字段和示例；`verify` 可在不写出构建产物的前提下完成内存编译、布局检查、容量预算核对与 C API 查询（也支持 `--context <路径>` 复用已配置的 ESP-IDF 工程）。`bundle-diff` 评估热推或 OTA 兼容性。

`image-audit` 比较直接引用位图的候选编码。运行时适配可能保留整张原图，即使控件很小。
AUTO 解码表面大小包含行对齐。STORE 可以直接映射像素，解码器则可能需要额外的临时内存。
用 `gspc verify --context <路径> --budget-flash <字节数>` 检查实际 Bundle 是否超出 Flash 预算。
用 `gspc diagnose --context <路径>` 检查所有已注册的页面。末尾追加一个已注册的场景路径可单独检查该页，
`goto` 的场景编号仍按整个 Bundle 的注册顺序判断。

需要额外检查静态根对象及屏幕内接圆时，加上 `--layout-check --round-safe-area`。子对象和动态几何会标为跳过。图片提示比较编码大小和展开后的像素大小；采用 `store_scale` 建议前，应按最大显示尺寸检查画质。运行时峰值内存还取决于解码器和缓存配置。

## Agent 辅助编写

[Agent 辅助 UI 开发](agent-assisted-ui.md)列出了如何查询单个字段、找到完整示例，以及按控件名定位生成的 C 接口。

## 检查应用

1. 执行 `idf.py build`，检查场景、资源和应用代码的构建结果。
2. 在模拟器中检查布局、数据更新和交互。
3. 烧录到目标板，检查颜色、旋转、裁剪、动画、触控和内存使用。

## 完成检查

- 分辨率和像素格式匹配显示目标。
- 应用控制对象具有稳定名称。
- 回调保持短小，阻塞工作交给应用任务。
- 生成 API 通过重建更新，没有手写复制。
- 动态集合使用模板，并按同时存活峰值配置。
- 在目标板上检查显示、触控和资源使用。

## 多场景构建与输入事件

`gsp_add_bundle()` 通过 `compile` 链接多场景，共享图片和字体字符集。CLI 的 `pack`
使用相同链接语义；组装已有二进制成员使用 `bundle`。需要独立生成工程产物时：

```sh
gspc compile scenes/*.json -o gsp-out/app.gspb \
  --api-header gsp-out/app_gsp.h --depfile gsp-out/app.d --symbol app
```

场景 ID 由显式输入顺序决定；CMake 自动发现时按文件名排序。它不是跨不同 Bundle
版本的永久编号。JSON 修改会触发重建，生成的 action 判断函数同时检查场景和局部编号。

Arc 需要显式 `bind`（例如 `bind: "volume"`）才能启用指针拖动；仅 `name` 和数值
setter 不会把仪表变成拖动控件。Slider 默认可拖动。

Slider/Arc 可在 `events` 中声明 `value -> call` 和 `release -> call`，分别处理值变化
与拖动提交。`arg` 转为 `int32_t` 后是声明的 `min/max` 单位；重复值不重复通知。
按下改变数值也会产生 `value`，拖出控件后释放仍产生 `release`；取消不产生提交。
只有 `callback` 而没有 `events` 的 Slider/Arc 默认在释放时回调。应用主动 setter
不会产生这些用户输入回调。回调里将业务工作投递到应用任务。

这两个事件也支持 `set_value`、`add_value`、显隐和导航等声明式动作，按 JSON 顺序执行，
在执行时间线控制、开关动画或发光动画前，以及事件结束时，提交暂存的属性写入。
后续对同一属性的写入在提交时接管动画。若后续动作失败，保留已提交的写入，丢弃
仍在暂存的写入。只有 `call` 的 `arg` 会替换成拖动后的实际值；其他动作
保留声明参数（例如 `set_value` 使用目标的 0..100 数值轨道，0 表示其最小值）。
因此，`release` 中先 `set_value: 0` 再 `call` 可以重置控件，并通知应用本次拖动结束值；
回调内 getter 仍可能读到声明式动作提交前的状态。隐藏或禁用捕获中的控件会取消拖动，
恢复显示或启用后，需要抬起再按下。

取色可以使用三个 Slider 表示 H、S、V（建议范围 0..359、0..100、0..100）：`value`
更新预览，`release` 提交灯光或主题设置。颜色空间转换由应用完成；业务保存完整 HSV
值；控件将声明范围划分为 100 个间隔，选择色相范围时应考虑这一精度。

Wheel 的生成绑定默认开启行吸附；高级 List 可用 `esp_gsp_list_snap()` 显式开启。
Wheel 设置 `cyclic: true` 可在首尾项之间循环滚动；`snap_to_item: false` 可关闭吸附，
生成头与自描述包行为一致。通过行回调处理选项选择，行吸附控制滚动停止位置。

## 动画与转场

通过应用动画 API 启动属性动画，将启动与生命周期管理放在同一模块，并检查返回值。
使用补间选项配置循环和往返播放。

使用 `esp_gsp_goto_scene()` 切换场景并选择转场，使用
`esp_gsp_set_swipe_transition()` 配置跟手效果。配置导航时，确认显示后端支持所选转场。

数字频繁变化时，只让变化的位数滚动。`examples/scenarios/thermostat` 的
**Rolling digits** 将每对新旧数字裁剪在同一格内。单步调节时滚动 120 ms，
快速转动时直接显示最新值，连续三次 50 ms 轮询没有变化后恢复滚动。
测试时试试快速反转和 19.5 → 20.0 进位，同时检查最终读数和相邻控件是否被遮挡。

在固件的 `menuconfig` 中选择 **Thermostat readout → Rolling digits**。
使用源码预览时，在例程目录运行 `GSP_THERMOSTAT_READOUT=roll ./preview.sh --interactive`。
只打开场景包不会执行 C 控制器。

源码仓库使用源码构建，预编译组件包使用包内库文件。升级时配套更新编译器和组件包。

## 编译器选择

先激活 ESP-IDF 环境，再安装 `esp-gsp-tools`。CMake 使用该环境的 Python，
安装到另一个 Python 中不会让当前构建找到管理器。

显式 `GSPC_EXECUTABLE` CMake 参数优先于同名环境变量。在 Linux 和 macOS 上，没有版本标记的源码仓库默认通过 Cargo 启动编译器。在原生 Windows 环境中，请在配置工程前将 `GSPC_EXECUTABLE` 设为配套 `gspc.exe` 的绝对路径。

组件包优先读取工程的 `.gspc_version`，否则读取包内标记。设置 `GSP_TOOLS_DIR` 后，
CMake 要求该目录或其 `bin` 子目录中有版本完全匹配的 `gspc`。未设置时先检查 PATH 中的
编译器，缺失或版本不符时使用管理器缓存或下载。所选编译器仍须通过格式和 ABI 校验。

CMake 会在下次构建时检测版本标记的新增、修改和删除，包括工程覆盖与组件默认版本
之间的切换。

离线预览时，将解压后的 `gspc` 和 `sim`（Windows 下为 `gspc.exe` 和 `sim.exe`）放入
`GSP_TOOLS_DIR` 指向的目录，每组配套工具单独存放。该环境变量使用相对路径时，
ESP-IDF 从工程根目录解析，sim_bridge 从执行命令的目录解析。也可提前联网填充管理器缓存。
自定义管理器缓存时，请将 `GSP_TOOLS_CACHE_DIR` 设为绝对路径，让配置和编译共用同一份缓存。
管理器与 GSPC 分别发布。升级管理器无法获取尚未发布的编译器。

## Dropdown 选择与颜色动作

`gsp_settings_display_mode_set_selected(ui, index)` 使用零基索引，作用于当前场景。
场景前缀区分 C 符号，不会将命令路由到未激活页面；应在对应
`ESP_GSP_EVENT_SCENE_CHANGED` 后恢复保存的选择。setter 更新运行时状态和显示文字，
不改写 JSON 的初始 `selected`。用户点击的新索引读取回调的 `event->arg`；回调内
getter 可能仍读到本次输入提交前的值。ESP-IDF 下 setter 成功表示命令已被接受入队。

使用 `set_bg_color` 从场景事件更新颜色 Bind。例如，声明
`bind: "button_color"`、`bind_target: "color"` 后使用：

```json
"events": [
  {"event":"click", "action":"set_bg_color", "target":"button_color", "arg":"#FF3020"}
]
```

跨目标使用的颜色应写为 `#RRGGBB` 字符串；整数参数按目标原生像素格式解释。
该动作更新颜色，透明度单独配置。可点击控件自带自动按压反馈。

数值动作用整数 `arg` 传参，`value` 为兼容别名。例如，`add_value` 设置
`arg: -5`，会将数值 Bind 在 0..100 范围内减少五步。`call` 也接受有符号
32 位参数，回调中将 `event->arg` 转为 `int32_t` 读取。页面和场景索引使用
无符号 16 位整数。类型错误或超出范围会定位到对应事件字段；显式 `arg`
优先于 `value`。

## 生成入口、事件编号与容量报告

`gsp_add_bundle()` 默认使用 `SYMBOL bundle`，因此生成 `bundle_gsp.h` 和
`gsp_bundle_config()`。指定 `SYMBOL ui`（CLI 为 `--symbol ui`）后，入口是
`gsp_ui_config()`；CMake 头文件也变为 `ui_gsp.h`。生成头文件开头会列出实际入口。

普通回调使用 `gsp_<scene>_event_is_<callback>()` 或 `event_decode_call()`，
它们同时检查场景和动作编号。`action_id` 是场景内局部编号，不是跨场景唯一 ID。
确需访问 `GSP_<SCENE>_ACT_ID_*` 时，在包含 Bundle 头之前定义
`GSP_BUNDLE_ENABLE_RAW_IDS`，并同时判断 `scene_id`；默认不导出这些原始编号。

容量报告中的 `text slots outside lists` 包含普通场景文字和独立模板实例的可更新文字；
`total glyph-run slots` 还包含列表文字和内部余量。
模板容量按 `max_instances × 每实例文字槽数` 推导；JSON 之外的运行时对象由应用配置额外容量。静态文字不占运行时文字槽。

多场景链接共用一组 `(font, size)` 字体包。`--max-font-packs` 默认 32，与 ESP-GSP
字体容量一致；使用自定义运行时时可指定对应上限。共享字体超限按 Bundle 报告一次。

## 检查最终 Bundle 与发布预期

以下 `bundle-info` 入口需要 GSPC 在 `compatibility` 或 `doctor` 报告中声明
`compiler_features.bundle_inspection: 1`：

```sh
gspc bundle-info app.gspb assets.gspb --format json
gspc bundle-info --expect release.json --format json
```

每个包的 `storage.gfb_by_encoding` 按编码汇总字库成员字节数。`storage.grb_payloads` 按同一 GRB 内的实际存储区间计数。`logical_bytes` 按资源条目累加，`unique_bytes` 对同一区间只计一次，差值 `reused_bytes` 表示已共享的编码数据。不要再从包大小中扣除这个差值。解码后的缓存占用需要在设备上测量。

只读报告直接分析最终 GSPB 字节，不依赖编译 sidecar。带版本的 JSON 报告包含文件与
成员身份、场景、绑定、资源引用、实际 codec/缓存策略，以及编译动画的帧数、循环次数、
逐帧间隔和单轮时长。间隔描述标称播放时间线，不代表实测显示节奏；旧包中为零的间隔
按播放器的 100 ms 回退值报告，原始值保留在 `stored_frame_intervals_ms`。不从最终字节
推断原始素材路径或编码选择原因。当前检查器将 EAF 时间线标为未解析；无法核对的
EAF 时序预期报告为未验证，不会说成素材缺失。

`resources[].animation` 描述单个资源成员。对于可识别的外置资源包，`external_assets`
另行汇总连续帧成员组成的完整素材时间线。无法确认的分组、外置零间隔或不一致的循环
值明确保留为未知或 `partial`，不限制通用 Bundle，也不套用嵌入播放器的 100 ms 回退。

对于包含两个场景的发布，最小 `release.json` 可以写为：

```json
{
  "schema_version": 1,
  "bundles": [{"path": "app.gspb", "scenes": [0, 1]}]
}
```

包路径相对声明文件解析。仅传入 `--expect` 时，声明中的路径决定输入；同时显式提供
包参数时，输入集合必须与声明一致。场景 ID 指 Bundle 成员/加载 ID，
`metadata_scene_id` 保留 GSB 内的值。每个包支持以下可选检查：

| 字段 | 预期的最终事实 |
|---|---|
| `identity` | 精确匹配所给的 `crc32`、`content_id`、`bytes`、`target_profile_id`、`version_major` 和/或 `version_minor`。 |
| `scenes` / `members` | 精确匹配场景 ID 集合或成员 `{kind, id}` 集合；成员还可固定 `content_id`、`name_hash`。设置 `allow_extra_scenes`、`allow_extra_members` 可允许额外条目。 |
| `bindings` | 要求 `{scene_id, bind_id}` 存在，可附加 `bind_type`，例如 `i32` 或 `resource`。 |
| `animations` | 要求 `{member_id, resource_id}` 指定的动画存在；可选核对该成员的 `frame_count`、`loop_count`、`cycle_duration_ms` 和/或 `frame_intervals_ms`。 |

按应用发布要求维护预期。将待检包的事实复制成声明只能检查可重复性，不能独立证明
该包就是预期发布。身份检查只固定明确提供的字段；省略身份字段时保留兼容素材更新
能力。此命令不改变运行时的外置包替换策略。

结构、CRC、可验证引用或声明预期不符时，命令以非零状态退出。使用 `--format json`
时，参数解析完成后的声明或输入准备错误也会输出带版本的失败报告和稳定诊断码。
未提供 `--expect` 时，
通过只表示已检查的结构和关系符合要求，不证明产品所需页面与资源齐全。报告会说明
未解析的外部依赖和验证范围。字体引用可按 asset/content ID 匹配一同提供的目录；
这只证明资源可取得，不证明应用已在运行时挂载。未解析字体或旧式顺序身份会使
`validation.references` 保留为 `partial`。完整 codec 解码、画面、设备 FPS 与运行时
切换时限仍由所属应用验证。

## 检查可选链接模块

通过 `gsp_add_bundle()` 或 `gsp_add_assets()` 注册资源后，执行：

```sh
idf.py gsp_feature_report
```

只读报告直接分析最终 GSPB 字节，包含隐藏场景、模板和外部素材，列出 JPEG、PNG、
EAF、参考渲染器、矢量、程序化效果和动画 Span、动画 DEFLATE 可选模块的需求及原因。
它不修改 sdkconfig、资源编码或链接根，也不预测 Flash 收益。
禁用能力会在组件构建前与最终资源核对，输入不变时复用检查结果。

注册资源之外的需求未知时，保留已启用模块。只有覆盖直接 API、下载和 OTA 资源后，
才通过已有的 `gsp_specialize_runtime(DYNAMIC_FEATURES ...)` 声明需求；`NONE` 表示
没有这些额外输入，额外包放入 `EXTRA_BUNDLES`。报告保留已启用的参考渲染器回退。
`AUTO` 和 `ALL` 尊重已禁用的链接能力；具有配置项的动态能力需要在项目配置中启用。
Span 解码器没有独立的 menuconfig 选项，由最终资源和 runtime-link 声明决定是否保留。
有配置项的候选通过 menuconfig 应用，再对比目标板 APP 大小、功能、帧时和内存。

也可以直接检查资源包，不需要构建侧报告或 sidecar：

```sh
gspc features app.gspb assets.gspb --sdkconfig build/config/sdkconfig.json
gspc features app.gspb --sdkconfig build/config/sdkconfig.json --runtime png,jpeg --format json
```

需要提供全部应用和外部素材包。`--runtime auto` 为默认值；需求明确时可选 `none`、
`all` 或完整的逗号分隔列表。`--check` 只检查需求，不打印裁剪建议。
此入口要求所选 GSPC 声明 `compiler_features.link_feature_report: 2`。

## 编译期多语言（i18n）

场景中的文本字段支持 `"$i18n:<key>"` 或 `"$i18n:<key>|<default>"` 引用，翻译词库可以是单个多语言 JSON 文件，或存放 `<locale>.json` 的目录（支持嵌套键扁平化，以及每个语言的 `_meta`：`font`、`font_size_delta`、`direction`、`name`）。

- **按语言编译独立精简 Bundle**（每个语言仅打包对应字符子集，RTL 语言自动镜像默认对齐）：

```sh
gspc pack scenes/home.json -o bundle_ar.gspb --i18n i18n.json --locale ar --i18n-strict
```

在 ESP-IDF 工程中也可直接通过 `gsp_add_bundle()` 传入 `I18N` / `LOCALE` / `FALLBACK_LOCALE` / `I18N_STRICT`（修改翻译文件自动触发增量重编）。

- **单固件零堆分配切换语言与静态审计**：

```sh
gspc i18n extract scenes/*.json -o i18n.json --merge i18n.json
gspc i18n check --i18n i18n.json scenes/*.json --strict-overflow
gspc i18n charset --i18n i18n.json --expand-arabic-forms -o charset.txt
gspc i18n codegen --i18n i18n.json -o app_i18n.h --prefix app_i18n --pre-shape-rtl
```

`gspc i18n check` 核验缺译键、未用键、`printf`/`{...}` 格式占位符一致性以及真实字库像素宽溢出；`gspc i18n codegen --pre-shape-rtl` 生成驻留 Flash 的零堆分配 C 头文件，并在编译期完成 RTL 阿拉伯连写与视觉重排，适用于直接显示的文本。含格式占位符的译文使用逻辑顺序生成，先格式化，再调用运行时 BiDi。

## LVGL 项目迁移扫描

对现有 LVGL（v8/v9、SquareLine、EEZ Studio）C/C++ 工程运行只读扫描，统计 `Direct` / `Assisted` / `Custom` 映射占比、图片/字体/事件回调清单，并可选导出可通过 `gspc diagnose` 检查的初步场景骨架 JSON：

```sh
gspc migrate-scan path/to/lvgl_app --format markdown -o migration_report.md \
  --emit-skeleton migrated_scenes/ --font /path/to/your-font.ttf
```

发布迁移后的界面前，替换占位图片、列表和网格模板以及图表数据。通过报告定位需要手动迁移的源 API 和回调。
