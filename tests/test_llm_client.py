import json

import httpx
import pytest

from ai.llm_client import (
    BaseLLMClient,
    DeepSeekLLMClient,
    FakeLLMClient,
    LLMMessage,
    LLMResponse,
    create_llm_client,
)
from ai.llm_config import LLMConfig


def build_messages(user_text: str) -> list[LLMMessage]:
    return [
        LLMMessage(
            role="system",
            content="桌宠名字：小雨\n用户称呼：航\n关系定位：桌面智能陪伴体",
        ),
        LLMMessage(role="user", content=user_text),
    ]


@pytest.mark.parametrize(
    ("user_text", "expected_reply"),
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
def test_fake_llm_client_returns_existing_mock_rules(
    user_text,
    expected_reply,
):
    response = FakeLLMClient().generate_reply(build_messages(user_text))

    payload = json.loads(response.text)
    assert payload["reply"] == expected_reply
    assert payload["emotion"] in {
        "neutral",
        "happy",
        "thinking",
        "gentle",
        "confused",
        "error",
    }
    assert payload["animation"] in {"idle", "blink", "wave"}
    assert type(payload["bubble"]) is bool
    assert response.provider == "fake"
    assert response.model == "fake-local"


def test_fake_llm_client_uses_safe_identity_defaults():
    response = FakeLLMClient().generate_reply(
        [LLMMessage(role="user", content="你是谁")]
    )

    assert json.loads(response.text)["reply"] == (
        "我是未命名，你的桌面智能陪伴体。"
    )


def test_fake_llm_client_uses_last_user_message():
    response = FakeLLMClient().generate_reply(
        [
            *build_messages("你好"),
            LLMMessage(role="assistant", content="你好呀，航。"),
            LLMMessage(role="user", content="设置在哪里"),
        ]
    )

    assert json.loads(response.text)["reply"] == (
        "可以从我的气泡或者右键菜单打开设置。"
    )


def test_fake_llm_client_hello_returns_visible_happy_feedback():
    response = FakeLLMClient().generate_reply(build_messages("你好小雨"))

    assert json.loads(response.text) == {
        "reply": "你好呀，航。",
        "emotion": "happy",
        "animation": "wave",
        "bubble": True,
    }


def test_llm_message_rejects_unsupported_role():
    with pytest.raises(ValueError, match="Unsupported LLM message role"):
        LLMMessage(role="tool", content="not supported")  # type: ignore[arg-type]


def test_base_llm_client_is_abstract():
    with pytest.raises(TypeError):
        BaseLLMClient()


def test_deepseek_success_sends_expected_request_and_parses_reply():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert request.url == httpx.URL(
            "https://example.invalid/chat/completions"
        )
        assert request.headers["Authorization"] == "Bearer test-key"
        assert request.headers["Content-Type"] == "application/json"
        assert json.loads(request.content) == {
            "model": "deepseek-test",
            "messages": [{"role": "user", "content": "你好"}],
            "stream": False,
        }
        return httpx.Response(
            200,
            json={
                "choices": [
                    {"message": {"role": "assistant", "content": " 你好呀！ "}}
                ]
            },
        )

    client = DeepSeekLLMClient(
        api_key="test-key",
        base_url="https://example.invalid",
        model="deepseek-test",
        timeout_seconds=5,
        transport=httpx.MockTransport(handler),
    )

    response = client.generate_reply(
        [LLMMessage(role="user", content="你好")]
    )

    assert response == LLMResponse(
        text="你好呀！",
        provider="deepseek",
        model="deepseek-test",
    )


SENSITIVE_TEST_KEY = "test-secret-key-must-not-leak"


def build_deepseek_client(
    handler,
    api_key: str = SENSITIVE_TEST_KEY,
) -> DeepSeekLLMClient:
    return DeepSeekLLMClient(
        api_key=api_key,
        base_url="https://example.invalid",
        model="deepseek-test",
        timeout_seconds=5,
        transport=httpx.MockTransport(handler),
    )


def assert_safe_deepseek_error(
    response: LLMResponse,
    expected_error: str,
) -> None:
    assert response == LLMResponse(
        text="",
        provider="deepseek",
        model="deepseek-test",
        error=expected_error,
    )
    assert SENSITIVE_TEST_KEY not in repr(response)


def test_deepseek_missing_api_key_returns_error_without_request():
    def unexpected_request(_request: httpx.Request) -> httpx.Response:
        raise AssertionError("missing-key client must not make a request")

    client = build_deepseek_client(unexpected_request, api_key="")

    response = client.generate_reply(
        [LLMMessage(role="user", content="你好")]
    )

    assert_safe_deepseek_error(response, "deepseek_missing_api_key")


@pytest.mark.parametrize("status_code", [401, 500])
def test_deepseek_http_error_returns_safe_code(status_code):
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status_code,
            json={"error": {"message": SENSITIVE_TEST_KEY}},
        )

    response = build_deepseek_client(handler).generate_reply(
        [LLMMessage(role="user", content="你好")]
    )

    assert_safe_deepseek_error(response, "deepseek_http_error")


def test_deepseek_timeout_returns_safe_code():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout(SENSITIVE_TEST_KEY, request=request)

    response = build_deepseek_client(handler).generate_reply(
        [LLMMessage(role="user", content="你好")]
    )

    assert_safe_deepseek_error(response, "deepseek_timeout")


def test_deepseek_network_error_returns_safe_code():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(SENSITIVE_TEST_KEY, request=request)

    response = build_deepseek_client(handler).generate_reply(
        [LLMMessage(role="user", content="你好")]
    )

    assert_safe_deepseek_error(response, "deepseek_network_error")


def test_deepseek_non_json_response_returns_safe_code():
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=f"not-json-{SENSITIVE_TEST_KEY}")

    response = build_deepseek_client(handler).generate_reply(
        [LLMMessage(role="user", content="你好")]
    )

    assert_safe_deepseek_error(response, "deepseek_invalid_response")


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"choices": []},
        {"choices": [{}]},
        {"choices": [{"message": {}}]},
        {"choices": [{"message": {"content": None}}]},
        {"choices": [{"message": {"content": ""}}]},
        {"choices": [{"message": {"content": "   "}}]},
    ],
)
def test_deepseek_malformed_response_returns_safe_code(payload):
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    response = build_deepseek_client(handler).generate_reply(
        [LLMMessage(role="user", content="你好")]
    )

    assert_safe_deepseek_error(response, "deepseek_invalid_response")


def test_create_llm_client_uses_fake_by_default():
    client = create_llm_client(LLMConfig())

    assert isinstance(client, FakeLLMClient)
    assert client.model == "fake-local"


def test_create_llm_client_uses_deepseek_even_without_api_key():
    config = LLMConfig(
        provider="deepseek",
        raw_provider="deepseek",
        deepseek_api_key="",
        deepseek_base_url="https://example.invalid",
        deepseek_model="deepseek-test",
        timeout_seconds=7,
    )

    client = create_llm_client(config)

    assert isinstance(client, DeepSeekLLMClient)
    assert client.api_key == ""
    assert client.model == "deepseek-test"
    assert client.timeout_seconds == 7


def test_create_llm_client_uses_fake_after_unknown_provider_resolution():
    config = LLMConfig.from_environment({"LLM_PROVIDER": "unknown"})

    client = create_llm_client(config)

    assert config.raw_provider == "unknown"
    assert config.provider == "fake"
    assert isinstance(client, FakeLLMClient)
