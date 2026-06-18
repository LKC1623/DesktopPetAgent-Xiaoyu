# DesktopPetAgent V1 基础骨架设计

## 目标与范围

本阶段交付一个可启动的 Python 3.10+、PySide6 桌面应用。应用读取并维护用户与桌宠档案，显示普通主窗口，并提供可编辑档案的设置对话框。

本阶段不实现真正桌宠形态、聊天、大模型、截图、OCR、语音、主动互动或电脑自动控制。为后续功能保留清晰模块边界和空模块，但不提前引入事件总线、服务容器或复杂控制器。

## 项目结构

仓库根目录直接作为 `DesktopPetAgent` 工程目录，包含：

- `main.py`：创建 `QApplication`、`MemoryManager` 和 `MainWindow`，启动事件循环。
- `config.py`：集中定义工程根目录、档案路径等稳定路径常量。
- `app/main_window.py`：主窗口 UI、打开设置窗口、响应档案更新信号。
- `app/settings_window.py`：设置表单、输入标准化、保存/取消行为及 Qt Signal。
- `app/desktop_pet.py`、`app/chat_window.py`、`app/controller.py`：后续阶段的模块占位说明，不包含未授权功能。
- `ai/memory_manager.py`：档案默认值、创建、读取、补全、校验和原子式保存。
- `ai/llm_client.py`、`ai/prompt_builder.py`：后续阶段的模块占位说明，不调用任何 API。
- `memory/profile.json`：UTF-8 用户档案。
- `memory/chat_history.json`、`memory/long_memory.json`：空 JSON 数组，占位但不参与本阶段运行。
- `assets/character/`、`assets/icons/`：通过 `.gitkeep` 保留空目录。
- `docs/dev_plan.md`、`docs/update_log.md`：阶段计划与更新记录。
- `tests/`：配置和关键 GUI 数据流的轻量 pytest 测试。

Python 包目录包含 `__init__.py`，确保导入行为明确。

## 档案模型与持久化

`MemoryManager` 持有 `profile_path`，默认指向 `<工程根目录>/memory/profile.json`，测试可注入临时路径。

默认档案字段为：

```json
{
  "user_name": "张先生",
  "pet_name": "未命名",
  "project_name": "DesktopPetAgent",
  "personality": "温柔、聪明、略带俏皮，但不过度打扰",
  "relationship": "桌面智能陪伴体",
  "goals": [
    "陪伴学习",
    "协助开发",
    "提醒复习",
    "后续支持看屏幕"
  ]
}
```

读取规则：

1. 文件不存在时，创建父目录并写入完整默认档案。
2. 文件存在时，以原对象为基础，仅补充缺失的已知字段；用户已有值及未知字段原样保留。
3. `pet_name` 缺失、不是字符串或去除首尾空白后为空时，标准化为“未命名”。
4. `user_name` 缺失、不是字符串或去除首尾空白后为空时，标准化为“张先生”。
5. `goals` 必须对 UI 暴露为字符串列表；无效类型回退默认列表。每个目标去除首尾空白并忽略空行。
6. 已补全或标准化的档案立即回写，保证磁盘和内存状态一致。
7. JSON 根节点不是对象或 JSON 损坏时，不静默覆盖原文件；抛出清晰异常，由启动层显示错误并退出，防止用户数据丢失。

保存规则：先合并当前磁盘档案中的未知字段和调用者提交的字段，再执行上述标准化。使用 UTF-8、`ensure_ascii=False`、`indent=2` 写入临时文件并通过替换完成保存，降低中途写入造成文件损坏的风险。

## 界面与数据流

`MainWindow` 不直接读写 JSON。构造函数接收 `MemoryManager`，调用其 `load_profile()` 获取档案，并据此设置：

- 标题：`DesktopPetAgent - <pet_name>`；其中固定前缀是工程名，桌宠名来自档案。
- 问候文字：`你好，我是“<pet_name>”`。
- “设置”按钮：打开 `SettingsWindow`。

`SettingsWindow` 构造函数接收 `MemoryManager` 和当前档案，使用 `QLineEdit` 编辑用户称呼、桌宠名字、项目名称和关系定位，使用多行文本框编辑性格描述与目标列表。目标列表在界面中每行一个，保存时转换为 JSON 字符串数组。

保存流程：

1. 收集表单内容并调用 `MemoryManager.save_profile()`。
2. 保存成功后发出 `profile_saved(dict)` Signal，并关闭对话框。
3. `MainWindow` 连接该 Signal，收到标准化后的档案后立即刷新标题和问候文字。
4. 保存失败时设置窗口显示错误消息且保持打开。
5. 取消按钮不保存任何内容并关闭对话框。

项目名称是可编辑档案字段，但主窗口标题的工程前缀仍固定为需求指定的 `DesktopPetAgent`；这避免用户档案字段改变实际工程身份。当前阶段仅持久化并展示该字段于设置界面。

## 错误处理

- 启动读取失败时显示 `QMessageBox.critical`，返回非零退出码。
- 设置保存失败时显示 `QMessageBox.critical`，不发出成功信号。
- 不捕获并吞掉 JSON 解析、权限或磁盘错误。
- 默认配置目录和文件在首次启动时自动创建。

## 测试策略

使用 pytest，GUI 测试通过 `QT_QPA_PLATFORM=offscreen` 运行，不要求真实显示器。

重点测试：

- 档案不存在时自动创建默认 UTF-8 JSON。
- 已有档案补全缺失字段、保留用户字段和未知字段。
- 空白桌宠名与用户称呼分别回退到“未命名”和“张先生”。
- 设置窗口将逐行目标转换为数组并持久化，发出保存信号。
- 主窗口初始读取档案，并在接收保存信号后立即刷新标题和问候文字。
- Python 模块编译检查和一次离屏启动烟雾检查。

## 验收标准

- `python main.py` 能显示普通窗口，首次标题为 `DesktopPetAgent - 未命名`，正文为 `你好，我是“未命名”`。
- 点击设置可编辑六类字段；空桌宠名和空用户称呼按默认值保存。
- 保存后 `memory/profile.json` 使用指定 JSON 编码格式持久化，主窗口无需重启立即刷新。
- 所有自动化测试通过；不存在任何大模型、截图、OCR、语音、主动互动或控制电脑的实现。
