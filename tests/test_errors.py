from __future__ import annotations

import json

import httpx
import pytest
import respx

from pocketalert import (
    APIConnectionError,
    APIConnectionTimeoutError,
    APIError,
    AuthenticationError,
    BadRequestError,
    ConflictError,
    InternalServerError,
    NotFoundError,
    PermissionDeniedError,
    PocketAlert,
    PocketAlertError,
    RateLimitError,
    UnprocessableEntityError,
)


@pytest.mark.parametrize(
    ("status", "error_class"),
    [
        (400, BadRequestError),
        (401, AuthenticationError),
        (403, PermissionDeniedError),
        (404, NotFoundError),
        (409, ConflictError),
        (422, UnprocessableEntityError),
        (429, RateLimitError),
        (500, InternalServerError),
        (502, InternalServerError),
        (503, InternalServerError),
        (418, APIError),
        (405, APIError),
    ],
)
def test_status_maps_to_error_class(
    api: respx.MockRouter, client: PocketAlert, status: int, error_class: type[APIError]
) -> None:
    api.get("/v1/devices").respond(
        status, json={"error": "boom", "details": "more"}, headers={"X-Request-Id": "r1"}
    )

    with pytest.raises(error_class) as info:
        client.devices.list()

    error = info.value
    assert type(error) is error_class
    assert isinstance(error, APIError)
    assert isinstance(error, PocketAlertError)
    assert error.status_code == status
    assert error.status == status
    assert error.message == "boom"
    assert error.details == "more"
    assert error.body == {"error": "boom", "details": "more"}
    assert error.headers["X-Request-Id"] == "r1"
    assert str(error) == f"{status}: boom"


def test_500_record_not_found_is_not_found(api: respx.MockRouter, client: PocketAlert) -> None:
    route = api.get("/v1/applications/missing").respond(500, json={"error": "record not found"})

    with pytest.raises(NotFoundError) as info:
        client.applications.get("missing")

    assert info.value.status_code == 500
    assert info.value.message == "record not found"
    assert route.call_count == 1


def test_500_with_other_error_is_internal_server_error(
    api: respx.MockRouter, client: PocketAlert
) -> None:
    api.post("/v1/messages").respond(500, json={"error": "record not found for user"})

    with pytest.raises(InternalServerError):
        client.messages.send(title="t", message="m")


def test_message_falls_back_to_raw_body(api: respx.MockRouter, client: PocketAlert) -> None:
    api.get("/v1/devices").respond(502, text="<html>Bad gateway</html>")

    with pytest.raises(InternalServerError) as info:
        client.devices.list()

    assert info.value.message == "<html>Bad gateway</html>"
    assert info.value.body == "<html>Bad gateway</html>"


def test_message_falls_back_to_json_body_without_error(
    api: respx.MockRouter, client: PocketAlert
) -> None:
    api.post("/v1/apikeys").respond(400, json={"message": "nope"})

    with pytest.raises(BadRequestError) as info:
        client.api_keys.create(name="x")

    assert json.loads(info.value.message) == {"message": "nope"}


def test_message_falls_back_to_status_text(api: respx.MockRouter, client: PocketAlert) -> None:
    api.delete("/v1/devices/d1").respond(403)

    with pytest.raises(PermissionDeniedError) as info:
        client.devices.delete("d1")

    assert info.value.message == "Forbidden"
    assert info.value.details is None


def test_rate_limit_fields(api: respx.MockRouter, client: PocketAlert) -> None:
    api.post("/v1/messages").respond(
        429,
        json={
            "error": "Daily message limit reached",
            "limit": 50,
            "used": 50,
            "resets_at": "2026-09-25T00:00:00Z",
            "upgrade_url": "https://pocketalert.app/pricing",
        },
        headers={"Retry-After": "36000"},
    )

    with pytest.raises(RateLimitError) as info:
        client.messages.send(title="t", message="m")

    error = info.value
    assert error.limit == 50
    assert error.used == 50
    assert error.resets_at == "2026-09-25T00:00:00Z"
    assert error.upgrade_url == "https://pocketalert.app/pricing"
    assert error.retry_after == 36000
    assert error.message == "Daily message limit reached"


def test_rate_limit_without_body_fields(api: respx.MockRouter, client: PocketAlert) -> None:
    api.post("/v1/messages").respond(429, json={"error": "slow down"})

    with pytest.raises(RateLimitError) as info:
        client.messages.send(title="t", message="m")

    assert info.value.limit is None
    assert info.value.retry_after is None


def test_network_error_is_connection_error(api: respx.MockRouter, client: PocketAlert) -> None:
    api.post("/v1/messages").mock(side_effect=httpx.ConnectError("refused"))

    with pytest.raises(APIConnectionError) as info:
        client.messages.send(title="t", message="m")

    assert not isinstance(info.value, APIConnectionTimeoutError)
    assert isinstance(info.value.__cause__, httpx.ConnectError)


def test_timeout_is_timeout_error(api: respx.MockRouter, client: PocketAlert) -> None:
    api.post("/v1/messages").mock(side_effect=httpx.ReadTimeout("slow"))

    with pytest.raises(APIConnectionTimeoutError) as info:
        client.messages.send(title="t", message="m")

    assert isinstance(info.value, APIConnectionError)


def test_invalid_json_on_success_raises(api: respx.MockRouter, client: PocketAlert) -> None:
    api.get("/v1/devices").respond(200, text="not json")

    with pytest.raises(PocketAlertError, match="Expected a JSON response"):
        client.devices.list()


def test_void_endpoint_tolerates_non_json_success(
    api: respx.MockRouter, client: PocketAlert
) -> None:
    api.delete("/v1/devices/d1").respond(200, text="OK")

    assert client.devices.delete("d1") is None
