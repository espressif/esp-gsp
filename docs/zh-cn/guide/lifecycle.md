# 生命周期与线程

## 推荐 API 层级

普通应用使用满足需求的最窄接口：

1. 包含生成的 `<symbol>_gsp.h`。
2. 从 `gsp_<symbol>_config()` 获得 Bundle 配置。
3. 用生成的 `gsp_<scene>_<object>_*()` 操作命名控件。
4. 用 `esp_gsp_on_event()` 配合生成的事件判断函数。
5. 只有生成对象 API 不覆盖数据驱动需求时，才使用通用图片、Canvas、集合或导航 API。

Bind、稳定 Key/Property 和原始 Widget/Template API 可用于兼容已有应用、编写编辑器或通用桥接。

## 启动顺序

1. BSP 初始化面板、Framebuffer、旋转、字节序和可选触控。
2. 应用包含 Bundle 头文件，从 `gsp_<symbol>_config()` 创建配置。
3. 使用 `ESP_GSP_ESP_LCD_CONFIG_INIT()` 创建显示适配配置。
4. 调用 `esp_gsp_esp_lcd_start()`，再注册事件、列表、媒体或 Canvas 回调。
5. 通过命名控件 API 提交初始产品状态。

若绑定、事件或定时器必须在首帧前就绪，使用
`esp_gsp_esp_lcd_start_prepared()` 的准备回调完成初始化。

## 独立于固件加载整套 UI

首次推送界面请参考[真机热重载示例](../../../examples/usage/device_live_reload/README_zh.md)。C3、P4、S3、S31 默认使用原生 USB。C61 以及启用 UART0 的 S3 RGB 和 S31 通过 USB 转串口连接，推送时加上 `--uart`。

