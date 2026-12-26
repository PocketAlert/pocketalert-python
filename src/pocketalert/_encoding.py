"""Conversion of Python parameter values to their wire representation."""

from __future__ import annotations

import json
import mimetypes
import os
from collections.abc import Iterable, Mapping
from datetime import datetime, timedelta
from pathlib import Path

from .models import Action
from .types import ActionParam, Delay, ImageInput, Level, QuestionOptionParam, Seconds, SendAt

LEVEL_VALUES: Mapping[str, int] = {
    "silent": -2,
    "low": -1,
    "default": 0,
    "high": 1,
    "critical": 2,
}

DEFAULT_IMAGE_FILENAME = "image"
_IMAGE_SIGNATURES: tuple[tuple[bytes, str], ...] = (
    (b"\x89PNG\r\n\x1a\n", ".png"),
    (b"\xff\xd8\xff", ".jpg"),
    (b"GIF87a", ".gif"),
    (b"GIF89a", ".gif"),
)


def _dump_json(value: object) -> str:
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def compact(values: Mapping[str, object | None]) -> dict[str, object]:
    return {key: value for key, value in values.items() if value is not None}


def encode_send_at(value: SendAt | None) -> str | int | None:
    if value is None or isinstance(value, str):
        return value
    if isinstance(value, datetime):
        if value.tzinfo is None or value.utcoffset() is None:
            # The server reads offsetless times in the account timezone.
            return value.strftime("%Y-%m-%d %H:%M")
        return value.replace(microsecond=0).isoformat()
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    raise TypeError(f"send_at must be a datetime, str or int, not {type(value).__name__}")


def encode_delay(value: Delay | None) -> str | None:
    if value is None or isinstance(value, str):
        return value
    if isinstance(value, timedelta):
        return str(int(value.total_seconds()))
    if isinstance(value, int) and not isinstance(value, bool):
        return str(value)
    raise TypeError(f"delay must be a str, int or timedelta, not {type(value).__name__}")


def encode_seconds(name: str, value: Seconds | None) -> int | None:
    if value is None:
        return None
    if isinstance(value, timedelta):
        return int(value.total_seconds())
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    raise TypeError(f"{name} must be an int or timedelta, not {type(value).__name__}")


def encode_question_options(
    options: Iterable[str | QuestionOptionParam] | None,
) -> list[str | dict[str, object]] | None:
    if options is None:
        return None
    encoded: list[str | dict[str, object]] = []
    for option in options:
        if isinstance(option, str):
            encoded.append(option)
        else:
            encoded.append(
                compact(
                    {
                        "id": option.get("id"),
                        "label": option["label"],
                        "auth": option.get("auth"),
                        "destructive": option.get("destructive"),
                    }
                )
            )
    return encoded


def check_level(value: Level | None) -> Level | None:
    if isinstance(value, bool):
        raise TypeError("level must be a level name or an integer, not bool")
    return value


def level_to_int(value: Level | None) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool):
        raise TypeError("default_level must be a level name or an integer, not bool")
    if isinstance(value, int):
        return value
    try:
        return LEVEL_VALUES[value]
    except KeyError:
        names = ", ".join(LEVEL_VALUES)
        raise ValueError(f"Unknown level {value!r}; expected one of {names} or -2..2") from None


def encode_actions(actions: Iterable[Action | ActionParam] | None) -> list[dict[str, str]] | None:
    if actions is None:
        return None
    return [
        action.to_dict()
        if isinstance(action, Action)
        else {"type": action["type"], "label": action["label"], "value": action["value"]}
        for action in actions
    ]


def encode_actions_template(actions: str | Iterable[Action | ActionParam] | None) -> str | None:
    if actions is None or isinstance(actions, str):
        return actions
    return _dump_json(encode_actions(actions))


def form_value(value: object) -> str:
    if isinstance(value, str):
        return value
    return _dump_json(value)


def image_upload(image: ImageInput, filename: str | None) -> tuple[str, bytes, str]:
    """Read a binary image into memory so the request body can be replayed on retry."""
    name: str | None
    if isinstance(image, (bytes, bytearray, memoryview)):
        content = bytes(image)
        name = filename
    elif isinstance(image, os.PathLike):
        path = Path(image)
        content = path.read_bytes()
        name = filename or path.name
    else:
        read = getattr(image, "read", None)
        if isinstance(image, str) or not callable(read):
            raise TypeError(
                "image must be a str (URL, data URL or base64), bytes, a path or a binary "
                f"file, not {type(image).__name__}"
            )
        raw = read()
        if not isinstance(raw, bytes):
            raise TypeError("image file objects must be opened in binary mode ('rb')")
        content = raw
        file_name = getattr(image, "name", None)
        name = filename or (os.path.basename(file_name) if isinstance(file_name, str) else None)

    if not name:
        name = DEFAULT_IMAGE_FILENAME + _sniff_extension(content)
    content_type = mimetypes.guess_type(name)[0] or "application/octet-stream"
    return name, content, content_type


def _sniff_extension(content: bytes) -> str:
    for signature, extension in _IMAGE_SIGNATURES:
        if content.startswith(signature):
            return extension
    if content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return ".webp"
    return ""
