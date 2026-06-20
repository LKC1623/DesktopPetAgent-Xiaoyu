import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ai.chat_history import ChatHistoryManager, ChatHistoryMessage


FIXED_TIME = datetime(
    2026,
    6,
    20,
    18,
    30,
    tzinfo=timezone(timedelta(hours=8)),
)


def build_manager(tmp_path, max_messages=100):
    return ChatHistoryManager(
        tmp_path / "chat_history.json",
        max_messages=max_messages,
        clock=lambda: FIXED_TIME,
    )


def test_missing_history_file_returns_empty_without_creating_file(tmp_path):
    manager = build_manager(tmp_path)

    assert manager.load() == []
    assert not manager.path.exists()


def test_append_user_and_assistant_persists_versioned_utf8_json(tmp_path):
    manager = build_manager(tmp_path)

    manager.append_user_message("你好小雨")
    manager.append_assistant_message("你好呀，我在呢～")

    reloaded = ChatHistoryManager(manager.path).load()
    assert reloaded == [
        ChatHistoryMessage(
            role="user",
            content="你好小雨",
            created_at="2026-06-20T18:30:00+08:00",
        ),
        ChatHistoryMessage(
            role="assistant",
            content="你好呀，我在呢～",
            created_at="2026-06-20T18:30:00+08:00",
        ),
    ]
    raw_text = manager.path.read_text(encoding="utf-8")
    assert "你好小雨" in raw_text
    assert "\\u4f60" not in raw_text
    assert json.loads(raw_text)["version"] == 1


def test_history_is_trimmed_to_newest_max_messages(tmp_path):
    manager = build_manager(tmp_path, max_messages=3)

    for index in range(5):
        manager.append_user_message(f"消息 {index}")

    assert [message.content for message in manager.load()] == [
        "消息 2",
        "消息 3",
        "消息 4",
    ]


def test_blank_messages_are_not_saved(tmp_path):
    manager = build_manager(tmp_path)

    assert manager.append_user_message("  \n ") is None
    assert manager.append_assistant_message("") is None
    assert manager.load() == []
    assert not manager.path.exists()


def test_damaged_json_is_preserved_and_loads_as_empty(tmp_path, caplog):
    history_path = tmp_path / "chat_history.json"
    damaged_text = "{not valid json"
    history_path.write_text(damaged_text, encoding="utf-8")
    manager = ChatHistoryManager(history_path)

    assert manager.load() == []
    assert history_path.read_text(encoding="utf-8") == damaged_text
    assert "chat history" in caplog.text.lower()


def test_invalid_records_are_skipped_without_exposing_metadata(tmp_path):
    history_path = tmp_path / "chat_history.json"
    history_path.write_text(
        json.dumps(
            {
                "version": 1,
                "messages": [
                    {
                        "role": "user",
                        "content": "有效消息",
                        "created_at": "2026-06-20T18:30:00+08:00",
                    },
                    {
                        "role": "system",
                        "content": "不应载入",
                        "created_at": "2026-06-20T18:30:01+08:00",
                    },
                    {
                        "role": "assistant",
                        "content": "  ",
                        "created_at": "2026-06-20T18:30:02+08:00",
                    },
                    {
                        "role": "assistant",
                        "content": "时间无效",
                        "created_at": "not-a-time",
                    },
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    messages = ChatHistoryManager(history_path).load()

    assert [message.content for message in messages] == ["有效消息"]


def test_get_recent_messages_returns_newest_requested_count(tmp_path):
    manager = build_manager(tmp_path)
    for index in range(6):
        manager.append_user_message(str(index))

    assert [message.content for message in manager.get_recent_messages(2)] == [
        "4",
        "5",
    ]
    assert manager.get_recent_messages(0) == []


def test_clear_writes_valid_empty_history(tmp_path):
    manager = build_manager(tmp_path)
    manager.append_user_message("稍后清空")

    manager.clear()

    assert manager.load() == []
    assert json.loads(manager.path.read_text(encoding="utf-8")) == {
        "version": 1,
        "messages": [],
    }


def test_save_uses_sibling_temporary_file_and_atomic_replace(tmp_path, monkeypatch):
    manager = build_manager(tmp_path)
    observed = {}
    real_replace = os.replace

    def recording_replace(source, destination):
        observed["source"] = source
        observed["destination"] = destination
        observed["source_existed"] = source.exists()
        real_replace(source, destination)

    monkeypatch.setattr("ai.chat_history.os.replace", recording_replace)

    manager.append_user_message("原子写入")

    assert observed["source"] == manager.path.with_suffix(".json.tmp")
    assert observed["destination"] == manager.path
    assert observed["source_existed"]
    assert not observed["source"].exists()


def test_real_chat_history_file_is_gitignored():
    project_root = Path(__file__).resolve().parents[1]
    ignore_lines = {
        line.strip()
        for line in (project_root / ".gitignore").read_text(encoding="utf-8").splitlines()
    }

    assert "memory/chat_history.json" in ignore_lines
