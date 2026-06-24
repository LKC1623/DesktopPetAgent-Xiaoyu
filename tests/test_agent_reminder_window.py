from __future__ import annotations

from datetime import datetime, timezone

from app.agent.reminders.models import AgentReminder, ReminderStatus
from app.agent.reminders.window import ReminderPopup


def make_reminder(message: str, reminder_id: str = "22222222-2222-4222-8222-222222222222"):
    now = datetime(2026, 6, 24, 8, 20, tzinfo=timezone.utc)
    return AgentReminder(
        reminder_id=reminder_id,
        message=message,
        created_at_utc=now,
        due_at_utc=now,
        status=ReminderStatus.FIRED,
        fired_at_utc=now,
    )


def test_popup_static_text_is_chinese_and_path_free(qapp):
    popup = ReminderPopup()

    popup.enqueue_reminder(make_reminder("休息一下"))

    assert popup.windowTitle() == "小雨提醒"
    assert popup.title_label.text() == "小雨提醒你"
    assert popup.message_label.text() == "休息一下"
    assert "原定时间：" in popup.due_label.text()
    assert popup.ack_button.text() == "知道了"
    assert "agent-reminders" not in popup.message_label.text()


def test_popup_queues_multiple_due_reminders(qapp):
    popup = ReminderPopup()
    first = make_reminder("第一条", "22222222-2222-4222-8222-000000000001")
    second = make_reminder("第二条", "22222222-2222-4222-8222-000000000002")

    popup.enqueue_reminder(first)
    popup.enqueue_reminder(second)

    assert popup.message_label.text() == "第一条"
    popup.ack_button.click()
    assert popup.message_label.text() == "第二条"
    popup.ack_button.click()
    assert popup.isVisible() is False


def test_popup_close_all_is_idempotent(qapp):
    popup = ReminderPopup()
    popup.enqueue_reminder(make_reminder("休息一下"))

    popup.close_all()
    popup.close_all()

    assert popup.isVisible() is False
    assert popup.pending_count == 0
