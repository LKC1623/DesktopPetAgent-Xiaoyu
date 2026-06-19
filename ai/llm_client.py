from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal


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
        elif "设置" in user_text:
            text = "可以从我的气泡或者右键菜单打开设置。"
        elif "你是谁" in user_text:
            text = f"我是{pet_name}，你的桌面智能陪伴体。"
        else:
            text = (
                f"我收到啦，{user_name}。"
                "真正的大模型对话会在后续版本接入。"
            )

        return LLMResponse(
            text=text,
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
