from __future__ import annotations

from ai.agent_planner_config import AgentPlannerConfig, load_agent_planner_config


def test_config_defaults_to_command_only_without_dotenv():
    config = load_agent_planner_config(env_path=None, environ={})

    assert config.natural_language_enabled is False
    assert config.provider == "command"
    assert config.model == ""
    assert config.max_tool_calls == 1
    assert config.timeout_seconds == 20.0
    assert config.task_read_tools_enabled is False
    assert config.task_create_enabled is False


def test_config_loads_from_temporary_env_file(tmp_path):
    env_path = tmp_path / ".env"
    env_path.write_text(
        "\n".join(
            [
                "AGENT_NATURAL_LANGUAGE_ENABLED=true",
                "AGENT_PLANNER_PROVIDER=deepseek",
                "AGENT_PLANNER_MODEL=planner-model",
                "AGENT_PLANNER_TIMEOUT_SECONDS=7",
                "AGENT_PLANNER_MAX_TOOL_CALLS=1",
                "AGENT_PLANNER_TASK_READ_TOOLS_ENABLED=true",
                "AGENT_PLANNER_TASK_CREATE_ENABLED=true",
            ]
        ),
        encoding="utf-8",
    )

    config = load_agent_planner_config(env_path=env_path, environ={})

    assert config.natural_language_enabled is True
    assert config.provider == "deepseek"
    assert config.model == "planner-model"
    assert config.timeout_seconds == 7.0
    assert config.max_tool_calls == 1
    assert config.task_read_tools_enabled is True
    assert config.task_create_enabled is True


def test_system_environment_overrides_temporary_env_file(tmp_path):
    env_path = tmp_path / ".env"
    env_path.write_text("AGENT_PLANNER_MODEL=file-model", encoding="utf-8")

    config = load_agent_planner_config(
        env_path=env_path,
        environ={"AGENT_PLANNER_MODEL": "system-model"},
    )

    assert config.model == "system-model"


def test_invalid_timeout_and_max_calls_fall_back_safely():
    config = load_agent_planner_config(
        env_path=None,
        environ={
            "AGENT_PLANNER_TIMEOUT_SECONDS": "-1",
            "AGENT_PLANNER_MAX_TOOL_CALLS": "99",
        },
    )

    assert config.timeout_seconds == 20.0
    assert config.max_tool_calls == 1


def test_config_repr_does_not_include_api_key():
    config = load_agent_planner_config(
        env_path=None,
        environ={"DEEPSEEK_API_KEY": "SECRET_AGENT_KEY"},
    )

    assert "SECRET_AGENT_KEY" not in repr(config)


def test_config_can_be_constructed_with_explicit_model():
    config = AgentPlannerConfig(
        natural_language_enabled=True,
        provider="deepseek",
        model="explicit-model",
        timeout_seconds=5.0,
        max_tool_calls=1,
    )

    assert config.model == "explicit-model"
