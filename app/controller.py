from __future__ import annotations

from pathlib import Path
from typing import Any, Literal, Mapping

from PySide6.QtCore import QObject, QThreadPool, Slot
from PySide6.QtWidgets import QApplication

from ai.chat_history import ChatHistoryManager
from ai.agent_planner_config import AgentPlannerConfig
from ai.llm_client import (
    BaseLLMClient,
    LLMMessage,
    LLMResponse,
    create_llm_client,
)
from ai.llm_config import LLMConfig, load_llm_config
from ai.llm_response_parser import parse_pet_reply
from ai.memory_manager import MemoryManager
from ai.prompt_builder import PromptBuilder
from app.agent.ui_controller import AgentUiController, build_default_agent_ui_controller
from app.agent.reminders.scheduler import ReminderScheduler
from app.agent.reminders.store import AgentReminderStore, JsonAgentReminderStore
from app.agent.reminders.window import ReminderPopup
from app.chat_window import ChatWindow
from app.desktop_pet import DesktopPetWindow
from app.global_hotkey import GlobalHotkeyManager
from app.llm_worker import LLMRequestTask
from app.main_window import MainWindow
from app.quick_chat_window import QuickChatWindow
from app.theme import apply_app_theme
from app.ui_preferences import UiPreferencesManager
from config import CHAT_HISTORY_PATH, IDLE_IMAGE_PATH, PET_MANIFEST_PATH


TextMessageSource = Literal["chat_window", "quick_chat"]


