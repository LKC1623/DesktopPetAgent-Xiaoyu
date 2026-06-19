import threading
import time

from ai.llm_client import (
    BaseLLMClient,
    DeepSeekLLMClient,
    LLMMessage,
    LLMResponse,
)
from ai.llm_config import LLMConfig
from ai.memory_manager import MemoryManager
from app.controller import AppController
from app.ui_preferences import UiPreferencesManager


class RecordingClient(BaseLLMClient):
    def __init__(self, response: LLMResponse | None = None):
        self.response = response or LLMResponse(
            text="后台回复",
            provider="fake",
            model="test-model",
        )
        self.calls: list[list[LLMMessage]] = []
        self.thread_ids: list[int] = []

    def generate_reply(self, messages: list[LLMMessage]) -> LLMResponse:
        self.calls.append(messages)
        self.thread_ids.append(threading.get_ident())
        return self.response


class BlockingClient(RecordingClient):
    def __init__(self):
        super().__init__()
        self.started = threading.Event()
        self.release = threading.Event()

    def generate_reply(self, messages: list[LLMMessage]) -> LLMResponse:
        self.calls.append(messages)
        self.thread_ids.append(threading.get_ident())
        self.started.set()
        if not self.release.wait(timeout=2):
            raise TimeoutError("test client was not released")
        return self.response


class RaisingClient(BaseLLMClient):
    def generate_reply(self, messages: list[LLMMessage]) -> LLMResponse:
        raise RuntimeError("simulated provider failure")


def wait_until(qapp, predicate, timeout_ms=2000):
    deadline = time.monotonic() + timeout_ms / 1000
    while time.monotonic() < deadline:
        qapp.processEvents()
        if predicate():
            return
        time.sleep(0.01)
    qapp.processEvents()
    assert predicate(), "condition did not become true before timeout"


def build_controller(qapp, tmp_path, llm_client=None, llm_config=None):
    manager = MemoryManager(tmp_path / "profile.json")
    ui_manager = UiPreferencesManager(tmp_path / "ui_preferences.json")
    controller = AppController(
        qapp,
        manager,
        image_path=tmp_path / "missing.png",
        manifest_path=tmp_path / "missing-manifest.json",
        ui_preferences_manager=ui_manager,
        llm_client=llm_client,
        llm_config=llm_config,
    )
    return controller, manager


