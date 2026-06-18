# DesktopPetAgent V1.2 Desktop Pet Window Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a transparent, always-on-top, draggable desktop pet window with safe image fallback, signal-only context actions, profile synchronization, and hidden-by-default control panel startup.

**Architecture:** `DesktopPetWindow` owns only desktop-pet presentation and emits request signals. A small `AppController` creates and coordinates `MemoryManager`, `MainWindow`, and `DesktopPetWindow`; `MainWindow.profile_updated` synchronously refreshes the pet. Tests inject temporary profile and image paths so the real modified `memory/profile.json` is never staged, committed, or overwritten.

**Tech Stack:** Python 3.10+, PySide6 6, pytest 8, Qt offscreen test platform.

---

## File map

- Modify `config.py`: add character asset and default idle-image paths.
- Replace `app/desktop_pet.py`: implement `DesktopPetWindow` image display, placeholder, window flags, drag handling, menu signals, and profile refresh.
- Modify `app/main_window.py`: add `profile_updated`, saved-profile handling, and optional initial profile injection.
- Replace `app/controller.py`: implement the narrow `AppController` coordinator.
- Modify `main.py`: create and retain `AppController`, start it, and enter the event loop.
- Create `tests/test_desktop_pet.py`: image, window property, menu, and profile behavior.
- Create `tests/test_controller.py`: startup visibility and synchronized profile behavior.
- Modify `tests/test_main_window.py`: verify the unified profile signal.
- Modify `tests/test_main.py`: verify the controller-based startup path.
- Modify `README.md`, `docs/dev_plan.md`, and `docs/update_log.md`: document V1.2 use, manual checks, and scope.
- Do not modify or stage `memory/profile.json`; it contains the real user profile with pet name “小雨”.

## Explicitly excluded scope

- Chat UI or chat behavior
- Any LLM or model API
- Screenshot capture or OCR
- Speech input or output
- Proactive interaction
- Computer automation
- Live2D, sprite animation, position persistence, or configurable pet dimensions
- Event bus, dependency-injection framework, or speculative abstractions for excluded features

### Task 1: Character image loading, scaling, and fallback

**Files:**
- Modify: `config.py`
- Replace: `app/desktop_pet.py`
- Create: `tests/test_desktop_pet.py`

- [ ] **Step 1: Write failing image tests**

```python
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage

from ai.memory_manager import DEFAULT_PROFILE
from app.desktop_pet import DesktopPetWindow


def save_test_image(path: Path, width: int, height: int) -> None:
    image = QImage(width, height, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.red)
    assert image.save(str(path))


@pytest.mark.parametrize("filename", ["missing.png", "damaged.png"])
def test_missing_or_damaged_image_uses_placeholder(qapp, tmp_path, filename):
    image_path = tmp_path / filename
    if filename == "damaged.png":
        image_path.write_text("not an image", encoding="utf-8")

    window = DesktopPetWindow(DEFAULT_PROFILE, image_path)

    assert window.size().width() == 180
    assert window.size().height() == 180
    assert window.image_label.text() == "未设置形象"
    assert window.image_label.pixmap().isNull()


def test_large_image_scales_to_bounds_without_distortion(qapp, tmp_path):
    image_path = tmp_path / "large.png"
    save_test_image(image_path, 520, 800)

    window = DesktopPetWindow(DEFAULT_PROFILE, image_path)
    pixmap = window.image_label.pixmap()

    assert (pixmap.width(), pixmap.height()) == (260, 400)
    assert window.size() == pixmap.size()


def test_small_image_keeps_original_size(qapp, tmp_path):
    image_path = tmp_path / "small.png"
    save_test_image(image_path, 120, 200)

    window = DesktopPetWindow(DEFAULT_PROFILE, image_path)
    pixmap = window.image_label.pixmap()

    assert (pixmap.width(), pixmap.height()) == (120, 200)
    assert window.size() == pixmap.size()
```

- [ ] **Step 2: Run image tests and verify RED**

Run: `python -m pytest tests/test_desktop_pet.py -q`

Expected: FAIL because `DesktopPetWindow` does not exist.

- [ ] **Step 3: Add asset path constants**

```python
# config.py additions
ASSETS_DIR = PROJECT_ROOT / "assets"
CHARACTER_DIR = ASSETS_DIR / "character"
IDLE_IMAGE_PATH = CHARACTER_DIR / "idle.png"
```

- [ ] **Step 4: Implement minimal image presentation**

