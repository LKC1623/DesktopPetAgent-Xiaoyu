from ai.llm_client import LLMMessage
from ai.memory_manager import DEFAULT_PROFILE
from ai.prompt_builder import PromptBuilder


def test_prompt_builder_includes_current_profile_in_system_prompt():
    profile = {
        **DEFAULT_PROFILE,
        "pet_name": "小雨",
        "user_name": "航",
        "relationship": "一起学习的桌面伙伴",
        "personality": "温柔、专注",
        "goals": ["陪伴学习", "协助开发"],
    }

    messages = PromptBuilder().build_messages(profile, [], "你好")

    system_prompt = messages[0]
    assert system_prompt.role == "system"
    assert "桌宠名字：小雨" in system_prompt.content
    assert "用户称呼：航" in system_prompt.content
    assert "关系定位：一起学习的桌面伙伴" in system_prompt.content
    assert "性格描述：温柔、专注" in system_prompt.content
    assert "目标列表：陪伴学习、协助开发" in system_prompt.content
    assert "自然、简洁" in system_prompt.content
    assert "桌面陪伴体" in system_prompt.content


def test_prompt_builder_orders_history_before_new_user_message():
    history = [
        LLMMessage(role="user", content="上一条问题"),
        LLMMessage(role="assistant", content="上一条回答"),
    ]

    messages = PromptBuilder().build_messages(
        DEFAULT_PROFILE,
        history,
        "  新问题  ",
    )

    assert messages[1:3] == history
    assert messages[-1] == LLMMessage(role="user", content="新问题")
    assert messages.count(LLMMessage(role="user", content="新问题")) == 1


def test_prompt_builder_does_not_mutate_runtime_history():
    history = [LLMMessage(role="user", content="已有消息")]

    PromptBuilder().build_messages(DEFAULT_PROFILE, history, "新消息")

    assert history == [LLMMessage(role="user", content="已有消息")]
