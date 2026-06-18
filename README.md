# DesktopPetAgent

DesktopPetAgent 是一个桌面陪伴型智能体项目。当前 V1.2 提供 PySide6 桌宠悬浮窗口、控制面板、JSON 档案管理和设置界面。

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

启动后默认显示桌宠悬浮窗口，控制面板保持隐藏。右键点击桌宠可打开设置、显示或隐藏控制面板、退出程序；左键按住桌宠可拖动位置。

首次启动时，如果 `memory/profile.json` 不存在，程序会自动创建默认档案。设置界面可修改用户称呼、桌宠名字、项目名称、性格描述、关系定位和目标列表。

目标列表每行填写一个目标。保存后配置会写回 UTF-8 JSON，控制面板和桌宠 Tooltip/菜单名称立即刷新。桌宠名字或用户称呼为空时，会分别回退为“未命名”和“张先生”。

## 角色图片

将 PNG 图片放到：

```text
assets/character/idle.png
```

图片不超过 260×400 时按原始像素尺寸显示，不会放大；超过边界时等比例缩小，不拉伸、不裁切。图片不存在或无法解码时，程序显示 180×180 的圆角“未设置形象”占位，不影响启动。

## 测试

```powershell
python -m pytest -q
```

测试使用 Qt 离屏平台，不需要打开真实窗口。

## 手工验证

1. 运行 `python main.py`，确认只显示置顶桌宠，控制面板默认隐藏。
2. 左键按住桌宠移动鼠标，确认窗口跟随移动。
3. 右键点击桌宠，依次验证“打开设置”“显示主窗口”“隐藏主窗口”。
4. 在设置中修改桌宠名字并保存，确认 Tooltip 和下次打开菜单时的名称立即更新。
5. 最后通过右键菜单“退出程序”关闭应用。

## 当前范围

当前实现：

- 透明、无边框、置顶的桌宠悬浮窗口
- 图片等比例缩小和安全占位形象
- 左键拖动与右键操作菜单
- 作为控制面板保留的主窗口和设置对话框
- `profile.json` 自动创建、补全、校验和保存
- 未知档案字段保留
- AppController 的简单窗口协调和设置保存后的 Qt Signal 即时刷新

当前未实现：

- Live2D、桌宠动画和位置持久化
- 聊天或任何大模型 API
- 截图、OCR、语音
- 主动互动或电脑自动控制

后续迭代方向见 `docs/dev_plan.md`。