```python
# app/desktop_pet.py
from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QContextMenuEvent, QMouseEvent, QPixmap
from PySide6.QtWidgets import QLabel, QMenu, QVBoxLayout, QWidget

from config import IDLE_IMAGE_PATH


class DesktopPetWindow(QWidget):
    open_settings_requested = Signal()
    show_main_window_requested = Signal()
    hide_main_window_requested = Signal()
    quit_requested = Signal()

    MAX_IMAGE_WIDTH = 260
    MAX_IMAGE_HEIGHT = 400
    PLACEHOLDER_SIZE = 180

    def __init__(
        self,
        profile: Mapping[str, Any],
        image_path: str | Path = IDLE_IMAGE_PATH,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._profile = dict(profile)
        self._image_path = Path(image_path)
        self._drag_offset: QPoint | None = None

        self.image_label = QLabel()
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_label.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents,
            True,
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.image_label)

        self._load_character_image()
        self.refresh_profile(self._profile)

    def _load_character_image(self) -> None:
        pixmap = QPixmap(str(self._image_path))
        if pixmap.isNull():
            self._show_placeholder()
            return

        if (
            pixmap.width() > self.MAX_IMAGE_WIDTH
            or pixmap.height() > self.MAX_IMAGE_HEIGHT
        ):
            pixmap = pixmap.scaled(
                self.MAX_IMAGE_WIDTH,
                self.MAX_IMAGE_HEIGHT,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )

        self.image_label.setStyleSheet("background: transparent;")
        self.image_label.setText("")
        self.image_label.setPixmap(pixmap)
        self.image_label.setFixedSize(pixmap.size())
        self.setFixedSize(pixmap.size())

    def _show_placeholder(self) -> None:
        self.image_label.clear()
        self.image_label.setText("未设置形象")
        self.image_label.setStyleSheet(
            "background-color: rgba(70, 80, 100, 190);"
            "border: 2px solid rgba(255, 255, 255, 150);"
            "border-radius: 36px;"
            "color: white;"
            "font-size: 16px;"
        )
        self.image_label.setFixedSize(self.PLACEHOLDER_SIZE, self.PLACEHOLDER_SIZE)
        self.setFixedSize(self.PLACEHOLDER_SIZE, self.PLACEHOLDER_SIZE)

    def refresh_profile(self, profile: Mapping[str, Any]) -> None:
        self._profile = dict(profile)
        pet_name = str(self._profile["pet_name"])
        tooltip = f"桌宠名：{pet_name}"
        self.setToolTip(tooltip)
        self.image_label.setToolTip(tooltip)
```

- [ ] **Step 5: Run image tests and verify GREEN**

Run: `python -m pytest tests/test_desktop_pet.py -q`

Expected: 4 passed.

### Task 2: Window properties, context signals, profile name, and drag path

**Files:**
- Modify: `tests/test_desktop_pet.py`
- Modify: `app/desktop_pet.py`

- [ ] **Step 1: Add failing window, menu, and profile tests**

```python
def test_window_is_frameless_translucent_always_on_top_tool(qapp, tmp_path):
    window = DesktopPetWindow(DEFAULT_PROFILE, tmp_path / "missing.png")
    flags = window.windowFlags()

    assert flags & Qt.WindowType.FramelessWindowHint
    assert flags & Qt.WindowType.WindowStaysOnTopHint
    assert flags & Qt.WindowType.Tool
    assert window.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)


def test_context_menu_actions_emit_requests(qapp, tmp_path):
    window = DesktopPetWindow(DEFAULT_PROFILE, tmp_path / "missing.png")
    emitted = []
    window.open_settings_requested.connect(lambda: emitted.append("settings"))
    window.show_main_window_requested.connect(lambda: emitted.append("show"))
    window.hide_main_window_requested.connect(lambda: emitted.append("hide"))
    window.quit_requested.connect(lambda: emitted.append("quit"))

    menu = window.create_context_menu()
    actions = {action.text(): action for action in menu.actions() if action.text()}
    for text in ("打开设置", "显示主窗口", "隐藏主窗口", "退出程序"):
        actions[text].trigger()

    assert emitted == ["settings", "show", "hide", "quit"]


def test_profile_refresh_updates_tooltip_and_menu_title(qapp, tmp_path):
    window = DesktopPetWindow(DEFAULT_PROFILE, tmp_path / "missing.png")

    window.refresh_profile({**DEFAULT_PROFILE, "pet_name": "小雨"})
    menu = window.create_context_menu()

    assert window.toolTip() == "桌宠名：小雨"
    assert window.image_label.toolTip() == "桌宠名：小雨"
    assert menu.actions()[0].text() == "桌宠：小雨"
    assert not menu.actions()[0].isEnabled()
```

