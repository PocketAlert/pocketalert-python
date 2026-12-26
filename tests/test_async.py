from __future__ import annotations

import httpx
import pytest
import respx

from pocketalert import (
    APIConnectionError,
    AsyncPocketAlert,
    InternalServerError,
    NotFoundError,
    RateLimitError,
    ScheduledMessageCreated,
    SentMessage,
)

from .helpers import BASE_URL, json_body, multipart
from .payloads import DEVICE, SCHEDULED_CREATED, SENT_MESSAGE, SUCCESS, message, page


async def test_send_json(api: respx.MockRouter, async_client: AsyncPocketAlert) -> None:
    route = api.post("/v1/messages").respond(201, json=SENT_MESSAGE)

    result = await async_client.messages.send(title="t", message="m", level="critical")

    assert isinstance(result, SentMessage)
    request = route.calls.last.request
    assert json_body(request) == {"title": "t", "message": "m", "level": "critical"}
    assert request.headers["Token"] == "test-key"
    assert request.headers["Idempotency-Key"]


async def test_send_scheduled(api: respx.MockRouter, async_client: AsyncPocketAlert) -> None:
    api.post("/v1/messages").respond(201, json=SCHEDULED_CREATED)

    result = await async_client.messages.send(title="t", message="m", delay="30m")

    assert isinstance(result, ScheduledMessageCreated)


async def test_send_multipart(api: respx.MockRouter, async_client: AsyncPocketAlert) -> None:
    route = api.post("/v1/messages").respond(201, json=SENT_MESSAGE)

    await async_client.messages.send(title="t", message="m", image=b"GIF89a", level=1)

    fields, files = multipart(route.calls.last.request)
    assert fields == {"title": "t", "message": "m", "level": "1"}
    assert files == {"image": ("image.gif", "image/gif", b"GIF89a")}


async def test_error_mapping(api: respx.MockRouter, async_client: AsyncPocketAlert) -> None:
    api.get("/v1/webhooks/nope").respond(500, json={"error": "record not found"})
    api.post("/v1/messages").respond(
        429,
        json={"error": "limit", "limit": 50, "used": 50, "resets_at": "2026-09-25T00:00:00Z"},
        headers={"Retry-After": "7200"},
    )

    with pytest.raises(NotFoundError):
        await async_client.webhooks.get("nope")
    with pytest.raises(RateLimitError) as info:
        await async_client.messages.send(title="t", message="m")

    assert info.value.limit == 50
    assert info.value.retry_after == 7200


async def test_get_retried_on_503(
    api: respx.MockRouter, async_client: AsyncPocketAlert, sleeps: list[float]
) -> None:
    route = api.get("/v1/devices").mock(
        side_effect=[httpx.Response(503), httpx.Response(200, json=[DEVICE])]
    )

    devices = await async_client.devices.list()

    assert [d.tid for d in devices] == ["dev1"]
    assert route.call_count == 2
    assert len(sleeps) == 1


async def test_post_not_retried_on_503(
    api: respx.MockRouter, async_client: AsyncPocketAlert, sleeps: list[float]
) -> None:
    route = api.post("/v1/messages").respond(503)

    with pytest.raises(InternalServerError):
        await async_client.messages.send(title="t", message="m")

    assert route.call_count == 1
    assert sleeps == []


async def test_post_retried_on_429_keeps_idempotency_key(
    api: respx.MockRouter, async_client: AsyncPocketAlert, sleeps: list[float]
) -> None:
    route = api.post("/v1/messages").mock(
        side_effect=[
            httpx.Response(429, headers={"Retry-After": "0"}),
            httpx.Response(201, json=SENT_MESSAGE),
        ]
    )

    await async_client.messages.send(title="t", message="m")

    keys = {call.request.headers["Idempotency-Key"] for call in route.calls}
    assert route.call_count == 2
    assert len(keys) == 1
    assert sleeps == [0.0]


async def test_network_error(api: respx.MockRouter, async_client: AsyncPocketAlert) -> None:
    api.post("/v1/messages").mock(side_effect=httpx.ConnectError("refused"))

    with pytest.raises(APIConnectionError):
        await async_client.messages.send(title="t", message="m")


async def test_iterate(api: respx.MockRouter, async_client: AsyncPocketAlert) -> None:
    api.get("/v2/messages").mock(
        side_effect=[
            httpx.Response(200, json=page([message("m1")], total=2, has_more=True, next_offset=1)),
            httpx.Response(200, json=page([message("m2")], total=2, has_more=False, next_offset=2)),
        ]
    )

    tids = [m.tid async for m in async_client.messages.iterate(size=1)]

    assert tids == ["m1", "m2"]


async def test_other_resources(api: respx.MockRouter, async_client: AsyncPocketAlert) -> None:
    api.put("/v1/messages/read-all").respond(200, json=SUCCESS)
    api.delete("/v1/messages/scheduled/s1").respond(200, json={"message": "ok"})
    create = api.post("/v1/apikeys").respond(201, json={"tid": "k", "name": "n", "token": "t"})

    await async_client.messages.mark_all_read()
    await async_client.scheduled_messages.cancel("s1")
    created = await async_client.api_keys.create(name="n")

    assert created.token == "t"
    assert json_body(create.calls.last.request) == {"name": "n"}


async def test_context_manager_closes_owned_client() -> None:
    async with AsyncPocketAlert("key", base_url=BASE_URL) as pa:
        http = pa._http
    assert http.is_closed


async def test_injected_client_not_closed(api: respx.MockRouter) -> None:
    api.get("/v1/devices").respond(200, json=[])
    http = httpx.AsyncClient()

    async with AsyncPocketAlert(bearer_token="jwt", base_url=BASE_URL, http_client=http) as pa:
        await pa.devices.list()

    assert api.calls.last.request.headers["Authorization"] == "Bearer jwt"
    assert not http.is_closed
    await http.aclose()
