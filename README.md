# DesktopPetAgent

DesktopPetAgent 是一个桌面陪伴型智能体项目。当前 V1.2.1 提供小型 PySide6 桌宠悬浮窗口、基础帧动画架构、控制面板、JSON 档案管理和设置界面。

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
8. 最后通过右键菜单“退出程序”关闭应用。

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

当前未实现：

- 最终 Q 版美术资产、Live2D 和位置持久化
- 聊天或任何大模型 API
- 截图、OCR、语音
- 主动互动或电脑自动控制

后续迭代方向见 `docs/dev_plan.md`。
