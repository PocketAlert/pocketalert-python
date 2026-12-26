from __future__ import annotations

import httpx
import pytest
import respx

from pocketalert import AsyncPocketAlert, PocketAlert, PocketAlertError, __version__

from .helpers import BASE_URL
from .payloads import DEVICE


def test_api_key_is_sent_as_token_header(api: respx.MockRouter, client: PocketAlert) -> None:
    route = api.get("/v1/devices").respond(200, json=[DEVICE])

    client.devices.list()

    request = route.calls.last.request
    assert request.headers["Token"] == "test-key"
    assert "Authorization" not in request.headers


def test_bearer_token_is_sent_as_authorization_header(api: respx.MockRouter) -> None:
    route = api.get("/v1/devices").respond(200, json=[])

    with PocketAlert(bearer_token="jwt-value", base_url=BASE_URL) as pa:
        pa.devices.list()

    request = route.calls.last.request
    assert request.headers["Authorization"] == "Bearer jwt-value"
    assert "Token" not in request.headers


def test_bearer_token_wins_over_env_api_key(
    api: respx.MockRouter, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("POCKETALERT_API_KEY", "env-key")
    route = api.get("/v1/devices").respond(200, json=[])

    with PocketAlert(bearer_token="jwt-value", base_url=BASE_URL) as pa:
        pa.devices.list()

    assert "Token" not in route.calls.last.request.headers


def test_user_agent_and_accept_headers(api: respx.MockRouter, client: PocketAlert) -> None:
    route = api.get("/v1/devices").respond(200, json=[])

    client.devices.list()

    request = route.calls.last.request
    assert request.headers["User-Agent"] == f"pocketalert-python/{__version__}"
    assert request.headers["Accept"] == "application/json"


def test_env_fallback_for_api_key_and_base_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("POCKETALERT_API_KEY", "env-key")
    monkeypatch.setenv("POCKETALERT_BASE_URL", "https://env.example.com/")

    with respx.mock(base_url="https://env.example.com") as router:
        route = router.get("/v1/devices").respond(200, json=[])
        with PocketAlert() as pa:
            assert pa.base_url == "https://env.example.com"
            pa.devices.list()

    assert route.calls.last.request.headers["Token"] == "env-key"


def test_explicit_arguments_override_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("POCKETALERT_API_KEY", "env-key")
    monkeypatch.setenv("POCKETALERT_BASE_URL", "https://env.example.com")

    with respx.mock(base_url=BASE_URL) as router:
        route = router.get("/v1/devices").respond(200, json=[])
        with PocketAlert("explicit-key", base_url=BASE_URL) as pa:
            pa.devices.list()

    assert route.calls.last.request.headers["Token"] == "explicit-key"


def test_default_base_url() -> None:
    with PocketAlert("key") as pa:
        assert pa.base_url == "https://api.pocketalert.app"


def test_trailing_slash_is_stripped(api: respx.MockRouter) -> None:
    route = api.get("/v1/devices").respond(200, json=[])

    with PocketAlert("key", base_url=BASE_URL + "///") as pa:
        pa.devices.list()

    assert str(route.calls.last.request.url) == BASE_URL + "/v1/devices"


@pytest.mark.parametrize("env_value", [None, ""])
def test_missing_credential_fails_at_construction(
    monkeypatch: pytest.MonkeyPatch, env_value: str | None
) -> None:
    if env_value is not None:
        monkeypatch.setenv("POCKETALERT_API_KEY", env_value)

    with pytest.raises(PocketAlertError, match="POCKETALERT_API_KEY"):
        PocketAlert()
    with pytest.raises(PocketAlertError):
        AsyncPocketAlert()


def test_both_credentials_is_a_config_error() -> None:
    with pytest.raises(PocketAlertError, match="either"):
        PocketAlert("key", bearer_token="jwt")


def test_negative_max_retries_is_a_config_error() -> None:
    with pytest.raises(PocketAlertError):
        PocketAlert("key", max_retries=-1)


def test_default_headers_are_sent(api: respx.MockRouter) -> None:
    route = api.get("/v1/devices").respond(200, json=[])

    with PocketAlert("key", base_url=BASE_URL, default_headers={"X-Trace": "abc"}) as pa:
        pa.devices.list()

    assert route.calls.last.request.headers["X-Trace"] == "abc"


def test_timeout_is_applied_per_request(api: respx.MockRouter) -> None:
    route = api.get("/v1/devices").respond(200, json=[])

    with PocketAlert("key", base_url=BASE_URL, timeout=12.5) as pa:
        pa.devices.list()
        pa.devices.list(timeout=3)

    first, second = (call.request.extensions["timeout"] for call in route.calls)
    assert first["read"] == 12.5
    assert second["read"] == 3


def test_injected_http_client_is_used_and_not_closed(api: respx.MockRouter) -> None:
    api.get("/v1/devices").respond(200, json=[])
    http = httpx.Client(headers={"X-From-Custom-Client": "yes"})

    with PocketAlert("key", base_url=BASE_URL, http_client=http) as pa:
        pa.devices.list()

    assert api.calls.last.request.headers["X-From-Custom-Client"] == "yes"
    assert not http.is_closed
    http.close()


def test_owned_http_client_is_closed() -> None:
    pa = PocketAlert("key")
    pa.close()
    assert pa._http.is_closed


def test_resources_are_exposed(client: PocketAlert) -> None:
    for name in (
        "messages",
        "scheduled_messages",
        "applications",
        "devices",
        "webhooks",
        "api_keys",
    ):
        assert getattr(client, name) is not None
