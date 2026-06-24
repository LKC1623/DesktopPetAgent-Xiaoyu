import ctypes
import logging

from PySide6.QtTest import QSignalSpy

from app.global_hotkey import (
    AGENT_HOTKEY_ID,
    DEFAULT_HOTKEY_ID,
    DEFAULT_MODIFIERS,
    MOD_ALT,
    MOD_CONTROL,
    MOD_NOREPEAT,
    VK_A,
    VK_SPACE,
    WM_HOTKEY,
    GlobalHotkeyManager,
    _WindowsMessage,
)


class FakeHotkeyBackend:
    def __init__(self, register_result=True):
        self.register_result = register_result
        self.register_calls = []
        self.unregister_calls = []

    def register(self, hotkey_id, modifiers, virtual_key):
        self.register_calls.append((hotkey_id, modifiers, virtual_key))
        return self.register_result

    def unregister(self, hotkey_id):
        self.unregister_calls.append(hotkey_id)


class FakeNativeEventHost:
    def __init__(self):
        self.installed_filters = []
        self.removed_filters = []

    def installNativeEventFilter(self, event_filter):
        self.installed_filters.append(event_filter)

    def removeNativeEventFilter(self, event_filter):
        self.removed_filters.append(event_filter)


def build_manager(qapp, backend=None, event_host=None):
    return GlobalHotkeyManager(
        qapp,
        backend=backend or FakeHotkeyBackend(),
        event_host=event_host or FakeNativeEventHost(),
    )


def test_default_shortcut_is_ctrl_alt_space_without_repeat(qapp):
    backend = FakeHotkeyBackend()
    event_host = FakeNativeEventHost()
    manager = build_manager(qapp, backend, event_host)

    assert manager.register()

    assert DEFAULT_MODIFIERS == MOD_CONTROL | MOD_ALT | MOD_NOREPEAT
    assert backend.register_calls == [
        (DEFAULT_HOTKEY_ID, DEFAULT_MODIFIERS, VK_SPACE),
        (AGENT_HOTKEY_ID, DEFAULT_MODIFIERS, VK_A),
    ]
    assert event_host.installed_filters == [manager.native_event_filter]
    manager.unregister()


def test_matching_hotkey_event_emits_activated_without_consuming_event(qapp):
    manager = build_manager(qapp)
    activated = QSignalSpy(manager.activated)
    manager.register()

    handled = manager.native_event_filter.dispatch_message(
        WM_HOTKEY,
        DEFAULT_HOTKEY_ID,
    )

    assert handled is False
    assert activated.count() == 1
    manager.unregister()


def test_agent_hotkey_event_emits_agent_signal_without_consuming_event(qapp):
    manager = build_manager(qapp)
    activated = QSignalSpy(manager.agent_activated)
    manager.register()

    handled = manager.native_event_filter.dispatch_message(
        WM_HOTKEY,
        AGENT_HOTKEY_ID,
    )

    assert handled is False
    assert activated.count() == 1
    manager.unregister()


def test_unrelated_message_and_hotkey_id_do_not_emit(qapp):
    manager = build_manager(qapp)
    activated = QSignalSpy(manager.activated)
    agent_activated = QSignalSpy(manager.agent_activated)
    manager.register()

    assert not manager.native_event_filter.dispatch_message(
        WM_HOTKEY + 1,
        DEFAULT_HOTKEY_ID,
    )
    assert not manager.native_event_filter.dispatch_message(
        WM_HOTKEY,
        DEFAULT_HOTKEY_ID + 99,
    )

    assert activated.count() == 0
    assert agent_activated.count() == 0
    manager.unregister()


def test_native_event_filter_reads_matching_windows_message_pointer(qapp):
    manager = build_manager(qapp)
    activated = QSignalSpy(manager.activated)
    manager.register()
    native_message = _WindowsMessage()
    native_message.message = WM_HOTKEY
    native_message.wParam = DEFAULT_HOTKEY_ID

    result = manager.native_event_filter.nativeEventFilter(
        b"windows_generic_MSG",
        ctypes.addressof(native_message),
    )

    assert result == (False, 0)
    assert activated.count() == 1
    manager.unregister()


def test_register_is_idempotent_and_installs_filter_once(qapp):
    backend = FakeHotkeyBackend()
    event_host = FakeNativeEventHost()
    manager = build_manager(qapp, backend, event_host)

    assert manager.register()
    assert manager.register()

    assert len(backend.register_calls) == 2
    assert event_host.installed_filters == [manager.native_event_filter]
    manager.unregister()


def test_registration_failure_logs_warning_and_does_not_install_filter(
    qapp,
    caplog,
):
    backend = FakeHotkeyBackend(register_result=False)
    event_host = FakeNativeEventHost()
    manager = build_manager(qapp, backend, event_host)

    with caplog.at_level(logging.WARNING):
        result = manager.register()

    assert not result
    assert not manager.is_registered
    assert event_host.installed_filters == []
    assert "global shortcut registration failed" in caplog.text.lower()
    assert "api" not in caplog.text.lower()


def test_unregister_is_idempotent_and_removes_filter_once(qapp):
    backend = FakeHotkeyBackend()
    event_host = FakeNativeEventHost()
    manager = build_manager(qapp, backend, event_host)
    manager.register()

    manager.unregister()
    manager.unregister()

    assert backend.unregister_calls == [DEFAULT_HOTKEY_ID, AGENT_HOTKEY_ID]
    assert event_host.removed_filters == [manager.native_event_filter]
    assert not manager.is_registered


def test_failed_registration_can_be_retried_without_unregister_call(qapp):
    backend = FakeHotkeyBackend(register_result=False)
    event_host = FakeNativeEventHost()
    manager = build_manager(qapp, backend, event_host)

    assert not manager.register()
    backend.register_result = True
    assert manager.register()
    manager.unregister()

    assert len(backend.register_calls) == 3
    assert backend.unregister_calls == [DEFAULT_HOTKEY_ID, AGENT_HOTKEY_ID]
    assert len(event_host.installed_filters) == 1
