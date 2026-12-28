from __future__ import annotations

import io
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
import respx

from pocketalert import (
    Action,
    AsyncPocketAlert,
    Message,
    MessageStat,
    MessageUsage,
    PocketAlert,
    ScheduledMessageCreated,
    SentMessage,
)

from .helpers import json_body, multipart
from .payloads import SCHEDULED_CREATED, SENT_MESSAGE, SUCCESS, message, page

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


def test_send_minimal(api: respx.MockRouter, client: PocketAlert) -> None:
    route = api.post("/v1/messages").respond(201, json=SENT_MESSAGE)

    result = client.messages.send(title="Deploy finished", message="v1.4.2 is live")

    assert json_body(route.calls.last.request) == {
        "title": "Deploy finished",
        "message": "v1.4.2 is live",
    }
    assert route.calls.last.request.headers["content-type"] == "application/json"
    assert isinstance(result, SentMessage)
    assert result.tid == "zvtfxzk55fpqugz7ueslmse2a"
    assert result.priority == 1
    assert result.actions == (
        Action(type="view", label="Open", value="https://status.example.com"),
    )


def test_send_maps_every_param_to_json(api: respx.MockRouter, client: PocketAlert) -> None:
    route = api.post("/v1/messages").respond(201, json=SCHEDULED_CREATED)

    result = client.messages.send(
        title="Reminder",
        message="Stand-up",
        application_id="app1",
        device_id="dev1",
        level="high",
        actions=[
            {"type": "view", "label": "Open", "value": "https://example.com"},
            Action(type="copy", label="Copy code", value="1234"),
        ],
        send_at="2026-10-01T09:00:00Z",
        image="https://example.com/chart.png",
    )

    assert json_body(route.calls.last.request) == {
        "title": "Reminder",
        "message": "Stand-up",
        "application_id": "app1",
        "device_id": "dev1",
        "level": "high",
        "actions": [
            {"type": "view", "label": "Open", "value": "https://example.com"},
            {"type": "copy", "label": "Copy code", "value": "1234"},
        ],
        "send_at": "2026-10-01T09:00:00Z",
        "image": "https://example.com/chart.png",
    }
    assert isinstance(result, ScheduledMessageCreated)
    assert result.scheduled is True
    assert result.deliver_at_utc == "2026-10-01T09:00:00Z"
    assert result.tz == "Europe/Berlin"


def test_send_integer_level(api: respx.MockRouter, client: PocketAlert) -> None:
    route = api.post("/v1/messages").respond(201, json=SENT_MESSAGE)

    client.messages.send(title="t", message="m", level=-2)

    assert json_body(route.calls.last.request)["level"] == -2


@pytest.mark.parametrize(
    ("send_at", "expected"),
    [
        (datetime(2026, 10, 1, 9, 0, 30, 123456, tzinfo=timezone.utc), "2026-10-01T09:00:30+00:00"),
        (
            datetime(2026, 10, 1, 11, 0, tzinfo=timezone(timedelta(hours=2))),
            "2026-10-01T11:00:00+02:00",
        ),
        (datetime(2026, 10, 1, 9, 5, 59), "2026-10-01 09:05"),
        ("tomorrow-ish string", "tomorrow-ish string"),
        (1790000000, 1790000000),
    ],
)
def test_send_at_conversion(
    api: respx.MockRouter, client: PocketAlert, send_at: Any, expected: Any
) -> None:
    route = api.post("/v1/messages").respond(201, json=SCHEDULED_CREATED)

    client.messages.send(title="t", message="m", send_at=send_at)

    assert json_body(route.calls.last.request)["send_at"] == expected


@pytest.mark.parametrize(
    ("delay", "expected"),
    [("30m", "30m"), (90, "90"), (timedelta(hours=2, seconds=5), "7205")],
)
def test_delay_conversion(
    api: respx.MockRouter, client: PocketAlert, delay: Any, expected: str
) -> None:
    route = api.post("/v1/messages").respond(201, json=SCHEDULED_CREATED)

    client.messages.send(title="t", message="m", delay=delay)

    assert json_body(route.calls.last.request)["delay"] == expected


@pytest.mark.parametrize("bad", [True, 1.5])
def test_delay_rejects_wrong_types(client: PocketAlert, bad: Any) -> None:
    with pytest.raises(TypeError):
        client.messages.send(title="t", message="m", delay=bad)


