import threading
import time
import json

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from ai.chat_history import ChatHistoryManager
from ai.llm_client import (
    BaseLLMClient,
    DeepSeekLLMClient,
    LLMMessage,
    LLMResponse,
)
from ai.llm_config import LLMConfig
from ai.memory_manager import MemoryManager
from app.controller import AppController
from app.global_hotkey import (
    AGENT_HOTKEY_ID,
    DEFAULT_HOTKEY_ID,
    GlobalHotkeyManager,
    WM_HOTKEY,
)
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


class FakeHotkeyBackend:
    def __init__(self, register_result=True):
        self.register_result = register_result
        self.register_calls = []
        self.unregister_calls = []

    def register(self, hotkey_id, modifiers, virtual_key):
        self.register_calls.append((hotkey_id, modifiers, virtual_key))
        return self.register_result

    def unregister(self, hotkey_id):
        self.unregister_calls.append(hotkey_id)


class FakeNativeEventHost:
    def __init__(self):
        self.installed_filters = []
        self.removed_filters = []

    def installNativeEventFilter(self, event_filter):
        self.installed_filters.append(event_filter)

    def removeNativeEventFilter(self, event_filter):
        self.removed_filters.append(event_filter)


def build_fake_hotkey_manager(qapp, register_result=True):
    backend = FakeHotkeyBackend(register_result=register_result)
    event_host = FakeNativeEventHost()
    manager = GlobalHotkeyManager(
        qapp,
        backend=backend,
        event_host=event_host,
    )
    return manager, backend, event_host


def wait_until(qapp, predicate, timeout_ms=2000):
    deadline = time.monotonic() + timeout_ms / 1000
    while time.monotonic() < deadline:
        qapp.processEvents()
        if predicate():
            return
        time.sleep(0.01)
    qapp.processEvents()
    assert predicate(), "condition did not become true before timeout"


def build_controller(
    qapp,
    tmp_path,
    llm_client=None,
    llm_config=None,
    chat_history_manager=None,
    global_hotkey_manager=None,
    agent_ui_controller=None,
    agent_planner_config=None,
):
    manager = MemoryManager(tmp_path / "profile.json")
    ui_manager = UiPreferencesManager(tmp_path / "ui_preferences.json")
    history_manager = chat_history_manager or ChatHistoryManager(
        tmp_path / "chat_history.json"
    )
    hotkey_manager = global_hotkey_manager or build_fake_hotkey_manager(qapp)[0]
    test_llm_config = llm_config or LLMConfig()
    controller = AppController(
        qapp,
        manager,
        image_path=tmp_path / "missing.png",
        manifest_path=tmp_path / "missing-manifest.json",
        ui_preferences_manager=ui_manager,
        chat_history_manager=history_manager,
        global_hotkey_manager=hotkey_manager,
        agent_ui_controller=agent_ui_controller,
        agent_planner_config=agent_planner_config,
        llm_client=llm_client,
        llm_config=test_llm_config,
    )
    return controller, manager


