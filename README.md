# DesktopPetAgent

DesktopPetAgent 是一个桌面陪伴型智能体项目。当前版本提供 PySide6 桌宠悬浮窗口、帧动画、控制面板、设置、文字聊天、Quick Chat，以及带安全边界的本地 Agent Console。

## 功能速看

- **桌面交互**：透明置顶桌宠、拖动/点击区分、右键菜单、设置窗口、角色动画和回复气泡。
- **文字聊天**：默认离线 Fake 模型，可选 DeepSeek 文本模型；聊天历史只保存在本地，真实 `memory/chat_history.json` 不提交。
- **Quick Chat**：Windows 下 `Ctrl + Alt + Space` 打开轻量快捷聊天，与主聊天共用同一条文字发送链路。
- **Agent Console**：`Ctrl + Alt + A` 打开本地 Agent 工作台，支持 `/calc`、`/time`、`/tools`、`/help`、`/status`、`/today`、本地笔记、待办和提醒。
- **安全边界**：读操作完全离线；创建笔记、待办、提醒等本地写入必须“确认一次”；普通聊天和 Quick Chat 不会被误判为 Agent 命令。
- **工程实践**：使用 pytest 覆盖桌宠 UI、文字聊天、Agent 工具、配置注入、隐私边界、快捷键隔离和语音核心抽象；开发过程中使用 Codex 协作进行需求拆分、TDD、重构和 QA 文档化。

## 环境要求

- Python 3.10 或更高版本
- Windows、macOS 或 Linux 桌面环境

## 安装

在项目根目录执行：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

macOS 或 Linux 激活虚拟环境时使用：

```bash
source .venv/bin/activate
```

## 运行

```powershell
python main.py
```

启动后默认显示桌宠悬浮窗口，控制面板保持隐藏。轻点桌宠会播放 `wave`（有动画资源时）并切换操作气泡；移动超过 6px 后视为拖动，不会误触挥手或气泡。右键菜单可打开设置、显示或隐藏控制面板、退出程序。

首次启动时，如果 `memory/profile.json` 不存在，程序会自动创建默认档案。设置界面可修改用户称呼、桌宠名字、项目名称、性格描述、关系定位和目标列表。

目标列表每行填写一个目标。保存后配置会写回 UTF-8 JSON，控制面板、Tooltip、右键菜单、悬停名字胶囊和操作气泡立即刷新。桌宠名字或用户称呼为空时，会分别回退为“未命名”和“张先生”。

## 聊天模型配置

程序默认使用完全离线的 `FakeLLMClient`，不需要 API Key，也不会发送网络请求：

```env
LLM_PROVIDER=fake
LLM_MODEL=fake-local
```

如需使用 DeepSeek，可将 `.env.example` 复制为项目根目录下的本地 `.env`，然后只在本地填写：

```env
LLM_PROVIDER=deepseek
LLM_MODEL=fake-local

DEEPSEEK_API_KEY=你的本地密钥
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-v4-flash
LLM_TIMEOUT_SECONDS=30
```

真实 `.env` 已被 Git 忽略。不要将密钥写入代码、`.env.example`、测试或提交记录。系统环境变量优先于 `.env`，包括显式设置为空的变量。

当明确选择 DeepSeek 但缺少密钥、网络超时、接口报错或响应异常时，程序不会静默切回假回复，而会在聊天窗口显示安全提示。未知的 `LLM_PROVIDER` 才会记录不含敏感信息的警告并回退到 Fake。

