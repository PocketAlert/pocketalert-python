from __future__ import annotations

import httpx
import pytest
import respx

from pocketalert import (
    APIConnectionError,
    APIConnectionTimeoutError,
    BadRequestError,
    InternalServerError,
    NotFoundError,
    PocketAlert,
    RateLimitError,
)
from pocketalert._base import backoff_delay

from .helpers import BASE_URL, multipart
from .payloads import DEVICE, SENT_MESSAGE, SUCCESS


def test_get_retried_on_503_then_succeeds(
    api: respx.MockRouter, client: PocketAlert, sleeps: list[float]
) -> None:
    route = api.get("/v1/devices").mock(
        side_effect=[
            httpx.Response(503, json={"error": "unavailable"}),
            httpx.Response(200, json=[DEVICE]),
        ]
    )

    devices = client.devices.list()

    assert [d.tid for d in devices] == ["dev1"]
    assert route.call_count == 2
    assert len(sleeps) == 1
    assert 0.375 <= sleeps[0] <= 0.625


def test_post_not_retried_on_503(
    api: respx.MockRouter, client: PocketAlert, sleeps: list[float]
) -> None:
    route = api.post("/v1/messages").respond(503, json={"error": "unavailable"})

    with pytest.raises(InternalServerError):
        client.messages.send(title="t", message="m")

    assert route.call_count == 1
    assert sleeps == []


def test_post_retried_on_429_with_retry_after_zero(
    api: respx.MockRouter, client: PocketAlert, sleeps: list[float]
) -> None:
    route = api.post("/v1/messages").mock(
        side_effect=[
            httpx.Response(429, json={"error": "slow down"}, headers={"Retry-After": "0"}),
            httpx.Response(201, json=SENT_MESSAGE),
        ]
    )

    result = client.messages.send(title="t", message="m")

    assert result.tid == SENT_MESSAGE["tid"]
    assert route.call_count == 2
    assert sleeps == [0.0]


def test_no_retry_on_429_with_long_retry_after(
    api: respx.MockRouter, client: PocketAlert, sleeps: list[float]
) -> None:
    route = api.post("/v1/messages").respond(
        429,
        json={"error": "Daily message limit reached", "limit": 50, "used": 50},
        headers={"Retry-After": "3600"},
    )

    with pytest.raises(RateLimitError) as info:
        client.messages.send(title="t", message="m")

    assert info.value.retry_after == 3600
    assert route.call_count == 1
    assert sleeps == []


def test_no_retry_on_429_without_retry_after(
    api: respx.MockRouter, client: PocketAlert, sleeps: list[float]
) -> None:
    route = api.get("/v1/devices").respond(429, json={"error": "slow down"})

    with pytest.raises(RateLimitError):
        client.devices.list()

    assert route.call_count == 1
    assert sleeps == []


def test_retry_after_header_sets_delay_for_5xx(
    api: respx.MockRouter, client: PocketAlert, sleeps: list[float]
) -> None:
    api.get("/v1/devices").mock(
        side_effect=[
            httpx.Response(503, headers={"Retry-After": "2"}),
            httpx.Response(200, json=[]),
        ]
    )

    client.devices.list()

    assert sleeps == [2.0]


def test_idempotency_key_is_identical_across_retries(
    api: respx.MockRouter, client: PocketAlert
) -> None:
    route = api.post("/v1/messages").mock(
        side_effect=[
            httpx.Response(429, headers={"Retry-After": "0"}),
            httpx.Response(429, headers={"Retry-After": "1"}),
            httpx.Response(201, json=SENT_MESSAGE),
        ]
    )

    client.messages.send(title="t", message="m")

    keys = {call.request.headers["Idempotency-Key"] for call in route.calls}
    assert route.call_count == 3
    assert len(keys) == 1


def test_multipart_body_is_replayed_on_retry(api: respx.MockRouter, client: PocketAlert) -> None:
    route = api.post("/v1/messages").mock(
        side_effect=[
            httpx.Response(429, headers={"Retry-After": "0"}),
            httpx.Response(201, json=SENT_MESSAGE),
        ]
    )

    client.messages.send(title="t", message="m", image=b"\x89PNG\r\n\x1a\nxx")

    first, second = (multipart(call.request) for call in route.calls)
    assert first == second
    assert second[1]["image"][2] == b"\x89PNG\r\n\x1a\nxx"


