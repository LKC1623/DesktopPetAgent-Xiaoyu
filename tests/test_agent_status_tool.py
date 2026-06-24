from __future__ import annotations

from datetime import datetime, timezone

from ai.agent_planner_config import AgentPlannerConfig
from ai.llm_config import LLMConfig
from app.agent.localization import format_tool_result
from app.agent.models import ToolCall
from app.agent.notes.models import AgentNote, AgentNoteSummary
from app.agent.notes.store import AgentNoteStore
from app.agent.registry import ToolRegistry
from app.agent.reminders.models import AgentReminder, AgentReminderSummary, ReminderStatus
from app.agent.reminders.store import AgentReminderStore
from app.agent.reminders.tools import CreateReminderTool, ListRemindersTool
from app.agent.state import ToolRisk
from app.agent.tools.calculator import CalculatorTool
from app.agent.tools.clock import CurrentTimeTool
from app.agent.tools.status import AgentStatusTool
from app.agent.ui_controller import build_default_agent_ui_controller


class FakeNoteStore(AgentNoteStore):
    def __init__(self, summaries: list[AgentNoteSummary]) -> None:
        self.summaries = summaries
        self.read_calls = 0
        self.create_calls = 0

    def create(self, *, content: str, title: str | None = None) -> AgentNote:
        self.create_calls += 1
        raise AssertionError("status must not create notes")

    def list_summaries(self) -> list[AgentNoteSummary]:
        return list(self.summaries)

    def read(self, note_id: str) -> AgentNote:
        self.read_calls += 1
        raise AssertionError("status must not read full notes")


class FakeReminderStore(AgentReminderStore):
    def __init__(self, summaries: list[AgentReminderSummary]) -> None:
        self.summaries = summaries
        self.create_calls = 0
        self.read_calls = 0
        self.cancel_calls = 0

    def create(self, *, message: str, due_at_utc: datetime) -> AgentReminder:
        self.create_calls += 1
        raise AssertionError("status must not create reminders")

    def list_summaries(self) -> list[AgentReminderSummary]:
        return list(self.summaries)

    def list_scheduled(self) -> list[AgentReminder]:
        raise AssertionError("status should use summary-only reminder data")

    def read(self, reminder_id: str) -> AgentReminder:
        self.read_calls += 1
        raise AssertionError("status must not read full reminders")

    def cancel(self, reminder_id: str) -> AgentReminder:
        self.cancel_calls += 1
        raise AssertionError("status must not cancel reminders")

    def mark_fired(self, reminder_id: str) -> AgentReminder:
        raise AssertionError("status must not update reminders")


def _note(title: str, summary: str, minute: int) -> AgentNoteSummary:
    return AgentNoteSummary(
        note_id=f"11111111-1111-4111-8111-1111111111{minute:02d}",
        title=title,
        created_at=datetime(2026, 6, 24, 14, minute, 0),
        safe_summary=summary,
    )


def _reminder(message: str, hour: int, status: ReminderStatus) -> AgentReminderSummary:
    return AgentReminderSummary(
        reminder_id=f"22222222-2222-4222-8222-2222222222{hour:02d}",
        message=message,
        due_at_utc=datetime(2026, 6, 24, hour, 30, 0, tzinfo=timezone.utc),
        status=status,
        safe_summary=message,
    )


def _registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(CalculatorTool())
    registry.register(CurrentTimeTool())
    return registry


def _tool(
    *,
    note_store: FakeNoteStore | None = None,
    reminder_store: FakeReminderStore | None = None,
    config: AgentPlannerConfig | None = None,
    api_key_configured: bool = False,
) -> AgentStatusTool:
    registry = _registry()
    tool = AgentStatusTool(
        registry=registry,
        note_store=note_store
        or FakeNoteStore(
            [
                _note("数学复习", "数学复习摘要", 20),
                _note("英语单词", "英语单词摘要", 10),
            ]
        ),
        reminder_store=reminder_store
        or FakeReminderStore(
            [
                _reminder("站起来活动一下", 16, ReminderStatus.SCHEDULED),
                _reminder("复习数学第二章", 18, ReminderStatus.SCHEDULED),
            ]
        ),
        planner_config=config or AgentPlannerConfig(),
        api_key_configured=api_key_configured,
    )
    registry.register(tool)
    return tool


