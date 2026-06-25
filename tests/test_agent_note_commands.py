from __future__ import annotations

from ai.agent_planner_config import AgentPlannerConfig
from app.agent.command_planner import CommandAgentPlanner
from app.agent.localization import format_tool_result
from app.agent.models import AgentRequest, ToolResult
from app.agent.notes.store import JsonAgentNoteStore
from app.agent.planner_router import AgentPlannerRouter
from app.agent.state import ToolRisk
from app.agent.ui_controller import build_default_agent_ui_controller


def plan_for(command: str):
    return CommandAgentPlanner().plan(AgentRequest(prompt=command))


def test_note_add_command_creates_confirmed_local_side_effect_call():
    plan = plan_for("/note add 明天下午复习数学第二章")

    assert plan.error_code == ""
    call = plan.tool_calls[0]
    assert call.tool_name == "create_note"
    assert call.arguments == {"content": "明天下午复习数学第二章"}
    assert call.risk is ToolRisk.LOCAL_SIDE_EFFECT
    assert call.user_confirmation_required is True


def test_note_add_empty_content_returns_note_error():
    plan = plan_for("/note add   ")

    assert plan.tool_calls == ()
    assert plan.error_code == "agent_note_content_empty"


def test_note_add_rejects_chained_slash_command_without_confirmation():
    plan = plan_for("/note add 明天复习 /notes")

    assert plan.tool_calls == ()
    assert plan.error_code == "agent_command_chained_not_supported"


def test_notes_command_lists_notes():
    plan = plan_for("/notes")

    assert plan.error_code == ""
    assert plan.tool_calls[0].tool_name == "list_notes"
    assert plan.tool_calls[0].arguments == {}
    assert plan.tool_calls[0].risk is ToolRisk.READ_ONLY


def test_note_show_command_reads_note_by_id():
    plan = plan_for("/note show 11111111-1111-4111-8111-111111111111")

    assert plan.error_code == ""
    assert plan.tool_calls[0].tool_name == "read_note"
    assert plan.tool_calls[0].arguments == {
        "note_id": "11111111-1111-4111-8111-111111111111"
    }


def test_note_slash_commands_are_not_sent_to_natural_language_planner():
    factory_calls = []
    router = AgentPlannerRouter(
        command_planner=CommandAgentPlanner(),
        natural_language_planner_factory=lambda: factory_calls.append("called"),
        config=AgentPlannerConfig(
            natural_language_enabled=True,
            provider="deepseek",
        ),
    )

    plan = router.plan(AgentRequest(prompt="/note add 只走离线命令"))

    assert plan.tool_calls[0].tool_name == "create_note"
    assert factory_calls == []


def test_note_results_are_localized_without_storage_paths():
    note_id = "11111111-1111-4111-8111-111111111111"
    list_result = ToolResult(
        call_id="command-1",
        success=True,
        safe_summary="listed",
        data={
            "notes": [
                {
                    "note_id": note_id,
                    "title": "数学复习",
                    "created_at": "2026-06-24T16:20:00",
                    "safe_summary": "数学复习",
                }
            ]
        },
    )
    read_result = ToolResult(
        call_id="command-1",
        success=True,
        safe_summary="数学复习",
        data={
            "operation": "read_note",
            "note": {
                "note_id": note_id,
                "title": "数学复习",
                "content": "明天下午复习数学第二章",
                "created_at": "2026-06-24T16:20:00",
                "updated_at": "2026-06-24T16:20:00",
            },
        },
    )

    create_result = ToolResult(
        "command-1",
        True,
        "ok",
        data={"operation": "create_note", "note": {}},
    )

    assert format_tool_result(create_result) == "笔记已保存。"
    assert format_tool_result(list_result).splitlines() == [
        "当前共有 1 条笔记：",
        f"- {note_id}｜数学复习｜2026年6月24日 16:20",
    ]
    assert format_tool_result(read_result).splitlines() == [
        "笔记：数学复习",
        "创建时间：2026年6月24日 16:20",
        "内容：",
        "明天下午复习数学第二章",
    ]


def test_default_agent_ui_controller_uses_injected_note_store(qapp, tmp_path):
    store = JsonAgentNoteStore(tmp_path / "agent-notes")
    ui = build_default_agent_ui_controller(note_store=store)

    ui.submit_command("/note add 测试注入存储")
    ui.confirm("command-1")

    assert store.list_summaries()[0].title == "测试注入存储"