def test_controller_start_shows_pet_and_hides_main(qapp, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    ui_manager = UiPreferencesManager(tmp_path / "ui_preferences.json")
    history_manager = ChatHistoryManager(tmp_path / "chat_history.json")
    hotkey_manager = build_fake_hotkey_manager(qapp)[0]
    controller = AppController(
        qapp,
        manager,
        image_path=tmp_path / "missing.png",
        manifest_path=tmp_path / "missing-manifest.json",
        ui_preferences_manager=ui_manager,
        chat_history_manager=history_manager,
        global_hotkey_manager=hotkey_manager,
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
    history_manager = ChatHistoryManager(tmp_path / "chat_history.json")
    hotkey_manager = build_fake_hotkey_manager(qapp)[0]
    controller = AppController(
        qapp,
        manager,
        image_path=tmp_path / "missing.png",
        manifest_path=tmp_path / "missing-manifest.json",
        ui_preferences_manager=ui_manager,
        chat_history_manager=history_manager,
        global_hotkey_manager=hotkey_manager,
    )

    controller.desktop_pet_window.open_chat_requested.emit()
    qapp.processEvents()

    assert controller.chat_window.isVisible()
    controller.chat_window.close()


def test_profile_update_synchronizes_main_and_pet(qapp, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    ui_manager = UiPreferencesManager(tmp_path / "ui_preferences.json")
    history_manager = ChatHistoryManager(tmp_path / "chat_history.json")
    hotkey_manager = build_fake_hotkey_manager(qapp)[0]
    controller = AppController(
        qapp,
        manager,
        image_path=tmp_path / "missing.png",
        manifest_path=tmp_path / "missing-manifest.json",
        ui_preferences_manager=ui_manager,
        chat_history_manager=history_manager,
        global_hotkey_manager=hotkey_manager,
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
    history_manager = ChatHistoryManager(tmp_path / "chat_history.json")
    hotkey_manager = build_fake_hotkey_manager(qapp)[0]
    controller = AppController(
        qapp,
        manager,
        image_path=tmp_path / "missing.png",
        manifest_path=tmp_path / "missing-manifest.json",
        ui_preferences_manager=ui_manager,
        chat_history_manager=history_manager,
        global_hotkey_manager=hotkey_manager,
    )

    controller.main_window.open_chat_requested.emit()
    qapp.processEvents()

    assert controller.chat_window.isVisible()
    controller.chat_window.close()


def test_controller_applies_updated_preferences_to_windows(qapp, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    ui_manager = UiPreferencesManager(tmp_path / "ui_preferences.json")
    history_manager = ChatHistoryManager(tmp_path / "chat_history.json")
    hotkey_manager = build_fake_hotkey_manager(qapp)[0]
    controller = AppController(
        qapp,
        manager,
        image_path=tmp_path / "missing.png",
        manifest_path=tmp_path / "missing-manifest.json",
        ui_preferences_manager=ui_manager,
        chat_history_manager=history_manager,
        global_hotkey_manager=hotkey_manager,
    )
    updated = {
        "background_type": "color",
        "background_color": "#112233",
        "background_image": "",
        "reply_bubble_color": "purple",
    }

    controller.main_window.ui_preferences_updated.emit(updated)

    assert controller.main_window.background_widget.preferences == updated
    assert controller.chat_window.background_widget.preferences == updated
    assert controller.desktop_pet_window.reply_bubble_theme_name == "purple"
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


def test_deepseek_error_response_uses_specific_friendly_message(
    qapp,
    tmp_path,
    monkeypatch,
):
    client = RecordingClient(
        LLMResponse(
            text="",
            provider="deepseek",
            model="deepseek-test",
            error="deepseek_timeout",
        )
    )
    controller, _ = build_controller(qapp, tmp_path, llm_client=client)
    bubbled = []
    monkeypatch.setattr(
        controller.desktop_pet_window,
        "show_pet_bubble",
        bubbled.append,
    )
    controller.chat_window.input_edit.setPlainText("测试 DeepSeek")

    controller.chat_window.send_current_message()

    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())
    history = controller.chat_window.history_view.toPlainText()
    assert (
        "我这边暂时连接不上 DeepSeek，可以检查一下 API Key、网络或模型配置。"
        in history
    )
    assert "deepseek_timeout" not in history
    assert bubbled == []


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


def test_controller_parses_structured_reply_and_coordinates_pet_feedback(
    qapp,
    tmp_path,
    monkeypatch,
):
    full_reply = "完整回复" * 25
    response_text = json.dumps(
        {
            "reply": full_reply,
            "emotion": "happy",
            "animation": "wave",
            "bubble": True,
        },
        ensure_ascii=False,
    )
    controller, _ = build_controller(
        qapp,
        tmp_path,
        RecordingClient(
            LLMResponse(response_text, "fake", "test-model")
        ),
    )
    played = []
    bubbled = []
    monkeypatch.setattr(
        controller.desktop_pet_window,
        "play_pet_animation",
        lambda name: played.append(name) or True,
    )
    monkeypatch.setattr(
        controller.desktop_pet_window,
        "show_pet_bubble",
        bubbled.append,
    )
    controller.chat_window.input_edit.setPlainText("你好小雨")

    controller.chat_window.send_current_message()

    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())
    history_text = controller.chat_window.history_view.toPlainText()
    assert full_reply in history_text
    assert response_text not in history_text
    assert controller.conversation_history[-1] == LLMMessage(
        role="assistant",
        content=full_reply,
    )
    assert played == ["wave"]
    assert bubbled == [full_reply]


def test_controller_shows_pet_bubble_for_each_consecutive_true_reply(
    qapp,
    tmp_path,
    monkeypatch,
):
    client = RecordingClient(
        LLMResponse(
            json.dumps(
                {
                    "reply": "第一条回复",
                    "emotion": "happy",
                    "animation": "wave",
                    "bubble": True,
                },
                ensure_ascii=False,
            ),
            "fake",
            "test-model",
        )
    )
    controller, _ = build_controller(qapp, tmp_path, client)
    bubbled = []
    monkeypatch.setattr(
        controller.desktop_pet_window,
        "show_pet_bubble",
        bubbled.append,
    )

    controller.chat_window.input_edit.setPlainText("第一问")
    controller.chat_window.send_current_message()
    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())

    client.response = LLMResponse(
        json.dumps(
            {
                "reply": "第二条回复",
                "emotion": "gentle",
                "animation": "blink",
                "bubble": True,
            },
            ensure_ascii=False,
        ),
        "fake",
        "test-model",
    )
    controller.chat_window.input_edit.setPlainText("第二问")
    controller.chat_window.send_current_message()
    wait_until(
        qapp,
        lambda: controller.chat_window.send_button.isEnabled()
        and len(client.calls) == 2,
    )

    assert bubbled == ["第一条回复", "第二条回复"]
    history = controller.chat_window.history_view.toPlainText()
    assert "未命名：第一条回复" in history
    assert "未命名：第二条回复" in history


def test_controller_rebuilds_reply_bubble_with_latest_successful_reply(
    qapp,
    tmp_path,
):
    client = RecordingClient(
        LLMResponse(
            json.dumps(
                {
                    "reply": "第一句",
                    "emotion": "happy",
                    "animation": "wave",
                    "bubble": True,
                },
                ensure_ascii=False,
            ),
            "deepseek",
            "test-model",
        )
    )
    controller, _ = build_controller(qapp, tmp_path, client)
    controller.desktop_pet_window.show()
    qapp.processEvents()

    controller.chat_window.input_edit.setPlainText("第一问")
    controller.chat_window.send_current_message()
    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())
    first_bubble = controller.desktop_pet_window.reply_bubble

    client.response = LLMResponse(
        json.dumps(
            {
                "reply": "第二句",
                "emotion": "gentle",
                "animation": "blink",
                "bubble": False,
            },
            ensure_ascii=False,
        ),
        "deepseek",
        "test-model",
    )
    controller.chat_window.input_edit.setPlainText("第二问")
    controller.chat_window.send_current_message()
    wait_until(
        qapp,
        lambda: controller.chat_window.send_button.isEnabled()
        and len(client.calls) == 2,
    )
    second_bubble = controller.desktop_pet_window.reply_bubble
    history = controller.chat_window.history_view.toPlainText()

    assert "未命名：第一句" in history
    assert "未命名：第二句" in history
    assert first_bubble is not None
    assert second_bubble is not None
    assert second_bubble is not first_bubble
    assert second_bubble.message_label.text() == "第二句"
    assert "第一句" not in second_bubble.message_label.text()


def test_controller_shows_pet_bubble_when_structured_flag_is_false(
    qapp,
    tmp_path,
    monkeypatch,
):
    response_text = json.dumps(
        {
            "reply": "只显示在聊天窗口。",
            "emotion": "neutral",
            "animation": "idle",
            "bubble": False,
        },
        ensure_ascii=False,
    )
    controller, _ = build_controller(
        qapp,
        tmp_path,
        RecordingClient(
            LLMResponse(response_text, "fake", "test-model")
        ),
    )
    played = []
    bubbled = []
    monkeypatch.setattr(
        controller.desktop_pet_window,
        "play_pet_animation",
        lambda name: played.append(name) or True,
    )
    monkeypatch.setattr(
        controller.desktop_pet_window,
        "show_pet_bubble",
        bubbled.append,
    )
    controller.chat_window.input_edit.setPlainText("继续")

    controller.chat_window.send_current_message()

    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())
    assert "只显示在聊天窗口。" in (
        controller.chat_window.history_view.toPlainText()
    )
    assert controller.conversation_history[-1] == LLMMessage(
        role="assistant",
        content="只显示在聊天窗口。",
    )
    assert played == ["idle"]
    assert bubbled == ["只显示在聊天窗口。"]


