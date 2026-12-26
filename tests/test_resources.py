from __future__ import annotations

import pytest
import respx

from pocketalert import (
    Action,
    ApiKey,
    ApiKeyCreated,
    Application,
    ConflictError,
    Device,
    PocketAlert,
    ScheduledMessage,
    Webhook,
    WebhookHistory,
)

from .helpers import json_body
from .payloads import (
    API_KEY,
    APPLICATION,
    DEVICE,
    SCHEDULED_MESSAGE,
    SUCCESS,
    WEBHOOK,
    WEBHOOK_HISTORY,
)


class TestScheduledMessages:
    def test_list_with_status(self, api: respx.MockRouter, client: PocketAlert) -> None:
        route = api.get("/v1/messages/scheduled").respond(200, json=[SCHEDULED_MESSAGE])

        result = client.scheduled_messages.list(status="all")

        assert route.calls.last.request.url.params["status"] == "all"
        assert result == [ScheduledMessage.from_dict(SCHEDULED_MESSAGE)]
        assert result[0].deliver_at == "01.10.2026 11:00:00"

    def test_list_default_sends_no_status(self, api: respx.MockRouter, client: PocketAlert) -> None:
        route = api.get("/v1/messages/scheduled").respond(200, json=[])

        assert client.scheduled_messages.list() == []
        assert route.calls.last.request.url.query == b""

    def test_cancel(self, api: respx.MockRouter, client: PocketAlert) -> None:
        route = api.delete("/v1/messages/scheduled/s1").respond(
            200, json={"message": "Scheduled message canceled"}
        )

        assert client.scheduled_messages.cancel("s1") is None
        assert route.called

    def test_cancel_conflict(self, api: respx.MockRouter, client: PocketAlert) -> None:
        api.delete("/v1/messages/scheduled/s1").respond(409, json={"error": "already sent"})

        with pytest.raises(ConflictError, match="already sent"):
            client.scheduled_messages.cancel("s1")


class TestApplications:
    def test_list_and_get(self, api: respx.MockRouter, client: PocketAlert) -> None:
        api.get("/v1/applications").respond(200, json=[APPLICATION])
        api.get("/v1/applications/app1").respond(200, json=APPLICATION)

        assert client.applications.list() == [Application.from_dict(APPLICATION)]
        assert client.applications.get("app1").color == "#FF5733"

    def test_create(self, api: respx.MockRouter, client: PocketAlert) -> None:
        route = api.post("/v1/applications").respond(201, json=APPLICATION)

        app = client.applications.create(
            name="Production API",
            description="Alerts from prod",
            color="#FF5733",
            icon="server",
            default_level="high",
            is_active=True,
        )

        assert json_body(route.calls.last.request) == {
            "name": "Production API",
            "description": "Alerts from prod",
            "color": "#FF5733",
            "icon": "server",
            "default_level": 1,
            "is_active": True,
        }
        assert app.tid == "app1"

    def test_update_sends_only_given_fields(
        self, api: respx.MockRouter, client: PocketAlert
    ) -> None:
        route = api.put("/v1/applications/app1").respond(200, json=SUCCESS)

        assert client.applications.update("app1", default_level=-1, is_active=False) is None
        assert json_body(route.calls.last.request) == {"default_level": -1, "is_active": False}

    def test_unknown_level_name_is_rejected(self, client: PocketAlert) -> None:
        with pytest.raises(ValueError, match="Unknown level"):
            client.applications.create(name="x", default_level="loud")  # type: ignore[arg-type]

    def test_delete(self, api: respx.MockRouter, client: PocketAlert) -> None:
        route = api.delete("/v1/applications/app1").respond(200, json=SUCCESS)

        client.applications.delete("app1")

        assert route.called


class TestDevices:
    def test_list(self, api: respx.MockRouter, client: PocketAlert) -> None:
        api.get("/v1/devices").respond(200, json=[DEVICE])

        assert client.devices.list() == [Device.from_dict(DEVICE)]

    def test_get_uses_tid_path(self, api: respx.MockRouter, client: PocketAlert) -> None:
        route = api.get("/v1/devices/tid/dev1").respond(200, json=DEVICE)

        device = client.devices.get("dev1")

        assert route.called
        assert device.serial_number == "abc123"

    def test_update(self, api: respx.MockRouter, client: PocketAlert) -> None:
        route = api.put("/v1/devices/dev1").respond(200, json=SUCCESS)

        client.devices.update("dev1", name="Work iPhone")

        assert json_body(route.calls.last.request) == {"name": "Work iPhone"}

    def test_delete(self, api: respx.MockRouter, client: PocketAlert) -> None:
        route = api.delete("/v1/devices/dev1").respond(200, json=SUCCESS)

        client.devices.delete("dev1")

        assert route.called


