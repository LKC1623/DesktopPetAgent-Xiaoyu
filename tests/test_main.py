from PySide6.QtCore import QTimer

import main
from ai.agent_planner_config import AgentPlannerConfig
from ai.llm_config import LLMConfig
from ai.memory_manager import MemoryManager
from app.ui_preferences import UiPreferencesManager


def test_main_starts_controller_and_exits_cleanly(qapp, monkeypatch, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    ui_manager = UiPreferencesManager(tmp_path / "ui_preferences.json")
    controllers = []
    visibility = []
    real_controller = main.AppController

    def create_controller(application, memory_manager, **kwargs):
        controller = real_controller(
            application,
            memory_manager,
            image_path=tmp_path / "missing.png",
            ui_preferences_manager=ui_manager,
            **kwargs,
        )
        controllers.append(controller)
        return controller

    def observe_visibility_and_quit():
        controller = controllers[0]
        visibility.append(
            (
                controller.desktop_pet_window.isVisible(),
                controller.main_window.isVisible(),
            )
        )
        qapp.quit()

    monkeypatch.setattr(main, "MemoryManager", lambda: manager)
    monkeypatch.setattr(main, "PROJECT_ENV_PATH", tmp_path / "missing.env")
    monkeypatch.setattr(main, "AppController", create_controller)
    QTimer.singleShot(0, observe_visibility_and_quit)

    exit_code = main.main()

    assert exit_code == 0
    assert len(controllers) == 1
    assert visibility == [(True, False)]


def test_main_loads_agent_planner_config_from_project_env(qapp, monkeypatch, tmp_path):
    env_path = tmp_path / ".env"
    env_path.write_text(
        "\n".join(
            [
                "AGENT_NATURAL_LANGUAGE_ENABLED=true",
                "AGENT_PLANNER_PROVIDER=deepseek",
                "AGENT_PLANNER_MODEL=agent-file-model",
                "DEEPSEEK_API_KEY=TEST_KEY_FOR_MAIN",
                "DEEPSEEK_MODEL=deepseek-file-model",
            ]
        ),
        encoding="utf-8",
    )
    captured = {}

    class FakeController:
        def __init__(self, application, memory_manager, **kwargs):
            captured.update(kwargs)

        def start(self):
            QTimer.singleShot(0, qapp.quit)

    monkeypatch.setattr(main, "PROJECT_ENV_PATH", env_path)
    monkeypatch.setattr(main, "MemoryManager", lambda: MemoryManager(tmp_path / "profile.json"))
    monkeypatch.setattr(main, "AppController", FakeController)

    exit_code = main.main()

    assert exit_code == 0
    assert isinstance(captured["agent_planner_config"], AgentPlannerConfig)
    assert captured["agent_planner_config"].natural_language_enabled is True
    assert captured["agent_planner_config"].provider == "deepseek"
    assert captured["agent_planner_config"].model == "agent-file-model"
    assert isinstance(captured["llm_config"], LLMConfig)
    assert captured["llm_config"].deepseek_api_key == "TEST_KEY_FOR_MAIN"


def test_main_system_environment_overrides_project_env(qapp, monkeypatch, tmp_path):
    env_path = tmp_path / ".env"
    env_path.write_text(
        "AGENT_PLANNER_MODEL=file-model\nDEEPSEEK_MODEL=file-deepseek-model",
        encoding="utf-8",
    )
    captured = {}

    class FakeController:
        def __init__(self, application, memory_manager, **kwargs):
            captured.update(kwargs)

        def start(self):
            QTimer.singleShot(0, qapp.quit)

    monkeypatch.setattr(main, "PROJECT_ENV_PATH", env_path)
    monkeypatch.setenv("AGENT_PLANNER_MODEL", "system-agent-model")
    monkeypatch.setenv("DEEPSEEK_MODEL", "system-deepseek-model")
    monkeypatch.setattr(main, "MemoryManager", lambda: MemoryManager(tmp_path / "profile.json"))
    monkeypatch.setattr(main, "AppController", FakeController)

    assert main.main() == 0

    assert captured["agent_planner_config"].model == "system-agent-model"
    assert captured["llm_config"].deepseek_model == "system-deepseek-model"