def test_controller_plain_text_fallback_still_shows_pet_bubble(
    qapp,
    tmp_path,
    monkeypatch,
):
    controller, _ = build_controller(
        qapp,
        tmp_path,
        RecordingClient(
            LLMResponse("普通文本回复", "deepseek", "test-model")
        ),
    )
    played = []
    bubbled = []
    monkeypatch.setattr(
        controller.desktop_pet_window,
        "play_pet_animation",
        lambda name: played.append(name) or True,
    )
    monkeypatch.setattr(
        controller.desktop_pet_window,
        "show_pet_bubble",
        bubbled.append,
    )
    controller.chat_window.input_edit.setPlainText("普通文本")

    controller.chat_window.send_current_message()

    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())
    assert "未命名：普通文本回复" in (
        controller.chat_window.history_view.toPlainText()
    )
    assert played == []
    assert bubbled == ["普通文本回复"]


def test_controller_strips_loose_key_value_metadata_from_chat_and_feedback(
    qapp,
    tmp_path,
    monkeypatch,
):
    natural_reply = "诶，这么快就要走啦？那好吧，别忘了下次来找我哦～"
    response_text = (
        f"reply {natural_reply}\n"
        "emotion gentle\n"
        "animation blink\n"
        "bubble true"
    )
    controller, _ = build_controller(
        qapp,
        tmp_path,
        RecordingClient(
            LLMResponse(response_text, "deepseek", "test-model")
        ),
    )
    played = []
    bubbled = []
    monkeypatch.setattr(
        controller.desktop_pet_window,
        "play_pet_animation",
        lambda name: played.append(name) or True,
    )
    monkeypatch.setattr(
        controller.desktop_pet_window,
        "show_pet_bubble",
        bubbled.append,
    )
    controller.chat_window.input_edit.setPlainText("不走了")

    controller.chat_window.send_current_message()

    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())
    history = controller.chat_window.history_view.toPlainText()
    assert f"未命名：{natural_reply}" in history
    assert "emotion gentle" not in history
    assert "animation blink" not in history
    assert "bubble true" not in history
    assert controller.conversation_history[-1] == LLMMessage(
        role="assistant",
        content=natural_reply,
    )
    assert played == ["blink"]
    assert bubbled == [natural_reply]