class TestWebhooks:
    def test_list_and_get(self, api: respx.MockRouter, client: PocketAlert) -> None:
        api.get("/v1/webhooks").respond(200, json=[WEBHOOK])
        api.get("/v1/webhooks/wh1").respond(200, json=WEBHOOK)

        assert client.webhooks.list() == [Webhook.from_dict(WEBHOOK)]
        webhook = client.webhooks.get("wh1")
        assert webhook.default_level == 1
        assert webhook.is_active is True

    def test_create_encodes_action_list(self, api: respx.MockRouter, client: PocketAlert) -> None:
        created = {key: value for key, value in WEBHOOK.items() if key != "is_active"}
        created.pop("default_level")
        route = api.post("/v1/webhooks").respond(201, json=created)

        webhook = client.webhooks.create(
            name="Grafana",
            message="%title%: %message%",
            url="grafana-alerts",
            application_id="app1",
            device_id="all",
            default_level="critical",
            actions=[
                {"type": "view", "label": "Open %title%", "value": "%url%"},
                Action(type="copy", label="Copy", value="%id%"),
            ],
        )

        assert json_body(route.calls.last.request) == {
            "name": "Grafana",
            "message": "%title%: %message%",
            "url": "grafana-alerts",
            "application_id": "app1",
            "device_id": "all",
            "default_level": 2,
            "actions": '[{"type":"view","label":"Open %title%","value":"%url%"},'
            '{"type":"copy","label":"Copy","value":"%id%"}]',
        }
        assert webhook.is_active is None
        assert webhook.default_level is None

    def test_create_passes_encoded_actions_through(
        self, api: respx.MockRouter, client: PocketAlert
    ) -> None:
        route = api.post("/v1/webhooks").respond(201, json=WEBHOOK)

        client.webhooks.create(name="n", message="*", actions='[{"type":"copy"}]')

        assert json_body(route.calls.last.request) == {
            "name": "n",
            "message": "*",
            "actions": '[{"type":"copy"}]',
        }

    def test_update(self, api: respx.MockRouter, client: PocketAlert) -> None:
        route = api.put("/v1/webhooks/wh1").respond(200, json=SUCCESS)

        client.webhooks.update("wh1", name="Grafana", message="*", is_active=True)

        assert json_body(route.calls.last.request) == {
            "name": "Grafana",
            "message": "*",
            "is_active": True,
        }

    def test_delete(self, api: respx.MockRouter, client: PocketAlert) -> None:
        route = api.delete("/v1/webhooks/wh1").respond(200, json=SUCCESS)

        client.webhooks.delete("wh1")

        assert route.called

    def test_history(self, api: respx.MockRouter, client: PocketAlert) -> None:
        route = api.get("/v1/webhooks/wh1/history").respond(200, json=WEBHOOK_HISTORY)

        history = client.webhooks.history("wh1", page=2, per=10, status="error")

        assert dict(route.calls.last.request.url.params) == {
            "page": "2",
            "per": "10",
            "status": "error",
        }
        assert isinstance(history, WebhookHistory)
        assert history.retention_days == 7
        assert history.webhook.name == "Grafana"
        request = history.requests[0]
        assert request.headers == {"User-Agent": "Grafana"}
        assert request.priority is None
        assert request.duration_ms == 12


class TestApiKeys:
    def test_list(self, api: respx.MockRouter, client: PocketAlert) -> None:
        api.get("/v1/apikeys").respond(200, json=[API_KEY])

        assert client.api_keys.list() == [ApiKey.from_dict(API_KEY)]

    def test_create(self, api: respx.MockRouter, client: PocketAlert) -> None:
        route = api.post("/v1/apikeys").respond(
            201, json={"tid": "key2", "name": "ci-agent", "token": "pa_new"}
        )

        created = client.api_keys.create(name="ci-agent")

        assert json_body(route.calls.last.request) == {"name": "ci-agent"}
        assert created == ApiKeyCreated(tid="key2", name="ci-agent", token="pa_new")

    def test_delete(self, api: respx.MockRouter, client: PocketAlert) -> None:
        route = api.delete("/v1/apikeys/key1").respond(200, json=SUCCESS)

        client.api_keys.delete("key1")

        assert route.called
