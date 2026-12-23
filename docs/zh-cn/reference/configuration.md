# 配置参考

从生成的 `gsp_<symbol>_config()` 和 `ESP_GSP_ESP_LCD_CONFIG_INIT()` 开始。
普通场景不需要在 C 中复制工程配置：JSON 表达场景需求，Kconfig 提供固件级
默认值，只有单个 Bundle 不同于工程默认值时才调用 `esp_gsp_config_set()`。

```text
工程 Kconfig → GSPB 场景需求 → 单实例 Override → 预编译库能力上限
```

完整配置项、默认值、范围和是否支持 JSON 自适应见
[配置项参考](configuration-options.md)。

## Bundle 配置

`esp_gsp_config_t` 描述一个已编译 UI。生成配置已经提供 Bundle 字节、控件目录
和 JSON 推导的最低需求。

| 字段 | 默认行为 | 何时设置 |
|---|---|---|
| `struct_size` | 初始化器填写当前结构大小 | 不要手工改写 |
| `schema_version` | 初始化器选择当前 Schema | 不要手工改写；不匹配会失败 |
| `abi_version` | 初始化器选择当前 ABI | 不要手工改写；ABI 变化时配套重建 GSPC、核心库、工程配置桥接层和调用者 |
| `reserved_config` | 保持为 0 | 保留字段 |
| `overrides` | 八个空的内联条目 | 通常只通过 `esp_gsp_config_set()` 修改 |
| `bundle`、`bundle_size` | 由生成配置提供 | 仅高级加载器自行构造配置时设置 |
| `font_catalog` | 不使用外部共享字体目录 | Launcher 打开了外部字体目录时设置 |
| `directories`、`directory_count` | 由生成配置提供 | 仅高级配置自行注册控件目录时设置 |
| `ttf`、`ttf_size` | 不启用运行时轮廓字体回退 | 使用 `DYNAMIC_FONT` 或调用者持有字体 Blob 时设置 |
| `disable_swipe` | 多场景默认允许横向滑动 | 整个 UI 必须禁止场景滑动时设置 |
| `disable_bundle_crc` | 校验 GSPB 及内部 GSB/GRB/GFB 的 CRC | 仅可信构建资产已由外层分区完整性保护时设置 |
| `image_cache_bytes` | 根据目标可达 Heap 推导 | 根据同时显示的图片和可用内存设置 |

Bundle 加载会检查完整性与结构。在一次初始化期间，借用的包数据保持不可变时，
可复用已经验证的解析结果；重新加载时会重新校验。存储或更新层没有提供完整性
保障的包应保持 CRC 校验开启。

CRC 默认开启。应用已验证包完整性时，可在创建 UI 前手动关闭：

```c
esp_gsp_config_t config = gsp_product_config();
config.disable_bundle_crc = true;
```

这会跳过 GSPB 以及内部场景、资源、字体的 CRC，仍保留头部、对齐、范围、引用和
版本检查。将字段设回 `false`，下次创建 UI 时即恢复 CRC 校验。

使用 Deployable API 时，生成配置会继承打开包时的校验策略：

```c
esp_gsp_deployable_bundle_t *bundle = NULL;
esp_gsp_config_t config;
ESP_ERROR_CHECK(esp_gsp_deployable_bundle_open(data, size, false, &bundle));
ESP_ERROR_CHECK(esp_gsp_deployable_bundle_make_config(bundle, &config));
// config.disable_bundle_crc is true; override it before UI creation if needed.
```

正常加载时向 `esp_gsp_deployable_bundle_open()` 传入 `true`。之后修改配置不会撤销
`open()` 已经执行的校验。

### 单实例覆盖

在返回 `esp_err_t` 的启动函数中，先检查配置覆盖是否成功，再创建 UI。

