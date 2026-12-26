"""Every SDK method against a Prism mock of spec/openapi.json.

Prism runs with ``--errors``, so a request whose path, method, query or body does not
match the spec fails the call. Run through ``scripts/contract-test.sh``.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterator
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
import pytest

from pocketalert import (
    Action,
    ApiKey,
    ApiKeyCreated,
    Application,
    AsyncPocketAlert,
    Device,
    Message,
    MessagePage,
    MessageStat,
    MessageUsage,
    PocketAlert,
    Question,
    ScheduledMessage,
    ScheduledMessageCreated,
    SentMessage,
    Webhook,
    WebhookHistory,
)

PRISM_URL = os.environ.get("PRISM_URL")
TID = "qm47b9pzxzxgqm47b9pzxzxgq"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32

pytestmark = pytest.mark.skipif(not PRISM_URL, reason="PRISM_URL is not set")


@pytest.fixture
def client() -> Iterator[PocketAlert]:
    with PocketAlert("contract-test-key", base_url=PRISM_URL, max_retries=0) as pa:
        yield pa


SEND_RESULT = (SentMessage, ScheduledMessageCreated)

CALLS: list[tuple[str, Callable[[PocketAlert], Any], Any]] = [
    (
        "messages.send json",
        lambda pa: pa.messages.send(
            title="Deploy finished",
            message="v1.4.2 is live",
            application_id=TID,
            device_id="all",
            level="high",
            actions=[
                {"type": "view", "label": "Open", "value": "https://status.example.com"},
                Action(type="copy", label="Copy", value="v1.4.2"),
            ],
            send_at=datetime(2026, 10, 1, 9, 0, tzinfo=timezone.utc),
            image="https://example.com/chart.png",
        ),
        SEND_RESULT,
    ),
    (
        "messages.send int level + delay",
        lambda pa: pa.messages.send(title="t", message="m", level=-1, delay=timedelta(minutes=5)),
        SEND_RESULT,
    ),
    (
        "messages.send unix send_at",
        lambda pa: pa.messages.send(title="t", message="m", send_at=1790000000),
        SEND_RESULT,
    ),
    (
        "messages.send multipart",
        lambda pa: pa.messages.send(
            title="Chart",
            message="CPU",
            device_id=TID,
            level=2,
            actions=[{"type": "view", "label": "Open", "value": "https://example.com"}],
            delay="30m",
            image=PNG,
        ),
        SEND_RESULT,
    ),
    (
        "messages.list",
        lambda pa: pa.messages.list(offset=0, size=10, sort="asc", device_id=TID),
        MessagePage,
    ),
    ("messages.iterate", lambda pa: list(pa.messages.iterate(size=5)), list),
    ("messages.get", lambda pa: pa.messages.get(TID), Message),
    ("messages.delete", lambda pa: pa.messages.delete(TID), type(None)),
    ("messages.mark_read", lambda pa: pa.messages.mark_read(TID), type(None)),
    ("messages.mark_all_read", lambda pa: pa.messages.mark_all_read(), type(None)),
    ("messages.stats", lambda pa: pa.messages.stats(), list),
    ("messages.usage", lambda pa: pa.messages.usage(), MessageUsage),
    ("scheduled_messages.list", lambda pa: pa.scheduled_messages.list(status="all"), list),
    ("scheduled_messages.cancel", lambda pa: pa.scheduled_messages.cancel(TID), type(None)),
    ("applications.list", lambda pa: pa.applications.list(), list),
    ("applications.get", lambda pa: pa.applications.get(TID), Application),
    (
        "applications.create",
        lambda pa: pa.applications.create(
            name="Production API",
            description="prod",
            color="#FF5733",
            icon="server",
            default_level="high",
            is_active=True,
        ),
        Application,
    ),
    (
        "applications.update",
        lambda pa: pa.applications.update(TID, name="Renamed", default_level=0),
        type(None),
    ),
    ("applications.delete", lambda pa: pa.applications.delete(TID), type(None)),
    ("devices.list", lambda pa: pa.devices.list(), list),
    ("devices.get", lambda pa: pa.devices.get(TID), Device),
    ("devices.update", lambda pa: pa.devices.update(TID, name="Work iPhone"), type(None)),
    ("devices.delete", lambda pa: pa.devices.delete(TID), type(None)),
    ("webhooks.list", lambda pa: pa.webhooks.list(), list),
    ("webhooks.get", lambda pa: pa.webhooks.get(TID), Webhook),
    (
        "webhooks.create",
        lambda pa: pa.webhooks.create(
            name="Grafana",
            message="%title%: %message%",
            url="grafana-alerts",
            application_id=TID,
            device_id="all",
            default_level=1,
            actions=[{"type": "view", "label": "Open", "value": "%url%"}],
        ),
        Webhook,
    ),
    (
        "webhooks.update",
        lambda pa: pa.webhooks.update(
            TID, name="Grafana", message="*", device_id="all", is_active=True
        ),
        type(None),
    ),
    ("webhooks.delete", lambda pa: pa.webhooks.delete(TID), type(None)),
    (
        "webhooks.history",
        lambda pa: pa.webhooks.history(TID, page=1, per=50, status="success"),
        WebhookHistory,
    ),
    ("api_keys.list", lambda pa: pa.api_keys.list(), list),
    ("api_keys.create", lambda pa: pa.api_keys.create(name="ci-agent"), ApiKeyCreated),
    ("api_keys.delete", lambda pa: pa.api_keys.delete(TID), type(None)),
    (
        "questions.create",
        lambda pa: pa.questions.create(
            question="Deploy v1.4.2 to production?",
            title="Deploy",
            details="3 commits since v1.4.1",
            options=["Ship it", {"id": "abort", "label": "Abort", "destructive": True}],
            allow_text=True,
            text_placeholder="Reason",
            default_answer="abort",
            timeout=timedelta(minutes=10),
            wait=0,
            application_id=TID,
            device_id="all",
            level="high",
            callback_url="https://example.com/approvals",
        ),
        Question,
    ),
    ("questions.create minimal", lambda pa: pa.questions.create(question="Go?"), Question),
    ("questions.get", lambda pa: pa.questions.get(TID, wait=1), Question),
    ("questions.list", lambda pa: pa.questions.list(status="pending"), list),
    ("questions.cancel", lambda pa: pa.questions.cancel(TID), Question),
]


@pytest.mark.parametrize(("call", "expected"), [c[1:] for c in CALLS], ids=[c[0] for c in CALLS])
def test_method_matches_spec(
    client: PocketAlert, call: Callable[[PocketAlert], Any], expected: Any
) -> None:
    assert isinstance(call(client), expected)


def test_list_items_parse(client: PocketAlert) -> None:
    assert all(isinstance(m, MessageStat) for m in client.messages.stats())
    assert all(isinstance(s, ScheduledMessage) for s in client.scheduled_messages.list())
    assert all(isinstance(a, Application) for a in client.applications.list())
    assert all(isinstance(d, Device) for d in client.devices.list())
    assert all(isinstance(w, Webhook) for w in client.webhooks.list())
    assert all(isinstance(k, ApiKey) for k in client.api_keys.list())
    assert all(isinstance(q, Question) for q in client.questions.list())
    assert all(isinstance(m, Message) for m in client.messages.list().data)


def test_prism_rejects_requests_that_violate_the_spec() -> None:
    headers = {"Token": "contract-test-key"}
    with httpx.Client(base_url=str(PRISM_URL), headers=headers) as http:
        bad_body = http.post("/v1/messages", json={"title": "only a title"})
        bad_form = http.post(
            "/v1/messages", data={"message": "no title"}, files={"image": ("a.png", PNG)}
        )
        bad_query = http.get("/v2/messages", params={"sort": "sideways"})
        unknown_path = http.get("/v1/messages/usage/extra")
        bad_question = http.post("/v1/ask", json={"options": ["Yes"]})

    # Prism answers an invalid request with the operation's 400 response when the spec
    # defines one, otherwise with 422.
    assert bad_body.status_code == 400
    assert bad_form.status_code == 400
    assert bad_query.status_code == 422
    assert unknown_path.status_code == 404
    assert bad_question.status_code == 400


def test_ask_returns_answered_question(client: PocketAlert) -> None:
    answered = client.ask("Deploy v1.4.2 to production?", timeout=60, max_wait=5)

    assert isinstance(answered, Question)
    assert answered.status != "pending"


async def test_async_client_smoke() -> None:
    async with AsyncPocketAlert("contract-test-key", base_url=PRISM_URL, max_retries=0) as pa:
        sent = await pa.messages.send(title="t", message="m", level="low", image=PNG)
        page = await pa.messages.list(size=1)
        messages = [m async for m in pa.messages.iterate(size=1)]
        asked = await pa.questions.create(question="Go?", options=["Yes", "No"], wait=1)

    assert isinstance(sent, SEND_RESULT)
    assert isinstance(page, MessagePage)
    assert all(isinstance(m, Message) for m in messages)
    assert isinstance(asked, Question)
