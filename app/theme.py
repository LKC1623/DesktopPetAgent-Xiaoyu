from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPaintEvent, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QGraphicsDropShadowEffect, QWidget

from app.ui_preferences import DEFAULT_UI_PREFERENCES


BACKGROUND = "#0F172A"
SURFACE = "#111827"
CARD = "#182235"
CARD_ALT = "#1E293B"
BORDER = "rgba(148, 163, 184, 0.22)"
PRIMARY = "#2DD4BF"
PRIMARY_HOVER = "#5EEAD4"
PRIMARY_PRESSED = "#14B8A6"
SECONDARY = "#38BDF8"
TEXT = "#F8FAFC"
TEXT_MUTED = "#94A3B8"
DANGER = "#F87171"

REPLY_BUBBLE_THEMES: dict[str, dict[str, str]] = {
    "teal": {
        "background": "#0F766E",
        "border": "#5EEAD4",
        "text": "#F8FAFC",
    },
    "blue": {
        "background": "#1D4ED8",
        "border": "#93C5FD",
        "text": "#F8FAFC",
    },
    "purple": {
        "background": "#6D28D9",
        "border": "#C4B5FD",
        "text": "#F8FAFC",
    },
    "pink": {
        "background": "#BE185D",
        "border": "#F9A8D4",
        "text": "#F8FAFC",
    },
    "orange": {
        "background": "#C2410C",
        "border": "#FDBA74",
        "text": "#F8FAFC",
    },
    "dark": {
        "background": "#111827",
        "border": "#64748B",
        "text": "#F8FAFC",
    },
}


def resolve_reply_bubble_theme(
    theme_name: object,
) -> tuple[str, dict[str, str]]:
    normalized = (
        theme_name
        if isinstance(theme_name, str) and theme_name in REPLY_BUBBLE_THEMES
        else "teal"
    )
    return normalized, dict(REPLY_BUBBLE_THEMES[normalized])