```c
esp_gsp_config_t config = gsp_product_config();

esp_gsp_config_set_result_t result = esp_gsp_config_set(
    &config, ESP_GSP_FIELD_CONTEXT_DEFAULT_INSTANCES, 24);
if (result != ESP_GSP_CONFIG_SET_OK) {
    return ESP_ERR_INVALID_ARG;
}
```

Override 在调用时校验字段归属和范围。库布局字段是只读能力，尝试覆盖会返回
`ESP_GSP_CONFIG_SET_INVALID_FIELD`；应用应读取对应的
`ESP_GSP_BUILD_CAP_*` 常量。

`CONTEXT_DEFAULT_INSTANCES` 统计同时存活的模板实例，包括可见 List/Grid
条目以及应用创建的 Widget。GSPC 已把 JSON 中的 `max_instances` 和可见集合需求
写入 Bundle；应用代码额外创建对象时，Override 应填写包含编译需求在内的总容量，
不能只填写新增数量。

八个以上的单实例 Override 使用调用者持有的只读扩展表：

```c
static const esp_gsp_config_override_entry_t extra[] = {
    { .field_id = ESP_GSP_FIELD_SCROLL_DECAY_MS, .value = 400 },
    { .field_id = ESP_GSP_FIELD_SWIPE_SETTLE_MAX_MS, .value = 240 },
};

esp_gsp_config_t config = gsp_product_config();
esp_gsp_config_set_result_t result = esp_gsp_config_override_bind_external(
    &config.overrides, extra, sizeof(extra) / sizeof(extra[0]));
if (result != ESP_GSP_CONFIG_SET_OK) {
    return ESP_ERR_INVALID_ARG;
}
```

扩展表在应用创建完成前必须保持有效且不可修改。字段 ID 不能在内联表与扩展表中
重复。

## ESP-LCD 配置

`esp_gsp_esp_lcd_config_t` 把 UI 连接到显示目标和可选触摸设备。

任务栈和优先级字段为零时使用解析后的实例／工程策略，下表列出的是默认策略值。
活动动态字体使用 `task_stack_size_freetype`，并继续受已链接字体／矢量路径的栈下限约束。
`task_stack_psram=false` 不能覆盖工程中已启用的 PSRAM 栈策略；需要内部栈时，
应通过实例配置关闭对应策略。

| 字段 | 默认行为 | 何时设置 |
|---|---|---|
| `struct_size` | `ESP_GSP_ESP_LCD_CONFIG_INIT()` 填写 | 不要手工改写 |
| `display` | 没有有效默认值 | 使用 BSP 返回的显示目标 |
| `presenter` | 根据 `display` 新建 Presenter | 高级切换需要复用借用的 Presenter 时设置；设置后忽略 `display` |
| `touch` | 不启用输入 | BSP 提供 `esp_lcd_touch_handle_t` 时设置 |
| `touch_input_mode` | 有中断则使用中断，否则轮询 | 强制轮询或必须使用中断时设置 |
| `touch_wake_from_isr` | 不通知应用 | 应用需要从相同触摸中断唤醒自身任务时设置 |
| `touch_wake_user_ctx` | 空上下文 | Wake 回调需要应用上下文时设置 |
| `task_stack_size` | 12288；动态文本启用时为 32768 | 根据栈高水位测量调整 |
| `task_stack_size_freetype` | 动态文本启用时为 32768 | 根据 FreeType 路径的栈使用量调整 |
| `task_priority` | 4 | 根据应用调度需求调整 |
| `task_stack_psram` | 跟随工程渲染栈配置 | 回调满足 PSRAM 栈的 Flash/Cache 约束时设置 |
| `perf_log` | 关闭 | 测量时需要每五秒输出 FPS 时启用 |
| `render_alignment` | 不扩展脏区 | 显示或加速后端要求区域对齐时设置 |

AUTO 触摸模式在中断注册不可用时记录警告并回退轮询。强制 INTERRUPT 模式则
要求有效 INT，并在注册失败时明确失败。ISR 回调只能做 ISR-safe 通知，不能访问
I2C 或调用 ESP-GSP API。

