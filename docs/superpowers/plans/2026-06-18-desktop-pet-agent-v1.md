# DesktopPetAgent V1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a runnable PySide6 desktop application whose profile is managed in UTF-8 JSON and whose settings dialog immediately refreshes the main window after saving.

**Architecture:** `MemoryManager` is the only component that reads or writes `profile.json`. `SettingsWindow` collects input and emits the normalized saved profile through a Qt signal; `MainWindow` consumes profiles and never accesses JSON directly. The entry point wires these focused components without an event bus or global controller.

**Tech Stack:** Python 3.10+, PySide6, pytest, standard-library `json`, `pathlib`, and atomic `os.replace`.

---

## File map

- Create `.gitignore`, `requirements.txt`, and `README.md` for repository operation.
- Create `config.py` for stable project paths and `main.py` for application startup.
- Create `ai/memory_manager.py` for profile lifecycle; create `ai/llm_client.py` and `ai/prompt_builder.py` as non-functional boundaries.
- Create `app/main_window.py` and `app/settings_window.py` for the active GUI; create `app/desktop_pet.py`, `app/chat_window.py`, and `app/controller.py` as non-functional boundaries.
- Create tracked JSON defaults under `memory/` and tracked empty asset directories.
- Create `tests/test_memory_manager.py`, `tests/test_settings_window.py`, and `tests/test_main_window.py` for required behavior.

### Task 1: Repository and test foundation

**Files:**
- Create: `.gitignore`
- Create: `requirements.txt`
- Create: `ai/__init__.py`
- Create: `app/__init__.py`
- Create: `tests/conftest.py`

- [ ] **Step 1: Add repository exclusions and dependencies**

```text
# .gitignore
__pycache__/
pycache/
*.py[cod]
.venv/
venv/
.pytest_cache/
.env
.env.*
.coverage
htmlcov/
```

```text
# requirements.txt
PySide6>=6.6,<7
pytest>=8,<9
```

- [ ] **Step 2: Add a reusable QApplication fixture**

```python
# tests/conftest.py
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication


@pytest.fixture(scope="session")
def qapp():
    application = QApplication.instance() or QApplication([])
    yield application
```

- [ ] **Step 3: Install dependencies and verify pytest starts**

Run: `python -m pip install -r requirements.txt`

Run: `python -m pytest --collect-only -q`

Expected: pytest exits successfully after discovering the test directory, even before behavior tests are added.

### Task 2: Profile lifecycle with TDD

**Files:**
- Test: `tests/test_memory_manager.py`
- Create: `ai/memory_manager.py`
- Create: `config.py`

- [ ] **Step 1: Write failing tests for creation, completion, validation, preservation, and persistence**

```python
import json

from ai.memory_manager import DEFAULT_PROFILE, MemoryManager


def test_load_profile_creates_default_file(tmp_path):
    profile_path = tmp_path / "memory" / "profile.json"
    manager = MemoryManager(profile_path)

    profile = manager.load_profile()

    assert profile == DEFAULT_PROFILE
    assert json.loads(profile_path.read_text(encoding="utf-8")) == DEFAULT_PROFILE
    assert "未命名" in profile_path.read_text(encoding="utf-8")
    assert "\\u672a" not in profile_path.read_text(encoding="utf-8")


def test_load_profile_completes_missing_fields_and_preserves_values(tmp_path):
    profile_path = tmp_path / "profile.json"
    profile_path.write_text(
        json.dumps({"pet_name": "小航", "future_flag": True}, ensure_ascii=False),
        encoding="utf-8",
    )

    profile = MemoryManager(profile_path).load_profile()

    assert profile["pet_name"] == "小航"
    assert profile["user_name"] == "张先生"
    assert profile["future_flag"] is True


def test_save_profile_applies_blank_name_fallbacks(tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")

    profile = manager.save_profile({"pet_name": "  ", "user_name": ""})

    assert profile["pet_name"] == "未命名"
    assert profile["user_name"] == "张先生"


def test_save_profile_preserves_unknown_fields_and_goals(tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    manager.save_profile({"future_flag": "keep me"})

    saved = manager.save_profile({"goals": [" 学习 ", "", "开发"]})

    assert saved["goals"] == ["学习", "开发"]
    assert saved["future_flag"] == "keep me"
    assert json.loads(manager.profile_path.read_text(encoding="utf-8")) == saved
```