def build_stylesheet(preferences: Mapping[str, Any] | None = None) -> str:
    background = _valid_background_color(preferences or {})
    return f"""
QMainWindow#mainWindow, QDialog#settingsWindow, QWidget#chatWindow {{
    background-color: {background};
    color: {TEXT};
}}
QWidget#themedBackground {{
    background: transparent;
}}
QLabel {{
    color: {TEXT};
    background: transparent;
}}
QLabel[muted="true"] {{
    color: {TEXT_MUTED};
}}
QLabel#mainPetName {{
    color: {TEXT};
    font-size: 26px;
    font-weight: 700;
}}
QLabel#mainStatus {{
    color: {PRIMARY};
    font-size: 12px;
    font-weight: 600;
}}
QLabel#settingsSectionTitle {{
    color: {TEXT};
    font-size: 15px;
    font-weight: 700;
}}
QFrame[card="true"] {{
    background-color: rgba(24, 34, 53, 238);
    border: 1px solid {BORDER};
    border-radius: 16px;
}}
QPushButton {{
    min-height: 36px;
    padding: 0 16px;
    border: 1px solid rgba(148, 163, 184, 0.20);
    border-radius: 10px;
    background-color: #1A263A;
    color: #DCE7F2;
    font-weight: 600;
}}
QPushButton:hover {{
    border-color: rgba(45, 212, 191, 0.58);
    background-color: #22334A;
}}
QPushButton:pressed {{
    background-color: #101A2A;
    padding-top: 1px;
}}
QPushButton:disabled {{
    color: #64748B;
    border-color: rgba(100, 116, 139, 0.14);
    background-color: #131D2D;
}}
QPushButton[role="primary"] {{
    color: #052E2B;
    background-color: {PRIMARY};
    border-color: {PRIMARY};
    font-weight: 700;
}}
QPushButton[role="primary"]:hover {{
    background-color: {PRIMARY_HOVER};
    border-color: {PRIMARY_HOVER};
}}
QPushButton[role="primary"]:pressed {{
    background-color: {PRIMARY_PRESSED};
    border-color: {PRIMARY_PRESSED};
}}
QPushButton[role="danger"] {{
    color: {DANGER};
}}
QLineEdit, QPlainTextEdit, QTextEdit, QComboBox {{
    color: {TEXT};
    selection-color: #052E2B;
    selection-background-color: {PRIMARY};
    background-color: #0D1728;
    border: 1px solid rgba(148, 163, 184, 0.22);
    border-radius: 10px;
    padding: 8px 10px;
}}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QComboBox:focus {{
    border: 1px solid {PRIMARY};
    background-color: #101B2D;
}}
QLineEdit:disabled, QPlainTextEdit:disabled {{
    color: #64748B;
    background-color: #111A29;
}}
QScrollArea, QScrollArea > QWidget > QWidget {{
    background: transparent;
    border: none;
}}
QScrollBar:vertical {{
    width: 8px;
    margin: 2px;
    background: transparent;
}}
QScrollBar::handle:vertical {{
    min-height: 28px;
    border-radius: 4px;
    background: rgba(148, 163, 184, 0.28);
}}
QScrollBar::handle:vertical:hover {{
    background: rgba(45, 212, 191, 0.48);
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
QFrame#messageBubble[role="pet"] {{
    background-color: #1B2940;
    border: 1px solid rgba(148, 163, 184, 0.14);
    border-radius: 13px;
}}
QFrame#messageBubble[role="user"] {{
    background-color: #159F91;
    border: 1px solid rgba(45, 212, 191, 0.54);
    border-radius: 13px;
}}
QFrame#chatHeader {{
    background-color: rgba(15, 23, 42, 224);
    border: none;
    border-bottom: 1px solid rgba(148, 163, 184, 0.16);
}}
QLabel#chatConversationTitle {{
    color: {TEXT};
    font-size: 15px;
    font-weight: 700;
}}
QWidget#chatHistoryContent {{
    background: transparent;
}}
QFrame#chatComposer {{
    background-color: rgba(18, 29, 48, 245);
}}
QFrame#messageBubble QLabel#messageSender {{
    color: {TEXT_MUTED};
    font-size: 11px;
}}
QFrame#messageBubble[role="user"] QLabel#messageSender,
QFrame#messageBubble[role="user"] QLabel#messageContent {{
    color: #F0FFFD;
}}
QFrame#petActionBubble {{
    background-color: rgba(15, 23, 42, 242);
    border: 1px solid rgba(148, 163, 184, 0.26);
    border-radius: 15px;
}}
QFrame#petActionBubble QLabel#greetingLabel {{
    color: {TEXT};
    font-size: 14px;
    font-weight: 700;
}}
QFrame#petActionBubble QLabel#relationshipLabel {{
    color: {TEXT_MUTED};
    font-size: 11px;
}}
QFrame#petActionBubble QPushButton {{
    min-height: 31px;
    border-radius: 8px;
}}
QFrame#petReplyBubble {{
    background: transparent;
    border: none;
}}
QFrame#petReplyBubble QFrame#replyBubbleCard {{
    background-color: #0F766E;
    border: 1px solid #5EEAD4;
    border-radius: 18px;
}}
QFrame#petReplyBubble QLabel#replyBubbleText {{
    color: {TEXT};
    font-size: 15px;
    font-weight: 500;
    background: transparent;
    border: none;
}}
QFrame#petNameBadge {{
    background-color: rgba(15, 23, 42, 232);
    border: 1px solid rgba(148, 163, 184, 0.24);
    border-radius: 14px;
}}
QFrame#petNameBadge QLabel {{
    color: {TEXT};
    font-size: 12px;
}}
QLabel#statusDot {{
    background-color: {PRIMARY};
    border-radius: 4px;
}}
QWidget#quickChatWindow {{
    background: transparent;
}}
QFrame#quickChatCard {{
    background-color: rgba(15, 23, 42, 248);
    border: 1px solid rgba(148, 163, 184, 0.26);
    border-radius: 17px;
}}
QLabel#quickChatTitle {{
    color: {TEXT};
    font-size: 13px;
    font-weight: 700;
}}
QLabel#quickChatStatus {{
    color: {PRIMARY};
    font-size: 11px;
    font-weight: 600;
}}
QLineEdit#quickChatInput {{
    min-height: 36px;
    padding: 4px 12px;
    border-radius: 11px;
    font-size: 14px;
}}
QPushButton#quickChatSendButton {{
    min-height: 44px;
    border-radius: 11px;
    padding: 0 18px;
}}
QWidget#desktopPetWindow, QLabel#petImageLabel {{
    background: transparent;
    border: none;
}}
QToolTip {{
    color: {TEXT};
    background-color: #111C2E;
    border: 1px solid rgba(45, 212, 191, 0.35);
    border-radius: 6px;
    padding: 5px 8px;
}}
""".strip()


