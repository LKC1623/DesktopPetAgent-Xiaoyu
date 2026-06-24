from __future__ import annotations

from datetime import datetime

import pytest

from app.agent.notes.store import AgentNoteStoreError, JsonAgentNoteStore


def make_store(tmp_path, *, clock=None, uuid_factory=None) -> JsonAgentNoteStore:
    return JsonAgentNoteStore(
        tmp_path / "agent-notes",
        clock=clock or (lambda: datetime(2026, 6, 24, 16, 20, 0)),
        uuid_factory=uuid_factory or (lambda: "11111111-1111-4111-8111-111111111111"),
    )


def test_create_read_and_list_notes_without_exposing_storage_path(tmp_path):
    store = make_store(tmp_path)

    note = store.create(content="明天下午复习数学第二章")
    loaded = store.read(note.note_id)
    summaries = store.list_summaries()

    assert note.note_id == "11111111-1111-4111-8111-111111111111"
    assert loaded.content == "明天下午复习数学第二章"
    assert loaded.title == "明天下午复习数学第二章"
    assert summaries[0].note_id == note.note_id
    assert summaries[0].title == "明天下午复习数学第二章"
    assert str(tmp_path) not in repr(summaries[0])
    assert str(tmp_path) not in repr(note)


def test_empty_and_overlong_content_are_rejected(tmp_path):
    store = make_store(tmp_path)

    with pytest.raises(AgentNoteStoreError) as empty_error:
        store.create(content=" \n\t")
    with pytest.raises(AgentNoteStoreError) as long_error:
        store.create(content="x" * 2001)

    assert empty_error.value.error_code == "agent_note_content_empty"
    assert long_error.value.error_code == "agent_note_content_too_long"


def test_note_id_must_be_canonical_uuid_not_a_path(tmp_path):
    store = make_store(tmp_path)

    with pytest.raises(AgentNoteStoreError) as error:
        store.read("../memory/profile.json")

    assert error.value.error_code == "agent_note_not_found"


def test_note_limit_is_enforced(tmp_path):
    ids = (f"11111111-1111-4111-8111-{index:012d}" for index in range(101))
    store = make_store(tmp_path, uuid_factory=lambda: next(ids))

    for index in range(100):
        store.create(content=f"note {index}")
    with pytest.raises(AgentNoteStoreError) as error:
        store.create(content="one too many")

    assert error.value.error_code == "agent_note_limit_reached"


def test_failed_atomic_write_keeps_existing_notes_readable(tmp_path, monkeypatch):
    store = make_store(tmp_path)
    first = store.create(content="第一条")

    def fail_replace(_source, _target):
        raise OSError("disk full provider payload")

    monkeypatch.setattr(store, "_replace_file", fail_replace)
    with pytest.raises(AgentNoteStoreError) as error:
        store.create(content="第二条")

    assert error.value.error_code == "agent_note_store_failed"
    assert store.read(first.note_id).content == "第一条"
    assert len(store.list_summaries()) == 1


def test_store_rejects_symlink_base_directory(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    base_dir = tmp_path / "agent-notes"
    try:
        base_dir.symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("directory symlinks are not available in this environment")

    store = JsonAgentNoteStore(base_dir)

    with pytest.raises(AgentNoteStoreError) as error:
        store.create(content="should not follow symlink")

    assert error.value.error_code == "agent_note_store_failed"
