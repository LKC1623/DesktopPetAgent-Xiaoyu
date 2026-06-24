from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.agent.reminders.scheduler import ReminderScheduler
from app.agent.reminders.store import JsonAgentReminderStore


NOW = datetime(2026, 6, 24, 8, 20, tzinfo=timezone.utc)


class FakeClock:
    def __init__(self, current: datetime) -> None:
        self.current = current

    def __call__(self) -> datetime:
        return self.current

    def advance(self, delta: timedelta) -> None:
        self.current += delta


class FakeTimer:
    def __init__(self) -> None:
        self.started_ms: list[int] = []
        self.callback = None
        self.stopped = 0

    def start(self, delay_ms: int, callback) -> None:
        self.started_ms.append(delay_ms)
        self.callback = callback

    def stop(self) -> None:
        self.stopped += 1

    def fire(self) -> None:
        if self.callback is not None:
            self.callback()


def make_store(tmp_path, clock: FakeClock) -> JsonAgentReminderStore:
    ids = (f"22222222-2222-4222-8222-{index:012d}" for index in range(1, 10))
    return JsonAgentReminderStore(
        tmp_path / "agent-reminders",
        clock=clock,
        uuid_factory=lambda: next(ids),
    )


def test_scheduler_uses_fake_timer_and_triggers_due_once(tmp_path):
    clock = FakeClock(NOW)
    timer = FakeTimer()
    store = make_store(tmp_path, clock)
    reminder = store.create(message="休息一下", due_at_utc=NOW + timedelta(seconds=30))
    scheduler = ReminderScheduler(store, clock=clock, timer_factory=lambda: timer)
    due = []
    scheduler.reminder_due.connect(due.append)

    scheduler.start()
    clock.advance(timedelta(seconds=30))
    timer.fire()
    timer.fire()

    assert timer.started_ms[0] == 30_000
    assert [item.reminder_id for item in due] == [reminder.reminder_id]
    assert store.read(reminder.reminder_id).status.value == "fired"


def test_cancelled_and_fired_reminders_do_not_trigger(tmp_path):
    clock = FakeClock(NOW)
    timer = FakeTimer()
    store = make_store(tmp_path, clock)
    cancelled = store.create(message="取消", due_at_utc=NOW + timedelta(seconds=10))
    fired = store.create(message="已触发", due_at_utc=NOW + timedelta(seconds=10))
    store.cancel(cancelled.reminder_id)
    store.mark_fired(fired.reminder_id)
    scheduler = ReminderScheduler(store, clock=clock, timer_factory=lambda: timer)
    due = []
    scheduler.reminder_due.connect(due.append)

    scheduler.start()
    clock.advance(timedelta(seconds=10))
    timer.fire()

    assert due == []


def test_overdue_reminders_on_restart_emit_once_in_due_order(tmp_path):
    clock = FakeClock(NOW)
    timer = FakeTimer()
    store = make_store(tmp_path, clock)
    second = store.create(message="第二", due_at_utc=NOW - timedelta(minutes=1))
    first = store.create(message="第一", due_at_utc=NOW - timedelta(minutes=2))
    scheduler = ReminderScheduler(store, clock=clock, timer_factory=lambda: timer)
    due = []
    scheduler.reminder_due.connect(due.append)

    scheduler.start()
    scheduler.start()

    assert [item.reminder_id for item in due] == [first.reminder_id, second.reminder_id]
    assert store.read(first.reminder_id).status.value == "fired"
    assert store.read(second.reminder_id).status.value == "fired"


def test_shutdown_ignores_late_timer_callback(tmp_path):
    clock = FakeClock(NOW)
    timer = FakeTimer()
    store = make_store(tmp_path, clock)
    store.create(message="休息", due_at_utc=NOW + timedelta(seconds=10))
    scheduler = ReminderScheduler(store, clock=clock, timer_factory=lambda: timer)
    due = []
    scheduler.reminder_due.connect(due.append)

    scheduler.start()
    scheduler.shutdown()
    clock.advance(timedelta(seconds=10))
    timer.fire()
    scheduler.shutdown()

    assert due == []
    assert timer.stopped >= 1
