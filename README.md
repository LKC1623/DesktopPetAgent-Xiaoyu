# DesktopPetAgent

DesktopPetAgent 是一个桌面陪伴型智能体项目。当前 V1 第一阶段只提供可启动的 PySide6 普通窗口、JSON 档案管理和设置界面，为后续聊天、记忆及桌面交互能力保留清晰边界。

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

首次启动时，如果 `memory/profile.json` 不存在，程序会自动创建默认档案。主窗口显示当前桌宠名字；点击“设置”可修改用户称呼、桌宠名字、项目名称、性格描述、关系定位和目标列表。

目标列表每行填写一个目标。保存后配置会写回 UTF-8 JSON，主窗口标题和问候文字立即刷新。桌宠名字或用户称呼为空时，会分别回退为“未命名”和“张先生”。

## 测试

```powershell
python -m pytest -q
```

测试使用 Qt 离屏平台，不需要打开真实窗口。

## 当前范围

当前实现：

- 普通主窗口和设置对话框
- `profile.json` 自动创建、补全、校验和保存
- 未知档案字段保留
- 设置保存后的 Qt Signal 即时刷新

当前未实现：

- 真正桌宠形态和动画
- 聊天或任何大模型 API
- 截图、OCR、语音
- 主动互动或电脑自动控制

后续迭代方向见 `docs/dev_plan.md`。