`CONFIG_ESP_GSP_ACCEL_SYNC_TIMEOUT_MS` 指报告拷贝超时并禁用该引擎后续拷贝的等待时间。
缓冲区会保留到硬件实际完成；永久停滞会阻塞渲染，直到复位。
调大此值不能修复完成通知丢失。

## 内存吃紧时如何调整

先区分内部 RAM、PSRAM 和连续块不足，再调整对应项。`image_cache_bytes`
是解码图片缓存预算，不是整个 GSP 的 RAM 配额；增大它不会增加实际可用内存。
`0` 表示自动推导，而不是关闭缓存。

按需读取设备堆信息，不需要 UI 句柄，初始化失败后也能调用：

```c
#include "esp_gsp_debug.h"

esp_gsp_heap_stats_t heap;
if (esp_gsp_heap_stats(&heap)) {
    // Inspect heap.internal and heap.psram:
    // free_bytes and largest_free_block, both in bytes.
}
```

该查询包含应用和驱动的堆使用，不是 GSP 独占用量；两个堆分别采样，结果会随
其他任务分配而变化。无 PSRAM 时对应数值为零；PC 不提供这些能力时返回
`false` 并清零输出。仅在任务上下文按需调用，不放入每帧回调或 ISR。
最大连续块也不保证满足 DMA、对齐或多个同时分配的要求。

| 观察到的问题 | 优先处理 | 代价或条件 |
|---|---|---|
| 内部 RAM 少，PSRAM 充足 | 检查渲染／解码栈及动画帧是否适合放 PSRAM | PSRAM 栈必须满足 Flash/Cache 约束；动画的 Prefer PSRAM 仍允许回退内部 RAM |
| 图片缓存没有可淘汰空间 | 为活动图片和待替换图片预留同时驻留的预算 | 仅在堆有余量时提高 `image_cache_bytes`，否则减少同时驻留的解码图片 |
| 图片分配失败 | 比较请求字节数与两类堆的最大连续块，检查显示缓冲和解码临时内存 | 预算充足不代表堆能分配；降低缓存或关闭快照可能增加绘制／解码开销 |
| 总内存紧张 | 检查显示缓冲配置、缓存预算、转场快照和后台解码 | 关闭后台解码会将工作转移到渲染任务；显示缓冲需由 BSP／Presenter 配合调整 |

每个图片缓存首次堆分配失败时额外输出两类堆的信息；后续失败保留请求大小，
避免反复扫描堆。需要最新堆状态时调用上述按需查询。

`esp_gsp_media_stats()` 提供缓存占用、峰值、分配失败和解码失败计数。
这些计数不涵盖所有预算拒绝；结合具体失败日志判断，不要把每个
`LIMIT_EXCEEDED` 都解释成整机堆耗尽。读取媒体计数时沿用其 UI 序列化要求。

任务栈开关位于 `ESP-GSP → Advanced settings (optional) → Project runtime defaults
→ Runtime tasks`。默认渲染栈为 12 KiB，动态 FreeType 为 32 KiB；后台解码栈为
4 KiB。启用 PSRAM 栈前核对任务及回调中的 Flash、NVS、文件系统操作，必要时
转交内部栈任务或 Flash dispatcher。初始化仍使用调用者栈，修改渲染栈不改变
`app_main()` 栈。缩栈前必须测量所有启用路径的历史最低剩余空间。

标准 FreeType 灰度光栅器自身包含 16 KiB 局部渲染池。动态字体与编译矢量共用
“链接库渲染池 + 16 KiB”的栈下限，标准构建为 32 KiB。运行时会提高过小的请求，
保留更大的显式设置。可选字体初始化失败时仍保留静态字形，也不选择较大的字体栈。
提高字形缓存上限不会增加任务栈。

