from __future__ import annotations

import email
import email.policy
import json
from typing import Any

import httpx

BASE_URL = "https://api.test"
API_KEY = "test-key"


def json_body(request: httpx.Request) -> Any:
    return json.loads(request.read())


def multipart(request: httpx.Request) -> tuple[dict[str, str], dict[str, tuple[str, str, bytes]]]:
    """Split a multipart request into text fields and ``{name: (filename, type, bytes)}``."""
    head = f"Content-Type: {request.headers['content-type']}\r\n\r\n".encode()
    parsed = email.message_from_bytes(head + request.read(), policy=email.policy.HTTP)
    fields: dict[str, str] = {}
    files: dict[str, tuple[str, str, bytes]] = {}
    for part in parsed.iter_parts():
        name = part.get_param("name", header="content-disposition")
        payload = part.get_payload(decode=True)
        filename = part.get_filename()
        if filename is not None:
            files[str(name)] = (filename, part.get_content_type(), payload)
        else:
            fields[str(name)] = payload.decode()
    return fields, files
