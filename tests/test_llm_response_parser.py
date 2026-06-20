import pytest

from ai.llm_response_parser import (
    FALLBACK_REPLY,
    PetReply,
    parse_pet_reply,
)


def test_parse_valid_structured_pet_reply():
    result = parse_pet_reply(
        '{"reply":"当然可以呀。","emotion":"happy",'
        '"animation":"wave","bubble":true}'
    )

    assert result == PetReply(
        reply="当然可以呀。",
        emotion="happy",
        animation="wave",
        bubble=True,
    )


def test_parse_complete_markdown_json_fence():
    result = parse_pet_reply(
        "```json\n"
        '{"reply":"我在呢。","emotion":"gentle",'
        '"animation":"blink","bubble":false}'
        "\n```"
    )

    assert result == PetReply("我在呢。", "gentle", "blink", False)


@pytest.mark.parametrize(
    ("raw_text", "expected"),
    [
        (
            "reply 你好呀～\nemotion happy\nanimation wave\nbubble true",
            PetReply("你好呀～", "happy", "wave", True),
        ),
        (
            "reply: 你好呀～\nemotion: happy\nanimation: wave\nbubble: true",
            PetReply("你好呀～", "happy", "wave", True),
        ),
        (
            "reply：你好呀～\nemotion：happy\nanimation：wave\nbubble：true",
            PetReply("你好呀～", "happy", "wave", True),
        ),
        (
            "Reply: 你好呀～\nEmotion: gentle\nAnimation: blink\nBubble: True",
            PetReply("你好呀～", "gentle", "blink", True),
        ),
    ],
)
def test_loose_key_value_reply_formats_parse(raw_text, expected):
    assert parse_pet_reply(raw_text) == expected


def test_loose_key_value_reply_keeps_natural_text_with_spaces_and_punctuation():
    result = parse_pet_reply(
        "reply 诶，这么快就要走啦？那好吧，别忘了下次来找我哦～\n"
        "emotion gentle\n"
        "animation blink\n"
        "bubble true"
    )

    assert result == PetReply(
        "诶，这么快就要走啦？那好吧，别忘了下次来找我哦～",
        "gentle",
        "blink",
        True,
    )


@pytest.mark.parametrize(
    ("raw_value", "expected"),
    [
        ("true", True),
        ("True", True),
        ("yes", True),
        ("1", True),
        ("false", False),
        ("False", False),
        ("no", False),
        ("0", False),
    ],
)
def test_loose_key_value_bubble_variants_parse(raw_value, expected):
    result = parse_pet_reply(f"reply 收到\nbubble {raw_value}")

    assert result.bubble is expected


def test_loose_key_value_unknown_values_stay_safe():
    result = parse_pet_reply(
        "reply 收到。\nemotion excited\nanimation dance\nbubble maybe"
    )

    assert result == PetReply("收到。", "neutral", None, False)


def test_loose_key_value_without_reply_falls_back_to_plain_text():
    text = "emotion gentle\nanimation blink\nbubble true"

    assert parse_pet_reply(text) == PetReply(text)


@pytest.mark.parametrize(
    "text",
    [
        "普通回复",
        "```json\n{not valid json}\n```",
    ],
)
def test_non_json_text_falls_back_to_plain_reply_without_feedback(text):
    result = parse_pet_reply(text)

    assert result == PetReply(text)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "   ",
        "[]",
        '{"emotion":"happy","animation":"wave","bubble":true}',
        '{"reply":"   ","emotion":"happy","bubble":true}',
        '{"reply":42,"emotion":"happy","bubble":true}',
    ],
)
def test_missing_or_invalid_reply_uses_confused_safe_fallback(text):
    result = parse_pet_reply(text)

    assert result == PetReply(FALLBACK_REPLY, "confused", None, False)


def test_unknown_emotion_and_animation_are_not_forwarded():
    result = parse_pet_reply(
        '{"reply":"收到。","emotion":"excited",'
        '"animation":"dance","bubble":true}'
    )

    assert result == PetReply("收到。", "neutral", None, True)


def test_non_string_emotion_and_animation_are_not_forwarded():
    result = parse_pet_reply(
        '{"reply":"收到。","emotion":[],"animation":{},"bubble":false}'
    )

    assert result == PetReply("收到。", "neutral", None, False)


@pytest.mark.parametrize("bubble_value", [None, 1, "true", [], {}])
def test_missing_or_non_boolean_bubble_defaults_false(bubble_value):
    bubble_json = "" if bubble_value is None else f',"bubble":{_json(bubble_value)}'
    result = parse_pet_reply(
        '{"reply":"收到。","emotion":"neutral","animation":"idle"'
        f"{bubble_json}}}"
    )

    assert result.bubble is False


def _json(value):
    import json

    return json.dumps(value)
