# DesktopPetAgent V1.2 桌宠形象模块设计

## 目标与范围

V1.2 在现有 PySide6 应用中增加真正的桌面悬浮宠物窗口，同时保留 `MainWindow` 作为控制面板。桌宠支持透明置顶显示、角色图片、左键拖动和右键菜单；设置保存后，控制面板和桌宠名称同步刷新。

本阶段不实现聊天、大模型 API、截图、OCR、语音、主动互动、电脑自动控制、Live2D 或动画。

真实用户档案 `memory/profile.json` 当前包含桌宠名“小雨”等未提交配置。实现和测试不得覆盖、还原或提交该文件；测试必须向 `MemoryManager` 注入临时档案路径。

## 架构

采用简单 `AppController` 协调以下三个组件：

- `MemoryManager`：继续作为唯一的 `profile.json` 读写边界。
- `MainWindow`：继续提供控制面板和设置入口，保存成功后发出统一 `profile_updated(dict)` Signal。
- `DesktopPetWindow`：只负责悬浮桌宠的显示和输入事件，通过 Qt Signal 请求控制器执行设置、显示/隐藏控制面板和退出操作。

`AppController` 持有两个窗口及 `MemoryManager`，负责连接信号和管理启动状态。它不是事件总线，不注册全局服务，也不包含未来功能抽象。

## DesktopPetWindow

### 窗口属性

窗口基于 `QWidget`，使用：

- `Qt.FramelessWindowHint`：无系统边框。
- `Qt.WindowStaysOnTopHint`：保持置顶。
- `Qt.Tool`：尽量避免显示任务栏入口。
- `Qt.WA_TranslucentBackground`：启用透明背景。

窗口仅包含一个用于显示角色或占位内容的 `QLabel`，布局边距为零。

### 角色图片

默认图片路径由 `config.py` 定义为 `assets/character/idle.png`。构造函数允许注入其他路径，供测试隔离使用。

加载规则：

1. 使用 `QPixmap` 读取图片。
2. 文件不存在或 `QPixmap.isNull()` 为真时，进入占位模式，不抛出异常。
3. 原图宽度不超过 260 且高度不超过 400 时，按原始像素尺寸显示，不放大。
4. 任一尺寸超过上限时，以 `Qt.KeepAspectRatio` 和 `Qt.SmoothTransformation` 缩小到 260×400 边界内。
5. QLabel 和窗口尺寸匹配最终显示尺寸，透明区域由图片自身 alpha 通道决定。

缺图或损坏时显示 180×180 的圆角矩形，文字为“未设置形象”。占位样式使用半透明背景、圆角和可读前景色。

### 名称显示与更新

构造函数接收已标准化的 profile。`refresh_profile(profile)` 更新内部档案和当前名字，并设置：

- Tooltip：`桌宠名：<pet_name>`。
- 右键菜单第一项：禁用的名称标题 `桌宠：<pet_name>`。

菜单每次打开时创建或刷新，因此保存新名字后下一次右键会立即显示新值。

### 拖动

- 左键按下时记录鼠标全局坐标与窗口左上角的偏移。
- 左键保持按下并移动时，将窗口移动到全局坐标减偏移的位置。
- 左键释放时清除拖动状态。
- 右键不触发拖动。

V1.2 不持久化窗口坐标；后续可将尺寸和位置加入配置。

### 右键菜单和信号

窗口公开四个无参数 Signal：

- `open_settings_requested`
- `show_main_window_requested`
- `hide_main_window_requested`
- `quit_requested`

右键菜单依次包含名称标题、分隔线以及“打开设置”“显示主窗口”“隐藏主窗口”“退出程序”。动作只发出对应 Signal，DesktopPetWindow 不访问 MainWindow 或 QApplication。

## MainWindow 变更

`MainWindow` 新增 `profile_updated = Signal(dict)`。设置窗口保存后由一个内部处理方法：

1. 调用现有 `refresh_profile(profile)` 更新标题和问候。
2. 发出 `profile_updated(profile)`。

`open_settings()` 继续负责创建 `SettingsWindow`，但将其 `profile_saved` 连接到上述内部处理方法。MainWindow 不持有 DesktopPetWindow，也不承担应用退出和窗口可见性协调。

## AppController 与启动流程

`AppController` 构造函数接收 `QApplication` 和 `MemoryManager`，并创建 `MainWindow` 与 `DesktopPetWindow`。为了测试图片行为，可选注入角色图片路径。

连接关系：

- `MainWindow.profile_updated` → `DesktopPetWindow.refresh_profile`
- `DesktopPetWindow.open_settings_requested` → `MainWindow.open_settings`
- `show_main_window_requested` → 控制器显示、置前并激活 MainWindow
- `hide_main_window_requested` → `MainWindow.hide`
- `quit_requested` → `QApplication.quit`

`start()` 显示 DesktopPetWindow 并隐藏 MainWindow。`main.py` 创建 QApplication、MemoryManager 和 AppController，调用 `start()` 后进入事件循环。控制器在事件循环期间保留强引用，避免窗口被垃圾回收。

## 错误处理

- 档案读取失败沿用现有启动错误对话框和非零退出码。
- 图片缺失、格式损坏或 Qt 无法解码时显示占位形象，不中断启动。
- 设置保存失败继续由 SettingsWindow 显示错误并保持对话框打开。
- 不吞掉与档案相关的 JSON、权限或磁盘异常。

## 测试策略

pytest 继续使用 `QT_QPA_PLATFORM=offscreen`，所有档案写入 `tmp_path`。

自动化测试覆盖：

- DesktopPetWindow 包含无边框、置顶和 Tool flags，并启用透明背景属性。
- 缺失图片进入 180×180 占位模式且不崩溃。
- 使用测试生成的 520×800 图片时缩小到 260×400；使用较小图片时不放大。
- 创建右键菜单后触发四个 QAction，分别发出对应 Signal。
- `refresh_profile()` 更新 Tooltip 和菜单名称标题。
- AppController `start()` 后桌宠可见、MainWindow 隐藏。
- MainWindow 的 profile 更新信号使自身标题、问候及桌宠 Tooltip 同步。
- 更新入口烟雾测试，验证 AppController 启动并能退出事件循环。

鼠标拖动在自动化测试中只验证核心位置计算或基础事件路径。由于离屏 Qt 平台不代表真实桌面窗口管理器，最终验收还需在真实桌面手工拖动，并逐项触发右键菜单。

## 验收标准

- `python main.py` 默认只显示桌宠悬浮窗口，控制面板隐藏。
- 有效 `idle.png` 按原始尺寸显示，仅在超过 260×400 时等比例缩小。
- 图片缺失或损坏时显示 180×180 圆角占位形象。
- 桌宠可用左键拖动，右键菜单四项操作均生效。
- 设置修改桌宠名后，控制面板和桌宠 Tooltip/菜单标题无需重启立即刷新。
- 完整 pytest、编译检查和离屏启动烟雾测试通过。
- 当前真实 `memory/profile.json` 保持未提交且内容不被更改。