def test_controller_strips_loose_key_value_metadata_across_multiple_replies(
    qapp,
    tmp_path,
    monkeypatch,
):
    client = RecordingClient(
        LLMResponse(
            "reply 第一条自然回复\nemotion gentle\nanimation blink\nbubble true",
            "deepseek",
            "test-model",
        )
    )
    controller, _ = build_controller(qapp, tmp_path, client)
    bubbled = []
    monkeypatch.setattr(
        controller.desktop_pet_window,
        "show_pet_bubble",
        bubbled.append,
    )

    controller.chat_window.input_edit.setPlainText("第一问")
    controller.chat_window.send_current_message()
    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())

    client.response = LLMResponse(
        "Reply: 第二条自然回复\nEmotion: happy\nAnimation: wave\nBubble: yes",
        "deepseek",
        "test-model",
    )
    controller.chat_window.input_edit.setPlainText("第二问")
    controller.chat_window.send_current_message()
    wait_until(
        qapp,
        lambda: controller.chat_window.send_button.isEnabled()
        and len(client.calls) == 2,
    )

    history = controller.chat_window.history_view.toPlainText()
    assert "未命名：第一条自然回复" in history
    assert "未命名：第二条自然回复" in history
    assert "emotion" not in history.lower()
    assert "animation" not in history.lower()
    assert "bubble" not in history.lower()
    assert bubbled == ["第一条自然回复", "第二条自然回复"]


