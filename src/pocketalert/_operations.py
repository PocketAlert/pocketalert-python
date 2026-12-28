"""Request builders for every operation, shared by the sync and async resources.

Builders take every argument explicitly (no defaults) so the public resource methods
remain the single place that defines defaults.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable, Mapping
from typing import TypeAlias
from urllib.parse import quote

from ._base import (
    APIRequest,
    Timeout,
    ignore_body,
    list_parser,
    model_parser,
)
from ._encoding import (
    check_level,
    compact,
    encode_actions,
    encode_actions_template,
    encode_delay,
    encode_question_options,
    encode_seconds,
    encode_send_at,
    form_value,
    image_upload,
    level_to_int,
)
from .models import (
    Action,
    ApiKey,
    ApiKeyCreated,
    Application,
    Device,
    Message,
    MessagePage,
    MessageStat,
    MessageUsage,
    Question,
    ScheduledMessage,
    SendResult,
    Webhook,
    WebhookHistory,
    send_result_from_dict,
)
from .types import (
    ActionParam,
    Delay,
    ImageInput,
    Level,
    QuestionOptionParam,
    QuestionStatus,
    ScheduledStatusFilter,
    Seconds,
    SendAt,
    SortOrder,
    WebhookRequestStatus,
)

ActionsInput: TypeAlias = Iterable[Action | ActionParam]
QuestionOptionsInput: TypeAlias = Iterable[str | QuestionOptionParam]

# Long-polls hold the connection for `wait` seconds; the extra margin covers the push
# send and network latency so the client does not time out a request the server will answer.
LONG_POLL_MARGIN = 15.0


def _query(values: Mapping[str, str | int | None]) -> dict[str, str | int]:
    return {key: value for key, value in values.items() if value is not None}


def _path(template: str, tid: str) -> str:
    if not isinstance(tid, str) or not tid:
        raise ValueError(f"tid must be a non-empty string, got {tid!r}")
    # URL normalization drops dot segments, so such a tid would address the whole collection.
    if tid in (".", ".."):
        raise ValueError(f"invalid tid: {tid!r}")
    return template.format(tid=quote(tid, safe=""))


# messages


def send_message(
    *,
    title: str,
    message: str,
    application_id: str | None,
    device_id: str | None,
    level: Level | None,
    actions: ActionsInput | None,
    send_at: SendAt | None,
    delay: Delay | None,
    image: ImageInput | None,
    image_filename: str | None,
    idempotency_key: str | None,
    timeout: Timeout | None,
) -> APIRequest[SendResult]:
    fields = compact(
        {
            "title": title,
            "message": message,
            "application_id": application_id,
            "device_id": device_id,
            "level": check_level(level),
            "actions": encode_actions(actions),
            "send_at": encode_send_at(send_at),
            "delay": encode_delay(delay),
        }
    )
    headers = {"Idempotency-Key": idempotency_key or str(uuid.uuid4())}
    parse = model_parser(send_result_from_dict)

    if image is None or isinstance(image, str):
        if image is not None:
            fields["image"] = image
        return APIRequest(
            "POST", "/v1/messages", parse, json_body=fields, headers=headers, timeout=timeout
        )
    return APIRequest(
        "POST",
        "/v1/messages",
        parse,
        form={key: form_value(value) for key, value in fields.items()},
        files={"image": image_upload(image, image_filename)},
        headers=headers,
        timeout=timeout,
    )


def list_messages(
    *,
    offset: int | None,
    size: int | None,
    sort: SortOrder | None,
    device_id: str | None,
    timeout: Timeout | None,
) -> APIRequest[MessagePage]:
    return APIRequest(
        "GET",
        "/v2/messages",
        model_parser(MessagePage.from_dict),
        params=_query({"offset": offset, "size": size, "sort": sort, "tid": device_id}),
        timeout=timeout,
    )


def next_offset(page: MessagePage, current_offset: int) -> int | None:
    """Offset of the page after ``page``, or ``None`` when paging is done."""
    meta = page.meta
    if not meta.has_more or not page.data or meta.next_offset <= current_offset:
        return None
    return meta.next_offset


def get_message(tid: str, *, timeout: Timeout | None) -> APIRequest[Message]:
    return APIRequest(
        "GET", _path("/v1/messages/{tid}", tid), model_parser(Message.from_dict), timeout=timeout
    )


def delete_message(tid: str, *, timeout: Timeout | None) -> APIRequest[None]:
    path = _path("/v1/messages/{tid}", tid)
    # DELETE /v1/messages/bulk deletes every message on the account, and the server redirects
    # the same path with a slash at the end to it.
    if any(part.strip() == "bulk" for part in tid.split("/")):
        raise ValueError("'bulk' is not a message tid")
    return APIRequest("DELETE", path, ignore_body, timeout=timeout)


def mark_message_read(tid: str, *, timeout: Timeout | None) -> APIRequest[None]:
    return APIRequest(
        "PUT",
        _path("/v1/messages/{tid}", tid),
        ignore_body,
        json_body={"is_read": True},
        timeout=timeout,
    )


def mark_all_messages_read(*, timeout: Timeout | None) -> APIRequest[None]:
    return APIRequest("PUT", "/v1/messages/read-all", ignore_body, timeout=timeout)


def message_stats(*, timeout: Timeout | None) -> APIRequest[list[MessageStat]]:
    return APIRequest(
        "GET", "/v1/messages/stat", list_parser(MessageStat.from_dict), timeout=timeout
    )


def message_usage(*, timeout: Timeout | None) -> APIRequest[MessageUsage]:
    return APIRequest(
        "GET", "/v1/messages/usage", model_parser(MessageUsage.from_dict), timeout=timeout
    )


# scheduled messages


def list_scheduled_messages(
    *, status: ScheduledStatusFilter | None, timeout: Timeout | None
) -> APIRequest[list[ScheduledMessage]]:
    return APIRequest(
        "GET",
        "/v1/messages/scheduled",
        list_parser(ScheduledMessage.from_dict),
        params=_query({"status": status}),
        timeout=timeout,
    )


def cancel_scheduled_message(tid: str, *, timeout: Timeout | None) -> APIRequest[None]:
    return APIRequest(
        "DELETE", _path("/v1/messages/scheduled/{tid}", tid), ignore_body, timeout=timeout
    )


# applications


def list_applications(*, timeout: Timeout | None) -> APIRequest[list[Application]]:
    return APIRequest(
        "GET", "/v1/applications", list_parser(Application.from_dict), timeout=timeout
    )


def get_application(tid: str, *, timeout: Timeout | None) -> APIRequest[Application]:
    return APIRequest(
        "GET",
        _path("/v1/applications/{tid}", tid),
        model_parser(Application.from_dict),
        timeout=timeout,
    )


def _application_body(
    *,
    name: str | None,
    description: str | None,
    color: str | None,
    icon: str | None,
    default_level: Level | None,
    is_active: bool | None,
) -> dict[str, object]:
    return compact(
        {
            "name": name,
            "description": description,
            "color": color,
            "icon": icon,
            "default_level": level_to_int(default_level),
            "is_active": is_active,
        }
    )


def create_application(
    *,
    name: str,
    description: str | None,
    color: str | None,
    icon: str | None,
    default_level: Level | None,
    is_active: bool | None,
    timeout: Timeout | None,
) -> APIRequest[Application]:
    body = _application_body(
        name=name,
        description=description,
        color=color,
        icon=icon,
        default_level=default_level,
        is_active=is_active,
    )
    return APIRequest(
        "POST",
        "/v1/applications",
        model_parser(Application.from_dict),
        json_body=body,
        timeout=timeout,
    )


def update_application(
    tid: str,
    *,
    name: str | None,
    description: str | None,
    color: str | None,
    icon: str | None,
    default_level: Level | None,
    is_active: bool | None,
    timeout: Timeout | None,
) -> APIRequest[None]:
    body = _application_body(
        name=name,
        description=description,
        color=color,
        icon=icon,
        default_level=default_level,
        is_active=is_active,
    )
    return APIRequest(
        "PUT", _path("/v1/applications/{tid}", tid), ignore_body, json_body=body, timeout=timeout
    )


def delete_application(tid: str, *, timeout: Timeout | None) -> APIRequest[None]:
    return APIRequest("DELETE", _path("/v1/applications/{tid}", tid), ignore_body, timeout=timeout)


# devices


def list_devices(*, timeout: Timeout | None) -> APIRequest[list[Device]]:
    return APIRequest("GET", "/v1/devices", list_parser(Device.from_dict), timeout=timeout)


def get_device(tid: str, *, timeout: Timeout | None) -> APIRequest[Device]:
    return APIRequest(
        "GET", _path("/v1/devices/tid/{tid}", tid), model_parser(Device.from_dict), timeout=timeout
    )


def update_device(tid: str, *, name: str, timeout: Timeout | None) -> APIRequest[None]:
    return APIRequest(
        "PUT",
        _path("/v1/devices/{tid}", tid),
        ignore_body,
        json_body={"name": name},
        timeout=timeout,
    )


def delete_device(tid: str, *, timeout: Timeout | None) -> APIRequest[None]:
    return APIRequest("DELETE", _path("/v1/devices/{tid}", tid), ignore_body, timeout=timeout)


# webhooks


def list_webhooks(*, timeout: Timeout | None) -> APIRequest[list[Webhook]]:
    return APIRequest("GET", "/v1/webhooks", list_parser(Webhook.from_dict), timeout=timeout)


def get_webhook(tid: str, *, timeout: Timeout | None) -> APIRequest[Webhook]:
    return APIRequest(
        "GET", _path("/v1/webhooks/{tid}", tid), model_parser(Webhook.from_dict), timeout=timeout
    )


def create_webhook(
    *,
    name: str,
    message: str,
    url: str | None,
    application_id: str | None,
    device_id: str | None,
    default_level: Level | None,
    actions: str | ActionsInput | None,
    timeout: Timeout | None,
) -> APIRequest[Webhook]:
    body = compact(
        {
            "name": name,
            "message": message,
            "url": url,
            "application_id": application_id,
            "device_id": device_id,
            "default_level": level_to_int(default_level),
            "actions": encode_actions_template(actions),
        }
    )
    return APIRequest(
        "POST", "/v1/webhooks", model_parser(Webhook.from_dict), json_body=body, timeout=timeout
    )


def update_webhook(
    tid: str,
    *,
    name: str,
    message: str,
    url: str | None,
    application_id: str | None,
    device_id: str | None,
    actions: str | ActionsInput | None,
    is_active: bool | None,
    timeout: Timeout | None,
) -> APIRequest[None]:
    body = compact(
        {
            "name": name,
            "message": message,
            "url": url,
            "application_id": application_id,
            "device_id": device_id,
            "actions": encode_actions_template(actions),
            "is_active": is_active,
        }
    )
    return APIRequest(
        "PUT", _path("/v1/webhooks/{tid}", tid), ignore_body, json_body=body, timeout=timeout
    )


def delete_webhook(tid: str, *, timeout: Timeout | None) -> APIRequest[None]:
    return APIRequest("DELETE", _path("/v1/webhooks/{tid}", tid), ignore_body, timeout=timeout)


def webhook_history(
    tid: str,
    *,
    page: int | None,
    per: int | None,
    status: WebhookRequestStatus | None,
    timeout: Timeout | None,
) -> APIRequest[WebhookHistory]:
    return APIRequest(
        "GET",
        _path("/v1/webhooks/{tid}/history", tid),
        model_parser(WebhookHistory.from_dict),
        params=_query({"page": page, "per": per, "status": status}),
        timeout=timeout,
    )


# api keys


def list_api_keys(*, timeout: Timeout | None) -> APIRequest[list[ApiKey]]:
    return APIRequest("GET", "/v1/apikeys", list_parser(ApiKey.from_dict), timeout=timeout)


def create_api_key(*, name: str, timeout: Timeout | None) -> APIRequest[ApiKeyCreated]:
    return APIRequest(
        "POST",
        "/v1/apikeys",
        model_parser(ApiKeyCreated.from_dict),
        json_body={"name": name},
        timeout=timeout,
    )


def delete_api_key(tid: str, *, timeout: Timeout | None) -> APIRequest[None]:
    return APIRequest("DELETE", _path("/v1/apikeys/{tid}", tid), ignore_body, timeout=timeout)


# questions (approvals)


def _long_poll_timeout(wait: int | None, timeout: Timeout | None) -> Timeout | None:
    if timeout is not None or not wait:
        return timeout
    return wait + LONG_POLL_MARGIN


def create_question(
    *,
    question: str,
    title: str | None,
    details: str | None,
    options: QuestionOptionsInput | None,
    allow_text: bool | None,
    text_placeholder: str | None,
    default_answer: str | None,
    timeout: Seconds | None,
    wait: Seconds | None,
    application_id: str | None,
    device_id: str | None,
    level: Level | None,
    callback_url: str | None,
    request_timeout: Timeout | None,
) -> APIRequest[Question]:
    wait_seconds = encode_seconds("wait", wait)
    body = compact(
        {
            "question": question,
            "title": title,
            "details": details,
            "options": encode_question_options(options),
            "allow_text": allow_text,
            "text_placeholder": text_placeholder,
            "default_answer": default_answer,
            "timeout": encode_seconds("timeout", timeout),
            "wait": wait_seconds,
            "application_id": application_id,
            "device_id": device_id,
            "level": check_level(level),
            "callback_url": callback_url,
        }
    )
    return APIRequest(
        "POST",
        "/v1/ask",
        model_parser(Question.from_dict),
        json_body=body,
        timeout=_long_poll_timeout(wait_seconds, request_timeout),
    )


def get_question(
    tid: str, *, wait: Seconds | None, timeout: Timeout | None
) -> APIRequest[Question]:
    wait_seconds = encode_seconds("wait", wait)
    return APIRequest(
        "GET",
        _path("/v1/ask/{tid}", tid),
        model_parser(Question.from_dict),
        params=_query({"wait": wait_seconds}),
        timeout=_long_poll_timeout(wait_seconds, timeout),
    )


def list_questions(
    *, status: QuestionStatus | None, timeout: Timeout | None
) -> APIRequest[list[Question]]:
    return APIRequest(
        "GET",
        "/v1/ask",
        list_parser(Question.from_dict),
        params=_query({"status": status}),
        timeout=timeout,
    )


def cancel_question(tid: str, *, timeout: Timeout | None) -> APIRequest[Question]:
    return APIRequest(
        "POST",
        _path("/v1/ask/{tid}/cancel", tid),
        model_parser(Question.from_dict),
        timeout=timeout,
    )
