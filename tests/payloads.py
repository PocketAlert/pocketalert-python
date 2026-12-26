"""Response bodies shaped like the OpenAPI examples."""

from __future__ import annotations

from typing import Any

ACTION: dict[str, Any] = {"type": "view", "label": "Open", "value": "https://status.example.com"}

ATTACHMENT: dict[str, Any] = {
    "tid": "att1",
    "file_name": "chart.png",
    "content_type": "image/png",
    "file_size": 2048,
    "link": "https://files.example.com/chart.png",
}

SENT_MESSAGE: dict[str, Any] = {
    "tid": "zvtfxzk55fpqugz7ueslmse2a",
    "title": "Deploy finished",
    "message": "v1.4.2 is live",
    "priority": 1,
    "application": "Production API",
    "device": "Work iPhone",
    "actions": [ACTION],
    "created_at": "04.01.2025 09:12:08",
}

SCHEDULED_CREATED: dict[str, Any] = {
    "tid": "sched1",
    "scheduled": True,
    "status": "pending",
    "title": "Reminder",
    "message": "Stand-up",
    "priority": 0,
    "deliver_at": "01.10.2026 11:00:00",
    "deliver_at_utc": "2026-10-01T09:00:00Z",
    "tz": "Europe/Berlin",
}


def message(tid: str = "m1", **overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "tid": tid,
        "title": "Title",
        "message": "Body",
        "application": "",
        "device": "All devices",
        "is_read": False,
        "priority": 0,
        "was_scheduled": False,
        "created_at": "04.01.2025 09:12:08",
    }
    body.update(overrides)
    return body


def page(data: list[dict[str, Any]], *, total: int, has_more: bool, next_offset: int) -> dict:
    return {
        "data": data,
        "meta": {"total": total, "has_more": has_more, "next_offset": next_offset},
    }


SCHEDULED_MESSAGE: dict[str, Any] = {
    "tid": "sched1",
    "title": "Reminder",
    "message": "Stand-up",
    "priority": 0,
    "status": "pending",
    "deliver_at": "01.10.2026 11:00:00",
    "deliver_at_utc": "2026-10-01T09:00:00Z",
    "tz": "Europe/Berlin",
    "application": "",
    "device": "",
    "created_at": "24.09.2026 10:00:00",
}

APPLICATION: dict[str, Any] = {
    "tid": "app1",
    "name": "Production API",
    "color": "#FF5733",
    "default_level": 1,
    "is_active": True,
    "created_at": "04.01.2025 09:12:08",
}

DEVICE: dict[str, Any] = {
    "tid": "dev1",
    "serial_number": "abc123",
    "name": "Work iPhone",
    "is_active": True,
    "created_at": "04.01.2025 09:12:08",
}

WEBHOOK: dict[str, Any] = {
    "tid": "wh1",
    "name": "Grafana",
    "url": "grafana-alerts",
    "application_tid": "app1",
    "device_tid": "all",
    "message": "%title%: %message%",
    "actions": "",
    "default_level": 1,
    "is_active": True,
    "created_at": "04.01.2025 09:12:08",
}

WEBHOOK_HISTORY: dict[str, Any] = {
    "requests": [
        {
            "id": 7,
            "method": "POST",
            "source_ip": "203.0.113.5",
            "content_type": "application/json",
            "query": "",
            "headers": {"User-Agent": "Grafana"},
            "body": '{"title":"CPU"}',
            "size": 15,
            "status": "success",
            "error_code": "",
            "rendered_message": "CPU: high",
            "message_tid": "m1",
            "priority": None,
            "duration_ms": 12,
            "created_at": "04.01.2025 09:12:08",
        }
    ],
    "total": 1,
    "page": 1,
    "per": 50,
    "retention_days": 7,
    "webhook": {"tid": "wh1", "name": "Grafana", "url": "grafana-alerts", "is_active": True},
}

API_KEY: dict[str, Any] = {
    "tid": "key1",
    "name": "ci-agent",
    "token": "pa_live_xxx",
    "is_active": True,
    "created_at": "04.01.2025 09:12:08",
}

SUCCESS: dict[str, Any] = {"data": "success"}


ANSWER: dict[str, Any] = {"option": "approve", "label": "Approve", "text": None}


def question(status: str, *, answer: dict[str, Any] | None = ANSWER) -> dict[str, Any]:
    """A Question body; ``answer`` is dropped for pending questions."""
    return {
        "tid": "q_8f2k",
        "status": status,
        "question": "Deploy v1.4.2 to production?",
        "options": [{"id": "approve", "label": "Approve"}, {"id": "deny", "label": "Deny"}],
        "allow_text": False,
        "answer": None if status == "pending" else answer,
        "answered_at": "2026-12-20T10:01:12Z" if status == "answered" else None,
        "expires_at": "2026-12-20T11:00:00Z",
        "created_at": "2026-12-20T10:00:00Z",
        "message_tid": "m_3jd9",
        "unknown_field": "ignored",
    }
