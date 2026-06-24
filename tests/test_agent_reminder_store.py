from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.agent.reminders.models import ReminderStatus
from app.agent.reminders.store import AgentReminderStoreError, JsonAgentReminderStore


NOW = datetime(2026, 6, 24, 8, 20, tzinfo=timezone.utc)


def make_store(tmp_path, *, clock=None, uuid_factory=None) -> JsonAgentReminderStore:
    return JsonAgentReminderStore(
        tmp_path / "agent-reminders",
        clock=clock or (lambda: NOW),
        uuid_factory=uuid_factory or (lambda: "22222222-2222-4222-8222-222222222222"),
    )


def test_create_read_and_list_reminders_with_utc_timestamps(tmp_path):
    store = make_store(tmp_path)

    reminder = store.create(message="休息一下", due_at_utc=NOW + timedelta(minutes=10))
    loaded = store.read(reminder.reminder_id)
    summaries = store.list_summaries()

    assert reminder.reminder_id == "22222222-2222-4222-8222-222222222222"
    assert loaded.message == "休息一下"
    assert loaded.created_at_utc.tzinfo is timezone.utc
    assert loaded.due_at_utc == NOW + timedelta(minutes=10)
    assert summaries[0].reminder_id == reminder.reminder_id
    assert summaries[0].status is ReminderStatus.SCHEDULED
    assert str(tmp_path) not in repr(summaries[0])


def test_empty_and_overlong_message_are_rejected(tmp_path):
    store = make_store(tmp_path)

    with pytest.raises(AgentReminderStoreError) as empty_error:
        store.create(message="\n\t", due_at_utc=NOW + timedelta(seconds=10))
    with pytest.raises(AgentReminderStoreError) as long_error:
        store.create(message="x" * 201, due_at_utc=NOW + timedelta(seconds=10))

    assert empty_error.value.error_code == "agent_reminder_message_empty"
    assert long_error.value.error_code == "agent_reminder_message_too_long"


def test_reminder_id_must_be_uuid_not_path(tmp_path):
    store = make_store(tmp_path)

    with pytest.raises(AgentReminderStoreError) as error:
        store.read("../memory/profile.json")

    assert error.value.error_code == "agent_reminder_not_found"


def test_scheduled_limit_is_enforced(tmp_path):
    ids = (f"22222222-2222-4222-8222-{index:012d}" for index in range(101))
    store = make_store(tmp_path, uuid_factory=lambda: next(ids))

    for index in range(100):
        store.create(
            message=f"reminder {index}",
            due_at_utc=NOW + timedelta(minutes=index + 1),
        )
    with pytest.raises(AgentReminderStoreError) as error:
        store.create(message="too many", due_at_utc=NOW + timedelta(days=1))

    assert error.value.error_code == "agent_reminder_limit_reached"


def test_cancel_and_mark_fired_have_strict_state_transitions(tmp_path):
    store = make_store(tmp_path)
    reminder = store.create(message="休息一下", due_at_utc=NOW + timedelta(minutes=10))

    cancelled = store.cancel(reminder.reminder_id)

    assert cancelled.status is ReminderStatus.CANCELLED
    with pytest.raises(AgentReminderStoreError) as cancelled_error:
        store.mark_fired(reminder.reminder_id)
    with pytest.raises(AgentReminderStoreError) as second_cancel_error:
        store.cancel(reminder.reminder_id)

    assert cancelled_error.value.error_code == "agent_reminder_already_cancelled"
    assert second_cancel_error.value.error_code == "agent_reminder_already_cancelled"


def test_atomic_write_failure_keeps_existing_reminders(tmp_path, monkeypatch):
    store = make_store(tmp_path)
    first = store.create(message="第一条", due_at_utc=NOW + timedelta(minutes=10))

    def fail_replace(_source, _target):
        raise OSError("disk full")

    monkeypatch.setattr(store, "_replace_file", fail_replace)
    with pytest.raises(AgentReminderStoreError) as error:
        store.create(message="第二条", due_at_utc=NOW + timedelta(minutes=20))

    assert error.value.error_code == "agent_reminder_store_failed"
    assert store.read(first.reminder_id).message == "第一条"
    assert len(store.list_summaries()) == 1


def test_store_rejects_symlink_base_directory(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    base_dir = tmp_path / "agent-reminders"
    try:
        base_dir.symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("directory symlinks are not available in this environment")

    store = JsonAgentReminderStore(base_dir)

    with pytest.raises(AgentReminderStoreError) as error:
        store.create(message="bad", due_at_utc=NOW + timedelta(minutes=1))

    assert error.value.error_code == "agent_reminder_store_failed"