def test_controller_start_shows_pet_and_hides_main(qapp, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    ui_manager = UiPreferencesManager(tmp_path / "ui_preferences.json")
    controller = AppController(
        qapp,
        manager,
        image_path=tmp_path / "missing.png",
        manifest_path=tmp_path / "missing-manifest.json",
        ui_preferences_manager=ui_manager,
    )

    controller.start()
    qapp.processEvents()

    assert controller.desktop_pet_window.isVisible()
    assert not controller.main_window.isVisible()
    assert not controller.chat_window.isVisible()
    controller.desktop_pet_window.hide()


def test_controller_opens_chat_window_from_pet_request(qapp, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    ui_manager = UiPreferencesManager(tmp_path / "ui_preferences.json")
    controller = AppController(
        qapp,
        manager,
        image_path=tmp_path / "missing.png",
        manifest_path=tmp_path / "missing-manifest.json",
        ui_preferences_manager=ui_manager,
    )

    controller.desktop_pet_window.open_chat_requested.emit()
    qapp.processEvents()

    assert controller.chat_window.isVisible()
    controller.chat_window.close()


def test_profile_update_synchronizes_main_and_pet(qapp, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    ui_manager = UiPreferencesManager(tmp_path / "ui_preferences.json")
    controller = AppController(
        qapp,
        manager,
        image_path=tmp_path / "missing.png",
        manifest_path=tmp_path / "missing-manifest.json",
        ui_preferences_manager=ui_manager,
    )
    saved = manager.save_profile(
        {
            "user_name": "航",
            "pet_name": "小雨",
            "relationship": "一起学习的桌面伙伴",
        }
    )

    controller.main_window._on_profile_saved(saved)

    assert controller.main_window.windowTitle() == "DesktopPetAgent - 小雨"
    assert controller.desktop_pet_window.toolTip() == "桌宠名：小雨"
    assert controller.desktop_pet_window.name_badge.name_label.text() == "小雨"
    assert controller.chat_window.windowTitle() == "和小雨聊天"
    assert (
        controller.desktop_pet_window.action_bubble.greeting_label.text()
        == "你好，我是“小雨”"
    )
    assert (
        controller.desktop_pet_window.action_bubble.relationship_label.text()
        == "一起学习的桌面伙伴"
    )


def test_controller_opens_chat_from_main_window_request(qapp, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    ui_manager = UiPreferencesManager(tmp_path / "ui_preferences.json")
    controller = AppController(
        qapp,
        manager,
        image_path=tmp_path / "missing.png",
        manifest_path=tmp_path / "missing-manifest.json",
        ui_preferences_manager=ui_manager,
    )

    controller.main_window.open_chat_requested.emit()
    qapp.processEvents()

    assert controller.chat_window.isVisible()
    controller.chat_window.close()


def test_controller_applies_updated_preferences_to_windows(qapp, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    ui_manager = UiPreferencesManager(tmp_path / "ui_preferences.json")
    controller = AppController(
        qapp,
        manager,
        image_path=tmp_path / "missing.png",
        manifest_path=tmp_path / "missing-manifest.json",
        ui_preferences_manager=ui_manager,
    )
    updated = {
        "background_type": "color",
        "background_color": "#112233",
        "background_image": "",
    }

    controller.main_window.ui_preferences_updated.emit(updated)

    assert controller.main_window.background_widget.preferences == updated
    assert controller.chat_window.background_widget.preferences == updated
    assert "#112233" in qapp.styleSheet()


def test_controller_runs_llm_client_off_gui_thread_and_appends_reply(
    qapp,
    tmp_path,
):
    client = RecordingClient()
    controller, _ = build_controller(qapp, tmp_path, client)
    gui_thread_id = threading.get_ident()
    controller.chat_window.input_edit.setPlainText("你好")

    controller.chat_window.send_current_message()

    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())
    assert len(client.calls) == 1
    assert client.thread_ids[0] != gui_thread_id
    assert "小雨" not in controller.chat_window.history_view.toPlainText()
    assert "未命名：后台回复" in controller.chat_window.history_view.toPlainText()
    assert controller.conversation_history == [
        LLMMessage(role="user", content="你好"),
        LLMMessage(role="assistant", content="后台回复"),
    ]


def test_controller_allows_only_one_request_and_keeps_input_editable(
    qapp,
    tmp_path,
):
    client = BlockingClient()
    controller, _ = build_controller(qapp, tmp_path, client)
    controller.chat_window.input_edit.setPlainText("第一条")

    controller.chat_window.send_current_message()
    assert client.started.wait(timeout=1)
    qapp.processEvents()
    assert not controller.chat_window.send_button.isEnabled()
    assert controller.chat_window.input_edit.isEnabled()

    controller.chat_window.input_edit.setPlainText("第二条草稿")
    controller.chat_window.send_current_message()
    controller.chat_window.message_submitted.emit("绕过界面的重复请求")
    assert len(client.calls) == 1
    assert controller.chat_window.input_edit.toPlainText() == "第二条草稿"

    client.release.set()
    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())
    assert len(client.calls) == 1
    assert controller.chat_window.input_edit.toPlainText() == "第二条草稿"


def test_controller_exception_shows_friendly_error_and_restores_send(
    qapp,
    tmp_path,
):
    controller, _ = build_controller(qapp, tmp_path, RaisingClient())
    controller.chat_window.input_edit.setPlainText("触发异常")

    controller.chat_window.send_current_message()

    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())
    assert "抱歉，我暂时无法回复，请稍后再试。" in (
        controller.chat_window.history_view.toPlainText()
    )
    assert controller.conversation_history == [
        LLMMessage(role="user", content="触发异常")
    ]


def test_controller_response_error_shows_friendly_error_and_restores_send(
    qapp,
    tmp_path,
):
    client = RecordingClient(
        LLMResponse(
            text="",
            provider="fake",
            model="test-model",
            error="simulated response error",
        )
    )
    controller, _ = build_controller(qapp, tmp_path, client)
    controller.chat_window.input_edit.setPlainText("触发错误响应")

    controller.chat_window.send_current_message()

    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())
    assert "抱歉，我暂时无法回复，请稍后再试。" in (
        controller.chat_window.history_view.toPlainText()
    )
    assert controller.conversation_history == [
        LLMMessage(role="user", content="触发错误响应")
    ]


def test_controller_uses_updated_profile_for_future_prompt(qapp, tmp_path):
    client = RecordingClient()
    controller, manager = build_controller(qapp, tmp_path, client)
    saved = manager.save_profile(
        {
            "user_name": "航",
            "pet_name": "小雨",
            "relationship": "一起学习的桌面伙伴",
        }
    )
    controller.main_window._on_profile_saved(saved)
    controller.chat_window.input_edit.setPlainText("你是谁")

    controller.chat_window.send_current_message()

    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())
    system_prompt = client.calls[0][0].content
    assert "桌宠名字：小雨" in system_prompt
    assert "用户称呼：航" in system_prompt


