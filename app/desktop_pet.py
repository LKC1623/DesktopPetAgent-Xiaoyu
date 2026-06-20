from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Mapping

from PySide6.QtCore import QEvent, QPoint, Qt, Signal
from PySide6.QtGui import (
    QContextMenuEvent,
    QEnterEvent,
    QGuiApplication,
    QMouseEvent,
    QPixmap,
    QResizeEvent,
)
from PySide6.QtWidgets import QLabel, QMenu, QVBoxLayout, QWidget

from app.pet_animation import PetAnimationPlayer
from app.pet_widgets import PetActionBubble, PetNameBadge, PetReplyBubble
from app.theme import resolve_reply_bubble_theme
from config import IDLE_IMAGE_PATH, PET_MANIFEST_PATH


class DesktopPetWindow(QWidget):
    """Display a character image or a safe placeholder."""

    open_chat_requested = Signal()
    open_settings_requested = Signal()
    show_main_window_requested = Signal()
    hide_main_window_requested = Signal()
    quit_requested = Signal()

    MAX_IMAGE_HEIGHT = 180
    PLACEHOLDER_SIZE = 180
    DRAG_THRESHOLD = 6
    ALLOWED_ANIMATIONS = frozenset({"idle", "blink", "wave"})

    def __init__(
        self,
        profile: Mapping[str, Any],
        image_path: str | Path = IDLE_IMAGE_PATH,
        manifest_path: str | Path = PET_MANIFEST_PATH,
        blink_interval_provider: Callable[[], int] | None = None,
        parent: QWidget | None = None,
        ui_preferences: Mapping[str, Any] | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("desktopPetWindow")
        self._profile = dict(profile)
        self._image_path = Path(image_path)
        self._press_global_position: QPoint | None = None
        self._window_position_at_press: QPoint | None = None
        self._dragging = False
        self.reply_bubble_theme_name = "teal"
        self.refresh_ui_preferences(ui_preferences or {})

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        self.image_label = QLabel()
        self.image_label.setObjectName("petImageLabel")
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_label.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents,
            True,
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.image_label)

        self.name_badge = PetNameBadge(profile, self)
        self.name_badge.hide()
        self.action_bubble: PetActionBubble | None = None
        self.action_bubble = self._create_action_bubble()
        self.action_bubble.hide()
        self.reply_bubble: PetReplyBubble | None = None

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
        self._position_name_badge()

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
        self._position_name_badge()

    def refresh_profile(self, profile: Mapping[str, Any]) -> None:
        self._profile = dict(profile)
        pet_name = str(self._profile["pet_name"])
        tooltip = f"桌宠名：{pet_name}"
        self.setToolTip(tooltip)
        self.image_label.setToolTip(tooltip)
        self.name_badge.update_profile(self._profile)
        if self.action_bubble is not None:
            self.action_bubble.update_profile(self._profile)
        self._position_name_badge()

    def refresh_ui_preferences(
        self,
        preferences: Mapping[str, Any],
    ) -> None:
        self.reply_bubble_theme_name, _ = resolve_reply_bubble_theme(
            preferences.get("reply_bubble_color")
        )

    def play_pet_animation(self, animation_name: str) -> bool:
        if animation_name not in self.ALLOWED_ANIMATIONS:
            return False
        if not self.animation_player.is_available:
            return False
        return self.animation_player.play(animation_name)

    def show_pet_bubble(self, text: str) -> None:
        self._destroy_reply_bubble()
        self._destroy_action_bubble()
        if not self.isVisible():
            return
        screen = self.screen() or QGuiApplication.primaryScreen()
        if screen is None:
            return
        bubble = PetReplyBubble(
            text,
            parent=self,
            theme_name=self.reply_bubble_theme_name,
        )
        if not bubble.message_label.text():
            bubble.deleteLater()
            return
        self.reply_bubble = bubble
        bubble.show_near(self.frameGeometry(), screen.availableGeometry())
        bubble.start_auto_hide(
            PetReplyBubble.DISPLAY_DURATION_MS,
            on_hidden=lambda current=bubble: self._clear_reply_bubble_if_current(
                current
            ),
        )

    def show_action_bubble(self) -> None:
        self._destroy_action_bubble()
        self._destroy_reply_bubble()
        screen = self.screen() or QGuiApplication.primaryScreen()
        if screen is None:
            return
        self.action_bubble = self._create_action_bubble()
        self.action_bubble.show_near(
            self.frameGeometry(),
            screen.availableGeometry(),
        )
        self.action_bubble.raise_()
        self.action_bubble.update()
        self.action_bubble.repaint()

    def _destroy_reply_bubble(self) -> None:
        bubble = self.reply_bubble
        if bubble is None:
            return
        bubble.stop_auto_hide()
        bubble.hide()
        bubble.close()
        bubble.deleteLater()
        self.reply_bubble = None

    def _clear_reply_bubble_if_current(self, bubble: PetReplyBubble) -> None:
        if self.reply_bubble is not bubble:
            return
        bubble.stop_auto_hide()
        bubble.hide()
        bubble.close()
        bubble.deleteLater()
        self.reply_bubble = None

    def _create_action_bubble(self) -> PetActionBubble:
        bubble = PetActionBubble(self._profile, parent=self)
        self._connect_action_bubble_signals(bubble)
        return bubble

    def _connect_action_bubble_signals(self, bubble: PetActionBubble) -> None:
        bubble.chat_requested.connect(self._handle_action_chat_requested)
        bubble.settings_requested.connect(self._handle_action_settings_requested)
        bubble.show_main_requested.connect(self._handle_action_show_main_requested)

    def _disconnect_action_bubble_signals(self, bubble: PetActionBubble) -> None:
        for signal, slot in (
            (bubble.chat_requested, self._handle_action_chat_requested),
            (bubble.settings_requested, self._handle_action_settings_requested),
            (bubble.show_main_requested, self._handle_action_show_main_requested),
        ):
            try:
                signal.disconnect(slot)
            except (RuntimeError, TypeError):
                pass

    def _destroy_action_bubble(self) -> None:
        bubble = self.action_bubble
        if bubble is None:
            return
        self._disconnect_action_bubble_signals(bubble)
        bubble.hide()
        bubble.close()
        bubble.deleteLater()
        self.action_bubble = None

    def _destroy_all_bubbles(self) -> None:
        self._destroy_reply_bubble()
        self._destroy_action_bubble()

    def _handle_action_chat_requested(self) -> None:
        self._destroy_action_bubble()
        self.open_chat_requested.emit()

    def _handle_action_settings_requested(self) -> None:
        self._destroy_action_bubble()
        self.open_settings_requested.emit()

    def _handle_action_show_main_requested(self) -> None:
        self._destroy_action_bubble()
        self.show_main_window_requested.emit()

    def _position_name_badge(self) -> None:
        if not hasattr(self, "name_badge"):
            return
        self.name_badge.adjustSize()
        x = max(0, (self.width() - self.name_badge.width()) // 2)
        y = max(0, self.height() - self.name_badge.height() - 8)
        self.name_badge.move(x, y)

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
            self._press_global_position = event.globalPosition().toPoint()
            self._window_position_at_press = self.pos()
            self._dragging = False
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if (
            self._press_global_position is not None
            and self._window_position_at_press is not None
            and event.buttons() & Qt.MouseButton.LeftButton
        ):
            delta = event.globalPosition().toPoint() - self._press_global_position
            if delta.x() ** 2 + delta.y() ** 2 > self.DRAG_THRESHOLD**2:
                self._dragging = True
            if self._dragging:
                self._destroy_action_bubble()
                self._destroy_reply_bubble()
                self.move(self._window_position_at_press + delta)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            if self._press_global_position is not None and not self._dragging:
                self._handle_light_tap()
            self._press_global_position = None
            self._window_position_at_press = None
            self._dragging = False
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def _handle_light_tap(self) -> None:
        self.play_pet_animation("wave")
        self.show_action_bubble()

    def enterEvent(self, event: QEnterEvent) -> None:
        self.name_badge.show()
        self.name_badge.raise_()
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        self.name_badge.hide()
        super().leaveEvent(event)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._position_name_badge()
