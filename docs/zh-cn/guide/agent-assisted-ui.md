# Agent 辅助 UI 开发

使用工程选中的 GSPC，可以查询控件、检查场景，并找到应用要调用的 C 接口。以下命令也可直接在终端使用。

## 按任务查找

| 想做什么 | 从哪里开始 |
|---|---|
| 选择控件 | 浏览[控件库](../components/index.md)，或运行 `gspc cards --list` 查看类型和用途。 |
| 用已选控件编写场景 | `gspc cards --brief --guide --resolve-aliases label button` 一次返回编写规则、对象片段、字段类型和枚举、动态字段、布局字段及 `doc_paths`。省略 `--brief` 可查看卡片所选字段的详细定义，`example_path` 指向完整场景。 |
| 检查已有工程或独立场景 | 用 `gspc verify --context <路径>` 读取已有构建上下文（用 `gspc doctor . --build build` 获取路径），也可直接传入场景和目标参数。ESP32-S3 带 PSRAM 的例子是 `gspc verify scenes/main.json --platform-soc esp32s3 --psram`。按需附加 `--layout-check`、`--include-api` 或 `--budget-flash <字节>`。排查图片体积用 `gspc image-audit`，比对热推/OTA 兼容性用 `gspc bundle-diff`。 |
| 判断 C 能否修改某个属性 | 运行 `gspc authoring scenes/main.json --object power --runtime-property color`（也支持 `x`/`y`/`w`/`h`/`opacity` 与颜色别名），查看对象的源位置和当前可用的 C setter。缺少 setter 时，`existing_binding` 说明现有绑定的用途；有可行的新增声明时，`suggestion.add` 给出经编译核对的字段。可加 `--context <路径>` 复用目标配置。 |
| 从 C 更新命名控件 | 运行 `gspc api --context <路径> --name NAME` 查询对象或回调的 C 签名。没有构建上下文时，按目标 Bundle 的 `SCENES` 注册顺序传入实际选用的场景文件。若 `pc/` 下有 `sim_bridge` 工程，也可用 `python managed_components/espressif__esp-gsp/tools/sim_bridge/build.py --project pc --api [NAME...]` 查询这些签名。C 代码包含生成的 Bundle 头文件（默认为 `bundle_gsp.h`）。见[运行时与生成 API](runtime-api.md)。 |
| 在电脑上试界面 | 只看布局、多语言/RTL、控件或声明式动作时可用[场景预览](../configuration/simulator-preview.md)（`sim_bridge/run.py --scenes ... --watch [--i18n i18n.json --locale ar]`）。运行应用自己的 C 回调或定时器时，用 [sim_bridge](../../../tools/sim_bridge/README.md)（`run.py --scenario-schema` 可输出紧凑的场景格式速查）。 |
| 多语言、EAF 静态转换与 LVGL 迁移 | 运行 `gspc i18n check --i18n i18n.json scenes/*.json` 审计缺译、占位符与字宽溢出；用 `gspc eaf-convert` 将 `.eaf` 静态转码为原生动画，或用 `gspc eaf4-export` 生成独立播放文件；用 `gspc migrate-scan <lvgl目录> --emit-skeleton out/` 评估 LVGL 工程并生成场景骨架。 |
| 在真机上预览布局、颜色或资源 | 沿用工程现有的上板流程。若当前固件已有兼容接收端，可按[USB 热推示例](../../../examples/usage/device_live_reload/README_zh.md)只打包并推送资源包。示例重启后恢复固件内置界面。 |
| Light-sleep 唤醒后保留 UI 状态 | 按[待机生命周期](lifecycle.md#接入-esp-idf-light-sleep)接入。沿用应用的唤醒策略，根据板级显示资源的所有权选择保屏或重建。 |
| 交付重启后仍可用的界面 | 更新工程在启动时加载的资源。若资源包内置于应用，用更新后的资源和代码构建并烧录应用。重启开发板，确认界面及其交互。 |

安装了 `jq` 时，可以单独查询某个字段的类型和允许值：

```sh
gspc cards label | jq '.cards[0].fields[] | select(.name == "text_wrap")'
```

`doc_paths` 指向组件包中的文档，源码仓库中的中文控件页位于 `docs/src/content/docs/zh-cn/components/<widget>.mdx`（英文路径省略 `zh-cn/`）。
部分字段只在卡片的 `more_fields` 中列名，完整定义见对应的控件页或[编写参考](../reference/authoring.md)。

查询时间线和骨骼属性时，打开构建生成的 `*.api.json`。`timeline_writable` 表示时间线能否驱动该属性，受关节驱动的属性还会在 `derived_from_joint` 中给出关节名。

## DeepSeek Harness

DeepSeek Harness 插件是可选工具，可识别工程的 GSPC，查询控件、诊断场景并检查 Bundle 体积预算。
使用 DeepSeek Harness 0.2.2-rc.5 和 Node.js 24.9 或更高版本，确保 PATH 中有 `pnpm`。
如果尚未安装 Harness 或 pnpm，请先安装缺少的工具，再添加插件。

```sh
npm install -g @deepseek-ai/dsh@0.2.2-rc.5 pnpm
dsh plugin --profile web add gsp-deepseek-harness@0.1.3
```

已有 profile 的用户也可用上面的插件命令升级，然后重启 Harness。GSP 组件升级与插件升级各自执行。
参见 [npm 包页面](https://www.npmjs.com/package/gsp-deepseek-harness)和
[插件 README](https://github.com/espressif/esp-gsp/blob/dsh-plugin/README.md)。

重启 Harness 后打开 ESP-IDF 应用目录。其他 profile 可以将 `web` 换成对应名称。快速检查使用上次构建的 Bundle 配置。更改 CMake 注册项或目标配置后，构建工程即可刷新配置。

验证固件构建前，请在已激活 ESP-IDF 环境的终端中启动 Harness。若 ccache 在沙箱中无法写入，
可用 `IDF_CCACHE_ENABLE=0` 启动，或将 `CCACHE_DIR` 和 `CCACHE_TEMPDIR` 指向工程内可写的目录。

## 安装 Skill

权威 Skill 位于 [ESP-GSP 仓库](https://github.com/espressif/esp-gsp)的
`skills/esp-gsp-ui`，从公开仓库的 `master` 分支安装。Skill 会根据工程实际选用的
组件文档和 GSPC 工作。Codex 可以通过 `$skill-installer` 安装：

```text
使用 $skill-installer，从 espressif/esp-gsp 仓库的 master 分支安装
skills/esp-gsp-ui。
```

如果已经取得源码仓库，也可以复制或链接到当前编码 Agent 的 Skill 目录。
例如 Codex：

```sh
mkdir -p ~/.codex/skills
cp -R skills/esp-gsp-ui ~/.codex/skills/
```

下一轮对话通过 `$esp-gsp-ui` 调用。Skill 属于 GitHub 开发体验，不进入
ESP-IDF 组件压缩包。使用托管组件的工程仍然包含中英文文档、控件示例与生成参考，
Skill 会读取这些与组件版本匹配的内容。未安装 Skill 时，也可以直接按本指南运行
`gspc doctor`、`gspc cards` 和 `gspc diagnose`。

## 迁移 LVGL 场景

提供原工程路径及需要迁移的页面或流程即可。Skill 会读取相关调用、实际选中的 LVGL
头文件、配置与构建信息，无须提前确认版本。可以请求只评估、迁移单页或迁移完整应用。

```text
使用 $esp-gsp-ui，把 /path/to/lvgl-project 的设置页迁移为原生 GSP 场景和 C 集成。
保留亮度提交时机、Wi-Fi 状态及返回重进行为，保持原有视觉意图。
构建受影响应用，通过真实输入核对状态，并说明尚未完成的部分。
```

要还原原界面，请提供原始素材和需要保留的 LVGL 界面状态截图，并说明哪些地方要改。
如需比较性能，在同一块板上用相同负载测量两个版本。

Skill 的 `references/lvgl-migration.md` 说明语义差异和集成检查。源码 checkout 中的
`examples/usage/design_reference` 提供迁移示例，也可以运行对应的 LVGL 版本作对照。

## 提供有效需求

从参考设计开始时，提供独立参考图、原始素材、字体文件、逻辑尺寸，以及需要实现的
状态和动作。普通场景编写不依赖设计工具插件。交互控件和动态文字保持原生对象，
静态装饰使用独立图片；用实际输入和应用状态验证功能，并与独立设计对照画面。
运行时文字变化不会自动推动兄弟对象重排。

提供工程路径，描述希望实现的页面行为即可。Skill 会从现有工程读取芯片、显示、
Bundle 和工具配置。新工程可在需求中补充相关的显示尺寸或方向；已有工程配置会优先
用于确定这些信息，工程中没有表达且会影响产品行为的选择可以直接写在需求里。

页面状态、动态数据、导航、可用资源和需要检查的交互，都有助于明确需求。
无需事先了解生成 API 名称或资源 slot 规则。

创建页面时可以这样描述：

```text
在这个 ESP-IDF 工程中使用 $esp-gsp-ui。为 480x320 RGB888 显示创建
scenes/settings.json，包含亮度 Slider、Wi-Fi Toggle、语言 Dropdown 和返回动作。
接入生成 API，构建工程，并在模拟器中预览页面。
```

使用参考图时，应说明它是视觉参考，还是必须随产品发布的真实资源。静态图不能说明
按下、禁用、滚动、加载、错误和导航行为；这些状态有要求时应在需求中明确。

修改现有 UI 时，应描述具体行为，而不是要求无差别重写：

```text
使用 $esp-gsp-ui 为 scenes/setup.json 增加应用数据驱动的 Wheel。
选项由应用提供，加载后可能变化；尽量保留当前选中项，支持空列表，
并预览滚动和选择行为。
```

排查问题时，描述操作步骤和预期结果即可：

```text
使用 $esp-gsp-ui 排查：点击 Enter 切换到时钟页后，同一位置的卡片也被触发。
请在模拟器中复现、定位并修复，让一次触摸只触发起始页面。
```

## 工程配置与场景诊断

`doctor` 的 `build_contract` 包含目标、组件名称和源码路径。构建目录与当前工程或芯片不符时，可从
`stale_reasons` 查看原因。Bundle 上下文为 `pending` 时先构建该 Bundle；修改 CMake、sdkconfig 或 Profile 后重新生成上下文。
上下文诊断会同时检查注册的场景、共享资源和工程容量。常见报错和 `--fix` 的用法见[诊断说明](../configuration/troubleshooting.md#结构化修复建议)。

## 预览结果与交互

- **场景来源。** daemon 的 `compile/preview` 通过 `success`、`stale`、`inputIdentity` 和 `artifactIdentity` 标明本次输入与实际展示的 Bundle。编译失败时，画面可能仍显示上一次成功结果。预览使用同一次编译的 Bundle 和 API 文件。
- **布局与文字。** 编译器支持 `scene_inspection` 时，可通过 `inspect: {"name":"title"}` 查找初始位置由哪个对象或样式控制。编译级 `GSPC-TEXT-CLIPPED` 会指出初始静态文字的裁切。daemon 的 `diagnostics/pull` 可在 `doctor/get` 声明支持时选择 `level: "compile"`。
- **点击与切页。** 用坐标点击检查重叠控件，可通过 `callbacks: []` 表达空白区域不应触发回调。用 `wait_component` 等待 Drawer 或 PageFlow 停稳，切页后用 `wait_scene` 观察当前页面。键盘读取、截图对比与输入断言见[原生场景测试](../../../tools/sim_bridge/README.md#repeatable-application-checks)。

## 选择预览路径

在已安装 ESP-GSP 组件、且提供 `pc/CMakeLists.txt` 的应用根目录运行：

```sh
python -m pip install -U esp-gsp-tools
python managed_components/espressif__esp-gsp/tools/sim_bridge/run.py --project pc
```

浏览器可以操作由应用 C 代码驱动的界面。新工程可先[运行 Hello World 示例](../getting-started.md#在电脑上运行示例)。
要重放操作，在命令后加 `--scenario pc/check.json`。[开关测试示例](../../../tools/sim_bridge/README.md#repeatable-application-checks)先检查回调和开关状态，再等滑块到位后截图。各步结果记录在 `report.json` 中。
面板方向、触控映射和刷新时序见[显示集成](display.md)。

## 验收组合更新

多个更新需要共同完成时，使用[目标帧回执 RPC](update-receipts.md#模拟器与-ai-操作)。
保留返回的原样回执 ID，确认结果为 `COMPLETE` 后再比较目标区域与参考图；根据后端能力和实际到达
的阶段区分渲染证据与设备显示证据。验收结束后调用 `release_update` 释放回执，
目标或画面对比失败时也应释放。