def test_empty_chat_input_does_not_call_llm_client(qapp, tmp_path):
    client = RecordingClient()
    controller, _ = build_controller(qapp, tmp_path, client)
    controller.chat_window.input_edit.setPlainText("  \n ")

    controller.chat_window.send_current_message()
    qapp.processEvents()

    assert client.calls == []
    assert controller.chat_window.send_button.isEnabled()


def test_controller_uses_factory_when_deepseek_configured(qapp, tmp_path):
    config = LLMConfig(
        provider="deepseek",
        raw_provider="deepseek",
        deepseek_api_key="",
        deepseek_base_url="https://example.invalid",
        deepseek_model="deepseek-test",
        timeout_seconds=9,
    )

    controller, _ = build_controller(
        qapp,
        tmp_path,
        llm_config=config,
    )

    assert isinstance(controller.llm_client, DeepSeekLLMClient)
    assert controller.llm_client.api_key == ""
    assert controller.llm_client.model == "deepseek-test"


def test_deepseek_error_response_uses_specific_friendly_message(qapp, tmp_path):
    client = RecordingClient(
        LLMResponse(
            text="",
            provider="deepseek",
            model="deepseek-test",
            error="deepseek_timeout",
        )
    )
    controller, _ = build_controller(qapp, tmp_path, llm_client=client)
    controller.chat_window.input_edit.setPlainText("测试 DeepSeek")

    controller.chat_window.send_current_message()

    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())
    history = controller.chat_window.history_view.toPlainText()
    assert (
        "我这边暂时连接不上 DeepSeek，可以检查一下 API Key、网络或模型配置。"
        in history
    )
    assert "deepseek_timeout" not in history


def test_deepseek_worker_exception_uses_specific_friendly_message(qapp, tmp_path):
    config = LLMConfig(provider="deepseek", raw_provider="deepseek")
    controller, _ = build_controller(
        qapp,
        tmp_path,
        llm_client=RaisingClient(),
        llm_config=config,
    )
    controller.chat_window.input_edit.setPlainText("触发异常")

    controller.chat_window.send_current_message()

    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())
    assert (
        "我这边暂时连接不上 DeepSeek，可以检查一下 API Key、网络或模型配置。"
        in controller.chat_window.history_view.toPlainText()
    )
