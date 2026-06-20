from __future__ import annotations

import json
import re
from dataclasses import dataclass


ALLOWED_EMOTIONS = frozenset(
    {"neutral", "happy", "thinking", "gentle", "confused", "error"}
)
ALLOWED_ANIMATIONS = frozenset({"idle", "blink", "wave"})
FALLBACK_REPLY = "我刚刚有点没组织好语言，我们再说一次吧。"
_JSON_FENCE = re.compile(
    r"\A```(?:json)?\s*\n?(.*?)\n?```\Z",
    re.IGNORECASE | re.DOTALL,
)
_LOOSE_FIELD_LINE = re.compile(
    r"^\s*(reply|emotion|animation|bubble)\s*(?:[:：]|\s)\s*(.*?)\s*$",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class PetReply:
    reply: str
    emotion: str = "neutral"
    animation: str | None = None
    bubble: bool = False


def parse_pet_reply(raw_text: str) -> PetReply:
    original_text = raw_text.strip() if isinstance(raw_text, str) else ""
    if not original_text:
        return _confused_fallback()

    candidate = original_text
    fenced_match = _JSON_FENCE.fullmatch(candidate)
    if fenced_match is not None:
        candidate = fenced_match.group(1).strip()

    try:
        payload = json.loads(candidate)
    except (json.JSONDecodeError, TypeError):
        loose_reply = _parse_loose_key_value(candidate)
        if loose_reply is not None:
            return loose_reply
        return PetReply(reply=original_text)

    if not isinstance(payload, dict):
        return _confused_fallback()

    reply = payload.get("reply")
    if not isinstance(reply, str) or not reply.strip():
        return _confused_fallback()

    emotion = _safe_emotion(payload.get("emotion", "neutral"))
    animation = _safe_animation(payload.get("animation"))
    bubble = _safe_json_bubble(payload.get("bubble", False))

    return PetReply(
        reply=reply.strip(),
        emotion=emotion,
        animation=animation,
        bubble=bubble,
    )


def _parse_loose_key_value(text: str) -> PetReply | None:
    fields: dict[str, str] = {}
    matched_any_field = False
    for line in text.splitlines():
        match = _LOOSE_FIELD_LINE.match(line)
        if match is None:
            continue
        matched_any_field = True
        key = match.group(1).lower()
        value = match.group(2).strip()
        fields[key] = value

    if not matched_any_field:
        return None

    reply = fields.get("reply", "").strip()
    if not reply:
        return None

    return PetReply(
        reply=reply,
        emotion=_safe_emotion(fields.get("emotion", "neutral")),
        animation=_safe_animation(fields.get("animation")),
        bubble=_safe_loose_bubble(fields.get("bubble", "")),
    )


def _safe_emotion(value: object) -> str:
    if isinstance(value, str) and value.strip().lower() in ALLOWED_EMOTIONS:
        return value.strip().lower()
    return "neutral"


def _safe_animation(value: object) -> str | None:
    if isinstance(value, str) and value.strip().lower() in ALLOWED_ANIMATIONS:
        return value.strip().lower()
    return None


def _safe_json_bubble(value: object) -> bool:
    if type(value) is bool:
        return value
    return False


def _safe_loose_bubble(value: object) -> bool:
    if not isinstance(value, str):
        return False
    normalized = value.strip().lower()
    if normalized in {"true", "yes", "1"}:
        return True
    if normalized in {"false", "no", "0"}:
        return False
    return False


def _confused_fallback() -> PetReply:
    return PetReply(
        reply=FALLBACK_REPLY,
        emotion="confused",
        animation=None,
        bubble=False,
    )