def test_controller_shows_pet_bubble_when_structured_field_is_missing(
    qapp,
    tmp_path,
    monkeypatch,
):
    response_text = json.dumps(
        {
            "reply": "模型漏掉了 bubble 字段。",
            "emotion": "gentle",
            "animation": "blink",
        },
        ensure_ascii=False,
    )
    controller, _ = build_controller(
        qapp,
        tmp_path,
        RecordingClient(
            LLMResponse(response_text, "deepseek", "test-model")
        ),
    )
    bubbled = []
    monkeypatch.setattr(
        controller.desktop_pet_window,
        "show_pet_bubble",
        bubbled.append,
    )
    controller.chat_window.input_edit.setPlainText("继续")

    controller.chat_window.send_current_message()

    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())
    assert bubbled == ["模型漏掉了 bubble 字段。"]
    assert "未命名：模型漏掉了 bubble 字段。" in (
        controller.chat_window.history_view.toPlainText()
    )


def test_controller_ignores_unknown_animation_from_structured_reply(
    qapp,
    tmp_path,
    monkeypatch,
):
    response_text = json.dumps(
        {
            "reply": "不会执行未知动作。",
            "emotion": "happy",
            "animation": "run_command",
            "bubble": False,
        },
        ensure_ascii=False,
    )
    controller, _ = build_controller(
        qapp,
        tmp_path,
        RecordingClient(
            LLMResponse(response_text, "fake", "test-model")
        ),
    )
    played = []
    monkeypatch.setattr(
        controller.desktop_pet_window,
        "play_pet_animation",
        lambda name: played.append(name) or True,
    )
    controller.chat_window.input_edit.setPlainText("测试未知动作")

    controller.chat_window.send_current_message()

    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())
    assert controller.conversation_history[-1] == LLMMessage(
        role="assistant",
        content="不会执行未知动作。",
    )
    assert played == []


def test_controller_loads_persisted_history_into_runtime_and_chat_ui(
    qapp,
    tmp_path,
):
    history_manager = ChatHistoryManager(tmp_path / "chat_history.json")
    history_manager.append_user_message("重启前的问题")
    history_manager.append_assistant_message("重启前的回答")

    controller, _ = build_controller(
        qapp,
        tmp_path,
        RecordingClient(),
        chat_history_manager=history_manager,
    )

    assert controller.conversation_history == [
        LLMMessage(role="user", content="重启前的问题"),
        LLMMessage(role="assistant", content="重启前的回答"),
    ]
    assert controller.chat_window.history_view.toPlainText().splitlines() == [
        "你：重启前的问题",
        "未命名：重启前的回答",
    ]


def test_controller_persists_user_message_before_llm_finishes(qapp, tmp_path):
    client = BlockingClient()
    history_manager = ChatHistoryManager(tmp_path / "chat_history.json")
    controller, _ = build_controller(
        qapp,
        tmp_path,
        client,
        chat_history_manager=history_manager,
    )
    controller.chat_window.input_edit.setPlainText("立即保存我")

    controller.chat_window.send_current_message()
    wait_until(qapp, client.started.is_set)

    assert [
        (message.role, message.content)
        for message in history_manager.load()
    ] == [("user", "立即保存我")]

    client.release.set()
    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())