class AppController(QObject):
    """Coordinate the control panel and desktop pet windows."""

    DEEPSEEK_ERROR_MESSAGE = (
        "我这边暂时连接不上 DeepSeek，"
        "可以检查一下 API Key、网络或模型配置。"
    )

    def __init__(
        self,
        application: QApplication,
        memory_manager: MemoryManager,
        image_path: str | Path = IDLE_IMAGE_PATH,
        manifest_path: str | Path = PET_MANIFEST_PATH,
        ui_preferences_manager: UiPreferencesManager | None = None,
        chat_history_manager: ChatHistoryManager | None = None,
        global_hotkey_manager: GlobalHotkeyManager | None = None,
        llm_client: BaseLLMClient | None = None,
        prompt_builder: PromptBuilder | None = None,
        llm_config: LLMConfig | None = None,
        thread_pool: QThreadPool | None = None,
        agent_ui_controller: AgentUiController | None = None,
        agent_planner_config: AgentPlannerConfig | None = None,
        reminder_store: AgentReminderStore | None = None,
        reminder_scheduler: ReminderScheduler | None = None,
        reminder_popup: ReminderPopup | None = None,
    ) -> None:
        super().__init__()
        self.application = application
        self.memory_manager = memory_manager
        self.ui_preferences_manager = (
            ui_preferences_manager or UiPreferencesManager()
        )
        self.chat_history_manager = (
            chat_history_manager or ChatHistoryManager(CHAT_HISTORY_PATH)
        )
        self.global_hotkey_manager = (
            global_hotkey_manager or GlobalHotkeyManager(application)
        )
        profile = self.memory_manager.load_profile()
        ui_preferences = self.ui_preferences_manager.load_preferences()
        persisted_history = self.chat_history_manager.load()
        self._profile = dict(profile)
        self.llm_config = llm_config or load_llm_config()
        self.agent_planner_config = agent_planner_config or AgentPlannerConfig()
        self.reminder_store = reminder_store or JsonAgentReminderStore()
        self.agent_ui_controller = (
            agent_ui_controller
            or build_default_agent_ui_controller(
                agent_planner_config=self.agent_planner_config,
                llm_config=self.llm_config,
                reminder_store=self.reminder_store,
            )
        )
        self.reminder_scheduler = reminder_scheduler or ReminderScheduler(
            self.reminder_store
        )
        self.reminder_popup = reminder_popup or ReminderPopup()
        self.llm_client = llm_client or create_llm_client(self.llm_config)
        self.prompt_builder = prompt_builder or PromptBuilder()
        self.thread_pool = thread_pool or QThreadPool.globalInstance()
        self.conversation_history = [
            LLMMessage(role=message.role, content=message.content)
            for message in persisted_history
        ]
        self._request_in_flight = False
        self._active_llm_task: LLMRequestTask | None = None
        apply_app_theme(self.application, ui_preferences)

        self.main_window = MainWindow(
            self.memory_manager,
            initial_profile=profile,
            ui_preferences_manager=self.ui_preferences_manager,
            initial_ui_preferences=ui_preferences,
        )
        self.chat_window = ChatWindow(profile, ui_preferences)
        self.chat_window.restore_messages(
            [(message.role, message.content) for message in persisted_history]
        )
        self.quick_chat_window = QuickChatWindow(profile)
        self.desktop_pet_window = DesktopPetWindow(
            profile,
            image_path,
            manifest_path,
            ui_preferences=ui_preferences,
        )

        self.main_window.profile_updated.connect(self._on_profile_updated)
        self.main_window.open_chat_requested.connect(
            self.chat_window.show_and_activate
        )
        self.main_window.ui_preferences_updated.connect(
            self.apply_ui_preferences
        )
        self.desktop_pet_window.open_chat_requested.connect(
            self.chat_window.show_and_activate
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
        self.chat_window.message_submitted.connect(self._submit_chat_message)
        self.quick_chat_window.message_submitted.connect(
            self._submit_quick_chat_message
        )
        self.chat_window.clear_history_requested.connect(
            self._clear_chat_history
        )
        self.global_hotkey_manager.activated.connect(self.toggle_quick_chat)
        self.global_hotkey_manager.agent_activated.connect(
            self.show_agent_window
        )
        self.application.aboutToQuit.connect(
            self.global_hotkey_manager.unregister
        )
        self.application.aboutToQuit.connect(self.agent_ui_controller.cancel)
        self.application.aboutToQuit.connect(self.reminder_scheduler.shutdown)
        self.application.aboutToQuit.connect(self.reminder_popup.close_all)
        self.reminder_scheduler.reminder_due.connect(
            self.reminder_popup.enqueue_reminder
        )
        if hasattr(self.agent_ui_controller, "agent_controller"):
            self.agent_ui_controller.agent_controller.result_ready.connect(
                self._on_agent_result_ready
            )

    def start(self) -> None:
        self.main_window.hide()
        self.quick_chat_window.hide()
        self.desktop_pet_window.show()
        self.global_hotkey_manager.register()
        self.reminder_scheduler.start()

    def toggle_quick_chat(self) -> None:
        if self.quick_chat_window.isVisible():
            self.quick_chat_window.hide()
            return
        self.quick_chat_window.show_and_focus()

    def show_agent_window(self) -> None:
        self.agent_ui_controller.show_window()

    @Slot(object)
    def _on_agent_result_ready(self, result: object) -> None:
        results = getattr(result, "results", ())
        for tool_result in results:
            data = getattr(tool_result, "data", {})
            if data.get("operation") in {"create_reminder", "cancel_reminder"}:
                self.reminder_scheduler.refresh()
                return

    def show_main_window(self) -> None:
        self.main_window.show()
        self.main_window.raise_()
        self.main_window.activateWindow()

    def apply_ui_preferences(self, preferences: dict) -> None:
        apply_app_theme(self.application, preferences)
        self.main_window.refresh_ui_preferences(preferences)
        self.chat_window.refresh_ui_preferences(preferences)
        self.desktop_pet_window.refresh_ui_preferences(preferences)

    @Slot(object)
    def _on_profile_updated(self, profile: Mapping[str, Any]) -> None:
        self._profile = dict(profile)
        self.desktop_pet_window.refresh_profile(profile)
        self.chat_window.refresh_profile(profile)
        self.quick_chat_window.refresh_profile(profile)

    @Slot(str)
    def _submit_chat_message(self, user_text: str) -> None:
        self._submit_text_message(user_text, source="chat_window")

    @Slot(str)
    def _submit_quick_chat_message(self, user_text: str) -> None:
        self._submit_text_message(user_text, source="quick_chat")

    def _submit_text_message(
        self,
        user_text: str,
        *,
        source: TextMessageSource,
    ) -> None:
        self.submit_user_message(user_text, source=source)

    def submit_user_message(
        self,
        user_text: str,
        source: TextMessageSource | str = "chat_window",
    ) -> None:
        text = user_text.strip() if isinstance(user_text, str) else ""
        if (
            self._request_in_flight
            or not text
            or source not in {"chat_window", "quick_chat"}
        ):
            return

        if source == "quick_chat":
            self.chat_window.append_user_message(text)
        self._set_request_in_flight(True)
        messages = self.prompt_builder.build_messages(
            self._profile,
            self.conversation_history,
            text,
        )
        self.conversation_history.append(
            LLMMessage(role="user", content=text)
        )
        self.chat_history_manager.append_user_message(text)

        task = LLMRequestTask(self.llm_client, messages)
        task.signals.succeeded.connect(self._on_llm_succeeded)
        task.signals.failed.connect(self._on_llm_failed)
        self._active_llm_task = task
        self.thread_pool.start(task)

    @Slot(object)
    def _on_llm_succeeded(self, response: LLMResponse) -> None:
        if not isinstance(response, LLMResponse):
            self._finish_with_error()
            return
        if response.error:
            self._finish_with_error(response.provider)
            return

        pet_reply = parse_pet_reply(response.text)
        self.conversation_history.append(
            LLMMessage(role="assistant", content=pet_reply.reply)
        )
        self.chat_history_manager.append_assistant_message(pet_reply.reply)
        self._clear_active_request()
        self.chat_window.append_assistant_message(pet_reply.reply)
        if pet_reply.animation is not None:
            self.desktop_pet_window.play_pet_animation(pet_reply.animation)
        if pet_reply.reply.strip():
            self.desktop_pet_window.show_pet_bubble(pet_reply.reply)

    @Slot(str)
    def _on_llm_failed(self, _error: str) -> None:
        self._finish_with_error(self.llm_config.provider)

    def _finish_with_error(self, provider: str | None = None) -> None:
        self._clear_active_request()
        if provider == "deepseek":
            self.chat_window.show_reply_error(self.DEEPSEEK_ERROR_MESSAGE)
            return
        self.chat_window.show_reply_error()

    def _clear_active_request(self) -> None:
        self._set_request_in_flight(False)
        self._active_llm_task = None

    def _set_request_in_flight(self, in_flight: bool) -> None:
        self._request_in_flight = bool(in_flight)
        self.chat_window.set_request_in_flight(self._request_in_flight)
        self.quick_chat_window.set_request_in_flight(
            self._request_in_flight
        )

    @Slot()
    def _clear_chat_history(self) -> None:
        if self._request_in_flight:
            return
        self.chat_history_manager.clear()
        self.conversation_history.clear()
        self.chat_window.clear_messages()