编译字符集内的文本变化使用 GFB，无需原始字体回退。仅加载 GFB 目录不会启用
动态字体缓存或 ID 映射。

超过 32768 个源字形的字体 face 在动态文本中使用稳定 ID 映射，使较大的
FreeType 字形索引仍可使用而无需改变字形运行格式。同一 face 的多个字号共享
该映射，按需增长（每个 face 最多映射 32768 个不同字形，上限约 192 KiB，优先使用
PSRAM 并支持回退内部内存）。该元数据不计入位图缓存预算，在 UI 停止时释放；
扩容时会短暂同时保留旧、新条目。重置位图缓存不会使现有 ID 失效。

驻留会话的任务栈不会随应用切换扩大。新应用的最低需求超过预算时，在切换前返回
`ESP_ERR_INVALID_SIZE`；创建会话时应覆盖最耗栈的应用，或另建会话。
用户回调可能需要额外栈空间，应测量完整调用路径。

启用 IDF 栈水位支持时，渲染任务最多每五秒检查一次历史最低剩余栈，低于 2 KiB
时告警一次并输出已分配与剩余字节数。

FreeType 字形缓存像素存储约为 `FREETYPE_CACHE_GLYPHS * FREETYPE_GLYPH_MAX_PX^2`
字节，宽、高分别受缓存上限约束。超限动态字形仍可绘制，使用一个可复用的堆工作区，
容量随请求的最大非缓存位图增长，并在缓存重置或 UI 销毁时释放；后续解析会重新光栅化。
该工作区与 FreeType 自身工作内存均不计入缓存预算。提高缓存上限可减少重复光栅化，
缓存内存则按上限的平方增长。

启动日志的 `memory` 来自实际栈地址，因此也反映 IDF 全局外部栈配置及其回退。
创建失败时只报告 `requested_memory`，因为此时不存在可检查的栈。
这些诊断不会自动改变预算、搬移任务栈或关闭功能。

## `gsp_add_bundle()` 参数

```cmake
gsp_add_bundle(<component-target>
    [SCENES <scene0.json> [scene1.json ...]]
    [PIXEL_FORMAT rgb565|rgb888]
    [IMAGE_CACHE_BYTES <bytes>]
    [BUNDLE_MAX_BYTES <bytes>]
    [STATIC_BAKE_MAX_BYTES <bytes>]
    [FONT_CODEC a8|a8_rle]
    [DYNAMIC_FONT <font.ttf>]
    [COMPONENTS_DIR <directory>]
    [I18N <catalog.json|dir> LOCALE <locale>
     [FALLBACK_LOCALE <locale>] [I18N_STRICT]]
    [IMAGE_PNG] [IMAGE_PNG8] [IMAGE_ALPHA_TRIM] [DEFLATE_ZOPFLI] [ANIMATION_EAF4]
    [SYMBOL <c_identifier>]
    [PROFILE <expert-profile.yaml>]
    [DEPLOYABLE])
```

