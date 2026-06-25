from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.agent.tasks.models import AgentTaskPriority, TaskStatus
from app.agent.tasks.store import (
    MAX_OPEN_TASK_COUNT,
    JsonAgentTaskStore,
    AgentTaskStoreError,
)


NOW = datetime(2026, 6, 25, 9, 30, tzinfo=timezone.utc)


def make_store(tmp_path, *, uuid_value: str = "33333333-3333-4333-8333-333333333333"):
    return JsonAgentTaskStore(
        tmp_path / "agent-tasks",
        clock=lambda: NOW,
        uuid_factory=lambda: uuid_value,
    )


def test_create_read_list_and_complete_task(tmp_path):
    store = make_store(tmp_path)

    created = store.create(
        title="复习概率论第二章",
        notes="只看错题",
        priority="high",
        due_hint="周五前",
    )
    summaries = store.list_summaries()
    read_back = store.read(created.task_id)
    completed = store.complete(created.task_id)

    assert created.task_id == "33333333-3333-4333-8333-333333333333"
    assert created.title == "复习概率论第二章"
    assert created.notes == "只看错题"
    assert created.priority is AgentTaskPriority.HIGH
    assert created.status is TaskStatus.OPEN
    assert created.created_at_utc == NOW
    assert summaries[0].title == "复习概率论第二章"
    assert summaries[0].priority is AgentTaskPriority.HIGH
    assert read_back.notes == "只看错题"
    assert completed.status is TaskStatus.COMPLETED
    assert completed.completed_at_utc == NOW
    assert store.list_summaries() == []
    assert store.list_summaries(include_completed=True)[0].status is TaskStatus.COMPLETED


def test_create_task_defaults_and_sanitizes_text(tmp_path):
    store = make_store(tmp_path)

    task = store.create(title="\x00  复习\n概率论  ", notes="第一章\r\n第二章", priority="")

    assert task.title == "复习 概率论"
    assert task.notes == "第一章\n第二章"
    assert task.priority is AgentTaskPriority.NORMAL
    assert task.due_hint == ""


def test_rejects_invalid_task_values(tmp_path):
    store = make_store(tmp_path)

    with pytest.raises(AgentTaskStoreError, match="agent_task_title_empty"):
        store.create(title="   ")
    with pytest.raises(AgentTaskStoreError, match="agent_task_title_too_long"):
        store.create(title="x" * 121)
    with pytest.raises(AgentTaskStoreError, match="agent_task_notes_too_long"):
        store.create(title="ok", notes="x" * 1001)
    with pytest.raises(AgentTaskStoreError, match="agent_task_priority_invalid"):
        store.create(title="ok", priority="urgent")


def test_rejects_more_than_open_task_limit(tmp_path):
    counter = {"value": 0}

    def uuid_factory() -> str:
        counter["value"] += 1
        return f"33333333-3333-4333-8333-{counter['value']:012d}"

    store = JsonAgentTaskStore(
        tmp_path / "agent-tasks",
        clock=lambda: NOW,
        uuid_factory=uuid_factory,
    )
    for index in range(MAX_OPEN_TASK_COUNT):
        store.create(title=f"任务 {index}")

    with pytest.raises(AgentTaskStoreError, match="agent_task_limit_reached"):
        store.create(title="超过上限")


def test_rejects_store_payload_that_exceeds_size_limit(tmp_path, monkeypatch):
    import app.agent.tasks.store as task_store_module

    monkeypatch.setattr(task_store_module, "MAX_TASK_STORE_BYTES", 100)
    store = make_store(tmp_path)

    with pytest.raises(AgentTaskStoreError, match="agent_task_store_failed"):
        store.create(title="x" * 80)


def test_atomic_write_failure_preserves_existing_tasks(tmp_path):
    class FailingReplaceStore(JsonAgentTaskStore):
        def __init__(self, *args, fail_after: int = 1, **kwargs) -> None:
            super().__init__(*args, **kwargs)
            self._replace_calls = 0
            self._fail_after = fail_after

        def _replace_file(self, source, target) -> None:
            self._replace_calls += 1
            if self._replace_calls > self._fail_after:
                raise OSError("simulated replace failure")
            super()._replace_file(source, target)

    store = FailingReplaceStore(
        tmp_path / "agent-tasks",
        clock=lambda: NOW,
        uuid_factory=lambda: "33333333-3333-4333-8333-333333333333",
    )
    store.create(title="第一条")
    store._uuid_factory = lambda: "44444444-4444-4444-8444-444444444444"

    with pytest.raises(AgentTaskStoreError, match="agent_task_store_failed"):
        store.create(title="第二条")

    summaries = store.list_summaries()
    assert [summary.title for summary in summaries] == ["第一条"]


def test_invalid_or_completed_task_errors_are_safe(tmp_path):
    store = make_store(tmp_path)
    task = store.create(title="复习概率论")
    store.complete(task.task_id)

    with pytest.raises(AgentTaskStoreError, match="agent_task_already_completed"):
        store.complete(task.task_id)
    with pytest.raises(AgentTaskStoreError, match="agent_task_not_found"):
        store.read("not-a-uuid")


def test_task_store_stays_in_injected_sandbox(tmp_path):
    store = make_store(tmp_path)

    store.create(title="沙箱内待办")

    assert (tmp_path / "agent-tasks" / "tasks.json").is_file()
    assert not (tmp_path / "memory").exists()
    assert str(tmp_path) not in repr(store.list_summaries()[0].to_safe_dict())