def apply_app_theme(
    application: QApplication,
    preferences: Mapping[str, Any] | None = None,
) -> None:
    application.setStyle("Fusion")
    application.setFont(_application_font())
    application.setStyleSheet(build_stylesheet(preferences))


def add_soft_shadow(
    widget: QWidget,
    *,
    blur_radius: float = 28.0,
    y_offset: float = 8.0,
) -> QGraphicsDropShadowEffect:
    shadow = QGraphicsDropShadowEffect(widget)
    shadow.setBlurRadius(blur_radius)
    shadow.setOffset(QPoint(0, int(y_offset)))
    shadow.setColor(QColor(0, 0, 0, 92))
    widget.setGraphicsEffect(shadow)
    return shadow


class ThemedBackgroundWidget(QWidget):
    """Paint a solid color or a proportionally cropped local image."""

    def __init__(
        self,
        preferences: Mapping[str, Any] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("themedBackground")
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)
        self.preferences: dict[str, Any] = {}
        self._source_pixmap = QPixmap()
        self._scaled_pixmap = QPixmap()
        self._scaled_for_size = None
        self.update_preferences(preferences or DEFAULT_UI_PREFERENCES)

    def update_preferences(self, preferences: Mapping[str, Any]) -> None:
        merged = {**DEFAULT_UI_PREFERENCES, **dict(preferences)}
        merged["background_color"] = _valid_background_color(merged)
        self.preferences = merged
        image_path = str(merged.get("background_image", ""))
        if merged.get("background_type") == "image" and image_path:
            self._source_pixmap = QPixmap(str(Path(image_path)))
        else:
            self._source_pixmap = QPixmap()
        if self._source_pixmap.isNull():
            self.preferences["background_type"] = "color"
        self._scaled_pixmap = QPixmap()
        self._scaled_for_size = None
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(self.preferences["background_color"]))
        if not self._source_pixmap.isNull():
            scaled = self._background_pixmap()
            x = (self.width() - scaled.width()) // 2
            y = (self.height() - scaled.height()) // 2
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
            painter.drawPixmap(x, y, scaled)
        painter.end()

    def _background_pixmap(self) -> QPixmap:
        if self._scaled_for_size != self.size():
            self._scaled_pixmap = self._source_pixmap.scaled(
                self.size(),
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            self._scaled_for_size = self.size()
        return self._scaled_pixmap


def _valid_background_color(preferences: Mapping[str, Any]) -> str:
    color = str(
        preferences.get(
            "background_color",
            DEFAULT_UI_PREFERENCES["background_color"],
        )
    )
    candidate = QColor(color)
    if len(color) == 7 and color.startswith("#") and candidate.isValid():
        return color
    return BACKGROUND


def _application_font() -> QFont:
    available_families = set(QFontDatabase.families())
    for family in ("Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI"):
        if family in available_families:
            return QFont(family, 10)
    return QFont(QApplication.font().family(), 10)
