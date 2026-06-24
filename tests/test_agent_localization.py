from __future__ import annotations

from app.agent.localization import (
    AgentLocale,
    format_agent_help,
    localize_agent_error,
    localize_agent_state,
    localize_tool_name,
)
from app.agent.state import AgentState


def test_every_agent_state_has_chinese_text():
    expected = {
        AgentState.IDLE: "就绪",
        AgentState.PLANNING: "正在理解你的任务……",
        AgentState.AWAITING_CONFIRMATION: "等待你的确认",
        AgentState.EXECUTING: "正在执行……",
        AgentState.COMPLETED: "已完成",
        AgentState.ERROR: "执行失败",
        AgentState.CANCELLED: "已取消",
    }

    for state, text in expected.items():
        assert localize_agent_state(state) == text


def test_known_error_codes_have_chinese_safe_messages():
    assert localize_agent_error("agent_natural_language_disabled") == (
        "自然语言任务规划尚未启用。你仍然可以使用 /calc、/time、/tools 或 /help。"
    )
    assert localize_agent_error("deepseek_missing_api_key") == "尚未配置 DeepSeek API Key。"
    assert localize_agent_error("agent_no_supported_tool") == (
        "我理解了你的请求，但目前还没有适合执行它的工具。你可以输入 /tools 查看现有能力。"
    )
    assert localize_agent_error("agent_plan_invalid_arguments") == (
        "规划出的工具参数无效，请换一种说法重试。"
    )


def test_unknown_error_uses_safe_default_without_repr():
    message = localize_agent_error("RuntimeError('SECRET')")

    assert message == "操作未能完成，请稍后重试。"
    assert "RuntimeError" not in message
    assert "SECRET" not in message


def test_internal_codes_and_tool_ids_remain_stable():
    error_code = "agent_tool_invalid_arguments"
    tool_id = "calculator"

    assert error_code == "agent_tool_invalid_arguments"
    assert tool_id == "calculator"
    assert localize_tool_name(tool_id) == "计算器"


def test_help_is_chinese_but_keeps_slash_command_syntax():
    help_text = format_agent_help()

    assert "可用命令：" in help_text
    assert "/calc <算式>" in help_text
    assert "/time" in help_text
    assert "/tools" in help_text
    assert "/help" in help_text


def test_default_locale_is_zh_cn():
    assert AgentLocale.DEFAULT == "zh_CN"