- [ ] **Step 2: Run new tests and verify RED**

Run: `python -m pytest tests/test_desktop_pet.py -q`

Expected: FAIL because flags and `create_context_menu()` are not implemented.

- [ ] **Step 3: Add flags, menu, context event, and drag handlers**

Add to `DesktopPetWindow.__init__` before creating the label:

```python
self.setWindowFlags(
    Qt.WindowType.FramelessWindowHint
    | Qt.WindowType.WindowStaysOnTopHint
    | Qt.WindowType.Tool
)
self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
```

Add these methods:

```python
def create_context_menu(self) -> QMenu:
    menu = QMenu(self)
    pet_name = str(self._profile["pet_name"])
    title_action = menu.addAction(f"桌宠：{pet_name}")
    title_action.setEnabled(False)
    menu.addSeparator()

    settings_action = menu.addAction("打开设置")
    show_action = menu.addAction("显示主窗口")
    hide_action = menu.addAction("隐藏主窗口")
    menu.addSeparator()
    quit_action = menu.addAction("退出程序")

    settings_action.triggered.connect(
        lambda checked=False: self.open_settings_requested.emit()
    )
    show_action.triggered.connect(
        lambda checked=False: self.show_main_window_requested.emit()
    )
    hide_action.triggered.connect(
        lambda checked=False: self.hide_main_window_requested.emit()
    )
    quit_action.triggered.connect(lambda checked=False: self.quit_requested.emit())
    return menu

def contextMenuEvent(self, event: QContextMenuEvent) -> None:
    self.create_context_menu().exec(event.globalPos())

def mousePressEvent(self, event: QMouseEvent) -> None:
    if event.button() == Qt.MouseButton.LeftButton:
        self._drag_offset = (
            event.globalPosition().toPoint() - self.frameGeometry().topLeft()
        )
        event.accept()
        return
    super().mousePressEvent(event)

def mouseMoveEvent(self, event: QMouseEvent) -> None:
    if (
        self._drag_offset is not None
        and event.buttons() & Qt.MouseButton.LeftButton
    ):
        self.move(event.globalPosition().toPoint() - self._drag_offset)
        event.accept()
        return
    super().mouseMoveEvent(event)

def mouseReleaseEvent(self, event: QMouseEvent) -> None:
    if event.button() == Qt.MouseButton.LeftButton:
        self._drag_offset = None
        event.accept()
        return
    super().mouseReleaseEvent(event)
```

- [ ] **Step 4: Run desktop-pet tests and verify GREEN**

Run: `python -m pytest tests/test_desktop_pet.py -q`

Expected: 7 passed.

- [ ] **Step 5: Commit desktop-pet behavior without the user profile**

Run:

```powershell
git add config.py app/desktop_pet.py tests/test_desktop_pet.py
git diff --cached --name-only
git diff --cached --check
git commit -m "feat: add desktop pet window"
```

Expected staged names: only `config.py`, `app/desktop_pet.py`, and `tests/test_desktop_pet.py`.

### Task 3: MainWindow unified profile signal

**Files:**
- Modify: `tests/test_main_window.py`
- Modify: `app/main_window.py`

- [ ] **Step 1: Add a failing saved-profile signal test**

```python
def test_saved_profile_refreshes_window_and_emits_signal(qapp, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    window = MainWindow(manager)
    emitted = []
    window.profile_updated.connect(emitted.append)
    saved = manager.save_profile({"pet_name": "小雨"})

    window._on_profile_saved(saved)

    assert window.windowTitle() == "DesktopPetAgent - 小雨"
    assert window.greeting_label.text() == "你好，我是“小雨”"
    assert emitted == [saved]
```

- [ ] **Step 2: Run MainWindow tests and verify RED**

Run: `python -m pytest tests/test_main_window.py -q`

Expected: FAIL because `profile_updated` and `_on_profile_saved` do not exist.

- [ ] **Step 3: Implement the unified signal and optional initial profile**

