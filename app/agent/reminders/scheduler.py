from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone
from typing import Protocol

from PySide6.QtCore import QObject, QTimer, Signal

from app.agent.reminders.models import AgentReminder
from app.agent.reminders.store import AgentReminderStore, AgentReminderStoreError


class ReminderTimer(Protocol):
    def start(self, delay_ms: int, callback: Callable[[], None]) -> None: ...

    def stop(self) -> None: ...


class QtReminderTimer:
    def __init__(self) -> None:
        self._timer = QTimer()
        self._timer.setSingleShot(True)
        self._callback: Callable[[], None] | None = None
        self._timer.timeout.connect(self._on_timeout)

    def start(self, delay_ms: int, callback: Callable[[], None]) -> None:
        self.stop()
        self._callback = callback
        self._timer.start(max(0, delay_ms))

    def stop(self) -> None:
        self._timer.stop()
        self._callback = None

    def _on_timeout(self) -> None:
        callback = self._callback
        self._callback = None
        if callback is not None:
            callback()


class ReminderScheduler(QObject):
    reminder_due = Signal(object)

    def __init__(
        self,
        store: AgentReminderStore,
        *,
        clock: Callable[[], datetime] | None = None,
        timer_factory: Callable[[], ReminderTimer] | None = None,
    ) -> None:
        super().__init__()
        self._store = store
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._timer = (timer_factory or QtReminderTimer)()
        self._running = False
        self._scheduled_reminder_id = ""

    def start(self) -> None:
        if not self._running:
            self._running = True
        self._emit_overdue_once()
        self._schedule_next()

    def refresh(self) -> None:
        if self._running:
            self._emit_overdue_once()
            self._schedule_next()

    def shutdown(self) -> None:
        self._running = False
        self._scheduled_reminder_id = ""
        self._timer.stop()

    def _emit_overdue_once(self) -> None:
        now = _to_utc(self._clock())
        due_now = [
            reminder
            for reminder in self._store.list_scheduled()
            if reminder.due_at_utc <= now
        ]
        for reminder in due_now:
            if not self._running:
                return
            try:
                fired = self._store.mark_fired(reminder.reminder_id)
            except AgentReminderStoreError:
                continue
            self.reminder_due.emit(fired)

    def _schedule_next(self) -> None:
        self._timer.stop()
        self._scheduled_reminder_id = ""
        if not self._running:
            return
        now = _to_utc(self._clock())
        future = [
            reminder
            for reminder in self._store.list_scheduled()
            if reminder.due_at_utc > now
        ]
        if not future:
            return
        next_reminder = min(future, key=lambda item: item.due_at_utc)
        self._scheduled_reminder_id = next_reminder.reminder_id
        delay_ms = int((next_reminder.due_at_utc - now).total_seconds() * 1000)
        self._timer.start(delay_ms, self._on_timer_due)

    def _on_timer_due(self) -> None:
        if not self._running or not self._scheduled_reminder_id:
            return
        reminder_id = self._scheduled_reminder_id
        self._scheduled_reminder_id = ""
        try:
            reminder = self._store.read(reminder_id)
            if reminder.status.value != "scheduled":
                self._schedule_next()
                return
            if reminder.due_at_utc > _to_utc(self._clock()):
                self._schedule_next()
                return
            fired = self._store.mark_fired(reminder_id)
        except AgentReminderStoreError:
            self._schedule_next()
            return
        self.reminder_due.emit(fired)
        self._emit_overdue_once()
        self._schedule_next()


def _to_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)
