from __future__ import annotations

import dataclasses

import pytest
import respx

from pocketalert import (
    Application,
    Message,
    MessagePage,
    MessageUsage,
    PocketAlert,
    ScheduledMessageCreated,
    SentMessage,
    Webhook,
)
from pocketalert.models import send_result_from_dict

from .payloads import SCHEDULED_CREATED, SENT_MESSAGE, message


def test_unknown_response_fields_are_ignored(api: respx.MockRouter, client: PocketAlert) -> None:
    body = {**SENT_MESSAGE, "brand_new_field": {"nested": True}, "another": [1, 2]}
    api.post("/v1/messages").respond(201, json=body)

    result = client.messages.send(title="t", message="m")

    assert result == SentMessage.from_dict(SENT_MESSAGE)


def test_unknown_fields_in_nested_objects_are_ignored() -> None:
    action = {"type": "view", "label": "l", "value": "v", "icon": "i"}
    body = {
        "data": [message("m1", surprise="x", actions=[action])],
        "meta": {"total": 1, "has_more": False, "next_offset": 1, "cursor": "abc"},
        "links": {},
    }

    parsed = MessagePage.from_dict(body)

    assert parsed.data[0].actions[0].value == "v"
    assert parsed.meta.total == 1


def test_missing_optional_fields_become_none_or_empty() -> None:
    minimal = {
        "tid": "t",
        "title": "x",
        "message": "y",
        "priority": 0,
        "created_at": "04.01.2025 09:12:08",
    }

    sent = SentMessage.from_dict(minimal)

    assert sent.application is None
    assert sent.device is None
    assert sent.actions == ()
    assert sent.attachment is None


def test_missing_required_fields_get_zero_values() -> None:
    parsed = Message.from_dict({"tid": "only"})

    assert parsed.tid == "only"
    assert parsed.title == ""
    assert parsed.priority == 0
    assert parsed.is_read is False


def test_nullable_fields() -> None:
    usage = MessageUsage.from_dict(
        {"used": 1, "limit": None, "unlimited": True, "rejected": 0, "resets_at": "x"}
    )
    webhook = Webhook.from_dict({"tid": "w", "default_level": None})

    assert usage.limit is None
    assert webhook.default_level is None
    assert webhook.is_active is None


def test_send_result_discriminated_by_scheduled_flag() -> None:
    assert isinstance(send_result_from_dict(SENT_MESSAGE), SentMessage)
    assert isinstance(send_result_from_dict(SCHEDULED_CREATED), ScheduledMessageCreated)
    assert isinstance(send_result_from_dict({**SENT_MESSAGE, "scheduled": False}), SentMessage)


def test_models_are_frozen() -> None:
    sent = SentMessage.from_dict(SENT_MESSAGE)

    with pytest.raises(dataclasses.FrozenInstanceError):
        sent.title = "changed"  # type: ignore[misc]


def test_non_object_body_is_tolerated(api: respx.MockRouter, client: PocketAlert) -> None:
    api.get("/v1/devices").respond(200, json={"unexpected": "object"})
    api.get("/v1/messages/usage").respond(200, json=[1, 2])

    assert client.devices.list() == []
    assert client.messages.usage().used == 0


def test_message_question() -> None:
    parsed = Message.from_dict(
        {
            "tid": "m",
            "question": {
                "tid": "q1",
                "status": "answered",
                "answer": {"option": "approve", "label": "Approve", "text": None},
                "answered_at": "2026-12-26T10:00:00Z",
                "expires_at": "2026-12-26T11:00:00Z",
            },
        }
    )
    assert parsed.question is not None
    assert parsed.question.tid == "q1"
    assert parsed.question.answer is not None
    assert parsed.question.answer.option == "approve"
    assert Message.from_dict({"tid": "m"}).question is None


def test_application_default_level() -> None:
    assert Application.from_dict({"tid": "a", "default_level": -1}).default_level == -1
    assert Application.from_dict({"tid": "a", "default_level": None}).default_level is None