```python
# app/main_window.py
from __future__ import annotations

from typing import Any, Mapping

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QLabel, QMainWindow, QPushButton, QVBoxLayout, QWidget

from ai.memory_manager import MemoryManager
from app.settings_window import SettingsWindow


class MainWindow(QMainWindow):
    """Display the active pet profile and open the settings dialog."""

    profile_updated = Signal(dict)

    def __init__(
        self,
        memory_manager: MemoryManager,
        initial_profile: Mapping[str, Any] | None = None,
    ) -> None:
        super().__init__()
        self._memory_manager = memory_manager
        self._profile = (
            dict(initial_profile)
            if initial_profile is not None
            else self._memory_manager.load_profile()
        )

        self.greeting_label = QLabel()
        self.greeting_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.settings_button = QPushButton("设置")
        self.settings_button.clicked.connect(self.open_settings)

        layout = QVBoxLayout()
        layout.addStretch()
        layout.addWidget(self.greeting_label)
        layout.addWidget(
            self.settings_button,
            alignment=Qt.AlignmentFlag.AlignCenter,
        )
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

    def _on_profile_saved(self, profile: Mapping[str, Any]) -> None:
        self.refresh_profile(profile)
        self.profile_updated.emit(dict(profile))

    def open_settings(self) -> None:
        dialog = SettingsWindow(self._memory_manager, self._profile, self)
        dialog.profile_saved.connect(self._on_profile_saved)
        dialog.exec()
```

- [ ] **Step 4: Run MainWindow and existing settings tests**

Run: `python -m pytest tests/test_main_window.py tests/test_settings_window.py -q`

Expected: 3 passed.

### Task 4: AppController startup and synchronization

**Files:**
- Replace: `app/controller.py`
- Create: `tests/test_controller.py`

- [ ] **Step 1: Write failing controller tests**

```python
from ai.memory_manager import MemoryManager
from app.controller import AppController


def test_controller_start_shows_pet_and_hides_main(qapp, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    controller = AppController(
        qapp,
        manager,
        image_path=tmp_path / "missing.png",
    )

    controller.start()
    qapp.processEvents()

    assert controller.desktop_pet_window.isVisible()
    assert not controller.main_window.isVisible()
    controller.desktop_pet_window.hide()


def test_profile_update_synchronizes_main_and_pet(qapp, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    controller = AppController(
        qapp,
        manager,
        image_path=tmp_path / "missing.png",
    )
    saved = manager.save_profile({"pet_name": "小雨"})

    controller.main_window._on_profile_saved(saved)

    assert controller.main_window.windowTitle() == "DesktopPetAgent - 小雨"
    assert controller.desktop_pet_window.toolTip() == "桌宠名：小雨"
```

- [ ] **Step 2: Run controller tests and verify RED**

Run: `python -m pytest tests/test_controller.py -q`

Expected: FAIL because `AppController` does not exist.

- [ ] **Step 3: Implement the narrow coordinator**

```python
# app/controller.py
from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QApplication

from ai.memory_manager import MemoryManager
from app.desktop_pet import DesktopPetWindow
from app.main_window import MainWindow
from config import IDLE_IMAGE_PATH


class AppController:
    def __init__(
        self,
        application: QApplication,
        memory_manager: MemoryManager,
        image_path: str | Path = IDLE_IMAGE_PATH,
    ) -> None:
        self.application = application
        self.memory_manager = memory_manager
        profile = self.memory_manager.load_profile()
        self.main_window = MainWindow(self.memory_manager, initial_profile=profile)
        self.desktop_pet_window = DesktopPetWindow(profile, image_path)

        self.main_window.profile_updated.connect(
            self.desktop_pet_window.refresh_profile
        )
        self.desktop_pet_window.open_settings_requested.connect(
            self.main_window.open_settings
        )
        self.desktop_pet_window.show_main_window_requested.connect(
            self.show_main_window
        )
        self.desktop_pet_window.hide_main_window_requested.connect(
            self.main_window.hide
        )
        self.desktop_pet_window.quit_requested.connect(self.application.quit)

    def start(self) -> None:
        self.main_window.hide()
        self.desktop_pet_window.show()

    def show_main_window(self) -> None:
        self.main_window.show()
        self.main_window.raise_()
        self.main_window.activateWindow()
```

- [ ] **Step 4: Run controller and desktop-pet tests**

Run: `python -m pytest tests/test_controller.py tests/test_desktop_pet.py -q`

Expected: 9 passed.

- [ ] **Step 5: Commit coordination changes without the user profile**

Run:

```powershell
git add app/main_window.py app/controller.py tests/test_main_window.py tests/test_controller.py
git diff --cached --name-only
git diff --cached --check
git commit -m "feat: coordinate desktop pet and control panel"
```