- [ ] **Step 2: Run the tests and verify RED**

Run: `python -m pytest tests/test_memory_manager.py -q`

Expected: collection fails because `ai.memory_manager` does not exist.

- [ ] **Step 3: Implement the minimal MemoryManager**

```python
# config.py
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
MEMORY_DIR = PROJECT_ROOT / "memory"
PROFILE_PATH = MEMORY_DIR / "profile.json"
```

```python
# ai/memory_manager.py
from __future__ import annotations

import json
import os
from copy import deepcopy
from pathlib import Path
from typing import Any, Mapping

from config import PROFILE_PATH

DEFAULT_PROFILE: dict[str, Any] = {
    "user_name": "张先生",
    "pet_name": "未命名",
    "project_name": "DesktopPetAgent",
    "personality": "温柔、聪明、略带俏皮，但不过度打扰",
    "relationship": "桌面智能陪伴体",
    "goals": ["陪伴学习", "协助开发", "提醒复习", "后续支持看屏幕"],
}


class MemoryManager:
    def __init__(self, profile_path: str | Path = PROFILE_PATH) -> None:
        self.profile_path = Path(profile_path)

    def load_profile(self) -> dict[str, Any]:
        if not self.profile_path.exists():
            profile = deepcopy(DEFAULT_PROFILE)
            self._write_profile(profile)
            return profile

        with self.profile_path.open("r", encoding="utf-8") as profile_file:
            loaded = json.load(profile_file)
        if not isinstance(loaded, dict):
            raise ValueError("profile.json 的根节点必须是 JSON 对象")

        normalized = self._normalize_profile(loaded)
        if normalized != loaded:
            self._write_profile(normalized)
        return normalized

    def save_profile(self, updates: Mapping[str, Any]) -> dict[str, Any]:
        current = self.load_profile() if self.profile_path.exists() else deepcopy(DEFAULT_PROFILE)
        merged = {**current, **dict(updates)}
        normalized = self._normalize_profile(merged)
        self._write_profile(normalized)
        return normalized

    @staticmethod
    def _normalize_profile(profile: Mapping[str, Any]) -> dict[str, Any]:
        normalized = deepcopy(dict(profile))
        for key, value in DEFAULT_PROFILE.items():
            normalized.setdefault(key, deepcopy(value))

        for key in ("user_name", "pet_name"):
            value = normalized.get(key)
            normalized[key] = value.strip() if isinstance(value, str) and value.strip() else DEFAULT_PROFILE[key]

        for key in ("project_name", "personality", "relationship"):
            if not isinstance(normalized.get(key), str):
                normalized[key] = DEFAULT_PROFILE[key]

        goals = normalized.get("goals")
        if isinstance(goals, list):
            normalized["goals"] = [item.strip() for item in goals if isinstance(item, str) and item.strip()]
        else:
            normalized["goals"] = deepcopy(DEFAULT_PROFILE["goals"])
        return normalized

    def _write_profile(self, profile: Mapping[str, Any]) -> None:
        self.profile_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = self.profile_path.with_suffix(self.profile_path.suffix + ".tmp")
        with temporary_path.open("w", encoding="utf-8", newline="\n") as profile_file:
            json.dump(dict(profile), profile_file, ensure_ascii=False, indent=2)
            profile_file.write("\n")
        os.replace(temporary_path, self.profile_path)
```

- [ ] **Step 4: Run tests and verify GREEN**

Run: `python -m pytest tests/test_memory_manager.py -q`

Expected: 4 passed.

### Task 3: Settings dialog with TDD

**Files:**
- Test: `tests/test_settings_window.py`
- Create: `app/settings_window.py`

- [ ] **Step 1: Write a failing signal and persistence test**

