"""Types accepted as request parameters."""

from __future__ import annotations

import os
from datetime import datetime, timedelta
from typing import IO, Literal, TypeAlias, TypedDict

__all__ = [
    "ActionParam",
    "ActionType",
    "Delay",
    "ImageInput",
    "Level",
    "LevelName",
    "QuestionOptionParam",
    "QuestionStatus",
    "ScheduledStatusFilter",
    "Seconds",
    "SendAt",
    "SortOrder",
    "WebhookRequestStatus",
]

LevelName: TypeAlias = Literal["silent", "low", "default", "high", "critical"]
Level: TypeAlias = LevelName | int
"""A level name or an integer from -2 (silent) to 2 (critical)."""

ActionType: TypeAlias = Literal["view", "http", "copy"]
SortOrder: TypeAlias = Literal["asc", "desc"]
ScheduledStatusFilter: TypeAlias = Literal[
    "all", "pending", "sending", "sent", "canceled", "failed"
]
WebhookRequestStatus: TypeAlias = Literal["success", "error"]
QuestionStatus: TypeAlias = Literal["pending", "answered", "expired", "cancelled"]

Seconds: TypeAlias = int | timedelta
"""Whole seconds, or a timedelta (truncated to whole seconds)."""

SendAt: TypeAlias = datetime | str | int
"""Aware datetime (sent as RFC 3339), naive datetime (``YYYY-MM-DD HH:MM`` in the account
timezone), a string passed through as-is, or Unix seconds."""

Delay: TypeAlias = str | int | timedelta
"""A duration string such as ``"30m"``, ``"2h"`` or ``"1h30m"`` (there is no day unit),
integer seconds, or a timedelta."""

ImageInput: TypeAlias = str | bytes | bytearray | os.PathLike[str] | IO[bytes]
"""A ``str`` (http(s) URL, data URL or base64) is sent in the JSON body. Bytes, a path-like
object or a binary file object is uploaded as ``multipart/form-data``."""


class ActionParam(TypedDict):
    """A notification action button. At most three per message."""

    type: ActionType
    label: str
    value: str


class _QuestionOptionRequired(TypedDict):
    label: str


class QuestionOptionParam(_QuestionOptionRequired, total=False):
    """A question button. ``id`` is reported as ``answer.option`` and defaults to the label.

    ``auth`` requires unlocking the phone to press it; ``destructive`` shows it in red.
    """

    id: str
    auth: bool
    destructive: bool