def test_agent_status_tool_is_read_only_and_summary_only():
    note_store = FakeNoteStore(
        [
            _note("数学复习", "数学复习摘要", 40),
            _note("英语单词", "英语单词摘要", 30),
            _note("物理错题", "物理错题摘要", 20),
            _note("私密完整内容标题", "只允许摘要", 10),
        ]
    )
    reminder_store = FakeReminderStore(
        [
            _reminder("站起来活动一下", 16, ReminderStatus.SCHEDULED),
            _reminder("复习数学第二章", 18, ReminderStatus.SCHEDULED),
            _reminder("已经完成的提醒", 19, ReminderStatus.FIRED),
            _reminder("已取消提醒", 20, ReminderStatus.CANCELLED),
        ]
    )
    tool = _tool(
        note_store=note_store,
        reminder_store=reminder_store,
        config=AgentPlannerConfig(
            natural_language_enabled=True,
            provider="deepseek",
            model="planner-model",
            note_create_enabled=True,
        ),
        api_key_configured=True,
    )

    result = tool.execute(
        ToolCall("status-1", "agent_status", {}, ToolRisk.READ_ONLY, False)
    )

    assert tool.risk is ToolRisk.READ_ONLY
    assert result.success is True
    assert result.data["operation"] == "agent_status"
    assert result.data["note_count"] == 4
    assert result.data["pending_reminder_count"] == 2
    assert len(result.data["recent_notes"]) == 3
    assert len(result.data["pending_reminders"]) == 2
    assert result.data["planner"]["natural_language_enabled"] is True
    assert result.data["planner"]["provider"] == "deepseek"
    assert result.data["planner"]["model"] == "planner-model"
    assert result.data["planner"]["api_key_configured"] is True
    assert "safe_summary" not in result.data["recent_notes"][0]
    assert note_store.create_calls == 0
    assert note_store.read_calls == 0
    assert reminder_store.create_calls == 0
    assert reminder_store.read_calls == 0
    assert reminder_store.cancel_calls == 0
    payload = repr(result.data)
    assert "content" not in payload
    assert "私密完整内容正文" not in payload
    assert ".env" not in payload
    assert "agent-notes" not in payload
    assert "agent-reminders" not in payload


def test_agent_status_localized_output_is_safe_and_useful():
    result = _tool(api_key_configured=False).execute(
        ToolCall("status-1", "agent_status", {}, ToolRisk.READ_ONLY, False)
    )

    text = format_tool_result(result)

    assert "小雨 Agent 状态" in text
    assert "当前能力：" in text
    assert "本地数据：" in text
    assert "最近笔记：" in text
    assert "待处理提醒：" in text
    assert "自然语言 Planner：" in text
    assert "安全状态：" in text
    assert "API Key：未配置" in text
    assert "/status：完全离线" in text
    assert "不会发送到 DeepSeek" in text
    assert "确认一次" in text
    assert ".env" not in text
    assert "agent-notes" not in text
    assert "agent-reminders" not in text


def test_agent_status_result_handles_store_errors_safely():
    class BrokenNoteStore(FakeNoteStore):
        def list_summaries(self) -> list[AgentNoteSummary]:
            raise RuntimeError("PATH C:/private SHOULD_NOT_LEAK")

    result = _tool(note_store=BrokenNoteStore([])).execute(
        ToolCall("status-1", "agent_status", {}, ToolRisk.READ_ONLY, False)
    )

    assert result.success is False
    assert result.error_code == "agent_status_unavailable"
    assert "C:/private" not in result.safe_summary


def test_default_agent_ui_status_uses_injected_snapshot_without_leaking_key(qapp):
    note_store = FakeNoteStore([_note("数学复习", "PRIVATE_FULL_NOTE_BODY", 20)])
    reminder_store = FakeReminderStore(
        [_reminder("站起来活动一下", 16, ReminderStatus.SCHEDULED)]
    )
    ui_controller = build_default_agent_ui_controller(
        agent_planner_config=AgentPlannerConfig(
            natural_language_enabled=True,
            provider="deepseek",
            model="planner-model",
        ),
        llm_config=LLMConfig(
            provider="deepseek",
            raw_provider="deepseek",
            deepseek_api_key="placeholder-value-not-shown",
            deepseek_model="llm-model",
        ),
        note_store=note_store,
        reminder_store=reminder_store,
    )

    result = ui_controller.submit_command("/status")
    text = ui_controller.window.result_view.toPlainText()

    assert result.success is True
    assert "小雨 Agent 状态" in text
    assert "Natural language：Enabled" in text
    assert "Provider：DeepSeek" in text
    assert "Model：planner-model" in text
    assert "API Key：已配置" in text
    assert "数学复习" in text
    assert "站起来活动一下" in text
    assert "placeholder-value-not-shown" not in text
    assert "PRIVATE_FULL_NOTE_BODY" not in text