| 参数 | 作用 |
|---|---|
| `SCENES` | 显式列出散落 JSON；未设置时按名称排序编译 `PROJECT_DIR/scenes/*.json` |
| `PIXEL_FORMAT` | 选择 `rgb565` 或 `rgb888`；未提供 Profile 时默认 `rgb565` |
| `IMAGE_CACHE_BYTES` | 同时设置编译期和运行时解码图片预算 |
| `BUNDLE_MAX_BYTES` | 限制最终 GSPB 的字节数，`0` 表示不限 |
| `STATIC_BAKE_MAX_BYTES` | 限制单场景静态烘焙的原生像素载荷，`0` 表示不限 |
| `FONT_CODEC` | 默认 `a8`。选择 `a8_rle` 时，对达到节省门槛的字库启用无损压缩 |
| `DYNAMIC_FONT` | 嵌入运行时 TTF/OTF Blob 并启用 FreeType 路径 |
| `COMPONENTS_DIR` | 加载共享项目组件，目录相对调用处的 `CMakeLists.txt`；修改、增删定义时重建 Bundle |
| `I18N` / `LOCALE` | 编译期多语言词库（单 JSON 或 `<locale>.json` 目录）及目标语言，自动追踪译文变更并增量重编 |
| `FALLBACK_LOCALE` | 可选回退语言，缺译时回退至该语言 |
| `I18N_STRICT` | 开启后将缺译视为构建错误而非回退警告 |
| `IMAGE_PNG` | 允许 `auto` 与 `size` 策略静态图片输出自适应色彩类型（灰度/索引调色板/RGB/RGBA）无损 PNG（`speed`/`default` 及无缓存模式不受影响） |
| `IMAGE_PNG8` | 在允许有损编码的策略下使用 256 色 RGBA 量化候选。体积和解码耗时取决于素材 |
| `IMAGE_ALPHA_TRIM` | 对固定 1:1 栅格图自动裁掉至少 15% 的透明边，保留原热区。可用 `--image-alpha-trim` 或 Profile 的 `image_alpha_trim: true` 开启。变换、资源替换和 RGB565 抖动跳过自动裁边。 |
| `DEFLATE_ZOPFLI` | 对自动评估的 PNG 候选和分组压缩动画启用离线 Zopfli DEFLATE 压缩 |
| `ANIMATION_EAF4` | 允许 `size` 策略动画与 EAF4 4×4 帧间像素差分竞争择优 |
| `SYMBOL` | 设置 Bundle 和生成头文件使用的 C 标识符 |
| `PROFILE` | 高级编译 Profile；普通工程优先使用目标默认能力 |
| `DEPLOYABLE` | 增加自描述 GMD 元数据，使 Bundle 可脱离生成目录加载 |

没有 `SCENES` 时，工程必须至少包含一个 `scenes/*.json`。不同 Bundle 必须使用
不同 `SYMBOL`。`DEPLOYABLE` 不负责分区、传输、升级、回滚或签名策略。

