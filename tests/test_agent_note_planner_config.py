from __future__ import annotations

from ai.agent_planner_config import AgentPlannerConfig, load_agent_planner_config


def test_note_planner_gates_default_to_disabled():
    config = load_agent_planner_config(env_path=None, environ={})

    assert config.note_read_tools_enabled is False
    assert config.note_create_enabled is False


def test_note_planner_gates_load_from_temporary_env_file(tmp_path):
    env_path = tmp_path / ".env"
    env_path.write_text(
        "\n".join(
            [
                "AGENT_PLANNER_NOTE_READ_TOOLS_ENABLED=true",
                "AGENT_PLANNER_NOTE_CREATE_ENABLED=true",
            ]
        ),
        encoding="utf-8",
    )

    config = load_agent_planner_config(env_path=env_path, environ={})

    assert config.note_read_tools_enabled is True
    assert config.note_create_enabled is True


def test_system_environment_overrides_note_planner_gates(tmp_path):
    env_path = tmp_path / ".env"
    env_path.write_text(
        "\n".join(
            [
                "AGENT_PLANNER_NOTE_READ_TOOLS_ENABLED=true",
                "AGENT_PLANNER_NOTE_CREATE_ENABLED=true",
            ]
        ),
        encoding="utf-8",
    )

    config = load_agent_planner_config(
        env_path=env_path,
        environ={
            "AGENT_PLANNER_NOTE_READ_TOOLS_ENABLED": "false",
            "AGENT_PLANNER_NOTE_CREATE_ENABLED": "false",
        },
    )

    assert config.note_read_tools_enabled is False
    assert config.note_create_enabled is False


def test_invalid_note_planner_gate_values_fall_back_to_false():
    config = load_agent_planner_config(
        env_path=None,
        environ={
            "AGENT_PLANNER_NOTE_READ_TOOLS_ENABLED": "definitely",
            "AGENT_PLANNER_NOTE_CREATE_ENABLED": "maybe",
        },
    )

    assert config.note_read_tools_enabled is False
    assert config.note_create_enabled is False


def test_note_planner_config_repr_does_not_include_api_key():
    config = load_agent_planner_config(
        env_path=None,
        environ={
            "AGENT_PLANNER_NOTE_READ_TOOLS_ENABLED": "true",
            "DEEPSEEK_API_KEY": "SECRET_NOTE_KEY",
        },
    )

    assert "SECRET_NOTE_KEY" not in repr(config)


def test_note_planner_config_can_be_constructed_explicitly():
    config = AgentPlannerConfig(
        natural_language_enabled=True,
        provider="deepseek",
        note_read_tools_enabled=True,
        note_create_enabled=True,
    )

    assert config.note_read_tools_enabled is True
    assert config.note_create_enabled is True
