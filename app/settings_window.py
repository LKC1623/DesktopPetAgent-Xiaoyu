from __future__ import annotations

from typing import Any, Mapping

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QColorDialog,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ai.memory_manager import MemoryManager
from app.theme import ThemedBackgroundWidget, add_soft_shadow
from app.ui_preferences import DEFAULT_UI_PREFERENCES, UiPreferencesManager


class SettingsWindow(QDialog):
    """Edit profile data and optional local UI preferences."""

    profile_saved = Signal(dict)
    ui_preferences_saved = Signal(dict)

    def __init__(
        self,
        memory_manager: MemoryManager,
        profile: Mapping[str, Any],
        ui_preferences_manager: UiPreferencesManager | None = None,
        ui_preferences: Mapping[str, Any] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("settingsWindow")
        self._memory_manager = memory_manager
        self._ui_preferences_manager = ui_preferences_manager
        self._ui_preferences = {
            **DEFAULT_UI_PREFERENCES,
            **dict(ui_preferences or {}),
        }
        self.setWindowTitle("设置")
        self.resize(660, 720)
        self.setMinimumSize(560, 620)

        self.user_name_edit = QLineEdit(str(profile["user_name"]))
        self.pet_name_edit = QLineEdit(str(profile["pet_name"]))
        self.project_name_edit = QLineEdit(str(profile["project_name"]))
        self.personality_edit = QPlainTextEdit(str(profile["personality"]))
        self.personality_edit.setFixedHeight(86)
        self.relationship_edit = QLineEdit(str(profile["relationship"]))
        self.goals_edit = QPlainTextEdit("\n".join(profile["goals"]))
        self.goals_edit.setFixedHeight(112)

        self.background_type_combo = QComboBox()
        self.background_type_combo.addItem("纯色", "color")
        self.background_type_combo.addItem("本地图片", "image")
        selected_type = str(self._ui_preferences["background_type"])
        selected_index = self.background_type_combo.findData(selected_type)
        self.background_type_combo.setCurrentIndex(max(0, selected_index))
        self.background_color_edit = QLineEdit(
            str(self._ui_preferences["background_color"])
        )
        self.background_image_edit = QLineEdit(
            str(self._ui_preferences["background_image"])
        )
        self.background_image_edit.setPlaceholderText("选择本地 PNG、JPG 或 WebP")
        self.reply_bubble_color_combo = QComboBox()
        for label, value in (
            ("青绿色", "teal"),
            ("蓝色", "blue"),
            ("紫色", "purple"),
            ("粉色", "pink"),
            ("橙色", "orange"),
            ("深黑", "dark"),
        ):
            self.reply_bubble_color_combo.addItem(label, value)
        selected_bubble_color = str(
            self._ui_preferences["reply_bubble_color"]
        )
        selected_bubble_index = self.reply_bubble_color_combo.findData(
            selected_bubble_color
        )
        self.reply_bubble_color_combo.setCurrentIndex(
            max(0, selected_bubble_index)
        )

        color_button = QPushButton("选择颜色")
        color_button.clicked.connect(self._choose_background_color)
        image_button = QPushButton("选择图片")
        image_button.clicked.connect(self._choose_background_image)
        self.reset_appearance_button = QPushButton("恢复默认")
        self.reset_appearance_button.clicked.connect(self._reset_appearance)

        self.basic_info_card, basic_layout = self._create_card(
            "基本信息",
            "basicInfoCard",
        )
        basic_form = QFormLayout()
        basic_form.setContentsMargins(0, 0, 0, 0)
        basic_form.setHorizontalSpacing(18)
        basic_form.setVerticalSpacing(10)
        basic_form.addRow("用户称呼", self.user_name_edit)
        basic_form.addRow("桌宠名字", self.pet_name_edit)
        basic_form.addRow("项目名称", self.project_name_edit)
        basic_layout.addLayout(basic_form)

        self.persona_card, persona_layout = self._create_card(
            "人设设定",
            "personaCard",
        )
        persona_form = QFormLayout()
        persona_form.setContentsMargins(0, 0, 0, 0)
        persona_form.setHorizontalSpacing(18)
        persona_form.setVerticalSpacing(10)
        persona_form.addRow("性格描述", self.personality_edit)
        persona_form.addRow("关系定位", self.relationship_edit)
        persona_layout.addLayout(persona_form)

        self.goals_card, goals_layout = self._create_card(
            "目标列表",
            "goalsCard",
        )
        goals_layout.addWidget(self.goals_edit)

        self.appearance_card, appearance_layout = self._create_card(
            "外观",
            "appearanceCard",
        )
        color_row = QWidget()
        color_row_layout = QHBoxLayout(color_row)
        color_row_layout.setContentsMargins(0, 0, 0, 0)
        color_row_layout.setSpacing(8)
        color_row_layout.addWidget(self.background_color_edit, 1)
        color_row_layout.addWidget(color_button)
        image_row = QWidget()
        image_row_layout = QHBoxLayout(image_row)
        image_row_layout.setContentsMargins(0, 0, 0, 0)
        image_row_layout.setSpacing(8)
        image_row_layout.addWidget(self.background_image_edit, 1)
        image_row_layout.addWidget(image_button)
        appearance_form = QFormLayout()
        appearance_form.setContentsMargins(0, 0, 0, 0)
        appearance_form.setHorizontalSpacing(18)
        appearance_form.setVerticalSpacing(10)
        appearance_form.addRow("背景类型", self.background_type_combo)
        appearance_form.addRow("背景颜色", color_row)
        appearance_form.addRow("背景图片", image_row)
        appearance_form.addRow("回复气泡颜色", self.reply_bubble_color_combo)
        appearance_layout.addLayout(appearance_form)
        appearance_layout.addWidget(self.reset_appearance_button)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(18, 18, 18, 18)
        content_layout.setSpacing(14)
        content_layout.addWidget(self.basic_info_card)
        content_layout.addWidget(self.persona_card)
        content_layout.addWidget(self.goals_card)
        content_layout.addWidget(self.appearance_card)
        content_layout.addStretch()

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        scroll_area.setWidget(content)

        self.save_button = QPushButton("保存")
        self.save_button.setProperty("role", "primary")
        self.save_button.clicked.connect(self.save_settings)
        self.cancel_button = QPushButton("取消")
        self.cancel_button.clicked.connect(self.reject)
        buttons_layout = QHBoxLayout()
        buttons_layout.addStretch()
        buttons_layout.addWidget(self.cancel_button)
        buttons_layout.addWidget(self.save_button)

        self.background_widget = ThemedBackgroundWidget(self._ui_preferences)
        background_layout = QVBoxLayout(self.background_widget)
        background_layout.setContentsMargins(14, 14, 14, 14)
        background_layout.setSpacing(12)
        background_layout.addWidget(scroll_area, 1)
        background_layout.addLayout(buttons_layout)

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.addWidget(self.background_widget)

    @staticmethod
    def _create_card(title: str, object_name: str) -> tuple[QFrame, QVBoxLayout]:
        card = QFrame()
        card.setObjectName(object_name)
        card.setProperty("card", True)
        add_soft_shadow(card, blur_radius=20, y_offset=5)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 18)
        layout.setSpacing(12)
        title_label = QLabel(title)
        title_label.setObjectName("settingsSectionTitle")
        layout.addWidget(title_label)
        return card, layout

    def save_settings(self) -> None:
        updates = {
            "user_name": self.user_name_edit.text(),
            "pet_name": self.pet_name_edit.text(),
            "project_name": self.project_name_edit.text(),
            "personality": self.personality_edit.toPlainText(),
            "relationship": self.relationship_edit.text(),
            "goals": [
                line.strip()
                for line in self.goals_edit.toPlainText().splitlines()
                if line.strip()
            ],
        }
        ui_updates = {
            "background_type": self.background_type_combo.currentData(),
            "background_color": self.background_color_edit.text(),
            "background_image": self.background_image_edit.text(),
            "reply_bubble_color": self.reply_bubble_color_combo.currentData(),
        }

        try:
            profile = self._memory_manager.save_profile(updates)
            preferences = (
                self._ui_preferences_manager.save_preferences(ui_updates)
                if self._ui_preferences_manager is not None
                else None
            )
        except (OSError, ValueError) as error:
            QMessageBox.critical(self, "保存失败", f"无法保存设置：{error}")
            return

        self.profile_saved.emit(profile)
        if preferences is not None:
            self.ui_preferences_saved.emit(preferences)
        self.accept()

    def _choose_background_color(self) -> None:
        initial_color = QColor(self.background_color_edit.text())
        selected = QColorDialog.getColor(initial_color, self, "选择背景颜色")
        if selected.isValid():
            self.background_color_edit.setText(selected.name().upper())

    def _choose_background_image(self) -> None:
        selected, _ = QFileDialog.getOpenFileName(
            self,
            "选择背景图片",
            self.background_image_edit.text(),
            "图片 (*.png *.jpg *.jpeg *.webp)",
        )
        if selected:
            self.background_image_edit.setText(selected)
            self.background_type_combo.setCurrentIndex(
                self.background_type_combo.findData("image")
            )

    def _reset_appearance(self) -> None:
        self.background_type_combo.setCurrentIndex(
            self.background_type_combo.findData("color")
        )
        self.background_color_edit.setText(
            str(DEFAULT_UI_PREFERENCES["background_color"])
        )
        self.background_image_edit.clear()
        self.reply_bubble_color_combo.setCurrentIndex(
            self.reply_bubble_color_combo.findData(
                DEFAULT_UI_PREFERENCES["reply_bubble_color"]
            )
        )