固件支持加载独立 UI 包后，修改布局、样式或声明式动效只需重新打包场景并交付新包。新增原生 C 回调仍需编译固件。
在 ESP-IDF 工程根目录打包要交付的场景。以下命令使用[入门场景](../getting-started.md#编写第一个场景)，
目标为带 PSRAM 的 ESP32-P4，输出格式为 RGB565：

```sh
gspc pack scenes/main.json --platform-soc esp32p4 --psram \
  --pixel-format rgb565 --deployable -o hello.gspb
```

打包替换 UI 时，沿用应用的场景尺寸、像素格式和 Bundle 配置。

1. 将 `hello.gspb` 交给设备应用。由应用实现 USB 接收或存储读取，并按需选择 Flash 分区、认证和回滚策略。
2. 包含头文件 `esp_gsp_deployable.h`，将完整的包放在 64 字节对齐的缓冲区，调用
   `esp_gsp_deployable_bundle_open(data, size, true, &bundle)` 校验 CRC，再用
   `esp_gsp_deployable_bundle_make_config(bundle, &config)` 生成 `esp_gsp_esp_lcd_start()` 所需的配置。
3. UI 存活期间保持缓冲区内容不变、包句柄有效。UI 销毁后，先调用
   `esp_gsp_deployable_bundle_close(bundle)`，再释放缓冲区。

要让新版 UI 继续触发同一个 C 回调，保留场景中填写的回调名称，用
`esp_gsp_deployable_bundle_action_key()` 将各场景的动作 ID 映射到该名称对应的稳定键。

要在已有 LCD 会话中替换临时 UI，新包的逻辑宽高和像素格式须与显示配置一致。
使用 `esp_gsp_esp_lcd_replace_on_session_prepared_ex()`，根据会话结果判断何时可以释放旧包。
详见[挂起、替换与恢复](#挂起与临时应用)。

## 配置生命周期

`gsp_<symbol>_config()` 会写入 `struct_size`、Bundle 和生成目录。手工构造配置时从
`ESP_GSP_CONFIG_INIT()` 开始；LCD 配置从 `ESP_GSP_ESP_LCD_CONFIG_INIT()` 开始。

在 UI 的整个生命周期内，保持 Bundle 字节、组件目录、可选轮廓字体字节、借用的字体目录及其底层数据有效。
独立启动的 UI 须等到 `esp_gsp_stop()` 成功返回后才能释放这些资源。

编译后的 Bundle 字节应保持不可变。同一次加载可以复用场景、共享内嵌图片及字体已经通过的
CRC 校验结果，但仍执行结构和边界检查。校验结果不跨 UI 实例保留，外部字体目录
单独校验。

## 提交状态与异步更新

ESP-IDF 加速器由 UI 实例共享。首次有效引用设置策略，后续引用保留该策略并维持
后端寿命；同时运行的实例应使用一致的加速设置。释放所有实例后再改变共享策略，
启动失败不会修改已有实例的策略。

ESP-IDF 上的 setter 把更新提交到渲染任务。返回成功表示更新已接受，不表示屏幕已经
完成提交。普通业务流不要每次 setter 后调用 `esp_gsp_flush()`；仅在测试截图、顺序
切换或停止前等明确同步边界使用。

```text
应用任务 → 命令队列 → 渲染任务 → 状态提交 → 渲染
```

Getter 读取当前场景已经提交的状态；另一个任务刚调用 Setter 后立即读取，仍可能看到
旧值。相关标量必须原子可见时，使用 `esp_gsp_component_set_many()` 或
`esp_gsp_component_set_properties()`，不要依赖多个异步 Setter 的到达顺序。
例如，时钟组件生成的 `*_set_time()` 一次更新三根指针。PC 桥接每次最多提交
16,384 项。如果返回 `ESP_GSP_ERR_NOT_SUPPORTED`，请一起升级模拟器和 WASI 模块。

## 同步栅栏

`esp_gsp_flush(ui, timeout_ms)` 等待调用前已提交的命令被应用，并等待随后一次显示提交
尝试完成。它适用于确定性测试、截图和有序停止，不应放入动画或遥测循环，也不能从
渲染或解码任务回调中调用。超时不会取消已经进入队列的栅栏；渲染错误仍通过
`esp_gsp_render_error_stats()` 获取。

后台图片替换在栅栏完成时仍可能正在解码。需要截图包含新图片时，先等待对应图片完成回调
报告 `GSP_OK`，再用 flush 同步后续渲染尝试；flush 不代替解码完成通知。

## 回调上下文

以下回调运行在框架任务上，必须快速返回：

- UI 事件与定时器；
- List/Grid/Wheel/Message List 数据绑定；
- 图片释放；
- Canvas Direct Draw；
- 指针观察和 pinch 通知。

网络、存储、传感器访问和产品状态转换应通过队列或任务通知交给应用任务。应用完成
处理后，再通过 setter 更新界面。

普通渲染任务回调可以使用 setter，状态可直接应用；Canvas Direct Draw 正处于绘制过程，
不能调用修改 GSP 状态的 API。不要从渲染或解码任务回调中调用 flush 或 stop。

替换临时应用或恢复 Hub 时，框架会等该应用的在途解码与源释放完成后再销毁应用。
这些回调应快速返回；等待期间不会持有渲染任务的缓存锁。

## 媒体所有权

| 模式 | 调用后缓冲区责任 |
|---|---|
| COPY | 框架复制数据，调用返回后应用可释放原缓冲区 |
| BORROW | 保持字节不可变，直到该缓冲区的释放回调执行 |
| TAKE | 仅成功提交后转移所有权；提供释放回调时由回调释放，否则框架调用 `free()` |

立即提交失败不转移 BORROW/TAKE 所有权，也不会随后调用释放或完成回调。
已发布图片会保留编码输入，以便缓存淘汰后重新解码；预算还须包含已接受但仍在队列、
解码或等待发布的替换输入。取消请求后，在途解码也可能暂时保留输入。

Canvas、列表数据源和回调上下文同样遵守各自的绑定生命周期。成功提交
`esp_gsp_canvas_stop()` 并成功 flush 后才能释放 Direct Draw 上下文；借用帧必须等各自
释放回调后才能复用。停止生产者本身不会归还已经提交的帧。

## List 绑定生命周期

每个逻辑 List 或 Wheel 在一个 UI 实例内只绑定一次，并保存返回的 Handle。绑定会在
场景切换时保留：页面隐藏时行实例被停放，再次可见时重新激活。

不要在每次 Scene Ready 事件中重复调用 `esp_gsp_list_bind_component()`，否则会持续
占用 List Pool，最终返回 `ESP_GSP_LIST_NONE`。数据总数变化时调用生成的
`set_total()`，可见数据变化时调用 `refresh()`。当前 API 没有单独 Unbind；所有绑定
在 `esp_gsp_stop()` 中释放。

## 停止顺序

1. 应用停止产生新帧、新行数据和新异步请求。
2. 解绑或关闭外部生产者，等待其不再进入框架。
3. 从应用任务调用 `esp_gsp_stop()`，不要在框架回调内部停止。
4. 停止完成后再释放借用缓冲、数据源、字体、Bundle 和 BSP 资源。

挂起/恢复只暂停运行行为，不转移资源所有权。需要销毁资源时仍应完成正式停止流程。

`esp_gsp_stop()` 可能返回 `ESP_GSP_ERR_TIMEOUT`；此时 Handle 仍归应用所有，可以重试。
成功后 Handle 和框架拥有的全部回调注册均已失效。

## 暂停和恢复同一个应用

`esp_gsp_esp_lcd_pause()` 暂停当前 UI 并等待 Presenter 栅栏，不销毁应用。
保存 Pause Token，通过 `esp_gsp_esp_lcd_resume_paused()` 恢复原应用；保留 Hub 会话中的
临时应用也使用同一路径。

pause 返回 `ESP_ERR_TIMEOUT` 时，可以继续使用原 UI，`out_pause` 为 NULL。
返回 `ESP_ERR_NOT_FINISHED` 时，表示回滚恢复失败，`out_pause` 会返回可用于
重试 `resume_paused()` 的有效 Token。这不代表显示交接已经就绪：传输／呈现栅栏可能
仍未完成，不能把显示交给另一个生产者。其他 pause 错误不转交 Token。
resume 失败时原应用和 Token 继续保留，供再次恢复；只有成功才消费 Token。
全过程都要保留借用资源。

## 接入 ESP-IDF Light-sleep

需要静态界面按需唤醒时，启动后调用 `esp_gsp_esp_lcd_set_event_driven_idle(ui, true)`。
静态页上的渲染和解码等待命令、输入或下一个期限，触摸轮询、动效和渲染恢复继续按各自节拍运行。
应用负责配置 ESP-IDF 自动 Light-sleep 和能在睡眠中工作的唤醒源。

需要由应用进入待机时，在应用任务中完成以下步骤。

1. 暂停会访问 UI 或外部存储的应用生产者，再调用 `esp_gsp_esp_lcd_prepare_sleep()`。
   成功后渲染、解码、Presenter 和渲染加速器已经停稳，场景和控件状态由暂停令牌保留。
2. 保留面板时可以直接进入待机。若要释放显示硬件，先调用 `esp_gsp_esp_lcd_detach_paused()`，
   成功后由 BSP 释放面板和触摸。借用的 Presenter 由其所有者停止和释放。
3. 唤醒后恢复曾断电的资源读取通道。若已解绑显示，先重建硬件，再通过 `esp_gsp_esp_lcd_rebind_paused()` 绑定新句柄。
   `esp_gsp_esp_lcd_resume_paused()` 恢复同一个 UI 并全量重绘。
   需要在首帧前登记帧完成通知时，使用 `esp_gsp_esp_lcd_resume_paused_prepared()`。

待机准备返回 `ESP_OK` 后才能释放硬件或进入待机。若返回 `ESP_ERR_NOT_FINISHED`，保留令牌并重试恢复。
恢复成功时会消费令牌，应用可继续提交 UI 更新。部分解绑失败时，保留令牌和板级资源并重试解绑。
解绑会取消旧显示的待完成帧回执。首帧失败后重试可能再次调用准备回调，注册回调和定时器时应避免重复注册。

待机期间的系统唤醒期限由应用维护。恢复时每个已到期的 UI 定时器执行一次，随后按原周期运行。
升级到 ESP-GSP 1.13 时，按[显示配置指南](display.md)迁移至 Present 2.x，
使用配套的预编译库重新构建应用。RGB/MIPI 使用双缓冲或三缓冲。
提交成功仅表示已受理，确认显示需等待被跟踪帧的显示回执。

- BSP 单独配置 Light-sleep 唤醒源。`touch_wake_from_isr` 在已绑定的触摸设备触发中断时通知应用。
  若要让第一次触摸只用于唤醒，应用先清理唤醒触摸报告，等手指抬起再恢复 UI。
  触摸设备已解绑或断电时，由 BSP 提供可用的唤醒路径。
- ESP32-S3 的 ESP-IDF RGB panel 驱动在面板存活期间持有 PM 锁。待机前先解绑 GSP，再由 BSP 删除 RGB panel，唤醒后重建重绑。只关背光会保留该锁。
- 流式字体和 EAF4 播放依赖原挂载和打开的文件在待机期间保持有效。重新挂载前须关闭流。
  暂停的 UI 仍借用流式字体。若产品会给存储断电，可把字体预读到内存，或停止 UI 后再更换挂载。

[Light-sleep 示例](../../../examples/usage/light_sleep/README.md)演示了如何在待机时保留 QSPI 面板（S3 ST77916 和 C61 ST77926），以及如何在唤醒时重建 P4 的 MIPI-DSI 显示。UI 恢复次数只反映应用行为，是否进入浅睡眠请查看 IDF 的睡眠计数。

## 挂起与临时应用

ESP-LCD 适配器可以保留一个 Hub UI 与显示任务，同时在同一显示 Host 上运行临时
Bundle：

```text
Hub → suspend → Session → 启动临时应用 → 停止临时应用并恢复 Hub
```

从应用任务调用 `esp_gsp_esp_lcd_suspend()`。成功后 Session 持有 Hub 的运行时、
场景和组件状态，已解码图片 Surface 会释放，挂起期间不得再通过 Hub Handle 提交工作。

若临时应用需要较大的连续内存，可以在成功 suspend 后、调用
`esp_gsp_esp_lcd_start_on_session*()` 之前显式调用
`esp_gsp_esp_lcd_trim_session(session, timeout_ms, &released_bytes)`，归还闲置的
viewport 快照 atlas。对 Pause Token 使用 `esp_gsp_esp_lcd_trim_paused()`。
这只回收可重建 atlas，不释放组件状态、字体、借用源或显示缓冲；不调用时仍按原策略复用。
返回字节数为 atlas 负载，不含分配器开销，也不保证其他模块能获得同样大小的连续块。

回收在暂停的渲染任务中执行，等待 Presenter 与加速器栅栏；失败不释放 atlas，也不消费
Session/Pause Token，可以重试或恢复。`ESP_ERR_NOT_FINISHED` 表示未能确认加速器读取已结束。
`timeout_ms` 限制 Presenter 等待，任务派发和加速器同步可能更久。调用方应从应用任务
串行执行该 UI 的生命周期操作。恢复仍走原来的 resume 接口，强制完整首帧；后续手势按需重新捕获。

若 suspend 返回 `ESP_ERR_NOT_FINISHED`，表示回滚也未能恢复 Hub，`out_session` 仍会
返回一个没有临时应用的有效 Session。保留它，通过
`esp_gsp_esp_lcd_resume(session, NULL, &hub)` 重试，或销毁 Session。
其他 suspend 错误不会向调用方转交 Session。

`esp_gsp_esp_lcd_start_on_session()` 要求临时 Bundle 的逻辑宽高和像素格式与保留显示
一致。常驻渲染任务不会扩大栈；新应用需求超过原预算时返回 `ESP_ERR_INVALID_SIZE`。
创建 Hub 时用 `task_stack_size` 覆盖最耗栈的临时应用；标准构建中的动态字体或矢量路径
可能至少需要 32 KiB。临时应用配置不能扩大已有任务，详见[栈预算](../reference/configuration.md#内存吃紧时如何调整)。

用返回的临时应用 Handle 调用 `esp_gsp_esp_lcd_resume()`；它会停止临时应用、
恢复 Hub、安排完整首帧，并在成功时消费 Session。没有临时应用时可用
`esp_gsp_esp_lcd_session_destroy()` 销毁挂起的 Hub 和显示 Host。
临时应用应通过 Session 的 resume/replace 接口停止；共享 Hub 运行时的临时 Handle
不能使用 `esp_gsp_stop()`。

错误路径推荐使用 Session 的 `_ex` 接口。旧 `replace_on_session_prepared()` 在“暂停旧
App 失败”和“启动新 App 失败但已恢复 Hub”时，可能返回同一个错误及 NULL 新 App 输出，
但旧 App 和 Token 的生命周期不同，不能仅按最终错误码判断。

用 `ESP_GSP_ESP_LCD_SESSION_RESULT_INIT()` 初始化结果，并传入所持有 Session 指针的
地址。SDK 消费 Token 时会将该指针置 NULL。`result.outcome` 明确区分输入未变、旧 App
仍保留、新 App 已启动、保留空 Session 和 Hub 已恢复；`app`/`hub` 返回相应 Handle。
UNCHANGED 表示输入生命周期未变，不能把此时 NULL 输出 Handle 当成旧 App 已销毁。

APP_RETAINED 时保留旧 App 的回调上下文。replace 达到 APP_STARTED、EMPTY 或 HUB_RESUMED
时，传入的旧临时 GSP App 已销毁；APP_STARTED 仍须保留新 App 上下文。空 Session 用
`esp_gsp_esp_lcd_resume_ex(&session, NULL, &hub, &result)` 重试。Hub 恢复时 Token 虽已消费，
Hub 及其借用源仍在正常存活，不能随 Token 一起释放。

`stage`/`operation_error` 记录主操作失败，`recovery_error` 保留 start/replace 自动恢复
Hub 的原始错误，未尝试恢复时为 ESP_OK。结果描述生命周期和运行时激活，不是屏幕已显示
的回执。生命周期仍需应用串行调用。结果 `struct_size` 不匹配时无副作用、结果保持原样；
使用初始化函数，不能在尺寸拒绝后把旧结果当作本次结果。

临时应用的创建、兼容性或激活失败后，适配器尝试恢复 Hub。恢复成功会消费 Session，
并返回原启动错误；`ESP_ERR_NOT_FINISHED` 表示 Hub 恢复也失败，Session 仍有效且没有
临时应用，`out_gsp` 为 NULL，可使用 `app = NULL` 重试 resume 或销毁。入口指针／会话状态校验拒绝则
保持 Session 不变。替换临时应用的启动失败遵循同一规则。

resume 在暂停临时应用时失败，会保留该应用；临时应用已销毁、但 Hub 恢复失败时，
返回 `ESP_ERR_NOT_FINISHED`，`out_hub` 为 NULL；此后用 `app = NULL` 重试，不能再传已销毁的 Handle。
Session 仅在恢复或销毁成功时消费。销毁失败后只继续重试销毁，不再 start/resume；
借用的素材和显示资源必须保留到销毁成功。

完整函数签名见[函数级 API 参考](../reference/api-functions.md)。

## 目标帧完成

用[目标帧更新回执](update-receipts.md)区分已接受、已应用、已渲染、已传输和硬件确认。
应用自有任务的静态栈核算见[编译器栈证据](stack-usage.md)。

## 组件时间线

在场景根节点用 `timelines` 为命名组件编写关键帧。大于零的 `duration_ms`
用于动画。省略时长或设为零时，各轨道用 `value` 定义立即应用的姿态。

```json
{
  "timelines": {
    "tilt": {
      "duration_ms": 300,
      "tracks": [
        {"target": "needle", "property": "rotation",
         "keyframes": [{"time_ms": 0, "value": 0}, {"time_ms": 300, "value": 30}]}
      ]
    }
  }
}
```

给可交互对象的 `events` 添加
`{"event":"click","action":"timeline_play","timeline":"tilt"}` 即可触发。
也可以用 `timeline_pause`、`timeline_resume` 和 `timeline_stop` 控制播放，
或用 `timeline_seek` 和 `position_ms` 定位到指定毫秒并保持该姿态。
C 应用可直接调用编译生成的 `<scene>_actions.h` 时间线函数。

`additive: true` 的关键帧记录相对偏移，适用于在现有姿态上叠加呼吸或轻微抖动。
用 `blend_ms` 平滑切换片段，用轨道的 `spring` 设置回弹。
位图和 SVG 组件使用相同的时间线接口。

## 关节与时间线

时间线以角度（度）编写关节旋转，C 组件接口以 0.1° 为单位。骨架驱动的图层
`x`、`y` 和 `rotation` 可用于读取最终姿态。写入时选择关节，独立的透明度和
矢量形变仍可写在图层上。编译生成的 `*.api.json` 用 `timeline_writable` 标明属性能否由时间线写入，
受关节驱动的属性还会在 `derived_from_joint` 中列出对应关节名。

需要两段关节的末端跟随目标时，可在 `rigs` 中声明 `ik_chains`，
再调用生成的 `reach` 和 `release` 函数。完整示例见[参数化动效](../../../examples/usage/motion/README.md)。

定位时间线会立即采样轨道指定的关节角度。其他关节弹簧、IK 和注视控制器继续按原节奏运行，单独驱动口型或外观不会重置它们。

`couple` 读取本帧已提交的局部旋转输入，采样发生在约束、IK 和关节弹簧之前。
这支持同帧双向联动。需要继承父关节求解后的世界变换时使用 `parent`。

运行 `gspc bundle-info ui.gspb --format json`，各场景的 `motion` 列出轨道、
关键帧、弹簧轨道、关节、可用 IK 父子对和约束条数。包级 `motion_capacity` 给出一个
UI 实例保留的元素数，各缓冲区分别取所有场景中的最大值。纯静态包的容量均为零。每个片段（含静态姿态）
占一个播放槽。任一场景使用轨道弹簧时，其查找表按最大轨道数分配。FK 更新槽按
实际输出属性数分配。每个可用的父子对可由 C API 动态启用一个 IK 控制器，上限为八个。
每个关节内含一个弹簧状态，每个 IK 或视线控制器内含两个。关键帧和约束直接读取包内
数据。换算字节数时以目标构建的类型大小和对齐为准。