def test_gives_up_after_max_retries(
    api: respx.MockRouter, client: PocketAlert, sleeps: list[float]
) -> None:
    route = api.delete("/v1/devices/d1").respond(502)

    with pytest.raises(InternalServerError):
        client.devices.delete("d1")

    assert route.call_count == 3
    assert len(sleeps) == 2
    assert 0.375 <= sleeps[0] <= 0.625
    assert 0.75 <= sleeps[1] <= 1.25


def test_max_retries_zero_disables_retries(api: respx.MockRouter, sleeps: list[float]) -> None:
    route = api.get("/v1/devices").respond(503)
    pa = PocketAlert("key", base_url=BASE_URL, max_retries=0)
    pa._sleep = sleeps.append

    with pytest.raises(InternalServerError):
        pa.devices.list()

    assert route.call_count == 1
    assert sleeps == []


@pytest.mark.parametrize("status", [408, 500, 502, 503, 504])
def test_put_retried_on_retryable_statuses(
    api: respx.MockRouter, client: PocketAlert, status: int
) -> None:
    route = api.put("/v1/devices/d1").mock(
        side_effect=[httpx.Response(status), httpx.Response(200, json=SUCCESS)]
    )

    client.devices.update("d1", name="Phone")

    assert route.call_count == 2


def test_record_not_found_is_never_retried(
    api: respx.MockRouter, client: PocketAlert, sleeps: list[float]
) -> None:
    route = api.get("/v1/devices/tid/x").respond(500, json={"error": "record not found"})

    with pytest.raises(NotFoundError):
        client.devices.get("x")

    assert route.call_count == 1
    assert sleeps == []


def test_4xx_is_not_retried(api: respx.MockRouter, client: PocketAlert) -> None:
    route = api.get("/v1/devices").respond(400, json={"error": "bad"})

    with pytest.raises(BadRequestError):
        client.devices.list()

    assert route.call_count == 1


def test_get_retried_on_network_error(
    api: respx.MockRouter, client: PocketAlert, sleeps: list[float]
) -> None:
    route = api.get("/v1/devices").mock(
        side_effect=[httpx.ConnectError("refused"), httpx.Response(200, json=[])]
    )

    assert client.devices.list() == []
    assert route.call_count == 2
    assert len(sleeps) == 1


def test_get_timeout_retried_then_raises(
    api: respx.MockRouter, client: PocketAlert, sleeps: list[float]
) -> None:
    route = api.get("/v1/devices").mock(side_effect=httpx.ReadTimeout("slow"))

    with pytest.raises(APIConnectionTimeoutError):
        client.devices.list()

    assert route.call_count == 3
    assert len(sleeps) == 2


def test_post_not_retried_on_network_error(
    api: respx.MockRouter, client: PocketAlert, sleeps: list[float]
) -> None:
    route = api.post("/v1/messages").mock(side_effect=httpx.ConnectError("refused"))

    with pytest.raises(APIConnectionError):
        client.messages.send(title="t", message="m")

    assert route.call_count == 1
    assert sleeps == []


def test_http_date_retry_after(api: respx.MockRouter, client: PocketAlert) -> None:
    api.post("/v1/messages").respond(
        429, headers={"Retry-After": "Wed, 21 Oct 2015 07:28:00 GMT"}, json={"error": "x"}
    )

    with pytest.raises(RateLimitError) as info:
        client.messages.send(title="t", message="m")

    assert info.value.retry_after == 0.0


@pytest.mark.parametrize(("attempt", "base"), [(0, 0.5), (1, 1.0), (3, 4.0), (4, 8.0), (9, 8.0)])
def test_backoff_is_capped_with_jitter(attempt: int, base: float) -> None:
    delays = [backoff_delay(attempt) for _ in range(200)]

    assert all(base * 0.75 <= d <= base * 1.25 for d in delays)
    assert len(set(delays)) > 1
