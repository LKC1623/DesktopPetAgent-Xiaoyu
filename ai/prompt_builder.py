from __future__ import annotations

from typing import Any, Mapping, Sequence

from ai.llm_client import LLMMessage


class PromptBuilder:
    """Build provider-neutral messages from profile and runtime history."""

    def __init__(self, history_limit: int = 20) -> None:
        self.history_limit = max(0, int(history_limit))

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
                "请只输出一个 JSON 对象，不要输出 Markdown 代码块或额外解释。",
                "JSON 必须使用 {} 包裹。",
                "JSON 字段名和值必须使用双引号。",
                "JSON 只能包含 reply、emotion、animation、bubble 四个字段。",
                "reply 必须是自然中文回复。",
                (
                    "emotion 只能是 neutral、happy、thinking、gentle、"
                    "confused、error 之一。"
                ),
                "animation 只能是 idle、blink、wave 之一。",
                "bubble 必须是 JSON 布尔值，用于短暂桌宠反馈。",
                "每次回复都必须包含 bubble，不能省略该字段。",
                "普通短回复推荐 bubble=true；长回复或复杂说明可以 bubble=false。",
                "不要输出 reply xxx。",
                "不要输出 emotion xxx。",
                "不要输出 animation xxx。",
                "不要输出 bubble xxx。",
                "不要输出 key-value 行格式。",
            ]
        )

        safe_history = [
            LLMMessage(role=message.role, content=message.content.strip())
            for message in history
            if message.role in ("user", "assistant")
            and isinstance(message.content, str)
            and message.content.strip()
        ]
        if self.history_limit:
            safe_history = safe_history[-self.history_limit :]
        else:
            safe_history = []

        return [
            LLMMessage(role="system", content=system_prompt),
            *safe_history,
            LLMMessage(role="user", content=user_text.strip()),
        ]