Expected staged names: the four explicit files only.

### Task 5: Controller-based entry point

**Files:**
- Modify: `tests/test_main.py`
- Modify: `main.py`

- [ ] **Step 1: Update the startup test to require AppController**

```python
from PySide6.QtCore import QTimer

import main
from ai.memory_manager import MemoryManager


def test_main_starts_controller_and_exits_cleanly(qapp, monkeypatch, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    controllers = []
    real_controller = main.AppController

    def create_controller(application, memory_manager):
        controller = real_controller(
            application,
            memory_manager,
            image_path=tmp_path / "missing.png",
        )
        controllers.append(controller)
        return controller

    monkeypatch.setattr(main, "MemoryManager", lambda: manager)
    monkeypatch.setattr(main, "AppController", create_controller)
    QTimer.singleShot(0, qapp.quit)

    exit_code = main.main()

    assert exit_code == 0
    assert len(controllers) == 1
    assert controllers[0].desktop_pet_window.isVisible()
    assert not controllers[0].main_window.isVisible()
```

- [ ] **Step 2: Run the startup test and verify RED**

Run: `python -m pytest tests/test_main.py -q`

Expected: FAIL because `main.AppController` does not exist.

- [ ] **Step 3: Update main.py and retain the controller local**

```python
import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from ai.memory_manager import MemoryManager
from app.controller import AppController


def main() -> int:
    application = QApplication.instance() or QApplication(sys.argv)
    try:
        controller = AppController(application, MemoryManager())
    except (OSError, ValueError) as error:
        QMessageBox.critical(None, "启动失败", f"无法读取配置：{error}")
        return 1

    controller.start()
    return application.exec()


if __name__ == "__main__":
    raise SystemExit(main())
```

The `controller` local remains alive until `application.exec()` returns, retaining both windows for the full event loop.

- [ ] **Step 4: Run the startup test and full suite**

Run: `python -m pytest tests/test_main.py -q`

Expected: 1 passed.

Run: `python -m pytest -q`

Expected: all tests pass.

### Task 6: User documentation and final verification

**Files:**
- Modify: `README.md`
- Modify: `docs/dev_plan.md`
- Modify: `docs/update_log.md`

- [ ] **Step 1: Document V1.2 operation and manual checks**

Add these facts to the documentation:

```markdown
- Put the optional character PNG at `assets/character/idle.png`.
- Images retain their original size unless larger than 260×400, then scale down proportionally.
- Missing or invalid images show a 180×180 placeholder.
- Run with `python main.py`; the pet appears and the control panel starts hidden.
- Manual test: left-drag the pet; right-click and verify settings, show, hide, and exit actions.
- V1.2 does not include chat, model APIs, screenshots, OCR, speech, proactive behavior, automation, Live2D, or animation.
```

- [ ] **Step 2: Run full automated verification**

Run: `python -m pytest -q`

Expected: all tests pass with no errors.

Run: `python -m compileall .`

Expected: exit code 0 and no syntax errors.

- [ ] **Step 3: Run a controller offscreen smoke test without touching the real profile**

Run:

```powershell
python -c "import os,tempfile; os.environ['QT_QPA_PLATFORM']='offscreen'; from pathlib import Path; from PySide6.QtCore import QTimer; from PySide6.QtWidgets import QApplication; from ai.memory_manager import MemoryManager; from app.controller import AppController; app=QApplication([]); root=Path(tempfile.mkdtemp()); controller=AppController(app,MemoryManager(root/'profile.json'),root/'missing.png'); controller.start(); assert controller.desktop_pet_window.isVisible(); assert not controller.main_window.isVisible(); QTimer.singleShot(100,app.quit); raise SystemExit(app.exec())"
```

Expected: exit code 0 with no traceback.

- [ ] **Step 4: Verify scope and user-profile protection**

Run:

```powershell
git diff -- memory/profile.json
git diff --cached --name-only
git status --short
```

Expected: `memory/profile.json` still shows only the pre-existing user changes and is never staged. Search Python imports to confirm no OpenAI, model, screenshot, OCR, speech, or automation libraries were added.

- [ ] **Step 5: Commit entry point and documentation without the user profile**

Run:

```powershell
git add main.py tests/test_main.py README.md docs/dev_plan.md docs/update_log.md
git diff --cached --name-only
git diff --cached --check
git commit -m "docs: complete desktop pet V1.2 startup"
```

Expected staged names: the five explicit files only; `memory/profile.json` remains unstaged.