def test_controller_persists_only_parsed_assistant_natural_text(
    qapp,
    tmp_path,
):
    raw_response = json.dumps(
        {
            "reply": "只保存自然回复",
            "emotion": "gentle",
            "animation": "blink",
            "bubble": True,
        },
        ensure_ascii=False,
    )
    history_manager = ChatHistoryManager(tmp_path / "chat_history.json")
    controller, _ = build_controller(
        qapp,
        tmp_path,
        RecordingClient(LLMResponse(raw_response, "fake", "test-model")),
        chat_history_manager=history_manager,
    )
    controller.chat_window.input_edit.setPlainText("测试保存")

    controller.chat_window.send_current_message()
    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())

    persisted = history_manager.load()
    assert [(message.role, message.content) for message in persisted] == [
        ("user", "测试保存"),
        ("assistant", "只保存自然回复"),
    ]
    assert raw_response not in history_manager.path.read_text(encoding="utf-8")


def test_controller_does_not_persist_friendly_llm_error_message(qapp, tmp_path):
    history_manager = ChatHistoryManager(tmp_path / "chat_history.json")
    controller, _ = build_controller(
        qapp,
        tmp_path,
        RecordingClient(
            LLMResponse(
                text="",
                provider="deepseek",
                model="test-model",
                error="deepseek_timeout",
            )
        ),
        chat_history_manager=history_manager,
    )
    controller.chat_window.input_edit.setPlainText("会失败的问题")

    controller.chat_window.send_current_message()
    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())

    assert [(message.role, message.content) for message in history_manager.load()] == [
        ("user", "会失败的问题")
    ]
    stored_text = history_manager.path.read_text(encoding="utf-8")
    assert "连接不上 DeepSeek" not in stored_text
    assert "deepseek_timeout" not in stored_text


def test_controller_prompt_contains_only_newest_twenty_persisted_messages(
    qapp,
    tmp_path,
):
    history_manager = ChatHistoryManager(tmp_path / "chat_history.json")
    for index in range(25):
        if index % 2 == 0:
            history_manager.append_user_message(f"历史 {index}")
        else:
            history_manager.append_assistant_message(f"历史 {index}")
    client = RecordingClient()
    controller, _ = build_controller(
        qapp,
        tmp_path,
        client,
        chat_history_manager=history_manager,
    )
    controller.chat_window.input_edit.setPlainText("当前问题")

    controller.chat_window.send_current_message()
    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())

    sent_history = client.calls[0][1:-1]
    assert len(sent_history) == 20
    assert sent_history[0].content == "历史 5"
    assert sent_history[-1].content == "历史 24"
    assert client.calls[0][-1] == LLMMessage(role="user", content="当前问题")


def test_controller_clear_request_clears_ui_runtime_and_local_history(
    qapp,
    tmp_path,
):
    history_manager = ChatHistoryManager(tmp_path / "chat_history.json")
    history_manager.append_user_message("需要清空")
    history_manager.append_assistant_message("一起清空")
    controller, _ = build_controller(
        qapp,
        tmp_path,
        RecordingClient(),
        chat_history_manager=history_manager,
    )

    controller.chat_window.clear_history_requested.emit()
    qapp.processEvents()

    assert controller.conversation_history == []
    assert history_manager.load() == []
    assert controller.chat_window.history_view.message_count == 0
    assert controller.chat_window.history_view.toPlainText() == ""


def test_controller_start_registers_hotkey_and_keeps_quick_chat_hidden(
    qapp,
    tmp_path,
):
    hotkey_manager, backend, event_host = build_fake_hotkey_manager(qapp)
    controller, _ = build_controller(
        qapp,
        tmp_path,
        RecordingClient(),
        global_hotkey_manager=hotkey_manager,
    )

    controller.start()

    assert len(backend.register_calls) == 2
    assert len(event_host.installed_filters) == 1
    assert not controller.quick_chat_window.isVisible()
    controller.desktop_pet_window.hide()
    hotkey_manager.unregister()


