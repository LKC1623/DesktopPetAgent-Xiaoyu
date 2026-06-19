import pytest

from ai.llm_client import BaseLLMClient, FakeLLMClient, LLMMessage, LLMResponse


def build_messages(user_text: str) -> list[LLMMessage]:
    return [
        LLMMessage(
            role="system",
            content="桌宠名字：小雨\n用户称呼：航\n关系定位：桌面智能陪伴体",
        ),
        LLMMessage(role="user", content=user_text),
    ]


@pytest.mark.parametrize(
    ("user_text", "expected"),
    [
        ("你好", "你好呀，航。"),
        ("设置在哪里", "可以从我的气泡或者右键菜单打开设置。"),
        ("你是谁", "我是小雨，你的桌面智能陪伴体。"),
        (
            "今天学习 Python",
            "我收到啦，航。真正的大模型对话会在后续版本接入。",
        ),
    ],
)
def test_fake_llm_client_returns_existing_mock_rules(user_text, expected):
    response = FakeLLMClient().generate_reply(build_messages(user_text))

    assert response == LLMResponse(
        text=expected,
        provider="fake",
        model="fake-local",
    )


def test_fake_llm_client_uses_safe_identity_defaults():
    response = FakeLLMClient().generate_reply(
        [LLMMessage(role="user", content="你是谁")]
    )

    assert response.text == "我是未命名，你的桌面智能陪伴体。"


def test_fake_llm_client_uses_last_user_message():
    response = FakeLLMClient().generate_reply(
        [
            *build_messages("你好"),
            LLMMessage(role="assistant", content="你好呀，航。"),
            LLMMessage(role="user", content="设置在哪里"),
        ]
    )

    assert response.text == "可以从我的气泡或者右键菜单打开设置。"


def test_llm_message_rejects_unsupported_role():
    with pytest.raises(ValueError, match="Unsupported LLM message role"):
        LLMMessage(role="tool", content="not supported")  # type: ignore[arg-type]


def test_base_llm_client_is_abstract():
    with pytest.raises(TypeError):
        BaseLLMClient()
