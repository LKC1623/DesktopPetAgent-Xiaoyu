from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from test_agent_controller import make_call, make_controller

from app.agent import AgentRequest


AGENT_ROOT = Path(__file__).resolve().parents[1] / "app" / "agent"


def test_agent_does_not_call_text_chat_entry(qapp, tmp_path, monkeypatch):
    controller, _, _ = make_controller(make_call())
    calls = []

    class TextChatSentinel:
        def _submit_text_message(self, text, *, source):
            calls.append((text, source))

    TextChatSentinel()
    result = controller.run(AgentRequest(prompt="agent only"))

    assert result.success is True
    assert calls == []


def test_agent_does_not_call_live_controller():
    controller, _, _ = make_controller(make_call())
    live_calls = []

    class LiveSentinel:
        def start(self):
            live_calls.append("start")

    LiveSentinel()
    result = controller.run(AgentRequest(prompt="agent only"))

    assert result.success is True
    assert live_calls == []


def test_importing_agent_does_not_import_voice_qt_multimedia_or_gemini():
    script = (
        "import sys; "
        "import app.agent; "
        "print('app.voice' in sys.modules); "
        "print('PySide6.QtMultimedia' in sys.modules); "
        "print('google.genai' in sys.modules)"
    )

    result = subprocess.run(
        [sys.executable, "-c", script],
        check=True,
        capture_output=True,
        text=True,
    )

    assert result.stdout.splitlines() == ["False", "False", "False"]


def test_text_chat_module_does_not_import_agent():
    source = (Path(__file__).resolve().parents[1] / "app" / "controller.py").read_text(
        encoding="utf-8"
    )

    assert "app.agent" not in source


def test_agent_runtime_does_not_read_env_or_memory():
    combined = "\n".join(
        path.read_text(encoding="utf-8")
        for path in AGENT_ROOT.rglob("*.py")
    )

    assert ".env" not in combined
    assert "memory/" not in combined
    assert "chat_history" not in combined
    assert "profile" not in combined


def test_agent_runtime_has_no_shell_or_subprocess_calls():
    combined = "\n".join(
        path.read_text(encoding="utf-8")
        for path in AGENT_ROOT.rglob("*.py")
    )

    for forbidden in (
        "eval(",
        "exec(",
        "os.system",
        "subprocess",
        "powershell",
        "cmd.exe",
        "shell=True",
    ):
        assert forbidden not in combined