建议使用 `deepseek-v4-flash`。旧模型名称后续可能不再推荐或可能停用，请以 [DeepSeek 官方文档](https://api-docs.deepseek.com/) 为准。

## 结构化回复与桌宠反馈

Fake 和 DeepSeek 回复都会经过同一个安全解析器。聊天窗口只显示自然语言 `reply`；模型最多可以从 `neutral`、`happy`、`thinking`、`gentle`、`confused`、`error` 中选择情绪标签，并从现有的 `idle`、`blink`、`wave` 中选择动画，不能指定其他程序操作。

每次模型成功返回非空回复时，桌宠旁都会显示独立的只读短气泡：聊天窗口仍保留完整回复，桌宠气泡最多显示 80 个字符并在约 3 秒后自动隐藏。`bubble` 仍作为模型建议字段保留，但不再决定 V1.5.1 是否显示气泡；字段缺失或为 `false` 也不会阻止应用层反馈。如果真实模型偶尔输出 `reply ...`、`emotion ...`、`animation ...`、`bubble ...` 这类非 JSON 行格式，程序会尽量只提取自然语言 `reply` 展示，避免把元信息显示到聊天窗口。非法 JSON、缺失字段和未知动画都会安全回退，不会执行模型返回的代码、命令、路径或 URL。

## 本地聊天历史

程序会把最近 100 条用户和桌宠自然语言消息保存在本地 `memory/chat_history.json`。重新启动后，聊天窗口会恢复这最多 100 条记录；发给模型的上下文只取最新 20 条历史，再加上当前问题，避免上下文持续膨胀。

聊天窗口右上角提供“清空聊天”按钮。确认后会同时清空界面、运行期上下文和本地历史，不影响桌宠档案、界面偏好或模型配置。模型连接错误和错误提示不会写入历史。

真实历史文件及损坏文件的安全副本都已被 Git 忽略。仓库只保留不含真实内容的 `memory/chat_history.example.json`。历史中不会保存 API Key、`.env`、Authorization Header、模型原始 JSON、请求体、错误堆栈、图片或截图。

## 快捷聊天

Windows 下运行程序后，可按 `Ctrl + Alt + Space` 显示或隐藏轻量 Quick Chat。输入问题后按 Enter 或点击“发送”，消息会进入与完整聊天窗口相同的本地历史、PromptBuilder 和 Fake/DeepSeek 异步调用链路；发送后快捷框保持可见并进入思考状态，完整回复仍会写入 ChatWindow，并继续触发桌宠回复气泡和安全动画。

按 Escape 只隐藏快捷框，不会清除尚未发送的草稿。模型正在回复时仍可打开快捷框并编辑下一条草稿，但 Enter 和发送按钮暂时不可用；当前请求成功或失败后会自动恢复发送能力并保留草稿。

设置窗口的“外观”区域可以切换桌宠短回复气泡颜色，支持青绿色、蓝色、紫色、粉色、橙色和深黑六种高对比预设。旧配置和非法值会安全回退到青绿色；保存后下一条回复气泡立即使用新主题。

全局快捷键通过 Windows `RegisterHotKey` 注册，不依赖第三方键盘库。若快捷键已被其他程序占用，或程序运行在非 Windows 平台，只会记录安全警告，不影响桌宠、设置和完整聊天功能。本版本快捷键暂不可配置。

## 角色资源

V1.2.1 仍可将静态 PNG 放到：

```text
assets/character/idle.png
```

静态图最大显示高度为 180px，保持比例，不放大、不拉伸、不裁切。图片不存在或无法解码时，程序显示 180×180 的圆角“未设置形象”占位，不影响启动。

动画资源目录为：

```text
assets/character/pet/manifest.json
assets/character/pet/idle/*.png
assets/character/pet/blink/*.png
assets/character/pet/wave/*.png
```

manifest 必须为版本 1、画布必须为 256×320，并完整提供 `idle`、`blink`、`wave` 三组同尺寸透明 PNG。任意字段、帧文件或帧尺寸无效时，整套动画会安全降级到 `assets/character/idle.png`；静态图也无效时再使用占位形象。正式 Q 版素材将在 V1.2.2 单独加入，本阶段没有提交测试帧或伪造 manifest。

正式素材加入后，可运行只读校验脚本：

```powershell
python scripts/validate_pet_assets.py
```

脚本会检查 manifest、动画类别、帧数量、PNG 编码、256×320 尺寸、alpha 通道和四角透明度。合格时输出 `Pet assets validation passed.`；不合格时一次列出发现的所有问题并返回退出码 1。当前未加入正式 manifest 时，报告 `manifest.json is missing` 属于预期结果。

## 测试

```powershell
python -m pytest -q
```

测试使用 Qt 离屏平台，不需要打开真实窗口。

## 手工验证

1. 运行 `python main.py`，确认只显示置顶桌宠，控制面板默认隐藏。
2. 将鼠标移到桌宠上，确认底部出现深色名字胶囊和青绿色状态点；移开后隐藏。
3. 轻点桌宠，确认操作气泡出现；再次轻点、按 Escape 或点击外部，确认气泡关闭。
4. 在气泡中验证“设置”和“打开控制面板”按钮。
5. 左键按住并移动超过 6px，确认窗口跟随移动且不弹气泡；很小的手抖仍视为轻点。
6. 右键点击桌宠，依次验证“打开设置”“显示主窗口”“隐藏主窗口”。
7. 在设置中修改桌宠名字和关系定位并保存，确认控制面板、Tooltip、名字胶囊及气泡文本立即更新。
8. 从操作气泡打开聊天，发送“你好小雨”，确认聊天窗口只显示自然语言回复而不是 JSON。
9. 连续发送多条消息，确认每次成功回复都显示约 3 秒的只读短气泡；允许的回复仍可触发 `idle`、`blink` 或 `wave`，且短气泡与操作气泡不会同时出现。
10. 按 `Ctrl + Alt + Space` 打开 Quick Chat，输入一句话并按 Enter；确认快捷框保持可见并显示思考状态、桌宠随后显示回复气泡，完整聊天窗口中能看到同一轮消息。
11. 再次打开 Quick Chat，输入草稿后按 Escape；重新唤醒并确认草稿仍然存在。
12. 最后通过右键菜单“退出程序”关闭应用，再次启动后确认快捷键没有残留占用。

## 当前范围

当前实现：

- 透明、无边框、置顶的桌宠悬浮窗口
- 严格 manifest 校验和 `idle`、`blink`、`wave` 帧动画播放
- 动画、静态图、占位形象三级安全降级与 180px 等比例显示
- 区分轻点和拖动、右键操作菜单
- 悬停名字胶囊与桌面操作气泡
- 作为控制面板保留的主窗口和设置对话框
- `profile.json` 自动创建、补全、校验和保存
- 未知档案字段保留
- AppController 的简单窗口协调和设置保存后的 Qt Signal 即时刷新
- 现代深色聊天界面、最多 100 条本地短期历史和 PromptBuilder
- 重启恢复历史、最近 20 条模型上下文与确认清空功能
- Windows 全局快捷键和共享聊天链路的轻量 Quick Chat
- `QRunnable + QThreadPool` 后台模型调用与单请求在途保护
- 离线 FakeLLMClient 和可选 DeepSeek 非流式文本聊天
- dotenv 配置、可配置超时和不泄露敏感信息的错误映射
- 结构化 PetReply 解析、动画白名单和临时只读回复气泡

当前未实现：

- Live2D 和位置持久化
- 流式模型回复、OpenAI、Gemini 和多模型自动路由
- 截图、OCR、语音
- 主动互动或电脑自动控制
- 长期记忆摘要、语义检索和云端同步

## Roadmap / 后续开发计划

本项目会继续沿着“桌面陪伴交互 + 本地 Agent 工具 + 明确安全边界”的方向迭代。后续开发不会优先追求无限制自动化，而是优先保证可测试、可解释、可回退和用户可控。

### 近期计划

- **完善 Agent 工具体系**
  - 增强本地笔记、待办、提醒的查询、筛选和编辑能力。
  - 为更多工具补充风险等级、确认流程和异常提示。
  - 保持 READ_ONLY 工具完全离线，LOCAL 写入工具必须经过用户确认。

- **优化自然语言 Planner**
  - 改进自然语言到工具调用的解析稳定性。
  - 继续隔离普通聊天、Quick Chat 和 Agent 命令，避免误触发工具。
  - 增加更多 fake provider / fake store 测试，降低真实模型不稳定带来的影响。

- **增强记忆系统**
  - 将短期聊天历史和长期记忆分层。
  - 增加摘要、检索和隐私控制。
  - 避免把敏感信息、路径、密钥或完整私人内容暴露给模型。

### 中期计划

- **屏幕理解与上下文感知**
  - 在用户明确授权后接入截图 / OCR。
  - 将屏幕内容作为只读上下文输入，而不是直接让模型控制电脑。
  - 为截图、OCR 和上下文读取增加可见状态和关闭机制。

- **语音与实时交互**
  - 重建语音输入、播放和 Live 对话链路。
  - 保持语音链路与文字聊天链路隔离，避免快捷键、输入状态和模型输出混用。
  - 优先实现稳定可用，再考虑声音风格和情绪表达。

- **桌宠行为与主动互动**
  - 增加更多桌宠状态、动画和位置持久化。
  - 基于本地日程、提醒和用户空闲状态进行轻量主动提示。
  - 主动互动必须支持关闭、暂停和频率限制。

### 长期方向

- **个人桌面 Agent 原型**
  - 探索桌宠作为个人 Agent 入口的可行性。
  - 将本地工具、长期记忆、多模态输入和安全确认流程组合成稳定工作流。
  - 目标不是替代用户操作，而是在用户明确授权下提供可控、透明、可撤销的辅助能力。

更多早期规划记录见 `docs/dev_plan.md`。