def test_send_generates_uuid_idempotency_key(api: respx.MockRouter, client: PocketAlert) -> None:
    route = api.post("/v1/messages").respond(201, json=SENT_MESSAGE)

    client.messages.send(title="t", message="m")
    client.messages.send(title="t", message="m")

    first, second = (call.request.headers["Idempotency-Key"] for call in route.calls)
    assert uuid.UUID(first).version == 4
    assert first != second


def test_send_uses_given_idempotency_key(api: respx.MockRouter, client: PocketAlert) -> None:
    route = api.post("/v1/messages").respond(201, json=SENT_MESSAGE)

    client.messages.send(title="t", message="m", idempotency_key="deploy-42")

    assert route.calls.last.request.headers["Idempotency-Key"] == "deploy-42"


def test_send_bytes_image_uses_multipart(api: respx.MockRouter, client: PocketAlert) -> None:
    route = api.post("/v1/messages").respond(201, json=SENT_MESSAGE)
    send_at = datetime(2026, 10, 1, 9, 0, tzinfo=timezone.utc)

    client.messages.send(
        title="Chart",
        message="CPU",
        application_id="app1",
        level=2,
        actions=[{"type": "view", "label": "Open", "value": "https://example.com"}],
        send_at=send_at,
        image=PNG,
    )

    request = route.calls.last.request
    assert request.headers["content-type"].startswith("multipart/form-data; boundary=")
    fields, files = multipart(request)
    assert fields == {
        "title": "Chart",
        "message": "CPU",
        "application_id": "app1",
        "level": "2",
        "actions": '[{"type":"view","label":"Open","value":"https://example.com"}]',
        "send_at": "2026-10-01T09:00:00+00:00",
    }
    assert files == {"image": ("image.png", "image/png", PNG)}


def test_send_path_image(api: respx.MockRouter, client: PocketAlert, tmp_path: Path) -> None:
    route = api.post("/v1/messages").respond(201, json=SENT_MESSAGE)
    path = tmp_path / "photo.jpg"
    path.write_bytes(b"\xff\xd8\xff\xe0jpeg")

    client.messages.send(title="t", message="m", image=path, delay=60)

    fields, files = multipart(route.calls.last.request)
    assert fields == {"title": "t", "message": "m", "delay": "60"}
    assert files == {"image": ("photo.jpg", "image/jpeg", b"\xff\xd8\xff\xe0jpeg")}


def test_send_file_object_image_with_custom_filename(
    api: respx.MockRouter, client: PocketAlert
) -> None:
    route = api.post("/v1/messages").respond(201, json=SENT_MESSAGE)

    client.messages.send(
        title="t", message="m", image=io.BytesIO(b"GIF89a..."), image_filename="anim.gif"
    )

    _, files = multipart(route.calls.last.request)
    assert files == {"image": ("anim.gif", "image/gif", b"GIF89a...")}


def test_send_open_file_uses_its_name(
    api: respx.MockRouter, client: PocketAlert, tmp_path: Path
) -> None:
    route = api.post("/v1/messages").respond(201, json=SENT_MESSAGE)
    path = tmp_path / "shot.png"
    path.write_bytes(PNG)

    with path.open("rb") as handle:
        client.messages.send(title="t", message="m", image=handle)

    _, files = multipart(route.calls.last.request)
    assert files["image"][0] == "shot.png"


def test_send_rejects_text_mode_file(client: PocketAlert) -> None:
    with pytest.raises(TypeError, match="binary"):
        client.messages.send(title="t", message="m", image=io.StringIO("x"))  # type: ignore[arg-type]


def test_list_query_params(api: respx.MockRouter, client: PocketAlert) -> None:
    route = api.get("/v2/messages").respond(
        200, json=page([message("m1")], total=10, has_more=True, next_offset=6)
    )

    result = client.messages.list(offset=5, size=1, sort="asc", device_id="dev1")

    assert dict(route.calls.last.request.url.params) == {
        "offset": "5",
        "size": "1",
        "sort": "asc",
        "tid": "dev1",
    }
    assert result.meta.total == 10
    assert result.meta.has_more is True
    assert result.meta.next_offset == 6
    assert [m.tid for m in result.data] == ["m1"]


def test_list_without_params_sends_no_query(api: respx.MockRouter, client: PocketAlert) -> None:
    route = api.get("/v2/messages").respond(
        200, json=page([], total=0, has_more=False, next_offset=0)
    )

    client.messages.list()

    assert route.calls.last.request.url.query == b""


