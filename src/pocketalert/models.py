"""Response models.

Every model is an immutable dataclass whose fields carry the API's wire names.
``from_dict`` is lenient: unknown keys are ignored so newer API versions do not break
older SDKs, and missing keys become ``None`` (optional fields) or a zero value.

``created_at`` and ``deliver_at`` are display strings (``DD.MM.YYYY HH:MM:SS`` in the
account timezone) and are kept as strings; ``*_utc`` and ``resets_at`` are RFC 3339 strings.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, TypeAlias, TypeVar

__all__ = [
    "Action",
    "ApiKey",
    "ApiKeyCreated",
    "Application",
    "Attachment",
    "Device",
    "Message",
    "MessagePage",
    "MessagePageMeta",
    "MessageStat",
    "MessageUsage",
    "Question",
    "QuestionAnswer",
    "QuestionOption",
    "ScheduledMessage",
    "ScheduledMessageCreated",
    "SendResult",
    "SentMessage",
    "Webhook",
    "WebhookHistory",
    "WebhookRequest",
    "WebhookSummary",
]

_T = TypeVar("_T")
_Data: TypeAlias = Mapping[str, Any]


def _mapping(value: object) -> _Data:
    return value if isinstance(value, Mapping) else {}


def _opt_str(data: _Data, key: str) -> str | None:
    value = data.get(key)
    if isinstance(value, str):
        return value
    if isinstance(value, (bool, int, float)):
        return str(value)
    return None


def _str(data: _Data, key: str) -> str:
    return _opt_str(data, key) or ""


def _opt_int(data: _Data, key: str) -> int | None:
    value = data.get(key)
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str):
        try:
            return int(value)
        except ValueError:
            return None
    return None


def _int(data: _Data, key: str) -> int:
    return _opt_int(data, key) or 0


def _opt_bool(data: _Data, key: str) -> bool | None:
    value = data.get(key)
    return value if isinstance(value, bool) else None


def _bool(data: _Data, key: str) -> bool:
    return _opt_bool(data, key) or False


def _items(data: _Data, key: str, parse: Callable[[_Data], _T]) -> tuple[_T, ...]:
    value = data.get(key)
    if not isinstance(value, list):
        return ()
    return tuple(parse(item) for item in value if isinstance(item, Mapping))


def _opt_obj(data: _Data, key: str, parse: Callable[[_Data], _T]) -> _T | None:
    value = data.get(key)
    return parse(value) if isinstance(value, Mapping) else None


def _str_map(data: _Data, key: str) -> dict[str, str] | None:
    value = data.get(key)
    if not isinstance(value, Mapping):
        return None
    return {str(k): v if isinstance(v, str) else str(v) for k, v in value.items()}


@dataclass(frozen=True, slots=True, kw_only=True)
class Action:
    """Notification action button.

    ``type`` is ``view`` (open a URL), ``http`` (background request described by a JSON
    string in ``value``) or ``copy`` (copy ``value``).
    """

    type: str
    label: str
    value: str

    @classmethod
    def from_dict(cls, data: _Data) -> Action:
        data = _mapping(data)
        return cls(type=_str(data, "type"), label=_str(data, "label"), value=_str(data, "value"))

    def to_dict(self) -> dict[str, str]:
        return {"type": self.type, "label": self.label, "value": self.value}


@dataclass(frozen=True, slots=True, kw_only=True)
class Attachment:
    tid: str
    file_name: str
    content_type: str
    file_size: int
    link: str | None = None

    @classmethod
    def from_dict(cls, data: _Data) -> Attachment:
        data = _mapping(data)
        return cls(
            tid=_str(data, "tid"),
            file_name=_str(data, "file_name"),
            content_type=_str(data, "content_type"),
            file_size=_int(data, "file_size"),
            link=_opt_str(data, "link"),
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class SentMessage:
    """Message accepted for immediate delivery."""

    tid: str
    title: str
    message: str
    priority: int
    created_at: str
    application: str | None = None
    device: str | None = None
    actions: tuple[Action, ...] = ()
    attachment: Attachment | None = None

    @classmethod
    def from_dict(cls, data: _Data) -> SentMessage:
        data = _mapping(data)
        return cls(
            tid=_str(data, "tid"),
            title=_str(data, "title"),
            message=_str(data, "message"),
            priority=_int(data, "priority"),
            created_at=_str(data, "created_at"),
            application=_opt_str(data, "application"),
            device=_opt_str(data, "device"),
            actions=_items(data, "actions", Action.from_dict),
            attachment=_opt_obj(data, "attachment", Attachment.from_dict),
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class ScheduledMessageCreated:
    """Message stored for delayed delivery (``send_at`` or ``delay`` in the future)."""

    tid: str
    scheduled: bool
    status: str
    title: str
    message: str
    priority: int
    deliver_at: str
    deliver_at_utc: str
    tz: str
    application: str | None = None
    device: str | None = None
    actions: tuple[Action, ...] = ()
    attachment: Attachment | None = None

    @classmethod
    def from_dict(cls, data: _Data) -> ScheduledMessageCreated:
        data = _mapping(data)
        return cls(
            tid=_str(data, "tid"),
            scheduled=_bool(data, "scheduled"),
            status=_str(data, "status"),
            title=_str(data, "title"),
            message=_str(data, "message"),
            priority=_int(data, "priority"),
            deliver_at=_str(data, "deliver_at"),
            deliver_at_utc=_str(data, "deliver_at_utc"),
            tz=_str(data, "tz"),
            application=_opt_str(data, "application"),
            device=_opt_str(data, "device"),
            actions=_items(data, "actions", Action.from_dict),
            attachment=_opt_obj(data, "attachment", Attachment.from_dict),
        )


SendResult: TypeAlias = SentMessage | ScheduledMessageCreated


def send_result_from_dict(data: _Data) -> SendResult:
    data = _mapping(data)
    if data.get("scheduled") is True:
        return ScheduledMessageCreated.from_dict(data)
    return SentMessage.from_dict(data)


@dataclass(frozen=True, slots=True, kw_only=True)
class Message:
    tid: str
    title: str
    message: str
    application: str
    device: str
    is_read: bool
    priority: int
    was_scheduled: bool
    created_at: str
    actions: tuple[Action, ...] = ()
    attachment: Attachment | None = None
    question: MessageQuestion | None = None

    @classmethod
    def from_dict(cls, data: _Data) -> Message:
        data = _mapping(data)
        return cls(
            tid=_str(data, "tid"),
            title=_str(data, "title"),
            message=_str(data, "message"),
            application=_str(data, "application"),
            device=_str(data, "device"),
            is_read=_bool(data, "is_read"),
            priority=_int(data, "priority"),
            was_scheduled=_bool(data, "was_scheduled"),
            created_at=_str(data, "created_at"),
            actions=_items(data, "actions", Action.from_dict),
            attachment=_opt_obj(data, "attachment", Attachment.from_dict),
            question=_opt_obj(data, "question", MessageQuestion.from_dict),
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class MessagePageMeta:
    total: int
    has_more: bool
    next_offset: int

    @classmethod
    def from_dict(cls, data: _Data) -> MessagePageMeta:
        data = _mapping(data)
        return cls(
            total=_int(data, "total"),
            has_more=_bool(data, "has_more"),
            next_offset=_int(data, "next_offset"),
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class MessagePage:
    data: tuple[Message, ...]
    meta: MessagePageMeta

    @classmethod
    def from_dict(cls, data: _Data) -> MessagePage:
        data = _mapping(data)
        return cls(
            data=_items(data, "data", Message.from_dict),
            meta=MessagePageMeta.from_dict(_mapping(data.get("meta"))),
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class MessageStat:
    """Message count for one day (``YYYY-MM-DD``, account timezone)."""

    date: str
    count: int

    @classmethod
    def from_dict(cls, data: _Data) -> MessageStat:
        data = _mapping(data)
        return cls(date=_str(data, "date"), count=_int(data, "count"))


@dataclass(frozen=True, slots=True, kw_only=True)
class MessageUsage:
    """Today's usage against the daily message limit. ``limit`` is ``None`` when unlimited."""

    used: int
    limit: int | None
    unlimited: bool
    rejected: int
    resets_at: str

    @classmethod
    def from_dict(cls, data: _Data) -> MessageUsage:
        data = _mapping(data)
        return cls(
            used=_int(data, "used"),
            limit=_opt_int(data, "limit"),
            unlimited=_bool(data, "unlimited"),
            rejected=_int(data, "rejected"),
            resets_at=_str(data, "resets_at"),
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class ScheduledMessage:
    """``status`` is one of ``pending``, ``sending``, ``sent``, ``canceled``, ``failed``."""

    tid: str
    title: str
    message: str
    priority: int
    status: str
    deliver_at: str
    deliver_at_utc: str
    tz: str
    application: str
    device: str
    created_at: str
    actions: tuple[Action, ...] = ()

    @classmethod
    def from_dict(cls, data: _Data) -> ScheduledMessage:
        data = _mapping(data)
        return cls(
            tid=_str(data, "tid"),
            title=_str(data, "title"),
            message=_str(data, "message"),
            priority=_int(data, "priority"),
            status=_str(data, "status"),
            deliver_at=_str(data, "deliver_at"),
            deliver_at_utc=_str(data, "deliver_at_utc"),
            tz=_str(data, "tz"),
            application=_str(data, "application"),
            device=_str(data, "device"),
            created_at=_str(data, "created_at"),
            actions=_items(data, "actions", Action.from_dict),
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class Application:
    tid: str
    name: str
    color: str
    is_active: bool
    created_at: str
    default_level: int | None = None

    @classmethod
    def from_dict(cls, data: _Data) -> Application:
        data = _mapping(data)
        return cls(
            tid=_str(data, "tid"),
            name=_str(data, "name"),
            color=_str(data, "color"),
            is_active=_bool(data, "is_active"),
            created_at=_str(data, "created_at"),
            default_level=_opt_int(data, "default_level"),
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class Device:
    tid: str
    serial_number: str
    name: str
    is_active: bool
    created_at: str

    @classmethod
    def from_dict(cls, data: _Data) -> Device:
        data = _mapping(data)
        return cls(
            tid=_str(data, "tid"),
            serial_number=_str(data, "serial_number"),
            name=_str(data, "name"),
            is_active=_bool(data, "is_active"),
            created_at=_str(data, "created_at"),
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class Webhook:
    """Webhook receiver; third-party services post JSON to ``https://p4a.me/wh/{url}``.

    ``actions`` is the JSON-encoded actions template (empty when none).
    ``default_level`` is only returned by ``get``; ``is_active`` is absent from ``create``.
    """

    tid: str
    name: str
    url: str
    application_tid: str
    device_tid: str
    message: str
    actions: str
    created_at: str
    default_level: int | None = None
    is_active: bool | None = None

    @classmethod
    def from_dict(cls, data: _Data) -> Webhook:
        data = _mapping(data)
        return cls(
            tid=_str(data, "tid"),
            name=_str(data, "name"),
            url=_str(data, "url"),
            application_tid=_str(data, "application_tid"),
            device_tid=_str(data, "device_tid"),
            message=_str(data, "message"),
            actions=_str(data, "actions"),
            created_at=_str(data, "created_at"),
            default_level=_opt_int(data, "default_level"),
            is_active=_opt_bool(data, "is_active"),
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class WebhookRequest:
    """One inbound request recorded for a webhook. ``status`` is ``success`` or ``error``."""

    id: int | None = None
    method: str | None = None
    source_ip: str | None = None
    content_type: str | None = None
    query: str | None = None
    headers: dict[str, str] | None = None
    body: str | None = None
    size: int | None = None
    status: str | None = None
    error_code: str | None = None
    rendered_message: str | None = None
    message_tid: str | None = None
    priority: int | None = None
    duration_ms: int | None = None
    created_at: str | None = None

    @classmethod
    def from_dict(cls, data: _Data) -> WebhookRequest:
        data = _mapping(data)
        return cls(
            id=_opt_int(data, "id"),
            method=_opt_str(data, "method"),
            source_ip=_opt_str(data, "source_ip"),
            content_type=_opt_str(data, "content_type"),
            query=_opt_str(data, "query"),
            headers=_str_map(data, "headers"),
            body=_opt_str(data, "body"),
            size=_opt_int(data, "size"),
            status=_opt_str(data, "status"),
            error_code=_opt_str(data, "error_code"),
            rendered_message=_opt_str(data, "rendered_message"),
            message_tid=_opt_str(data, "message_tid"),
            priority=_opt_int(data, "priority"),
            duration_ms=_opt_int(data, "duration_ms"),
            created_at=_opt_str(data, "created_at"),
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class WebhookSummary:
    tid: str | None = None
    name: str | None = None
    url: str | None = None
    is_active: bool | None = None

    @classmethod
    def from_dict(cls, data: _Data) -> WebhookSummary:
        data = _mapping(data)
        return cls(
            tid=_opt_str(data, "tid"),
            name=_opt_str(data, "name"),
            url=_opt_str(data, "url"),
            is_active=_opt_bool(data, "is_active"),
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class WebhookHistory:
    """A page of recorded requests. ``retention_days`` is 0 when unlimited."""

    requests: tuple[WebhookRequest, ...]
    total: int
    page: int
    per: int
    retention_days: int
    webhook: WebhookSummary

    @classmethod
    def from_dict(cls, data: _Data) -> WebhookHistory:
        data = _mapping(data)
        return cls(
            requests=_items(data, "requests", WebhookRequest.from_dict),
            total=_int(data, "total"),
            page=_int(data, "page"),
            per=_int(data, "per"),
            retention_days=_int(data, "retention_days"),
            webhook=WebhookSummary.from_dict(_mapping(data.get("webhook"))),
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class ApiKey:
    """``token`` is the plaintext API key."""

    tid: str
    name: str
    token: str
    is_active: bool
    created_at: str

    @classmethod
    def from_dict(cls, data: _Data) -> ApiKey:
        data = _mapping(data)
        return cls(
            tid=_str(data, "tid"),
            name=_str(data, "name"),
            token=_str(data, "token"),
            is_active=_bool(data, "is_active"),
            created_at=_str(data, "created_at"),
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class ApiKeyCreated:
    """``token`` is the plaintext API key."""

    tid: str
    name: str
    token: str

    @classmethod
    def from_dict(cls, data: _Data) -> ApiKeyCreated:
        data = _mapping(data)
        return cls(tid=_str(data, "tid"), name=_str(data, "name"), token=_str(data, "token"))


@dataclass(frozen=True, slots=True, kw_only=True)
class QuestionOption:
    """A button of a question; ``id`` is what ``answer.option`` reports."""

    id: str
    label: str

    @classmethod
    def from_dict(cls, data: _Data) -> QuestionOption:
        data = _mapping(data)
        return cls(id=_str(data, "id"), label=_str(data, "label"))


@dataclass(frozen=True, slots=True, kw_only=True)
class QuestionAnswer:
    """``option`` is the pressed option id, ``text`` the text reply (either may be ``None``).

    ``default`` is true when the question expired and ``default_answer`` was applied.
    """

    option: str | None
    label: str | None
    text: str | None
    default: bool = False

    @classmethod
    def from_dict(cls, data: _Data) -> QuestionAnswer:
        data = _mapping(data)
        return cls(
            option=_opt_str(data, "option"),
            label=_opt_str(data, "label"),
            text=_opt_str(data, "text"),
            default=_bool(data, "default"),
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class MessageQuestion:
    """Outcome of the question a message carries (``Message.question``).

    Read it from here, not from the message text: whoever sends a message writes its text.
    ``tid`` is the question TID, for ``questions.get``.
    """

    tid: str
    status: str
    answer: QuestionAnswer | None
    answered_at: str | None
    expires_at: str

    @classmethod
    def from_dict(cls, data: _Data) -> MessageQuestion:
        data = _mapping(data)
        return cls(
            tid=_str(data, "tid"),
            status=_str(data, "status"),
            answer=_opt_obj(data, "answer", QuestionAnswer.from_dict),
            answered_at=_opt_str(data, "answered_at"),
            expires_at=_str(data, "expires_at"),
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class Question:
    """A question asked on the phone (approvals).

    ``status`` is ``pending``, ``answered``, ``expired`` or ``cancelled``. Unlike messages,
    ``created_at``, ``answered_at`` and ``expires_at`` are RFC 3339 strings.
    ``callback_secret`` is only returned by ``create`` when ``callback_url`` was given.
    """

    tid: str
    status: str
    question: str
    options: tuple[QuestionOption, ...]
    allow_text: bool
    answer: QuestionAnswer | None
    answered_at: str | None
    expires_at: str
    created_at: str
    message_tid: str
    default_answer: str | None = None
    callback_secret: str | None = None

    @classmethod
    def from_dict(cls, data: _Data) -> Question:
        data = _mapping(data)
        return cls(
            tid=_str(data, "tid"),
            status=_str(data, "status"),
            question=_str(data, "question"),
            options=_items(data, "options", QuestionOption.from_dict),
            allow_text=_bool(data, "allow_text"),
            answer=_opt_obj(data, "answer", QuestionAnswer.from_dict),
            answered_at=_opt_str(data, "answered_at"),
            expires_at=_str(data, "expires_at"),
            created_at=_str(data, "created_at"),
            message_tid=_str(data, "message_tid"),
            default_answer=_opt_str(data, "default_answer"),
            callback_secret=_opt_str(data, "callback_secret"),
        )
