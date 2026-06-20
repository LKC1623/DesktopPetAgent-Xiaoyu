from __future__ import annotations

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal

import httpx

from ai.llm_config import LLMConfig


LLMRole = Literal["system", "user", "assistant"]
SUPPORTED_ROLES = {"system", "user", "assistant"}


@dataclass(frozen=True, slots=True)
class LLMMessage:
    role: LLMRole
    content: str

    def __post_init__(self) -> None:
        if self.role not in SUPPORTED_ROLES:
            raise ValueError(f"Unsupported LLM message role: {self.role}")


@dataclass(frozen=True, slots=True)
class LLMResponse:
    text: str
    provider: str
    model: str
    error: str | None = None


class BaseLLMClient(ABC):
    @abstractmethod
    def generate_reply(self, messages: list[LLMMessage]) -> LLMResponse:
        """Generate one assistant reply from an ordered conversation."""


class FakeLLMClient(BaseLLMClient):
    """Deterministic offline client used until a real provider is introduced."""

    provider = "fake"

    def __init__(self, model: str = "fake-local") -> None:
        self.model = model

    def generate_reply(self, messages: list[LLMMessage]) -> LLMResponse:
        user_text = self._last_user_text(messages)
        pet_name, user_name = self._identity_from_system_prompt(messages)

        if "你好" in user_text:
            text = f"你好呀，{user_name}。"
            emotion = "happy"
            animation = "wave"
            bubble = True
        elif "设置" in user_text:
            text = "可以从我的气泡或者右键菜单打开设置。"
            emotion = "neutral"
            animation = "idle"
            bubble = False
        elif "你是谁" in user_text:
            text = f"我是{pet_name}，你的桌面智能陪伴体。"
            emotion = "gentle"
            animation = "blink"
            bubble = True
        else:
            text = (
                f"我收到啦，{user_name}。"
                "真正的大模型对话会在后续版本接入。"
            )
            emotion = "neutral"
            animation = "idle"
            bubble = False

        return LLMResponse(
            text=json.dumps(
                {
                    "reply": text,
                    "emotion": emotion,
                    "animation": animation,
                    "bubble": bubble,
                },
                ensure_ascii=False,
                separators=(",", ":"),
            ),
            provider=self.provider,
            model=self.model,
        )

    @staticmethod
    def _last_user_text(messages: list[LLMMessage]) -> str:
        for message in reversed(messages):
            if message.role == "user":
                return message.content
        return ""

    @staticmethod
    def _identity_from_system_prompt(
        messages: list[LLMMessage],
    ) -> tuple[str, str]:
        pet_name = "未命名"
        user_name = "张先生"
        system_message = next(
            (message for message in messages if message.role == "system"),
            None,
        )
        if system_message is None:
            return pet_name, user_name

        for line in system_message.content.splitlines():
            if line.startswith("桌宠名字："):
                pet_name = line.removeprefix("桌宠名字：").strip() or pet_name
            elif line.startswith("用户称呼："):
                user_name = line.removeprefix("用户称呼：").strip() or user_name
        return pet_name, user_name


class DeepSeekLLMClient(BaseLLMClient):
    """Synchronous DeepSeek chat-completions client for Qt workers."""

    provider = "deepseek"

    def __init__(
        self,
        api_key: str,
        base_url: str,
        model: str,
        timeout_seconds: float,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.transport = transport

    def generate_reply(self, messages: list[LLMMessage]) -> LLMResponse:
        if not self.api_key.strip():
            return self._error_response("deepseek_missing_api_key")

        endpoint = f"{self.base_url.rstrip('/')}/chat/completions"
        payload = {
            "model": self.model,
            "messages": [
                {"role": message.role, "content": message.content}
                for message in messages
            ],
            "stream": False,
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        try:
            with httpx.Client(
                timeout=self.timeout_seconds,
                transport=self.transport,
            ) as client:
                response = client.post(endpoint, headers=headers, json=payload)
                response.raise_for_status()
        except httpx.TimeoutException:
            return self._error_response("deepseek_timeout")
        except httpx.HTTPStatusError:
            return self._error_response("deepseek_http_error")
        except httpx.RequestError:
            return self._error_response("deepseek_network_error")

        try:
            response_data = response.json()
            choices = response_data["choices"]
            content = choices[0]["message"]["content"]
        except (ValueError, TypeError, KeyError, IndexError):
            return self._error_response("deepseek_invalid_response")
        if not isinstance(content, str) or not content.strip():
            return self._error_response("deepseek_invalid_response")

        return LLMResponse(
            text=content.strip(),
            provider=self.provider,
            model=self.model,
        )

    def _error_response(self, error_code: str) -> LLMResponse:
        return LLMResponse(
            text="",
            provider=self.provider,
            model=self.model,
            error=error_code,
        )


def create_llm_client(config: LLMConfig) -> BaseLLMClient:
    if config.provider == "deepseek":
        return DeepSeekLLMClient(
            api_key=config.deepseek_api_key,
            base_url=config.deepseek_base_url,
            model=config.deepseek_model,
            timeout_seconds=config.timeout_seconds,
        )
    return FakeLLMClient(config.model)
