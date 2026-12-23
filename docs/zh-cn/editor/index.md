# ESP-GSP Studio 指南

ESP-GSP Studio 是面向 ESP-GSP 工程的独立可视化编辑器。它提供画布设计界面、实时
WASM 预览、属性检查、结构化编辑和 AI 协作功能。

## 在线试用

在浏览器中打开[在线编辑器（beta）](https://gsp-editor-online.pages.dev/)，无需安装桌面应用即可编辑场景。

## 下载

按下表选择与工程配套的 Studio。

| ESP-GSP 工程版本 | GSPC | Studio |
| --- | --- | --- |
| 1.13.0 | 0.14.0 | [0.17.0](#studio-0170) |
| 1.12.0–1.12.2 | 0.13.0 | [0.16.0](#studio-0160) |
| 1.11.0 | 0.12.0 | [0.14.0](#studio-0140) |
| 1.10.4 | 0.11.3 | [0.13.0](#studio-0130) |

### Studio 0.17.0

内置 GSPC 0.14.0 和 ESP-GSP 1.13.0 WASM 模拟器。
初次使用可直接[试用示例](operations.md)，也可[连接 AI 助手](collaboration.md)。
离线编辑和预览只需要安装包。使用独立协作脚本时，再下载脚本包。

固定使用 GSPC 0.13.0 的工程在 Studio 0.17.0 中只读。保留原版本时，请用 [Studio 0.16.0](#studio-0160) 编辑。
设备工程请按[升级与回退步骤](../guide/display.md#从-esp-gsp-112-升级)一起更新 ESP-GSP、Present 和工具链。
若工程根目录已有 `.gspc_version`，请改为 0.14.0。没有则无需新增。

若独立源码包使用 0.13.0 的 `build-context.json`，请保留原文件，在原工程升级并重新构建后再导出。
如果只有编辑器元数据记录了旧版本，仍可正常编辑。

- [Windows x64 安装包](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.17.0-win-x64.exe)
- [Linux x64 AppImage](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.17.0-linux-x86_64.AppImage)
- [Linux x64 DEB](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.17.0-linux-amd64.deb)
- [协作脚本包](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.17.0-scripts.zip)
- [SHA-256 校验清单](https://dl.espressif.com/AE/gsp/gsp-editor/SHA256SUMS-0.17.0.txt)

### Studio 0.16.0

Studio 0.16.0 内置 1.12.0 WASM 模拟器和 GSPC 0.13.0。通过欢迎页、工具栏或应用菜单的
**Language / 语言**，可选择简体中文、English 或**跟随系统**。

- [Windows x64 安装包](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.16.0-win-x64.exe)
- [Linux x64 AppImage](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.16.0-linux-x86_64.AppImage)
- [Linux x64 DEB](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.16.0-linux-amd64.deb)
- [协作脚本包](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.16.0-scripts.zip)
- [SHA-256 校验清单](https://dl.espressif.com/AE/gsp/gsp-editor/SHA256SUMS-0.16.0.txt)

### Studio 0.15.0

Studio 0.15.0 使用内置的 1.12.0 模拟器预览 1.12.0 和 1.12.1 工程。

- [Windows x64 安装包](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.15.0-win-x64.exe)
- [Linux x64 AppImage](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.15.0-linux-x86_64.AppImage)
- [Linux x64 DEB](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.15.0-linux-amd64.deb)
- [协作脚本包](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.15.0-scripts.zip)
- [SHA-256 校验清单](https://dl.espressif.com/AE/gsp/gsp-editor/SHA256SUMS-0.15.0.txt)

### Studio 0.14.0

- [Windows x64 安装包](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.14.0-win-x64.exe)
- [Linux x64 AppImage](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.14.0-linux-x86_64.AppImage)
- [Linux x64 DEB](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.14.0-linux-amd64.deb)
- [协作脚本包](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.14.0-scripts.zip)
- [SHA-256 校验清单](https://dl.espressif.com/AE/gsp/gsp-editor/SHA256SUMS-0.14.0.txt)

### Studio 0.13.0

- [Windows x64 安装包](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.13.0-win-x64.exe)
- [Linux x64 AppImage](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.13.0-linux-x86_64.AppImage)
- [Linux x64 DEB](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.13.0-linux-amd64.deb)
- [协作脚本包](https://dl.espressif.com/AE/gsp/gsp-editor/ESP-GSP%20Studio-0.13.0-scripts.zip)
- [SHA-256 校验清单](https://dl.espressif.com/AE/gsp/gsp-editor/SHA256SUMS-0.13.0.txt)

## 安装

下列命令使用 0.17.0 的文件名。选择其他版本时请替换成实际下载的文件名。
先用 Linux 的 `sha256sum` 或 Windows PowerShell 的 `Get-FileHash` 核对同版本校验清单。

- Windows x64：运行下载的 `.exe` 安装包。
- Linux x64：给下载的 AppImage 添加执行权限后运行，例如
  `chmod +x "ESP-GSP Studio-0.17.0-linux-x86_64.AppImage"`。
  Debian/Ubuntu 可运行 `sudo apt install "./ESP-GSP Studio-0.17.0-linux-amd64.deb"`。

如果 AppImage 提示缺少 FUSE，请在 Debian 或 Ubuntu 上使用 DEB。
Windows 0.16.0 和 0.17.0 的候选安装包未签名，受管设备请先核对安装策略。

编辑和预览使用 Studio 内置工具链。需要构建设备固件时，再按[安装与集成](../getting-started.md)配置 ESP-IDF。

## 打开工程

在 Studio 欢迎页选择 **试用示例**，即可编辑一个小面板。按 **F5** 运行仿真，再按 **F5** 返回编辑后，选择 **另存为项目…** 保存副本。

从零开始时，在欢迎页选择 **新建项目**，选一个空目录或尚无 GSP 场景的 ESP-IDF 工程根目录。
设置场景尺寸和字体，点击 **创建** 生成 `scenes/main.json`。将控件拖到画布上，按 **F5** 预览。

示例默认的 DejaVu Sans 不含汉字。要把标题改成中文，请先在 **样式 → 场景设置 → 默认字体**
中选择兼容中英文的字体。可用 **引用字体文件** 在本机试用。若要随工程分发字体，请按字体许可附上相应说明。

使用 **打开工程** 打开 GSP 工程目录，无需预先创建编辑器元数据。
Studio 会扫描源文件和构建信息，不改写场景或复制资源。
连接协作服务时，Studio 可能在 `.gsp-editor/` 下创建本地状态文件。

场景 JSON 始终可直接由 GSPC 编译。资源路径相对于原始场景文件。编辑器元数据
位于 `.gsp-editor/` 中，未保存的草稿也存放在该目录。清理前请先恢复并保存草稿。

在配套的 Studio 中打开 GSP 的 `examples/usage/motion/` 目录即可试用动效编辑。
已有 `.gspb` 场景包时，可以直接用[独立模拟器](../configuration/simulator-preview.md)运行。

## 功能概览

- **画布编辑** — 在设计画布上拖放、调整大小和排列控件。支持选择、多选和对齐。
- **属性面板** — 在结构化面板中编辑控件属性。属性来源区分本地值、样式和主题。
- **实时预览** — 内置 WASM 模拟器在每次修改后渲染当前场景。
  使用 **仿真 / F5** 打开带动画播放的完整交互式模拟器。
- **场景管理** — 通过标签页创建、重命名、删除和重新排序场景。
  拖动标签页或按 Alt+Left/Right 排序，Studio 会同步更新数字跳转目标。
  未关联构建上下文时，请将固件的 `SCENES` 与**手动导出场景**勾选的文件和编号对齐。
  省略 `SCENES` 时按文件名排序。已关联上下文时，Studio 可直接更新逐项列出的
  `SCENES`，之后需重新构建并刷新上下文。动态生成的列表需要在 CMake 中修改。
- **撤销 / 重做** — 每个场景维护独立的撤销历史。
- **自动保存** — 视觉编辑在最后一次操作后 500 ms 自动保存；
  指针手势（拖动、调整大小）在手势结束时保存。
- **外部变更** — Studio 监听场景、共享组件和工程设置。选择**备份草稿并读取磁盘**，
  可以先把本地修改保存到 `.gsp-editor/drafts/`，再载入外部修改。
- **草稿恢复** — 重新打开工程后选择**恢复草稿**，恢复后将自动保存。
  如遇冲突，请先核对涉及的设置和组件。选择**取消**可同时保留草稿和磁盘文件。
  共享文件已移动时，请先将其放回原路径。
- **组件编辑** — 就地编辑共享组件、复制创建独立变体、
  或通过编译器验证执行分离操作。
- **资源管理** — 导入图片、字体和视频，经编译器验证。
  替换图片保留现有布局尺寸。
- **导出** — 可以继续在 ESP-IDF 中使用、导出可重新构建的独立 UI 目录、
  或导出针对固件 Bundle 上下文的预编译资源。

## 随包工具链

每个 Studio 版本都随附配套的编译器、Schema 和 WASM 运行时，预览和导出均使用这套工具链。

**项目设置** → **随包工具链** 显示实际版本、平台和验证状态。原生工程兼容性使用
编译器版本和格式/ABI 契约。不受支持的原生需求会禁用内容编辑，但源码和恢复
功能仍可访问。

随包工具链使用配置 ABI 5，参见[兼容性契约](../reference/compatibility.md)。

## 构建上下文

对于已有 ESP-IDF 构建的工程，打开**项目设置** → **编译与预览配置**，选择构建目录
和 Bundle。编辑器通过 `gspc doctor <project> --build <build-dir>` 发现上下文，
提供场景顺序、Profile、组件目录、编译器传递和容量限制。

没有构建上下文时，选择 **手动预览配置**，自行设置预览和导出选项。工具栏会显示当前模式。

## 下一步

- [基本操作](operations.md) — 常用编辑工作流。
- [AI 协作](collaboration.md) — 使用 CLI 或 MCP 将编辑交给 AI Agent。
