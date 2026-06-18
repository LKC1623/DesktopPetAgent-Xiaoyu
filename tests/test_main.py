from PySide6.QtCore import QTimer

import main
from ai.memory_manager import MemoryManager


def test_main_starts_window_and_exits_cleanly(qapp, monkeypatch, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    monkeypatch.setattr(main, "MemoryManager", lambda: manager)
    QTimer.singleShot(0, qapp.quit)

    exit_code = main.main()

    assert exit_code == 0
    assert manager.profile_path.exists()
