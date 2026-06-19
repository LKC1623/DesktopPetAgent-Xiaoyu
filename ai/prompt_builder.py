from __future__ import annotations

from typing import Any, Mapping, Sequence

from ai.llm_client import LLMMessage


class PromptBuilder:
    """Build provider-neutral messages from profile and runtime history."""

    def build_messages(
        self,
        profile: Mapping[str, Any],
        history: Sequence[LLMMessage],
        user_text: str,
    ) -> list[LLMMessage]:
        goals = profile.get("goals") or []
        if isinstance(goals, str):
            goals_text = goals.strip()
        else:
            goals_text = "、".join(str(goal) for goal in goals if str(goal).strip())

        system_prompt = "\n".join(
            [
                f"桌宠名字：{profile.get('pet_name') or '未命名'}",
                f"用户称呼：{profile.get('user_name') or '张先生'}",
                f"关系定位：{profile.get('relationship') or '桌面智能陪伴体'}",
                f"性格描述：{profile.get('personality') or ''}",
                f"目标列表：{goals_text}",
                "请自然、简洁地回复，像一个温和的桌面陪伴体。",
            ]
        )

        return [
            LLMMessage(role="system", content=system_prompt),
            *list(history),
            LLMMessage(role="user", content=user_text.strip()),
        ]
