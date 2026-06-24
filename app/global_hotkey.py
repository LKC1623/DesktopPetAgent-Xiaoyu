from __future__ import annotations

import ctypes
import logging
import sys
from collections.abc import Callable
from typing import Protocol

from PySide6.QtCore import QAbstractNativeEventFilter, QCoreApplication, QObject, Signal

LOGGER = logging.getLogger(__name__)

WM_HOTKEY = 0x0312
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_NOREPEAT = 0x4000
VK_SPACE = 0x20
VK_A = 0x41
DEFAULT_HOTKEY_ID = 0x4450
AGENT_HOTKEY_ID = 0x4451
DEFAULT_MODIFIERS = MOD_CONTROL | MOD_ALT | MOD_NOREPEAT

_WINDOWS_EVENT_TYPES = {
    b"windows_generic_MSG",
    b"windows_dispatcher_MSG",
}


class HotkeyBackend(Protocol):
    def register(
        self,
        hotkey_id: int,
        modifiers: int,
        virtual_key: int,
    ) -> bool: ...

    def unregister(self, hotkey_id: int) -> None: ...


class NativeEventHost(Protocol):
    def installNativeEventFilter(
        self,
        event_filter: QAbstractNativeEventFilter,
    ) -> None: ...

    def removeNativeEventFilter(
        self,
        event_filter: QAbstractNativeEventFilter,
    ) -> None: ...


class _WindowsHotkeyBackend:
    """Small ctypes boundary around the Windows global-hotkey API."""

    def __init__(self) -> None:
        self._user32 = ctypes.windll.user32
        self._user32.RegisterHotKey.argtypes = [
            ctypes.c_void_p,
            ctypes.c_int,
            ctypes.c_uint,
            ctypes.c_uint,
        ]
        self._user32.RegisterHotKey.restype = ctypes.c_bool
        self._user32.UnregisterHotKey.argtypes = [
            ctypes.c_void_p,
            ctypes.c_int,
        ]
        self._user32.UnregisterHotKey.restype = ctypes.c_bool

    def register(
        self,
        hotkey_id: int,
        modifiers: int,
        virtual_key: int,
    ) -> bool:
        return bool(
            self._user32.RegisterHotKey(
                None,
                hotkey_id,
                modifiers,
                virtual_key,
            )
        )

    def unregister(self, hotkey_id: int) -> None:
        self._user32.UnregisterHotKey(None, hotkey_id)


class _UnavailableHotkeyBackend:
    def register(
        self,
        hotkey_id: int,
        modifiers: int,
        virtual_key: int,
    ) -> bool:
        return False

    def unregister(self, hotkey_id: int) -> None:
        return None


class _WindowsMessage(ctypes.Structure):
    _fields_ = [
        ("hwnd", ctypes.c_void_p),
        ("message", ctypes.c_uint32),
        ("wParam", ctypes.c_size_t),
        ("lParam", ctypes.c_ssize_t),
        ("time", ctypes.c_uint32),
        ("pt_x", ctypes.c_int32),
        ("pt_y", ctypes.c_int32),
        ("lPrivate", ctypes.c_uint32),
    ]


class _NativeHotkeyEventFilter(QAbstractNativeEventFilter):
    """Translate configured WM_HOTKEY messages into local callbacks."""

    def __init__(self, callbacks: dict[int, Callable[[], None]]) -> None:
        super().__init__()
        self._callbacks = dict(callbacks)

    def nativeEventFilter(self, event_type, message):
        try:
            event_name = bytes(event_type)
        except (TypeError, ValueError):
            return False, 0
        if event_name not in _WINDOWS_EVENT_TYPES:
            return False, 0
        try:
            address = int(message)
            if not address:
                return False, 0
            native_message = _WindowsMessage.from_address(address)
            self.dispatch_message(
                int(native_message.message),
                int(native_message.wParam),
            )
        except (TypeError, ValueError, OSError):
            return False, 0
        return False, 0

    def dispatch_message(self, message_code: int, hotkey_id: int) -> bool:
        callback = self._callbacks.get(hotkey_id)
        if message_code == WM_HOTKEY and callback is not None:
            callback()
        return False


class GlobalHotkeyManager(QObject):
    """Register app shortcuts and emit when their native events arrive."""

    activated = Signal()
    agent_activated = Signal()

    def __init__(
        self,
        application: QCoreApplication,
        backend: HotkeyBackend | None = None,
        event_host: NativeEventHost | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._backend = backend or self._default_backend()
        self._event_host = event_host or application
        self._is_registered = False
        self._registered_hotkey_ids: list[int] = []
        self.native_event_filter = _NativeHotkeyEventFilter(
            {
                DEFAULT_HOTKEY_ID: self.activated.emit,
                AGENT_HOTKEY_ID: self.agent_activated.emit,
            }
        )

    @property
    def is_registered(self) -> bool:
        return self._is_registered

    def register(self) -> bool:
        if self._is_registered:
            return True
        self._registered_hotkey_ids = []
        if not self._register_hotkey(DEFAULT_HOTKEY_ID, VK_SPACE):
            return False
        if not self._register_hotkey(AGENT_HOTKEY_ID, VK_A):
            LOGGER.warning(
                "Agent Console global shortcut registration failed; "
                "the console remains available without it."
            )
        try:
            self._event_host.installNativeEventFilter(
                self.native_event_filter
            )
        except (AttributeError, RuntimeError):
            self._release_registered_hotkeys()
            LOGGER.warning(
                "Global shortcut event filter could not be installed; "
                "Quick Chat remains available without it."
            )
            return False
        self._is_registered = True
        return True

    def unregister(self) -> None:
        if not self._is_registered:
            return
        self._is_registered = False
        try:
            self._event_host.removeNativeEventFilter(
                self.native_event_filter
            )
        except (AttributeError, RuntimeError):
            LOGGER.warning("Global shortcut event filter removal failed.")
        self._release_registered_hotkeys()

    def _register_hotkey(self, hotkey_id: int, virtual_key: int) -> bool:
        try:
            registered = self._backend.register(
                hotkey_id,
                DEFAULT_MODIFIERS,
                virtual_key,
            )
        except (AttributeError, OSError):
            registered = False
        if not registered:
            if hotkey_id == DEFAULT_HOTKEY_ID:
                LOGGER.warning(
                    "Global shortcut registration failed; "
                    "Quick Chat remains available without it."
                )
            return False
        self._registered_hotkey_ids.append(hotkey_id)
        return True

    def _release_registered_hotkeys(self) -> None:
        for hotkey_id in list(self._registered_hotkey_ids):
            try:
                self._backend.unregister(hotkey_id)
            except (AttributeError, OSError):
                LOGGER.warning("Global shortcut release failed.")
        self._registered_hotkey_ids = []

    @staticmethod
    def _default_backend() -> HotkeyBackend:
        if sys.platform == "win32":
            try:
                return _WindowsHotkeyBackend()
            except (AttributeError, OSError):
                return _UnavailableHotkeyBackend()
        return _UnavailableHotkeyBackend()
