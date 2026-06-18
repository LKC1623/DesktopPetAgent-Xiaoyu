from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Mapping

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QContextMenuEvent, QMouseEvent, QPixmap
from PySide6.QtWidgets import QLabel, QMenu, QVBoxLayout, QWidget

from app.pet_animation import PetAnimationPlayer
from config import IDLE_IMAGE_PATH, PET_MANIFEST_PATH


class DesktopPetWindow(QWidget):
    """Display a character image or a safe placeholder."""

    open_settings_requested = Signal()
    show_main_window_requested = Signal()
    hide_main_window_requested = Signal()
    quit_requested = Signal()

    MAX_IMAGE_HEIGHT = 180
    PLACEHOLDER_SIZE = 180

    def __init__(
        self,
        profile: Mapping[str, Any],
        image_path: str | Path = IDLE_IMAGE_PATH,
        manifest_path: str | Path = PET_MANIFEST_PATH,
        blink_interval_provider: Callable[[], int] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._profile = dict(profile)
        self._image_path = Path(image_path)
        self._drag_offset: QPoint | None = None

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        self.image_label = QLabel()
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_label.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents,
            True,
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.image_label)

        self.animation_player = PetAnimationPlayer(
            manifest_path,
            blink_interval_provider,
            self,
        )
        self.animation_player.frame_changed.connect(self._display_pixmap)
        if self.animation_player.load():
            self.animation_player.start()
        else:
            self._load_character_image()
        self.refresh_profile(self._profile)

    def _load_character_image(self) -> None:
        pixmap = QPixmap(str(self._image_path))
        if pixmap.isNull():
            self._show_placeholder()
            return
        self._display_pixmap(pixmap)

    def _display_pixmap(self, pixmap: QPixmap) -> None:
        if pixmap.height() > self.MAX_IMAGE_HEIGHT:
            pixmap = pixmap.scaledToHeight(
                self.MAX_IMAGE_HEIGHT,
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
        quit_action.triggered.connect(
            lambda checked=False: self.quit_requested.emit()
        )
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
