import json

from ai.memory_manager import DEFAULT_PROFILE, MemoryManager


def test_load_profile_creates_default_file(tmp_path):
    profile_path = tmp_path / "memory" / "profile.json"
    manager = MemoryManager(profile_path)

    profile = manager.load_profile()

    assert profile == DEFAULT_PROFILE
    assert json.loads(profile_path.read_text(encoding="utf-8")) == DEFAULT_PROFILE
    assert "未命名" in profile_path.read_text(encoding="utf-8")
    assert "\\u672a" not in profile_path.read_text(encoding="utf-8")


def test_load_profile_completes_missing_fields_and_preserves_values(tmp_path):
    profile_path = tmp_path / "profile.json"
    profile_path.write_text(
        json.dumps({"pet_name": "小航", "future_flag": True}, ensure_ascii=False),
        encoding="utf-8",
    )

    profile = MemoryManager(profile_path).load_profile()

    assert profile["pet_name"] == "小航"
    assert profile["user_name"] == "张先生"
    assert profile["future_flag"] is True


def test_save_profile_applies_blank_name_fallbacks(tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")

    profile = manager.save_profile({"pet_name": "  ", "user_name": ""})

    assert profile["pet_name"] == "未命名"
    assert profile["user_name"] == "张先生"


def test_save_profile_preserves_unknown_fields_and_goals(tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    manager.save_profile({"future_flag": "keep me"})

    saved = manager.save_profile({"goals": [" 学习 ", "", "开发"]})

    assert saved["goals"] == ["学习", "开发"]
    assert saved["future_flag"] == "keep me"
    assert json.loads(manager.profile_path.read_text(encoding="utf-8")) == saved