```python
from ai.memory_manager import MemoryManager
from app.settings_window import SettingsWindow


def test_settings_save_persists_lines_and_emits_profile(qapp, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    profile = manager.load_profile()
    dialog = SettingsWindow(manager, profile)
    emitted = []
    dialog.profile_saved.connect(emitted.append)
    dialog.user_name_edit.setText("  ")
    dialog.pet_name_edit.setText("小航")
    dialog.goals_edit.setPlainText("学习\n\n协助开发\n")

    dialog.save_settings()

    assert emitted[0]["user_name"] == "张先生"
    assert emitted[0]["pet_name"] == "小航"
    assert emitted[0]["goals"] == ["学习", "协助开发"]
    assert manager.load_profile() == emitted[0]
```

- [ ] **Step 2: Run the test and verify RED**

Run: `python -m pytest tests/test_settings_window.py -q`

Expected: collection fails because `app.settings_window` does not exist.

- [ ] **Step 3: Implement the settings dialog**

```python
from typing import Any, Mapping

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

from ai.memory_manager import MemoryManager


class SettingsWindow(QDialog):
    profile_saved = Signal(dict)

    def __init__(
        self,
        memory_manager: MemoryManager,
        profile: Mapping[str, Any],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._memory_manager = memory_manager
        self.setWindowTitle("设置")
        self.setMinimumWidth(480)

        self.user_name_edit = QLineEdit(str(profile["user_name"]))
        self.pet_name_edit = QLineEdit(str(profile["pet_name"]))
        self.project_name_edit = QLineEdit(str(profile["project_name"]))
        self.personality_edit = QPlainTextEdit(str(profile["personality"]))
        self.relationship_edit = QLineEdit(str(profile["relationship"]))
        self.goals_edit = QPlainTextEdit("\n".join(profile["goals"]))

        form = QFormLayout()
        form.addRow("用户称呼", self.user_name_edit)
        form.addRow("桌宠名字", self.pet_name_edit)
        form.addRow("项目名称", self.project_name_edit)
        form.addRow("性格描述", self.personality_edit)
        form.addRow("关系定位", self.relationship_edit)
        form.addRow("目标列表（每行一个）", self.goals_edit)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.save_settings)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    def save_settings(self) -> None:
        updates = {
            "user_name": self.user_name_edit.text(),
            "pet_name": self.pet_name_edit.text(),
            "project_name": self.project_name_edit.text(),
            "personality": self.personality_edit.toPlainText(),
            "relationship": self.relationship_edit.text(),
            "goals": [line.strip() for line in self.goals_edit.toPlainText().splitlines() if line.strip()],
        }
        try:
            profile = self._memory_manager.save_profile(updates)
        except (OSError, ValueError) as error:
            QMessageBox.critical(self, "保存失败", f"无法保存配置：{error}")
            return
        self.profile_saved.emit(profile)
        self.accept()
```

- [ ] **Step 4: Run the test and verify GREEN**

Run: `python -m pytest tests/test_settings_window.py -q`

Expected: 1 passed.

### Task 4: Main window refresh flow with TDD

**Files:**
- Test: `tests/test_main_window.py`
- Create: `app/main_window.py`

- [ ] **Step 1: Write failing initial-state and refresh tests**

```python
from ai.memory_manager import MemoryManager
from app.main_window import MainWindow


def test_main_window_loads_profile_and_refreshes(qapp, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    window = MainWindow(manager)

    assert window.windowTitle() == "DesktopPetAgent - 未命名"
    assert window.greeting_label.text() == "你好，我是“未命名”"

    saved = manager.save_profile({"pet_name": "小航"})
    window.refresh_profile(saved)

    assert window.windowTitle() == "DesktopPetAgent - 小航"
    assert window.greeting_label.text() == "你好，我是“小航”"
```

- [ ] **Step 2: Run the test and verify RED**

Run: `python -m pytest tests/test_main_window.py -q`

Expected: collection fails because `app.main_window` does not exist.

- [ ] **Step 3: Implement the main window**

