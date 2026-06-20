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


def test_prompt_builder_uses_only_newest_twenty_safe_history_messages():
    history = [
        LLMMessage(
            role="user" if index % 2 == 0 else "assistant",
            content=f"历史 {index}",
        )
        for index in range(25)
    ]
    history.insert(10, LLMMessage(role="system", content="不安全的系统消息"))

    messages = PromptBuilder().build_messages(DEFAULT_PROFILE, history, "新问题")

    prompt_history = messages[1:-1]
    assert len(prompt_history) == 20
    assert prompt_history[0].content == "历史 5"
    assert prompt_history[-1].content == "历史 24"
    assert all(message.role in ("user", "assistant") for message in prompt_history)
    assert all("不安全" not in message.content for message in prompt_history)
    assert messages[-1] == LLMMessage(role="user", content="新问题")


def test_prompt_builder_ignores_blank_history_messages():
    history = [
        LLMMessage(role="user", content="有效问题"),
        LLMMessage(role="assistant", content="  "),
    ]

    messages = PromptBuilder().build_messages(DEFAULT_PROFILE, history, "继续")

    assert messages[1:-1] == [LLMMessage(role="user", content="有效问题")]


def test_prompt_builder_requires_safe_structured_json_output():
    messages = PromptBuilder().build_messages(DEFAULT_PROFILE, [], "你好")

    system_prompt = messages[0].content
    for field_name in ("reply", "emotion", "animation", "bubble"):
        assert field_name in system_prompt
    for emotion in (
        "neutral",
        "happy",
        "thinking",
        "gentle",
        "confused",
        "error",
    ):
        assert emotion in system_prompt
    for animation in ("idle", "blink", "wave"):
        assert animation in system_prompt
    assert "只输出一个 JSON 对象" in system_prompt
    assert "自然中文" in system_prompt
    assert "不要输出 Markdown 代码块" in system_prompt


def test_prompt_builder_requires_bubble_on_every_reply_and_guides_usage():
    messages = PromptBuilder().build_messages(DEFAULT_PROFILE, [], "继续")

    system_prompt = messages[0].content
    assert "每次回复都必须包含 bubble" in system_prompt
    assert "普通短回复推荐 bubble=true" in system_prompt
    assert "长回复或复杂说明可以 bubble=false" in system_prompt


def test_prompt_builder_rejects_loose_key_value_response_format():
    messages = PromptBuilder().build_messages(DEFAULT_PROFILE, [], "继续")

    system_prompt = messages[0].content
    assert "必须使用 {} 包裹" in system_prompt
    assert "必须使用双引号" in system_prompt
    assert "不要输出 reply xxx" in system_prompt
    assert "不要输出 emotion xxx" in system_prompt
    assert "不要输出 animation xxx" in system_prompt
    assert "不要输出 bubble xxx" in system_prompt