def test_hotkey_activation_toggles_same_quick_chat_window(qapp, tmp_path):
    hotkey_manager, _, _ = build_fake_hotkey_manager(qapp)
    controller, _ = build_controller(
        qapp,
        tmp_path,
        RecordingClient(),
        global_hotkey_manager=hotkey_manager,
    )
    original_window = controller.quick_chat_window
    controller.start()

    hotkey_manager.native_event_filter.dispatch_message(
        WM_HOTKEY,
        DEFAULT_HOTKEY_ID,
    )
    qapp.processEvents()
    assert controller.quick_chat_window is original_window
    assert controller.quick_chat_window.isVisible()

    hotkey_manager.native_event_filter.dispatch_message(
        WM_HOTKEY,
        DEFAULT_HOTKEY_ID,
    )
    qapp.processEvents()
    assert not controller.quick_chat_window.isVisible()
    controller.desktop_pet_window.hide()
    hotkey_manager.unregister()


def test_quick_chat_submission_reuses_history_llm_and_full_chat_flow(
    qapp,
    tmp_path,
    monkeypatch,
):
    history_manager = ChatHistoryManager(tmp_path / "chat_history.json")
    client = RecordingClient(
        LLMResponse("快捷回复", "fake", "test-model")
    )
    controller, _ = build_controller(
        qapp,
        tmp_path,
        client,
        chat_history_manager=history_manager,
    )
    bubbled = []
    monkeypatch.setattr(
        controller.desktop_pet_window,
        "show_pet_bubble",
        bubbled.append,
    )
    controller.quick_chat_window.show_and_focus()
    controller.quick_chat_window.input_edit.setText("快捷问题")

    QTest.keyClick(
        controller.quick_chat_window.input_edit,
        Qt.Key.Key_Return,
    )
    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())

    assert len(client.calls) == 1
    assert controller.quick_chat_window.isVisible()
    assert controller.chat_window.history_view.toPlainText().splitlines() == [
        "你：快捷问题",
        "未命名：快捷回复",
    ]
    assert [
        (message.role, message.content)
        for message in history_manager.load()
    ] == [
        ("user", "快捷问题"),
        ("assistant", "快捷回复"),
    ]
    assert bubbled == ["快捷回复"]


def test_busy_request_allows_quick_chat_draft_but_blocks_second_send(
    qapp,
    tmp_path,
):
    client = BlockingClient()
    hotkey_manager, _, _ = build_fake_hotkey_manager(qapp)
    controller, _ = build_controller(
        qapp,
        tmp_path,
        client,
        global_hotkey_manager=hotkey_manager,
    )
    controller.start()
    controller.chat_window.input_edit.setPlainText("第一条")
    controller.chat_window.send_current_message()
    wait_until(qapp, client.started.is_set)

    hotkey_manager.native_event_filter.dispatch_message(
        WM_HOTKEY,
        DEFAULT_HOTKEY_ID,
    )
    qapp.processEvents()
    controller.quick_chat_window.input_edit.setText("等待中的快捷草稿")
    QTest.keyClick(
        controller.quick_chat_window.input_edit,
        Qt.Key.Key_Return,
    )

    assert controller.quick_chat_window.isVisible()
    assert controller.quick_chat_window.input_edit.isEnabled()
    assert not controller.quick_chat_window.send_button.isEnabled()
    assert not controller.quick_chat_window.status_label.isHidden()
    assert controller.quick_chat_window.input_edit.text() == "等待中的快捷草稿"
    assert len(client.calls) == 1

    client.release.set()
    wait_until(
        qapp,
        lambda: controller.chat_window.send_button.isEnabled()
        and controller.quick_chat_window.send_button.isEnabled(),
    )
    assert controller.quick_chat_window.input_edit.text() == "等待中的快捷草稿"
    assert controller.quick_chat_window.status_label.isHidden()
    controller.desktop_pet_window.hide()
    hotkey_manager.unregister()