```python
from typing import Any, Mapping

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QMainWindow, QPushButton, QVBoxLayout, QWidget

from ai.memory_manager import MemoryManager
from app.settings_window import SettingsWindow


class MainWindow(QMainWindow):
    def __init__(self, memory_manager: MemoryManager) -> None:
        super().__init__()
        self._memory_manager = memory_manager
        self._profile = self._memory_manager.load_profile()

        self.greeting_label = QLabel()
        self.greeting_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        settings_button = QPushButton("设置")
        settings_button.clicked.connect(self.open_settings)

        layout = QVBoxLayout()
        layout.addStretch()
        layout.addWidget(self.greeting_label)
        layout.addWidget(settings_button, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addStretch()
        container = QWidget()
        container.setLayout(layout)
        self.setCentralWidget(container)
        self.resize(520, 320)
        self.refresh_profile(self._profile)

    def refresh_profile(self, profile: Mapping[str, Any]) -> None:
        self._profile = dict(profile)
        pet_name = str(self._profile["pet_name"])
        self.setWindowTitle(f"DesktopPetAgent - {pet_name}")
        self.greeting_label.setText(f"你好，我是“{pet_name}”")

    def open_settings(self) -> None:
        dialog = SettingsWindow(self._memory_manager, self._profile, self)
        dialog.profile_saved.connect(self.refresh_profile)
        dialog.exec()
```

- [ ] **Step 4: Run the test and verify GREEN**

Run: `python -m pytest tests/test_main_window.py -q`

Expected: 1 passed.

### Task 5: Application entry point, defaults, and documentation

**Files:**
- Create: `main.py`
- Create: `memory/profile.json`
- Create: `memory/chat_history.json`
- Create: `memory/long_memory.json`
- Create: `app/desktop_pet.py`
- Create: `app/chat_window.py`
- Create: `app/controller.py`
- Create: `ai/llm_client.py`
- Create: `ai/prompt_builder.py`
- Create: `assets/character/.gitkeep`
- Create: `assets/icons/.gitkeep`
- Create: `README.md`
- Create: `docs/dev_plan.md`
- Create: `docs/update_log.md`

- [ ] **Step 1: Add the startup function**

```python
import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from ai.memory_manager import MemoryManager
from app.main_window import MainWindow


def main() -> int:
    application = QApplication.instance() or QApplication(sys.argv)
    try:
        window = MainWindow(MemoryManager())
    except (OSError, ValueError) as error:
        QMessageBox.critical(None, "启动失败", f"无法读取配置：{error}")
        return 1
    window.show()
    return application.exec()


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 2: Add default JSON and intentionally inactive module boundaries**

Write `profile.json` with the approved six fields using readable UTF-8 JSON and write `[]` to each history file. Each inactive Python module contains only a module docstring that states its future responsibility and that V1 intentionally has no implementation.

- [ ] **Step 3: Document installation, running, testing, scope, and next steps**

README commands must be:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
python -m pytest -q
```

`docs/dev_plan.md` records the deferred feature sequence; `docs/update_log.md` records the V1 skeleton release.

### Task 6: Full verification

**Files:**
- Verify all created files

- [ ] **Step 1: Run all tests**

Run: `python -m pytest -q`

Expected: 6 passed with no errors or warnings.

- [ ] **Step 2: Compile every Python module**

Run: `python -m compileall -q .`

Expected: exit code 0 with no syntax errors.

- [ ] **Step 3: Run an offscreen GUI smoke test**

Run a short PowerShell process with `QT_QPA_PLATFORM=offscreen` that creates `QApplication`, `MemoryManager`, and `MainWindow`, shows the window, schedules `application.quit()` with `QTimer.singleShot(100, ...)`, and runs the event loop.

Expected: exit code 0 and no traceback.

- [ ] **Step 4: Check scope and repository state**

Run: `git diff --check`

Run: `git status --short`

Confirm there are no imports or implementations for LLM APIs, screenshots, OCR, audio, proactive interaction, or computer control. Review the final diff against every requirement in the approved design.