`COMPONENTS_DIR` 是可选项，场景内组件仍然可用。命名、参数和配套 PC 构建选项见
[可复用项目组件](../guide/scenes.md#定义组件)。未知参数和缺少值的 `COMPONENTS_DIR` 会在配置时
直接报错。

新增三个参数需要 GSPC 支持 `cli_resource_overrides`。加载 GFB 1.3 字体需要配套运行时。

**没有 PSRAM 也能使用 GSP。** 自动配置只计入可分配的 PSRAM。没有 PSRAM 或设置
`CONFIG_SPIRAM_USE_MEMMAP=y` 时，即使勾选 `CONFIG_ESP_GSP_ENABLE_IMAGE_CACHE`，
`gsp_add_bundle()` 也默认使用区域解码，并按内部 RAM 限制动画预算。仅开启 XIP 不会把 PSRAM 加入堆。

- 使用默认区域解码时，普通编码图片入口接受与占位图同尺寸的 QOI，已准备的资源还支持 STORE/RLE。
- 使用 JPEG 编码或在运行时替换 PNG/JPEG 时，保持缓存开关开启。没有可分配的 PSRAM 时，在 `gsp_add_bundle()` 中显式设置正数 `IMAGE_CACHE_BYTES`。按同时使用的**解码后**图片估算预算，给业务留出内存；`65536` 只是示例，不是通用下限。
- 自行注册外部堆时可用显式 `PROFILE` 描述实际配置。需要缓存时设 `image_cache_enabled: true`。直接调用 GSPC 时去掉 `--default-disable-image-cache`，用 `--image-cache-bytes` 指定预算。

如果构建时出现 `GSPC-RS-RUNTIME-IMAGE-CACHE`，说明工程有运行时图片目标但缓存已关闭。可在生成的 `*.context.json` 中查看 `profile.image_cache_enabled`，不要仅凭预算数值判断缓存是否启用。

## 图片缓存与场景切换

零 `image_cache_bytes` 会根据可达 Heap、最大可分配块和场景需求推导预算。首帧前，
运行时先准备当前可见命令使用的编译图片，再用剩余预算预取隐藏页面的图片；即使资源
注册顺序从隐藏内容开始，也会优先准备首屏图片。返回保留的场景时可复用解码结果，超过
预算则优先释放最久未使用的非活动场景 Surface。

预算应容纳可见图片的解码工作集。容纳不下时，启动日志会报告
`Visible scene images exceed cache budget`；已准备的可见图片保持驻留，跳过的图片走
占位和按需解码路径。需要首帧完整就绪时，应增大 `image_cache_bytes` 或减小图片解码
尺寸。动画转场还要求新旧场景工作集同时驻留，其他保留场景也可能在缓存压力出现前
继续占用解码内存。`ESP_GSP_NO_TRANSITION` 避免转场必需的双场景峰值，
但不会主动清空全部非活动缓存。

关闭 `ESP_GSP_FIELD_ENABLE_IMAGE_CACHE` 后，QOI/RLE 等资源按区域解码；运行时
发布的 PNG/JPEG 需要解码图片缓存，在关闭状态下会被拒绝。

即使关闭图片缓存，矢量绘制仍需要额外内存。应使用应用的实际素材和转场测量峰值；
相关内存由框架自动管理。

## 可选渐变行缓存

目前缓存只接入 ESP32-C3 和 Host。其他 ESP 目标保留原有解释器，非零预算会产生启动提示，
不申请缓存。

通过 `ESP_GSP_FIELD_GRADIENT_CACHE_BYTES` 设置每个 UI 实例共享的渐变缓存预算。
默认值为零，保持关闭。水平渐变需要反复绘制到较小条带时，可按实测启用：

```c
esp_gsp_config_t config = gsp_product_config();
esp_gsp_config_set_result_t result = esp_gsp_config_set(
    &config, ESP_GSP_FIELD_GRADIENT_CACHE_BYTES, 2048);
if (result != ESP_GSP_CONFIG_SET_OK) {
    return ESP_ERR_INVALID_ARG;
}
```

预算包含缓存元数据，不包含分配器开销，与图片缓存和显示缓冲区分开计算。所有场景
共享一份缓存，ESP 目标在 UI 创建时申请内部 RAM，在销毁时释放。没有可用水平渐变
就不申请；分配失败时保持原渲染路径。实际申请值不超过最宽可用场景的行数据需求。

不透明 RGB565 水平渐变保存四个 Bayer 相位行，每个像素宽度需要 8 字节；RGB888
保存一行，每个像素宽度需要 3 字节，另加元数据。在 32 位 ESP 目标上，2 KiB 可容纳
240 像素宽的 RGB565 相位行。区域太宽、透明度不足 255 或竖向渐变会回退。
每帧固定首个进入缓存的渐变，避免多个渐变在条带间反复替换。键包含解析后的颜色、
插值几何和裁剪区间，因此不会改变既有像素及 RGB565 抖动结果。

配置 ABI 5 在容量表前新增了 `scene_image_window`。请使用 GSPC 0.14.0，
一起重建核心库、工程配置桥接层和调用方，不要混用 ABI 4 的目标文件或预编译库。
CMake 会拒绝 ABI 4 的编译器。GSPB/GSR 资源格式和
配置 Schema 版本没有改变，重新编译后仍可加载已有的 Schema 2 资源包。

## 相关文档

- [配置模型](../configuration/index.md)：JSON、Kconfig 与 Override 的职责。
- [Kconfig 使用](kconfig.md)：`menuconfig`、默认值和目标专用配置。
- [配置项参考](configuration-options.md)：全部当前配置与只读能力。
- [应用结构](../guide/application-structures.md)：配置结构和所有权。