def test_iterate_follows_next_offset_across_pages(
    api: respx.MockRouter, client: PocketAlert
) -> None:
    route = api.get("/v2/messages").mock(
        side_effect=[
            respx.MockResponse(
                200,
                json=page([message("m1"), message("m2")], total=3, has_more=True, next_offset=2),
            ),
            respx.MockResponse(
                200, json=page([message("m3")], total=3, has_more=False, next_offset=3)
            ),
        ]
    )

    tids = [m.tid for m in client.messages.iterate(size=2, device_id="dev1")]

    assert tids == ["m1", "m2", "m3"]
    offsets = [call.request.url.params["offset"] for call in route.calls]
    assert offsets == ["0", "2"]
    assert all(call.request.url.params["size"] == "2" for call in route.calls)
    assert all(call.request.url.params["tid"] == "dev1" for call in route.calls)


def test_iterate_stops_when_offset_does_not_advance(
    api: respx.MockRouter, client: PocketAlert
) -> None:
    route = api.get("/v2/messages").respond(
        200, json=page([message("m1")], total=5, has_more=True, next_offset=0)
    )

    assert [m.tid for m in client.messages.iterate()] == ["m1"]
    assert route.call_count == 1


def test_get_message(api: respx.MockRouter, client: PocketAlert) -> None:
    api.get("/v1/messages/m1").respond(
        200, json=message("m1", is_read=True, attachment={"tid": "a", "file_size": 3})
    )

    result = client.messages.get("m1")

    assert isinstance(result, Message)
    assert result.is_read is True
    assert result.attachment is not None
    assert result.attachment.file_size == 3
    assert result.attachment.link is None


def test_delete_message(api: respx.MockRouter, client: PocketAlert) -> None:
    route = api.delete("/v1/messages/m1").respond(200, json=SUCCESS)

    assert client.messages.delete("m1") is None
    assert route.called


def test_mark_read(api: respx.MockRouter, client: PocketAlert) -> None:
    route = api.put("/v1/messages/m1").respond(200, json=SUCCESS)

    client.messages.mark_read("m1")

    assert json_body(route.calls.last.request) == {"is_read": True}


def test_mark_all_read(api: respx.MockRouter, client: PocketAlert) -> None:
    route = api.put("/v1/messages/read-all").respond(200, json=SUCCESS)

    client.messages.mark_all_read()

    assert route.calls.last.request.content == b""


def test_stats(api: respx.MockRouter, client: PocketAlert) -> None:
    api.get("/v1/messages/stat").respond(200, json=[{"date": "2026-09-20", "count": 42}])

    assert client.messages.stats() == [MessageStat(date="2026-09-20", count=42)]


def test_usage(api: respx.MockRouter, client: PocketAlert) -> None:
    api.get("/v1/messages/usage").respond(
        200,
        json={
            "used": 3,
            "limit": None,
            "unlimited": True,
            "rejected": 0,
            "resets_at": "2026-09-25T00:00:00Z",
        },
    )

    assert client.messages.usage() == MessageUsage(
        used=3, limit=None, unlimited=True, rejected=0, resets_at="2026-09-25T00:00:00Z"
    )


def test_tid_is_url_encoded(api: respx.MockRouter, client: PocketAlert) -> None:
    route = api.get(url__regex=r"/v1/messages/.+").respond(200, json=message())

    client.messages.get("a/b c")

    assert route.calls.last.request.url.raw_path == b"/v1/messages/a%2Fb%20c"


def test_empty_tid_is_rejected(client: PocketAlert) -> None:
    with pytest.raises(ValueError, match="tid"):
        client.messages.get("")


@pytest.mark.parametrize("tid", [".", ".."])
def test_dot_segment_tid_is_rejected(api: respx.MockRouter, client: PocketAlert, tid: str) -> None:
    with pytest.raises(ValueError, match="tid"):
        client.messages.get(tid)


@pytest.mark.parametrize("tid", ["bulk", "bulk/"])
def test_delete_refuses_bulk(api: respx.MockRouter, client: PocketAlert, tid: str) -> None:
    with pytest.raises(ValueError, match="bulk"):
        client.messages.delete(tid)

    assert not api.calls


async def test_async_delete_refuses_bulk(
    api: respx.MockRouter, async_client: AsyncPocketAlert
) -> None:
    with pytest.raises(ValueError, match="bulk"):
        await async_client.messages.delete("bulk")

    assert not api.calls