def test_quick_chat_submission_stays_visible_through_busy_and_keeps_draft(
    qapp,
    tmp_path,
):
    client = BlockingClient()
    controller, _ = build_controller(qapp, tmp_path, client)
    window = controller.quick_chat_window
    window.show_and_focus()
    window.input_edit.setText("第一条快捷问题")

    QTest.keyClick(window.input_edit, Qt.Key.Key_Return)
    wait_until(qapp, client.started.is_set)

    assert window.isVisible()
    assert window.input_edit.text() == ""
    assert window.input_edit.isEnabled()
    assert not window.send_button.isEnabled()
    assert not window.status_label.isHidden()

    window.input_edit.setText("回复期间写的下一句")
    QTest.keyClick(window.input_edit, Qt.Key.Key_Return)
    assert len(client.calls) == 1

    client.release.set()
    wait_until(qapp, lambda: window.send_button.isEnabled())

    assert window.isVisible()
    assert window.status_label.isHidden()
    assert window.input_edit.text() == "回复期间写的下一句"
    assert window.input_edit.hasFocus()
    window.close()


def test_quick_chat_deepseek_error_does_not_persist_assistant_error(
    qapp,
    tmp_path,
):
    history_manager = ChatHistoryManager(tmp_path / "chat_history.json")
    client = RecordingClient(
        LLMResponse(
            text="",
            provider="deepseek",
            model="test-model",
            error="deepseek_timeout",
        )
    )
    controller, _ = build_controller(
        qapp,
        tmp_path,
        client,
        chat_history_manager=history_manager,
    )
    controller.quick_chat_window.input_edit.setText("快捷失败问题")

    controller.quick_chat_window.submit_current_message()
    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())

    assert [
        (message.role, message.content)
        for message in history_manager.load()
    ] == [("user", "快捷失败问题")]
    assert "连接不上 DeepSeek" in controller.chat_window.history_view.toPlainText()


def test_profile_update_refreshes_quick_chat_name(qapp, tmp_path):
    controller, manager = build_controller(qapp, tmp_path, RecordingClient())
    saved = manager.save_profile({"pet_name": "小雨"})

    controller.main_window._on_profile_saved(saved)

    assert controller.quick_chat_window.title_label.text() == "小雨 Quick Chat"
    assert controller.quick_chat_window.input_edit.placeholderText() == "问小雨点什么…"


def test_hotkey_registration_failure_does_not_break_controller_start(
    qapp,
    tmp_path,
):
    hotkey_manager, backend, event_host = build_fake_hotkey_manager(
        qapp,
        register_result=False,
    )
    controller, _ = build_controller(
        qapp,
        tmp_path,
        RecordingClient(),
        global_hotkey_manager=hotkey_manager,
    )

    controller.start()

    assert len(backend.register_calls) == 1
    assert event_host.installed_filters == []
    assert controller.desktop_pet_window.isVisible()
    assert not controller.quick_chat_window.isVisible()
    controller.desktop_pet_window.hide()


def test_application_shutdown_unregisters_hotkey(qapp, tmp_path):
    hotkey_manager, backend, event_host = build_fake_hotkey_manager(qapp)
    controller, _ = build_controller(
        qapp,
        tmp_path,
        RecordingClient(),
        global_hotkey_manager=hotkey_manager,
    )
    controller.start()

    qapp.aboutToQuit.emit()
    qapp.processEvents()

    assert backend.unregister_calls == [DEFAULT_HOTKEY_ID, AGENT_HOTKEY_ID]
    assert event_host.removed_filters == [hotkey_manager.native_event_filter]
    controller.desktop_pet_window.hide()
